"""Bounded real-data browser projections; no management commands or demo data."""
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import logging
from typing import Annotated, Literal

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator
from sqlalchemy import and_, false, func, or_, select, text, true

from app.admin_api.pwa_approval import _utc
from app.admin_api.pwa_google_transport import _PRIVATE_HEADERS, _reply
from app.admin_api.pwa_inbox import (InboxRequest, InboxUnreadRequest, InboxFeedbackDetailRequest,
                                     unified_inbox, unread_inbox, inbox_feedback_detail)
from app.admin_api.pwa_metrics import METRIC_DEFINITIONS, overall_activity_metrics
from app.admin_api.pwa_sessions import ADMIN_PWA_COOKIE_NAME, authenticate_admin_pwa_session
from app.admin_api.pwa_webauthn_transport import _body, _guard_post
from app.db.models.bot_feedback import BotFeedback
from app.db.models.course_miniapp_event import CourseMiniAppEvent
from app.db.models.course_progress import CourseProgress
from app.db.models.course_track_state import CourseTrackState
from app.db.models.desktop import DesktopDevice
from app.db.models.payment import Payment
from app.db.models.referral import Referral
from app.db.models.release_feedback import ReleaseFeedbackResponse
from app.db.models.user import User
from app.db.models.user_client_presence import UserClientPresence
from app.repositories.referral_repo import referral_owner_clause
from app.services.account_identity import owner_clause
from app.services.admin_miniapp_service import (
    AdminMiniAppService, HOT_LEAD_ACTIVITY_WINDOW, HOT_LEAD_PAYMENT_STATUSES,
    HOT_LEAD_STATUSES, _payment_user_join, admin_miniapp_today_start,
)
from app.services.android_analytics_service import AndroidAnalyticsService
from app.services.course_gamification_service import CourseGamificationService
from app.services.course_levels import level_spec
from app.services.desktop_analytics_service import DesktopAnalyticsService
from app.services.entitlements import resolve_state
from app.services.entitlements.state import access_expires_at

logger = logging.getLogger(__name__)
Id = Annotated[int, Field(strict=True, ge=1, le=2_147_483_647)]


# Read vocabulary, not the coarser ad/delivery capability or legacy analytics
# arguments. These leaves by themselves assert nothing about stored evidence.
READ_PLATFORM_LEAVES = ("pwa", "android_play", "android_direct", "telegram_miniapp", "telegram_bot")
_READ_PLATFORM_PARENTS = {
    "android": ("android_play", "android_direct"),
    "telegram": ("telegram_miniapp", "telegram_bot"),
}


@dataclass(frozen=True, slots=True)
class ReadPlatformScope:
    selected: tuple[str, ...]
    leaves: tuple[str, ...]
    unavailable: tuple[str, ...]
    include_unknown: bool


def resolve_read_platform_scope(
    selection: list[str] | tuple[str, ...],
    *,
    supported: frozenset[str],
    permitted: frozenset[str],
    supports_unknown: bool = False,
    permits_unknown: bool = False,
) -> ReadPlatformScope:
    """Resolve an explicit learner read selector without guessing evidence.

    selected is the canonical request (including the distinct All sentinel).
    leaves is one allowed OR predicate; the reader still decides evidence,
    time grain and canonical-account deduplication. Never use these leaves for
    a write or substitute a neutral filter when explicit scope is unavailable.
    """
    vocab = frozenset(READ_PLATFORM_LEAVES)
    if (not isinstance(supported, frozenset) or not supported <= vocab
            or not isinstance(permitted, frozenset) or not permitted <= vocab
            or type(supports_unknown) is not bool or type(permits_unknown) is not bool):
        raise ValueError("invalid_platform_read_capability")
    if (not isinstance(selection, (list, tuple))
            or len(selection) > len(READ_PLATFORM_LEAVES) + len(_READ_PLATFORM_PARENTS) + 1
            or any(not isinstance(item, str) for item in selection)):
        raise ValueError("invalid_read_platform_scope")

    if "all" in selection:
        if len(selection) != 1:
            raise ValueError("invalid_read_platform_scope")
        effective = supported & permitted
        return ReadPlatformScope(("all",), tuple(p for p in READ_PLATFORM_LEAVES if p in effective),
                                 (), supports_unknown and permits_unknown)

    requested = set()
    for item in selection:
        if item in _READ_PLATFORM_PARENTS:
            requested.update(_READ_PLATFORM_PARENTS[item])
        elif item in vocab:
            requested.add(item)
        else:
            raise ValueError("invalid_read_platform_scope")
    if not requested <= permitted:
        raise PermissionError("read_platform_scope_not_permitted")
    selected = tuple(p for p in READ_PLATFORM_LEAVES if p in requested)
    unavailable = tuple(p for p in selected if p not in supported)
    return ReadPlatformScope(selected, () if unavailable else selected, unavailable, False)


class ReadRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class StatisticsRequest(ReadRequest):
    period: Literal["weekly", "monthly", "all_time"] = "weekly"
    platform: Literal["overall", "telegram", "android", "macos", "windows", "iphone_pwa"] = "overall"


class StatisticsExportRequest(StatisticsRequest):
    format: Literal["json", "csv"]


class PageRequest(ReadRequest):
    limit: Annotated[int, Field(ge=1, le=100)] = 30
    before_id: Id | None = None


class UsersRequest(PageRequest):
    query: Annotated[str, Field(max_length=80)] = ""
    segment: Literal["all", "active_today", "paid", "pending", "wants_pay",
                     "trial", "free", "expired", "blocked", "bot_blocked", "expiring_pro"] = "all"
    # §7.1 (Penpot "Платформалар"): OR inside, AND with segment/search; empty
    # means every account. Android is one leaf (Play/Direct are not attested).
    platforms: Annotated[list[Literal["pwa", "android", "telegram", "telegram_miniapp", "telegram_bot", "unknown"]],
                         Field(max_length=6)] = Field(default_factory=list)
    # Penpot "Платформа мезони": verified presence, or current delivery reach.
    platform_criterion: Literal["presence", "reachable"] = "presence"

    @field_validator("platforms")
    @classmethod
    def _unique_platforms(cls, value):
        if len(value) != len(set(value)):
            raise ValueError("duplicate platform")
        order = ("pwa", "android", "telegram", "telegram_miniapp", "telegram_bot", "unknown")
        return [item for item in order if item in value]

    @model_validator(mode="after")
    def _criterion_scope(self):
        if self.platform_criterion == "reachable" and "unknown" in self.platforms:
            raise ValueError("unknown has no delivery channel")
        return self


class UserDetailRequest(ReadRequest):
    user_id: Id


class UserPaymentsRequest(PageRequest):
    user_id: Id


class FeedbackRequest(PageRequest):
    source: Literal["bot", "release"]
    user_id: Id | None = None


class PaymentsRequest(PageRequest):
    status: Literal["pending", "approved", "rejected"] = "pending"


async def payments(db, request: PaymentsRequest):
    query = select(Payment, User).outerjoin(User, _payment_user_join()).where(
        Payment.payment_status == request.status,
    )
    if request.before_id is not None:
        query = query.where(Payment.id < request.before_id)
    rows = (await db.execute(query.order_by(Payment.id.desc()).limit(request.limit+1))).all()
    page = rows[:request.limit]
    return {"items": [{"payment_id": p.id, "user_id": u.id if u else None,
                       "name": u.full_name if u else None, "plan_type": p.plan_type,
                       "payment_method": p.payment_method, "source": p.source,
                       "amount": p.amount, "currency": p.currency, "status": p.payment_status,
                       "submitted_at": _iso(p.submitted_at), "reviewed_at": _iso(p.reviewed_at),
                       "has_receipt": bool(p.screenshot_file_id)} for p, u in page],
            "next_before_id": page[-1][0].id if len(rows) > request.limit else None}


@asynccontextmanager
async def read_transaction(db):
    """Real PostgreSQL prevents writes and provides a coherent read snapshot."""
    async with db.begin():
        if db.get_bind().dialect.name == "postgresql":
            await db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
            await db.execute(text("SET LOCAL statement_timeout = '5000'"))
        yield


def _iso(value):
    return _utc(value).isoformat() if value else None


