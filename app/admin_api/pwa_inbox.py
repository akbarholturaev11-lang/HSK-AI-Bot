"""Bounded, read-only unified Admin PWA inbox; no remote MCP or attachment access.

This projection does not invent triage state and deliberately keeps historical
Android reports that were never stored outside its claimed coverage.
"""
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import String, and_, case, func, or_, select
from sqlalchemy.orm import aliased

from app.db.models.admin_pwa_native_report import AdminPwaNativeReport
from app.db.models.message import Message
from app.db.models.admin_pwa_inbox_triage import AdminPwaInboxTriage
from app.db.models.bot_feedback import BotFeedback
from app.db.models.diagnostic import DiagnosticIncident, DiagnosticReceipt
from app.db.models.payment import Payment
from app.db.models.release_feedback import ReleaseFeedbackResponse
from app.db.models.user import User
from app.services.monitoring import catalog, source
from app.services.monitoring.intake import fingerprint

Source = Literal["bot", "release", "android", "payment", "technical", "diagnostic"]
RowId = Annotated[int, Field(strict=True, ge=1, le=2_147_483_647)]
_RANK = {"diagnostic": 0, "technical": 5, "payment": 4, "android": 3, "release": 2, "bot": 1}
_MAX_MESSAGE = 2000


class InboxCursor(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    created_at: datetime
    source: Source
    source_id: RowId
    unread: bool = True
    important: bool = False

    @field_validator("created_at", mode="before")
    @classmethod
    def require_timezone(cls, value):
        # The HTTP body has already been JSON-decoded into Python strings.
        # Strict Pydantic datetime otherwise rejects our own ISO cursor.
        if not isinstance(value, str) or not 20 <= len(value) <= 40:
            raise ValueError("Cursor must be a bounded ISO 8601 string")
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError("Cursor must include a timezone")
        return parsed.astimezone(timezone.utc)


class InboxRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    source: Source | Literal["all"] = "all"
    platform: Literal["android", "iphone_pwa", "telegram", "server"] | None = None
    priority: Literal["all", "important"] = "all"
    status: Literal["all", "new", "read", "assigned", "resolved"] = "all"
    period: Literal["all_time", "weekly", "monthly"] = "all_time"
    user_id: RowId | None = None
    search: str | None = Field(default=None, min_length=3, max_length=80)
    limit: Annotated[int, Field(strict=True, ge=1, le=50)] = 30
    before: InboxCursor | None = None

    @field_validator("search")
    @classmethod
    def bound_search(cls, value):
        if value is None:
            return None
        value = value.strip()
        if not 3 <= len(value) <= 80 or any(ord(c) < 32 or ord(c) == 127 for c in value):
            raise ValueError("Search must be 3–80 printable characters")
        return value


class InboxFeedbackDetailRequest(BaseModel):
    """A passkey-gated detail lookup, separate from the identifier-free inbox list."""
    model_config = ConfigDict(extra="forbid", strict=True)
    source: Literal["bot", "release"]
    source_id: RowId


def _literal_contains(column, needle):
    # Explicit ESCAPE ensures %, _ and backslash in user input are literal.
    escaped = needle.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return column.ilike(f"%{escaped}%", escape="\\")


def _search_payment_id(value):
    # Numeric IDs only; never search payment notes, account/bank data or receipts.
    digits = value.removeprefix("#")
    return int(digits) if digits.isascii() and digits.isdecimal() and len(digits) <= 10 else None


def _utc(value):
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


_AUTO_IMPORTANT = frozenset(("payment", "android", "technical"))


def _is_unread(row):
    return row["triage_status"] == "new"


def _is_important(source):
    return source in _AUTO_IMPORTANT

def _technical_explanation_code():
    """Classify only allowlisted event markers without selecting diagnostic text.

    Message.content contains arbitrary client-provided URL/stack/text. SQL CASE
    yields fixed enum values only; no raw diagnostic content is transmitted.
    Both the producer signature and the explicit recovery flag are required.
    """
    onboarding = and_(
        Message.content.startswith("APP ERROR KONTEXTI:\n- source: miniapp\n"),
        Message.content.contains("\n- event_source: course_v3_onboarding\n"),
        Message.content.contains("\n- error_name: OnboardingSaveResponseError\n"),
    )
    recovered = Message.content.contains('\n- extra: {"recovered": true')
    placement = Message.content.contains(
        "\n- error_message: course_level_change_requires_placement\n"
    )
    timed_out = Message.content.contains("\n- error_message: onboarding_save_timeout\n")
    return case(
        (and_(onboarding, recovered, placement), "onboarding_recovered_placement"),
        (and_(onboarding, recovered, timed_out), "onboarding_recovered_timeout"),
        (and_(onboarding, recovered), "onboarding_recovered"),
        (and_(onboarding, placement), "onboarding_placement_required"),
        (and_(onboarding, timed_out), "onboarding_timeout"),
        (onboarding, "onboarding_unconfirmed"),
        else_="unknown",
    )



def _before(query, timestamp, row_id, source, cursor, *, importance=None):
    if cursor is None:
        return query
    # Keyset order: unread first, then automatic importance, then newest.
    # Derive priority only from server-owned source identity, never admin flags.
    unread = case((func.coalesce(AdminPwaInboxTriage.status, "new") == "new", 1), else_=0)
    u, priority = int(cursor.unread), int(cursor.important)
    source_priority = int(_is_important(source)) if importance is None else importance
    rank = _RANK[source]
    anchor_rank = _RANK[cursor.source]
    if rank > anchor_rank:
        later = timestamp < cursor.created_at
    elif rank < anchor_rank:
        later = timestamp <= cursor.created_at
    else:
        later = or_(timestamp < cursor.created_at,
                    and_(timestamp == cursor.created_at, row_id < cursor.source_id))
    return query.where(or_(
        unread < u,
        and_(unread == u, or_(
            source_priority < priority,
            and_(source_priority == priority, later),
        )),
    ))


def _source_order(query, timestamp, row_id, take, *, importance=None):
    unread = case((func.coalesce(AdminPwaInboxTriage.status, "new") == "new", 1), else_=0)
    return query.order_by(unread.desc(), *((importance.desc(),) if importance is not None else ()),
                          timestamp.desc(), row_id.desc()).limit(take)

def _filters(query, request, timestamp, now):
    # Missing triage rows are new. Filter before taking each source's bounded
    # page so unrelated rows cannot hide matching records behind the limit.
    if request.status != "all":
        query = query.where(func.coalesce(AdminPwaInboxTriage.status, "new") == request.status)
    if request.period != "all_time":
        since = now - timedelta(days=7 if request.period == "weekly" else 30)
        query = query.where(timestamp >= since, timestamp <= now)
    return query


def source_eligible(source, now):
    """One source-owned visibility predicate shared by list, badge and bulk read."""
    if source == "bot":
        # Requests are created *before* a subscriber answers. Drafts must
        # never appear as alerts and cannot gain content just from aging.
        return and_(
            BotFeedback.status == "completed",
            or_(BotFeedback.liked_code.is_not(None),
                BotFeedback.liked_text.is_not(None),
                BotFeedback.disliked_code.is_not(None),
                BotFeedback.disliked_text.is_not(None),
                BotFeedback.disliked_attachment_file_id.is_not(None)),
        )
    if source == "release":
        return ReleaseFeedbackResponse.completed_at <= now
    if source == "android":
        return AdminPwaNativeReport.expires_at > now
    if source == "payment":
        return and_(Payment.payment_status == "pending",
                    Payment.screenshot_file_id.is_not(None),
                    Payment.submitted_at.is_not(None))
    if source == "technical":
        return and_(Message.role == "assistant",
                    Message.content_type == "app_error_context",
                    Message.created_at >= now - timedelta(days=30),
                    Message.created_at <= now)
    if source == "diagnostic":
        return and_(DiagnosticIncident.occurrence_count > 0, DiagnosticIncident.last_seen_at <= now,
                    or_(DiagnosticIncident.last_seen_at >= now - timedelta(days=catalog.RECEIPT_RETENTION_DAYS),
                        func.coalesce(AdminPwaInboxTriage.status, "new") != "resolved"))
    raise ValueError("unsupported inbox source")


def source_timestamp(source):
    return {
        "bot": func.coalesce(BotFeedback.completed_at, BotFeedback.created_at),
        "release": ReleaseFeedbackResponse.completed_at,
        "android": AdminPwaNativeReport.created_at,
        "payment": Payment.submitted_at,
        "technical": Message.created_at,
        "diagnostic": DiagnosticIncident.last_seen_at,
    }[source]


def _triage(row):
    return {
        "triage_status": row.triage_status or "new",
        "triage_priority": "important" if _is_important(row.source_type) else "normal",
        "triage_assigned_to": row.triage_assignee,
        "triage_read_at": _utc(row.triage_read_at).isoformat() if row.triage_read_at else None,
        "triage_resolved_at": _utc(row.triage_resolved_at).isoformat() if row.triage_resolved_at else None,
        "triage_revision": row.triage_revision or 0,
    }


async def unified_inbox(db, request: InboxRequest):
    """Read <= limit+1 per source, merge bounded rows with a stable cursor.

    No screenshot bytes, Telegram attachment IDs, raw Telegram IDs or other
    account identifiers are returned. Source-specific delivery state is NOT
    a fabricated inbox read/assigned/resolved status.
    """
    now = datetime.now(timezone.utc)
    sources = tuple(source for source in _RANK if request.source in ("all", source)
                    and (request.priority != "important" or _is_important(source) or source == "diagnostic"))
    gathered = []
    take = request.limit + 1
    search_start = now - timedelta(days=30) if request.search is not None else None

    if "diagnostic" in sources and request.user_id is None:
        gathered.extend(await _diagnostic_rows(db, request, now, take))

    if "bot" in sources:
        stamp = func.coalesce(BotFeedback.completed_at, BotFeedback.created_at)
        query = select(
            BotFeedback.id.label("source_id"), stamp.label("created_at"),
            func.cast("bot", String).label("source_type"),
            User.id.label("user_id"),
            func.substr(func.coalesce(BotFeedback.disliked_text, BotFeedback.liked_text,
                                      BotFeedback.disliked_code, BotFeedback.liked_code), 1,
                        _MAX_MESSAGE).label("message"),
            func.substr(BotFeedback.liked_text, 1, _MAX_MESSAGE).label("liked_detail"),
            func.substr(BotFeedback.disliked_text, 1, _MAX_MESSAGE).label("disliked_detail"),
            BotFeedback.liked_code.label("liked_code"),
            BotFeedback.disliked_code.label("disliked_code"),
            BotFeedback.disliked_attachment_file_id.is_not(None).label("has_attachment"),
            and_(BotFeedback.disliked_attachment_file_id.is_not(None),
                 BotFeedback.disliked_attachment_type.in_(("photo", "document")),
                 User.id.is_not(None)).label("image_preview_available"),
            BotFeedback.status.label("feedback_status"),
            BotFeedback.submitted_platform.label("submitted_platform"),
            AdminPwaInboxTriage.status.label("triage_status"),
            AdminPwaInboxTriage.priority.label("triage_priority"),
            AdminPwaInboxTriage.assigned_to_user_id.label("triage_assignee"),
            AdminPwaInboxTriage.read_at.label("triage_read_at"),
            AdminPwaInboxTriage.resolved_at.label("triage_resolved_at"),
            AdminPwaInboxTriage.revision.label("triage_revision"),
        ).outerjoin(AdminPwaInboxTriage, and_(
            AdminPwaInboxTriage.source == "bot",
            AdminPwaInboxTriage.source_id == BotFeedback.id)).outerjoin(User, User.id == BotFeedback.user_id)
        query = query.where(source_eligible("bot", now))
        if request.user_id is not None:
            query = query.where(User.id == request.user_id)
        if request.search is not None:
            visible_text = func.coalesce(BotFeedback.disliked_text, BotFeedback.liked_text,
                                         BotFeedback.disliked_code, BotFeedback.liked_code)
            query = query.where(stamp >= search_start, _literal_contains(visible_text, request.search))
        query = _filters(query, request, stamp, now)
        query = _before(query, stamp, BotFeedback.id, "bot", request.before)
        rows = (await db.execute(_source_order(query, stamp, BotFeedback.id, take))).all()
        for row in rows:
            gathered.append({
                "source": "bot", "source_id": row.source_id, "created_at": _utc(row.created_at),
                "platform": row.submitted_platform or "telegram_bot",
                "user_id": row.user_id, "message": row.message, "has_attachment": row.has_attachment,
                "image_preview_available": bool(row.image_preview_available),
                "feedback_status": row.feedback_status,
                # Structured Telegram feedback has separate positive and negative answers.
                # Do not lose the first answer when the second one was also supplied.
                "feedback_parts": {
                    "liked": row.liked_detail or row.liked_code,
                    "disliked": row.disliked_detail or row.disliked_code,
                    # Paid-plan follow-up reuses disliked_* columns to hold the
                    # subscriber's *reason*, even for a positive rating.
                    "paid": bool(row.liked_code and row.liked_code.startswith("paid_")),
                },
                **_triage(row),
                "rating": None, "notification_delivery": None, "app_version": None, "screen": None,
            })

    if "release" in sources:
        stamp = ReleaseFeedbackResponse.completed_at
        query = select(
            ReleaseFeedbackResponse.id.label("source_id"), stamp.label("created_at"),
            func.cast("release", String).label("source_type"),
            User.id.label("user_id"),
            func.substr(ReleaseFeedbackResponse.comment_text, 1, _MAX_MESSAGE).label("message"),
            ReleaseFeedbackResponse.attachment_file_id.is_not(None).label("has_attachment"),
            and_(ReleaseFeedbackResponse.attachment_file_id.is_not(None),
                 ReleaseFeedbackResponse.attachment_type.in_(("photo", "document")),
                 User.id.is_not(None)).label("image_preview_available"),
            ReleaseFeedbackResponse.rating.label("rating"),
            ReleaseFeedbackResponse.submitted_platform.label("submitted_platform"),
            AdminPwaInboxTriage.status.label("triage_status"),
            AdminPwaInboxTriage.priority.label("triage_priority"),
            AdminPwaInboxTriage.assigned_to_user_id.label("triage_assignee"),
            AdminPwaInboxTriage.read_at.label("triage_read_at"),
            AdminPwaInboxTriage.resolved_at.label("triage_resolved_at"),
            AdminPwaInboxTriage.revision.label("triage_revision"),
        ).outerjoin(AdminPwaInboxTriage, and_(
            AdminPwaInboxTriage.source == "release",
            AdminPwaInboxTriage.source_id == ReleaseFeedbackResponse.id)).outerjoin(
            User,
            or_(
                User.id == ReleaseFeedbackResponse.user_id,
                and_(
                    ReleaseFeedbackResponse.user_id.is_(None),
                    User.telegram_id > 0,
                    User.telegram_id == ReleaseFeedbackResponse.user_telegram_id,
                ),
            ),
        )
        if request.user_id is not None:
            query = query.where(User.id == request.user_id)
        if request.search is not None:
            query = query.where(stamp >= search_start,
                                _literal_contains(ReleaseFeedbackResponse.comment_text, request.search))
        query = _filters(query, request, stamp, now)
        query = _before(query, stamp, ReleaseFeedbackResponse.id, "release", request.before)
        rows = (await db.execute(_source_order(query, stamp, ReleaseFeedbackResponse.id, take))).all()
        for row in rows:
            gathered.append({
                "source": "release", "source_id": row.source_id, "created_at": _utc(row.created_at),
                "platform": row.submitted_platform or "telegram_bot",
                "user_id": row.user_id, "message": row.message, "has_attachment": row.has_attachment,
                "image_preview_available": bool(row.image_preview_available),
                "feedback_status": None, "rating": row.rating, "notification_delivery": None,
                **_triage(row),
                "app_version": None, "screen": None,
            })

    if "android" in sources:
        stamp = AdminPwaNativeReport.created_at
        query = select(
            AdminPwaNativeReport.id.label("source_id"), stamp.label("created_at"),
            func.cast("android", String).label("source_type"),
            AdminPwaNativeReport.user_id.label("user_id"),
            func.substr(AdminPwaNativeReport.description, 1, _MAX_MESSAGE).label("message"),
            AdminPwaNativeReport.attachment_bytes.is_not(None).label("has_attachment"),
            AdminPwaNativeReport.notification_state.label("notification_delivery"),
            AdminPwaNativeReport.app_version.label("app_version"),
            AdminPwaNativeReport.screen.label("screen"),
            AdminPwaNativeReport.submitted_platform.label("submitted_platform"),
            AdminPwaInboxTriage.status.label("triage_status"),
            AdminPwaInboxTriage.priority.label("triage_priority"),
            AdminPwaInboxTriage.assigned_to_user_id.label("triage_assignee"),
            AdminPwaInboxTriage.read_at.label("triage_read_at"),
            AdminPwaInboxTriage.resolved_at.label("triage_resolved_at"),
            AdminPwaInboxTriage.revision.label("triage_revision"),
        ).outerjoin(AdminPwaInboxTriage, and_(
            AdminPwaInboxTriage.source == "android",
            AdminPwaInboxTriage.source_id == AdminPwaNativeReport.id)).where(AdminPwaNativeReport.expires_at > now)
        if request.user_id is not None:
            query = query.where(AdminPwaNativeReport.user_id == request.user_id)
        if request.search is not None:
            query = query.where(stamp >= search_start,
                                _literal_contains(AdminPwaNativeReport.description, request.search))
        query = _filters(query, request, stamp, now)
        query = _before(query, stamp, AdminPwaNativeReport.id, "android", request.before)
        rows = (await db.execute(_source_order(query, stamp, AdminPwaNativeReport.id, take))).all()
        for row in rows:
            gathered.append({
                "source": "android", "source_id": row.source_id, "created_at": _utc(row.created_at),
                "platform": row.submitted_platform or "android",
                "user_id": row.user_id, "message": row.message, "has_attachment": row.has_attachment,
                "feedback_status": None, "rating": None, "notification_delivery": row.notification_delivery,
                **_triage(row),
                "app_version": row.app_version, "screen": row.screen,
            })


    if "technical" in sources:
        # Never SELECT raw diagnostic content. Only a fixed SQL CASE result
        # identifying an allowlisted producer/outcome may leave this boundary.
        stamp = Message.created_at
        query = select(
            Message.id.label("source_id"), stamp.label("created_at"),
            func.cast("technical", String).label("source_type"),
            Message.user_id.label("user_id"),
            _technical_explanation_code().label("technical_code"),
            AdminPwaInboxTriage.status.label("triage_status"),
            AdminPwaInboxTriage.priority.label("triage_priority"),
            AdminPwaInboxTriage.assigned_to_user_id.label("triage_assignee"),
            AdminPwaInboxTriage.read_at.label("triage_read_at"),
            AdminPwaInboxTriage.resolved_at.label("triage_resolved_at"),
            AdminPwaInboxTriage.revision.label("triage_revision"),
        ).outerjoin(AdminPwaInboxTriage, and_(
            AdminPwaInboxTriage.source == "technical",
            AdminPwaInboxTriage.source_id == Message.id,
        )).where(
            Message.role == "assistant",
            Message.content_type == "app_error_context",
            stamp >= now - timedelta(days=30),
            stamp <= now,
        )
        if request.user_id is not None:
            query = query.where(Message.user_id == request.user_id)
        if request.search is not None and request.search.casefold() not in "mini app technical error":
            query = query.where(Message.id == -1)
        query = _filters(query, request, stamp, now)
        query = _before(query, stamp, Message.id, "technical", request.before)
        rows = (await db.execute(_source_order(query, stamp, Message.id, take))).all()
        for row in rows:
            gathered.append({
                "source": "technical", "source_id": row.source_id,
                "created_at": _utc(row.created_at), "user_id": row.user_id,
                "message": "Mini App technical error", "technical_code": row.technical_code,
                "has_attachment": False,
                "image_preview_available": False,
                "feedback_status": None, "rating": None, "notification_delivery": None,
                "app_version": None, "screen": None, **_triage(row),
            })

    if "payment" in sources:
        stamp = Payment.submitted_at
        # Include only a RECEIVED pending receipt; drafts/no-upload never alert.
        # Payment triage is a viewing state, never financial approval.
        join_user = or_(
            User.id == Payment.user_id,
            and_(Payment.user_id.is_(None), Payment.user_telegram_id > 0,
                 User.telegram_id == Payment.user_telegram_id),
        )
        query = select(
            Payment.id.label("source_id"), stamp.label("created_at"),
            func.cast("payment", String).label("source_type"),
            User.id.label("user_id"),
            AdminPwaInboxTriage.status.label("triage_status"),
            AdminPwaInboxTriage.priority.label("triage_priority"),
            AdminPwaInboxTriage.assigned_to_user_id.label("triage_assignee"),
            AdminPwaInboxTriage.read_at.label("triage_read_at"),
            AdminPwaInboxTriage.resolved_at.label("triage_resolved_at"),
            AdminPwaInboxTriage.revision.label("triage_revision"),
        ).outerjoin(AdminPwaInboxTriage, and_(
            AdminPwaInboxTriage.source == "payment",
            AdminPwaInboxTriage.source_id == Payment.id,
        )).outerjoin(User, join_user).where(
            Payment.payment_status == "pending",
            Payment.screenshot_file_id.is_not(None),
        )
        if request.user_id is not None:
            query = query.where(User.id == request.user_id)
        if request.search is not None:
            number = _search_payment_id(request.search)
            query = query.where(stamp >= search_start, Payment.id == (number if number is not None else -1))
        query = _filters(query, request, stamp, now)
        query = _before(query, stamp, Payment.id, "payment", request.before)
        rows = (await db.execute(_source_order(query, stamp, Payment.id, take))).all()
        for row in rows:
            gathered.append({
                "source": "payment", "source_id": row.source_id,
                "created_at": _utc(row.created_at), "user_id": row.user_id,
                "message": None, "has_attachment": True, "feedback_status": None,
                "rating": None, "notification_delivery": None,
                "app_version": None, "screen": None, **_triage(row),
            })

    gathered.sort(key=lambda r: (
        int(_is_unread(r)), int(r["triage_priority"] == "important"),
        r["created_at"], _RANK[r["source"]], r["source_id"],
    ), reverse=True)
    page = gathered[:request.limit]
    await _diagnostic_impact(db, page, now)
    await _diagnostic_samples(db, page, now)
    next_before = None
    if len(gathered) > request.limit:
        last = page[-1]
        next_before = {"created_at": last["created_at"].isoformat(),
                       "source": last["source"], "source_id": last["source_id"],
                       "unread": _is_unread(last),
                       "important": last["triage_priority"] == "important"}
    for row in page:
        row["created_at"] = row["created_at"].isoformat()
    return {
        "items": page,
        "next_before": next_before,
        "search_window_days": 30 if request.search is not None else None,
        "attachment_access": "not_exposed",
        "triage_available": True,
        "historical_android_reports_complete": False,
        "history_note": "Android reports previously sent only to Telegram cannot be reconstructed",
    }


def _iso(value):
    return _utc(value).isoformat() if value else None


async def _diagnostic_rows(db, request, now, take):
    incident, triage = DiagnosticIncident, AdminPwaInboxTriage
    important = case((incident.severity.in_(("critical", "high")), 1), else_=0)
    stamp = incident.last_seen_at
    query = select(
        incident.id, incident.platform, incident.feature_code, incident.failure_code, incident.site_code,
        incident.severity, incident.first_version, incident.last_version, incident.first_seen_at, stamp,
        incident.occurrence_count, incident.refused_count, incident.reopened_at, incident.reopened_version,
        triage.status, triage.revision, triage.resolved_at,
    ).outerjoin(triage, and_(triage.source == "diagnostic", triage.source_id == incident.id))
    query = query.where(source_eligible("diagnostic", now))
    if request.platform:
        query = query.where(incident.platform == request.platform)
    if request.priority == "important":
        query = query.where(important == 1)
    if request.search:
        query = query.where(or_(*(_literal_contains(column, request.search) for column in (
            incident.feature_code, incident.failure_code, incident.site_code))))
    query = _filters(query, request, stamp, now)
    query = _before(query, stamp, incident.id, "diagnostic", request.before, importance=important)
    rows = (await db.execute(_source_order(query, stamp, incident.id, take, importance=important))).all()
    return [{
        "source": "diagnostic", "source_id": row.id, "created_at": _utc(row.last_seen_at),
        "platform": row.platform, "feature_code": row.feature_code, "failure_code": row.failure_code,
        "explanation_key": catalog.FAILURES.get(row.failure_code, ("normal", "diagFailureUnknown"))[1],
        "severity": row.severity, "first_version": row.first_version, "last_version": row.last_version,
        "first_seen_at": _iso(row.first_seen_at), "last_seen_at": _iso(row.last_seen_at),
        "occurrences": row.occurrence_count, "reopened_at": _iso(row.reopened_at),
        "reopened_version": row.reopened_version, "triage_status": row.status or "new",
        "triage_revision": row.revision or 0, "triage_resolved_at": _iso(row.resolved_at),
        "triage_priority": "important" if row.severity in ("critical", "high") else "normal",
        "_refused": row.refused_count,
    } for row in rows]


async def _diagnostic_impact(db, page, now):
    items = {item["source_id"]: item for item in page if item["source"] == "diagnostic"}
    if not items:
        return
    receipt = DiagnosticReceipt
    cutoff = now - timedelta(days=catalog.RECEIPT_RETENTION_DAYS)
    rows = (await db.execute(select(
        receipt.incident_id, func.count(receipt.user_id.distinct()),
        func.max(case((receipt.channel == "play", 1), else_=0)),
        func.max(case((receipt.channel == "direct", 1), else_=0)),
    ).where(receipt.incident_id.in_(items), receipt.received_at >= cutoff,
            receipt.received_at <= now).group_by(receipt.incident_id))).all()
    by_id = {row[0]: row[1:] for row in rows}
    for source_id, item in items.items():
        count, play, direct = by_id.get(source_id, (0, 0, 0))
        refused = item.pop("_refused")
        server_only = item["failure_code"] in catalog.SERVER_FAILURES
        partial = refused > 0 or item["first_seen_at"] < cutoff.isoformat()
        item["affected_accounts"] = None if server_only or (partial and not count) else count
        item["affected_state"] = ("unknown" if server_only or (partial and not count) else
                                  "partial" if partial else "within_retention")
        item["channels"] = [label for label, present in (("play", play), ("direct", direct)) if present]


async def _diagnostic_samples(db, page, now):
    """Attach the last reported sample to each diagnostic row on the page.

    One newest retained receipt per incident: the latest carrying a source
    location, else the latest carrying a category. Each is one row from its
    partial index, so the read never scans an incident's receipt history.
    Only server-allowlisted values are stored on a receipt and returned here.
    """
    items = {item["source_id"]: item for item in page if item["source"] == "diagnostic"}
    if not items:
        return
    receipt, incident = DiagnosticReceipt, DiagnosticIncident
    cutoff = now - timedelta(days=catalog.RECEIPT_RETENTION_DAYS)

    def latest(column):
        candidate = aliased(DiagnosticReceipt)
        return select(candidate.id).where(
            candidate.incident_id == incident.id, candidate.received_at >= cutoff, candidate.received_at <= now,
            getattr(candidate, column).is_not(None),
        ).order_by(candidate.received_at.desc(), candidate.id.desc()).limit(1).scalar_subquery()

    chosen = func.coalesce(latest("locations"), latest("category"))
    rows = (await db.execute(select(
        incident.id, receipt.received_at, receipt.app_version, receipt.category, receipt.error_name,
        receipt.reason_code, receipt.locations, receipt.source_commit,
    ).select_from(incident).join(receipt, receipt.id == chosen).where(incident.id.in_(items)))).all()
    for item in items.values():
        item["sample"] = None
        item["grouping"] = None
    # NXT-011: a learner-web JS incident is either one allowlisted exception
    # identity or the page-level group of failures reported without one.
    script = [source_id for source_id, item in items.items() if item["failure_code"] in catalog.DEBUG_FAILURES]
    if script:
        for row in (await db.execute(select(
            incident.id, incident.fingerprint, incident.platform, incident.feature_code,
            incident.failure_code, incident.site_code,
        ).where(incident.id.in_(script)))).all():
            if row.platform in catalog.DEBUG_PLATFORMS:
                page_level = row.fingerprint == fingerprint(
                    row.platform, row.feature_code, row.failure_code, row.site_code)
                items[row.id]["grouping"] = "page" if page_level else "exception"
    for row in rows:
        items[row.id]["sample"] = {
            "received_at": _iso(row.received_at), "app_version": row.app_version,
            "category": row.category if row.category in catalog.CATEGORIES else None,
            "error_name": row.error_name if row.error_name in catalog.ERROR_NAMES else None,
            "reason_code": row.reason_code if row.reason_code in catalog.REASONS else None,
            "locations": [{
                "asset_id": place["asset_id"], "path": catalog.DEBUG_ASSETS[place["asset_id"]],
                "line": place["line"],
                "column": place["column"] if type(place.get("column")) is int else None,
                # A link only for bytes proven identical to an immutable commit.
                "source_url": (source.source_url(row.source_commit, place["asset_id"], place["line"])
                               if place.get("verified") is True else None),
            } for place in (row.locations or [])[:catalog.MAX_FRAMES + 1]
                if isinstance(place, dict) and place.get("asset_id") in catalog.DEBUG_ASSETS
                and type(place.get("line")) is int],
        }


async def inbox_feedback_detail(db, request: InboxFeedbackDetailRequest):
    """Return one completed feedback and its linked user's display context.

    Never return Telegram IDs in the inbox list, analytics or external MCP.
    The HTTP route for this detail is strictly WebAuthn-session-gated.
    """
    now = datetime.now(timezone.utc)
    if request.source == "bot":
        record = (await db.execute(
            select(BotFeedback, User).outerjoin(User, User.id == BotFeedback.user_id)
            .where(BotFeedback.id == request.source_id, source_eligible("bot", now))
            .limit(1)
        )).one_or_none()
    else:
        record = (await db.execute(
            select(ReleaseFeedbackResponse, User).outerjoin(
                User,
                or_(
                    User.id == ReleaseFeedbackResponse.user_id,
                    and_(
                        ReleaseFeedbackResponse.user_id.is_(None),
                        User.telegram_id > 0,
                        User.telegram_id == ReleaseFeedbackResponse.user_telegram_id,
                    ),
                ),
            )
            .where(ReleaseFeedbackResponse.id == request.source_id,
                   source_eligible("release", now))
            .limit(1)
        )).one_or_none()
    if record is None:
        return None

    feedback, user = record
    telegram_id = (user.telegram_id if user and user.telegram_id and user.telegram_id > 0
                   else feedback.telegram_id if request.source == "bot"
                   else feedback.user_telegram_id)
    age_days = max(0, (now - _utc(user.created_at)).days) if user and user.created_at else None
    detail = {
        "source": request.source,
        "source_id": feedback.id,
        "platform": feedback.submitted_platform or "telegram_bot",
        "user_id": user.id if user else None,
        "name": (user.full_name or user.username) if user else None,
        "telegram_id": telegram_id if telegram_id and telegram_id > 0 else None,
        "language": user.language if user else (feedback.language if request.source == "bot" else None),
        "level": user.level if user else None,
        "mode": user.learning_mode if user else None,
        "bot_days": age_days,
    }
    if request.source == "bot":
        paid = bool(feedback.liked_code and feedback.liked_code.startswith("paid_"))
        detail.update({
            "feedback_parts": {
                "liked": (feedback.liked_text or feedback.liked_code or "")[:_MAX_MESSAGE],
                "disliked": (feedback.disliked_text or feedback.disliked_code or "")[:_MAX_MESSAGE],
                "paid": paid,
            },
            "reward_granted": bool(feedback.reward_granted_at) if not paid else None,
            "has_attachment": bool(feedback.disliked_attachment_file_id),
            "rating": None,
            "message": None,
        })
    else:
        detail.update({
            "feedback_parts": None,
            "reward_granted": None,
            "has_attachment": bool(feedback.attachment_file_id),
            "rating": feedback.rating,
            "message": (feedback.comment_text or "")[:_MAX_MESSAGE],
        })
    return detail


class InboxUnreadRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


async def unread_inbox(db, request: InboxUnreadRequest):
    """Bounded, source-authoritative unread count, *not* the first page size.

    Stops at 100 matching rows. Untriaged source rows count as new; read,
    assigned, resolved rows are not unread. The response is a capped count
    (`99+` when at least 100), not a made-up exact total. No message fields,
    screenshot bytes or user identifiers are selected.
    """
    now = datetime.now(timezone.utc)
    maximum = 100
    found = 0
    for name, model in (("bot", BotFeedback), ("release", ReleaseFeedbackResponse),
                        ("android", AdminPwaNativeReport), ("payment", Payment),
                        ("technical", Message), ("diagnostic", DiagnosticIncident)):
        remaining = maximum - found
        if remaining <= 0:
            break
        query = select(model.id).outerjoin(AdminPwaInboxTriage, and_(
            AdminPwaInboxTriage.source == name,
            AdminPwaInboxTriage.source_id == model.id,
        )).where(or_(AdminPwaInboxTriage.status.is_(None),
                    AdminPwaInboxTriage.status == "new"))
        query = query.where(source_eligible(name, now))
        # The private technical feed uses its narrow, partial timestamp index.
        ordering = (source_timestamp(name).desc(), model.id.desc()) if name in ("technical", "diagnostic") else (model.id.desc(),)
        ids = (await db.execute(query.order_by(*ordering).limit(remaining))).all()
        found += len(ids)
    return {"unread_count": min(found, 99), "capped": found >= maximum,
            "count_limit": 99, "derived_from": "unread_source_rows",
            "generated_at": now.isoformat()}