# Telegram Mini App -> iPhone PWA one-time sign-in links, both server-written
# (docs/TELEGRAM_PWA_ANDROID_HANDOFF_CONTEXT.md). A completed link is a
# sign-in in a browser, never proof of a Home Screen install.
IPHONE_HANDOFF_STAGES = (("issued", "pwa_handoff_issued"), ("completed", "pwa_handoff_completed"))
IPHONE_HANDOFF_SOURCE = "course_miniapp_events.pwa_handoff"


async def _iphone_handoff_counts(db, *, since):
    conditions = [CourseMiniAppEvent.event_name.in_([name for _, name in IPHONE_HANDOFF_STAGES])]
    if since is not None:
        conditions.append(CourseMiniAppEvent.created_at >= since)
    rows = (await db.execute(
        select(CourseMiniAppEvent.event_name, func.count(CourseMiniAppEvent.id),
               func.count(func.distinct(CourseMiniAppEvent.user_id)))
        .where(*conditions).group_by(CourseMiniAppEvent.event_name))).all()
    found = {name: (int(events), int(users)) for name, events, users in rows}
    return {key: {"users": found.get(name, (0, 0))[1], "events": found.get(name, (0, 0))[0]}
            for key, name in IPHONE_HANDOFF_STAGES}


async def statistics(db, request: StatisticsRequest):
    now = datetime.now(timezone.utc)
    days = {"weekly": 7, "monthly": 30, "all_time": None}[request.period]
    since = now-timedelta(days=days) if days else None
    result = {"platform": request.platform, "period": request.period,
              "since": _iso(since), "generated_at": _iso(now), "timezone": "UTC",
              "platform_counts_overlap": True}
    if request.platform == "telegram":
        # No relabeling global course events as proven Telegram-only activity
        # before its attribution is audited.
        return {**result, "available": False, "metrics": None,
                "reason": "attribution_not_audited"}
    if request.platform == "iphone_pwa":
        # Only the Telegram handoff is measured. Installs and app activity are
        # not: a browser cannot prove a Home Screen install, so none is shown.
        return {**result, "available": True, "source": IPHONE_HANDOFF_SOURCE,
                "scope": {"telegram_handoff": request.period,
                          "install_and_activity": "not_instrumented"},
                "metrics": {"telegram_handoff": await _iphone_handoff_counts(db, since=since)}}
    if request.platform == "android":
        snapshot = await AndroidAnalyticsService(db).snapshot(now=now, since=since)
        return {**result, "available": True, "source": "AndroidAnalyticsService.snapshot",
                "scope": {"registry": "current_linked_devices", "active": "rolling_1_7_30_days",
                          "funnel": request.period},
                "metrics": {key: snapshot[key] for key in ("registry", "active", "funnel")}}
    if request.platform in {"macos", "windows"}:
        # Only the existing rolling detail projection is returned; do not load
        # all historical funnel cohorts for a platform's 30-day counters.
        snapshot = await DesktopAnalyticsService(db).snapshot(now=now, since=now-timedelta(days=30))
        return {**result, "available": True, "source": "DesktopAnalyticsService.snapshot.platforms",
                "scope": {"metrics": "rolling_30_days", "period_filter_applied": False},
                "metrics": {key: values[request.platform] for key, values in snapshot["platforms"].items()}}
    service = AdminMiniAppService(db)
    active_since = since or now-timedelta(days=30)
    statuses = await service._payment_status_counts(since)
    totals = await service._approved_currency_totals(since)
    activity = await overall_activity_metrics(db, since=since, now=now)
    return {**result, "available": True, "source": "AdminMiniAppService + pwa_metrics.overall_activity_metrics",
            "scope": {"users_total": "all_canonical_accounts", "new_accounts": request.period,
                      "active_accounts_since": _iso(active_since),
                      "payments": "reviewed_at_or_submitted_at"},
            "metric_definitions": METRIC_DEFINITIONS,
            "metrics": {**activity, "users_total": await service._count_users(),
                        "new_accounts": activity["registration_conversion"]["registered_accounts"],
                        "active_accounts": await service._count_users(User.last_active_at >= active_since,
                                                                       User.last_active_at <= now),
                        "payments_by_status": {key: statuses.get(key, {}).get("count", 0)
                                               for key in ("pending", "approved", "rejected")},
                        "approved_amounts_by_currency": [{"currency": row.currency, "amount": int(row.total_sum)}
                                                         for row in sorted(totals, key=lambda r: r.currency)]}}


def _user_segment_clause(segment: str, *, now: datetime):
    """SQL-level, paginated counterparts of the Mini App's user segments.

    Entitlement predicates follow resolve_state precedence; paid never includes
    previews/trials and hot leads exclude pending receipts.
    """
    # The canonical classifier strips outer whitespace; filtering must agree.
    status = func.trim(func.lower(func.coalesce(User.status, "")))
    payment = func.trim(func.lower(func.coalesce(User.payment_status, "")))
    blocked = status == "blocked"
    # Include IS NOT NULL before negating these predicates: SQL's three-valued
    # NULL logic must not discard ordinary free/expired accounts.
    active_end = and_(User.end_date.is_not(None), User.end_date > now)
    paid = and_(status == "active", payment == "approved", active_end)
    preview = User.payment_preview_payment_id.is_not(None)
    temporary = or_(preview, and_(status == "active", active_end))
    pro_trial = and_(User.pro_trial_ends_at.is_not(None),
                     User.pro_trial_ends_at > now, User.pro_trial_revoked_at.is_(None))
    trial = and_(~blocked, ~paid, pro_trial, or_(preview, ~temporary))
    temporary_access = and_(~blocked, ~paid, temporary, ~and_(preview, pro_trial))
    expired = and_(~blocked, ~paid, ~temporary, ~pro_trial,
                   or_(status == "expired", and_(status == "active", payment == "approved")))
    bot_blocked = and_(User.bot_blocked_at.is_not(None),
                       or_(User.bot_unblocked_at.is_(None),
                           User.bot_unblocked_at < User.bot_blocked_at))
    pending_receipt = select(Payment.id).where(
        _payment_user_join(), Payment.payment_status == "pending",
    ).exists()
    clauses = {
        "all": True,
        "active_today": and_(User.last_active_at >= admin_miniapp_today_start(now),
                             User.last_active_at <= now),
        "paid": and_(~blocked, paid),
        "expiring_pro": and_(~blocked, paid, User.end_date <= now+timedelta(days=3)),
        # Only actual pending payment records require review. The account's
        # denormalized payment_status may be stale after a review/cancellation.
        "pending": pending_receipt,
        "wants_pay": and_(status.in_(HOT_LEAD_STATUSES),
                          payment.in_(HOT_LEAD_PAYMENT_STATUSES),
                          User.last_active_at >= now - HOT_LEAD_ACTIVITY_WINDOW,
                          User.last_active_at <= now,
                          ~bot_blocked, ~pending_receipt),
        "trial": trial,
        "free": and_(~blocked, ~paid, ~temporary_access, ~trial, ~expired),
        "expired": expired,
        "blocked": blocked,
        "bot_blocked": bot_blocked,
    }
    return clauses[segment]


def _user_platform_clause(platforms, criterion="presence", settings_obj=None):
    """Users platform filter, shared with message/campaign audiences (user_repo).

    presence: linked evidence (current PWA/Android device, Mini App presence,
    linked Telegram account, or none = unknown). reachable: the same leaves
    mapped to destinations an Admin message could use now (§5 adapters).
    """
    if not platforms:
        return true()
    if criterion == "reachable":
        from app.admin_api.pwa_outbound_destinations import reachable_clause
        destinations = {"pwa": "pwa", "android": "android", "telegram": "telegram",
                        "telegram_miniapp": "telegram", "telegram_bot": "telegram"}
        clause = reachable_clause(tuple({destinations[item] for item in platforms}), settings_obj)
        return clause if clause is not None else false()
    from app.repositories.user_repo import platform_membership_clause
    return platform_membership_clause(platforms)


async def users(db, request: UsersRequest, settings_obj=None):
    query = select(User).where(_user_segment_clause(request.segment, now=datetime.now(timezone.utc)),
                               _user_platform_clause(request.platforms, request.platform_criterion, settings_obj))
    value = request.query.strip()
    if value:
        if value.isascii() and value.isdigit():
            number = int(value) if len(value) <= 10 else 0
            query = query.where(User.id == number if 0 < number <= 2_147_483_647 else False)
        else:
            value = value.removeprefix("@").lower()
            query = query.where(or_(func.lower(User.full_name).contains(value, autoescape=True),
                                   func.lower(User.username).contains(value, autoescape=True)))
    if request.before_id is not None:
        query = query.where(User.id < request.before_id)
    rows = list((await db.scalars(query.order_by(User.id.desc()).limit(request.limit+1))).all())
    page = rows[:request.limit]
    ids = [row.id for row in page]
    pending = set((await db.scalars(select(User.id).distinct().join(Payment, _payment_user_join()).where(
        User.id.in_(ids), Payment.payment_status == "pending",
        or_(Payment.user_id.is_not(None), User.telegram_id > 0),
    ))).all()) if ids else set()
    now = datetime.now(timezone.utc)
    paid_ids = [row.id for row in page if resolve_state(row, now=now) == "PRO_ACTIVE"]
    last_paid = {}
    if paid_ids:
        # A completed subscription clears users.selected_plan_type. Recover
        # the last purchased duration from canonical-owned approved payments.
        # Rank inside the bounded page, never mix legacy Telegram identifiers
        # with canonically owned payments, and never fall back for Free users.
        ranked = (select(
            User.id.label("owner_id"),
            Payment.plan_type.label("plan_type"),
            Payment.payment_method.label("payment_method"),
            func.row_number().over(partition_by=User.id,
                                   order_by=Payment.id.desc()).label("payment_rank"),
        ).join(Payment, _payment_user_join()).where(
            User.id.in_(paid_ids), Payment.payment_status == "approved",
            Payment.plan_type != "hsk30_unlock",
        ).subquery())
        approved = (await db.execute(select(
            ranked.c.owner_id, ranked.c.plan_type, ranked.c.payment_method,
        ).where(ranked.c.payment_rank == 1))).all()
        last_paid = {owner: (plan, method) for owner, plan, method in approved}
    return {"items": [{"user_id": row.id, "name": row.full_name, "username": row.username,
                       "language": row.language, "level": row.level, "status": row.status,
                       "access_state": resolve_state(row, now=now), "end_date": _iso(row.end_date),
                       "has_pending_payment": row.id in pending,
                       "created_at": _iso(row.created_at),
                       "selected_payment_method": row.payment_method,
                       "selected_plan_type": row.selected_plan_type,
                       "last_approved_plan_type": last_paid.get(row.id, (None, None))[0],
                       "last_approved_payment_method": last_paid.get(row.id, (None, None))[1],
                       "last_active_at": _iso(row.last_active_at),
                       "access_expires_at": _iso(access_expires_at(
                           row, resolve_state(row, now=now), now=now))}
                      for row in page],
            "next_before_id": page[-1].id if len(rows) > request.limit else None,
            "numeric_query_namespace": "users.id"}


async def user_payments(db, request: UserPaymentsRequest):
    user = await db.get(User, request.user_id)
    if user is None:
        return None
    query = select(Payment).where(owner_clause(Payment, user))
    if request.before_id is not None:
        query = query.where(Payment.id < request.before_id)
    rows = list((await db.scalars(query.order_by(Payment.id.desc()).limit(request.limit+1))).all())
    page = rows[:request.limit]
    return {"items": [{"payment_id": p.id, "status": p.payment_status, "plan_type": p.plan_type,
                       "amount": p.amount, "currency": p.currency, "source": p.source,
                       "payment_method": p.payment_method, "submitted_at": _iso(p.submitted_at),
                       "reviewed_at": _iso(p.reviewed_at), "has_receipt": bool(p.screenshot_file_id)}
                      for p in page],
            "next_before_id": page[-1].id if len(rows) > request.limit else None}


async def user_detail(db, request: UserDetailRequest):
    # The analytics module also uses this module's directory-segment clause.
    from app.admin_api.pwa_analytics_learning import learner_lifecycle_for

    user = await db.get(User, request.user_id)
    if user is None:
        return None
    now = datetime.now(timezone.utc)
    access = resolve_state(user, now=now)
    lifecycle = await learner_lifecycle_for(db, user.id, now)
    course_streak = (await CourseGamificationService.visible_streaks_for_users(
        db, [user.id], now=now,
    )).get(user.id, 0)
    progress = await db.scalar(select(CourseProgress).where(CourseProgress.user_id == user.id))
    tracks = (await db.scalars(select(CourseTrackState).where(
        CourseTrackState.user_id == user.id, CourseTrackState.track.in_(("hsk20", "hsk30")),
    ).order_by(CourseTrackState.track))).all()
    # Active course progress is authoritative; track snapshots are persisted
    # on switches and can lag behind newly completed lessons.
    active_spec = level_spec(user.level)
    active_track = active_spec.track if active_spec else "hsk20"
    track_data = [{"track": row.track, "level": row.level,
                   "completed_lessons": row.completed_lessons_count,
                   "unlocked_at": _iso(row.unlocked_at),
                   "is_active": row.track == active_track} for row in tracks]
    if progress is not None:
        active = next((row for row in track_data if row["is_active"]), None)
        if active is None:
            active = {"track": active_track, "unlocked_at": None, "is_active": True}
            track_data.append(active)
        active["level"] = user.level
        active["completed_lessons"] = progress.completed_lessons_count
    track_data.sort(key=lambda row: row["track"])

    # Settled Pro checkout clears selected_plan_type. Restore only display
    # metadata from an approved subscription (not one-time HSK 3.0 unlock).
    last_pro = None
    if access == "PRO_ACTIVE" and (not user.selected_plan_type or not user.payment_method):
        last_pro = await db.scalar(select(Payment).where(
            owner_clause(Payment, user), Payment.payment_status == "approved",
            Payment.plan_type != "hsk30_unlock",
        ).order_by(Payment.id.desc()).limit(1))

    referral_counts = (await db.execute(select(
        func.count(Referral.id), func.count(Referral.id).filter(Referral.status == "active"),
        func.count(Referral.id).filter(Referral.counts_for_discount.is_(True)),
    ).where(referral_owner_clause("referrer", user)))).one()
    platforms = ("android", "macos", "windows")
    # Fixed-grain aggregates stay bounded even for accounts with many installs.
    # Connection timestamps are not claimed as actual foreground app opens.
    devices = (await db.execute(select(
        DesktopDevice.platform, func.count(DesktopDevice.id).label("total"),
        func.count(DesktopDevice.id).filter(DesktopDevice.revoked_at.is_(None)).label("linked"),
        func.min(DesktopDevice.first_open_at).label("first_open"),
        func.max(DesktopDevice.last_seen_at).label("last_contact"),
    ).where(owner_clause(DesktopDevice, user, telegram_column="telegram_id"),
            DesktopDevice.platform.in_(platforms)).group_by(DesktopDevice.platform)
       .order_by(DesktopDevice.platform))).all()
    presence = (await db.execute(select(
        UserClientPresence.platform, func.max(UserClientPresence.last_foreground_at).label("last_open"),
    ).where(UserClientPresence.user_id == user.id, UserClientPresence.surface == "telegram_miniapp",
            UserClientPresence.platform.in_(("android", "ios", "macos", "windows", "web", "unknown")))
       .group_by(UserClientPresence.platform).order_by(UserClientPresence.platform))).all()
    # Existing authenticated device registry / recorded Telegram surface only.
    # The Mini App's host OS is not evidence of a linked native app or iPhone PWA.
    # None of these labels claim the acquisition/entry platform.
    known_platforms = [row.platform for row in devices]
    if user.created_at and any(
        row.last_open and _utc(user.created_at) <= _utc(row.last_open) <= now for row in presence
    ):
        known_platforms.append("telegram_miniapp")
    counts = {
        "bot": int(await db.scalar(select(func.count()).select_from(BotFeedback)
                   .where(BotFeedback.user_id == user.id)) or 0),
        "release": int(await db.scalar(select(func.count()).select_from(ReleaseFeedbackResponse).where(
            or_(
                ReleaseFeedbackResponse.user_id == user.id,
                and_(
                    ReleaseFeedbackResponse.user_id.is_(None),
                    ReleaseFeedbackResponse.user_telegram_id == user.telegram_id,
                ) if user.telegram_id and user.telegram_id > 0 else False,
            )
        )) or 0),
    }
    return {"generated_at": _iso(now), "user": {
        "user_id": user.id, "name": user.full_name, "username": user.username,
        "language": user.language, "level": user.level, "status": user.status,
        "created_at": _iso(user.created_at), "last_active_at": _iso(user.last_active_at),
        "selected_payment_method": user.payment_method or (last_pro.payment_method if last_pro else None),
        "access_state": access, "access_expires_at": _iso(access_expires_at(user, access, now=now)),
        "lifecycle_state": lifecycle, "course_streak": course_streak, "known_platforms": known_platforms,
        "selected_plan_type": user.selected_plan_type or (last_pro.plan_type if last_pro else None),
    }, "course": {"progress": {"level": progress.level,
        "completed_lessons": progress.completed_lessons_count,
        "last_opened_at": _iso(progress.last_opened_at),
        "last_completed_at": _iso(progress.last_completed_at),
        "homework_status": progress.homework_status} if progress else None,
        "tracks": track_data},
        "referral": {"invited_total": referral_counts[0], "invited_active": referral_counts[1],
                     "discount_qualified": referral_counts[2]},
        "devices": [{"platform": row.platform, "total": row.total, "linked": row.linked,
                     "first_open_at": _iso(row.first_open), "last_contact_at": _iso(row.last_contact)}
                    for row in devices],
        "miniapp_presence": [{"platform": row.platform, "last_opened_at": _iso(row.last_open),
                              "before_registration": bool(row.last_open and user.created_at and
                                  _utc(row.last_open) < _utc(user.created_at))}
                             for row in presence],
        "feedback_counts": counts,
        "payments": await user_payments(db, UserPaymentsRequest(user_id=user.id, limit=10))}


async def feedback(db, request: FeedbackRequest):
    model = BotFeedback if request.source == "bot" else ReleaseFeedbackResponse
    # BotFeedback already owns a canonical ID. Release feedback only has a
    # genuine legacy Telegram transport; never interpret it as users.id.
    join = (User.id == model.user_id if request.source == "bot"
            else or_(
                User.id == model.user_id,
                and_(model.user_id.is_(None), User.telegram_id > 0, User.telegram_id == model.user_telegram_id),
            ))
    query = select(model, User.id).outerjoin(User, join)
    if request.user_id is not None:
        query = query.where(User.id == request.user_id)
    if request.before_id is not None:
        query = query.where(model.id < request.before_id)
    rows = (await db.execute(query.order_by(model.id.desc()).limit(request.limit+1))).all()
    items = []
    for row, user_id in rows[:request.limit]:
        if request.source == "bot":
            item = {"status": row.status, "language": row.language,
                    "platform": row.submitted_platform or "telegram_bot",
                    "liked_code": row.liked_code, "liked_text": row.liked_text[:2000] if row.liked_text else None,
                    "disliked_code": row.disliked_code, "disliked_text": row.disliked_text[:2000] if row.disliked_text else None,
                    "text_truncated": any(len(value or "") > 2000 for value in (row.liked_text, row.disliked_text)),
                    "has_attachment": bool(row.disliked_attachment_file_id),
                    "created_at": _iso(row.created_at), "completed_at": _iso(row.completed_at)}
        else:
            item = {"campaign_id": row.campaign_id, "rating": row.rating,
                    "platform": row.submitted_platform or "telegram_bot",
                    "comment": row.comment_text[:2000] if row.comment_text else None,
                    "text_truncated": len(row.comment_text or "") > 2000,
                    "has_attachment": bool(row.attachment_file_id), "completed_at": _iso(row.completed_at)}
        items.append({"source": request.source, "source_id": row.id, "user_id": user_id, **item})
    return {"items": items, "next_before_id": items[-1]["source_id"] if len(rows) > request.limit else None,
            "unavailable_sources": ["android_bug_reports"], "attachment_access": "not_exposed"}


def create_admin_pwa_read_router(*, settings_obj, session_factory, statistics_reader=None, analytics_reader=None):
    from app.admin_api.pwa_statistics_cache import AdminPwaStatisticsReader

    statistics_reader = statistics_reader or AdminPwaStatisticsReader(
        settings_obj=settings_obj, session_factory=session_factory)
    router = APIRouter(tags=["admin-pwa-read"])
    from app.admin_api.pwa_analytics_transport import create_admin_pwa_analytics_router
    from app.admin_api.pwa_analytics_cache import AdminPwaAnalyticsReader
    if analytics_reader is None:
        analytics_reader = AdminPwaAnalyticsReader(settings_obj=settings_obj,session_factory=session_factory,
            refresh_mutex=getattr(statistics_reader,"_mutex",None))
    router.include_router(create_admin_pwa_analytics_router(settings_obj=settings_obj,
        session_factory=session_factory,analytics_reader=analytics_reader))

    async def handle(request: Request, schema, service):
        failure = _guard_post(request, settings_obj)
        if failure is not None:
            return failure
        cookie = request.cookies.get(ADMIN_PWA_COOKIE_NAME, "")
        if not cookie:
            return _reply(401, "admin_pwa_unauthorized")
        try:
            query = schema.model_validate(await _body(request, 2048))
        except ValidationError:
            return _reply(400, "admin_pwa_invalid_payload")
        try:
            async with session_factory() as db:
                async with read_transaction(db):
                    actor = await authenticate_admin_pwa_session(db, cookie, settings_obj)
                    if actor is None or (schema in (StatisticsExportRequest, InboxFeedbackDetailRequest) and actor.auth_method != "webauthn"):
                        return _reply(401, "admin_pwa_unauthorized")
                    if not isinstance(query, StatisticsRequest):
                        result = await service(db, query)
                        if result is None:
                            return _reply(404, "admin_pwa_user_not_found")
            if isinstance(query, StatisticsRequest):
                # Release the auth transaction/connection before cache IO or
                # waiting for another worker's refresh. Only a miss opens SQL.
                result = await statistics_reader(StatisticsRequest(period=query.period, platform=query.platform))
                # JSON and downloads both cross the same potentially slow
                # Redis/R2 boundary. Authority and rollout must still be live.
                failure = _guard_post(request, settings_obj)
                if failure is not None:
                    return failure
                async with session_factory() as db:
                    async with read_transaction(db):
                        current = await authenticate_admin_pwa_session(db, cookie, settings_obj)
                        if (current is None or current.user_id != actor.user_id
                                or (schema is StatisticsExportRequest and current.auth_method != "webauthn")):
                            return _reply(401, "admin_pwa_unauthorized")
            if schema is StatisticsExportRequest:
                from app.admin_api.pwa_statistics_export import render_statistics_export

                return render_statistics_export(result, query)
        except Exception:
            logger.exception("Admin PWA read projection unavailable")
            return _reply(503, "admin_pwa_read_unavailable")
        return JSONResponse(content={"ok": True, **result}, headers=_PRIVATE_HEADERS)

    @router.post("/api/admin/v1/statistics")
    async def read_statistics(request: Request):
        return await handle(request, StatisticsRequest, statistics)

    @router.post("/api/admin/v1/statistics/export")
    async def export_statistics(request: Request):
        return await handle(request, StatisticsExportRequest, statistics)

    @router.post("/api/admin/v1/users/search")
    async def read_users(request: Request):
        return await handle(request, UsersRequest, lambda db, query: users(db, query, settings_obj))

    @router.post("/api/admin/v1/users/detail")
    async def read_user_detail(request: Request):
        return await handle(request, UserDetailRequest, user_detail)

    @router.post("/api/admin/v1/users/payments")
    async def read_user_payments(request: Request):
        return await handle(request, UserPaymentsRequest, user_payments)

    @router.post("/api/admin/v1/feedback/list")
    async def read_feedback(request: Request):
        return await handle(request, FeedbackRequest, feedback)

    @router.post("/api/admin/v1/inbox/list")
    async def read_inbox(request: Request):
        return await handle(request, InboxRequest, unified_inbox)

    @router.post("/api/admin/v1/inbox/feedback-detail")
    async def read_inbox_feedback_detail(request: Request):
        return await handle(request, InboxFeedbackDetailRequest, inbox_feedback_detail)

    @router.post("/api/admin/v1/inbox/unread-count")
    async def read_unread_count(request: Request):
        return await handle(request, InboxUnreadRequest, unread_inbox)

    @router.post("/api/admin/v1/payments/list")
    async def read_payments(request: Request):
        return await handle(request, PaymentsRequest, payments)

    return router
