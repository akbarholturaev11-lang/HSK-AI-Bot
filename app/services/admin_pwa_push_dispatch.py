"""Apple Web Push delivery from the private, deduplicated outbox.

Worker-only, default OFF. Dispatch is at-least-once: a provider can accept an
HTTP request immediately before a worker crashes. Leases, capped retries and
a per-device cooldown limit duplicates; never promise exactly-once delivery.
No private inbox text or recipient details are sent or logged.
"""
import hashlib
import json
import logging
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit
from uuid import uuid4

from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import load_only

from app.admin_api.pwa_push import _configuration, _decode, _validate_subscription, SubscribeRequest
from app.admin_api.pwa_sessions import _authorized_pwa_owner, _current_pwa_owner_filter
from app.db.models.admin_pwa_inbox_triage import AdminPwaInboxTriage
from app.db.models.admin_pwa_native_report import AdminPwaNativeReport
from app.db.models.admin_pwa_push import AdminPwaPushSubscription
from app.db.models.admin_pwa_push_outbox import AdminPwaPushOutbox
from app.db.models.diagnostic import DiagnosticIncident
from app.db.models.payment import Payment
from app.db.models.message import Message
from app.db.models.user import User

logger = logging.getLogger(__name__)
_LEASE_SECONDS = 45
_DEVICE_COOLDOWN_SECONDS = 30
_MAX_ATTEMPTS = 4
_DIAGNOSTIC_MAX_AGE = timedelta(minutes=30)
_PUSH_SOURCES = frozenset({'payment', 'android', 'technical', 'bot', 'release', 'diagnostic'})


def _utc(value):
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def sender_config(settings_obj):
    """Verify ALL worker secrets and EC key pairing before touching the outbox."""
    if not getattr(settings_obj, "ADMIN_PWA_PUSH_SEND_ENABLED", False):
        return None
    base = _configuration(settings_obj)
    if base is None:
        return None
    try:
        encoded = str(getattr(settings_obj, "ADMIN_PWA_PUSH_VAPID_PRIVATE_KEY", ""))
        raw = _decode(encoded)
        if len(raw) != 32:
            return None
        private_key = ec.derive_private_key(int.from_bytes(raw, "big"), ec.SECP256R1())
        expected = private_key.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
        if expected != _decode(base[0]):
            return None
        subject = str(getattr(settings_obj, "ADMIN_PWA_PUSH_VAPID_SUBJECT", ""))
        if not 8 <= len(subject) <= 200 or any(c.isspace() for c in subject):
            return None
        parsed = urlsplit(subject)
        if parsed.scheme == "mailto":
            if not parsed.path or "@" not in parsed.path or parsed.query or parsed.fragment:
                return None
        elif parsed.scheme == "https":
            if not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
                return None
        else:
            return None
        return (encoded, subject, base[1])
    except (ValueError, TypeError, UnicodeError):
        return None


async def _webpush(subscription, encoded_key, subject, *, source, kind="important"):
    """Send only a trusted event category, never report text or payment details."""
    if source not in _PUSH_SOURCES:
        raise ValueError('invalid_push_source')
    kind = "reopened" if source == "diagnostic" and kind == "reopened" else "important"
    public_data = json.dumps({'kind': kind, 'source': source}, separators=(',', ':'))
    from app.services.webpush_transport import send_webpush
    return await send_webpush(subscription, public_data, encoded_key, subject, ttl=180, timeout=8)


def _http_status(exception):
    # pywebpush exposes status_code; never inspect/log exception text or response body.
    status = getattr(exception, "status_code", None)
    if status is None:
        status = getattr(getattr(exception, "response", None), "status_code", None)
    return int(status) if isinstance(status, int) and 100 <= status <= 599 else None


async def _relevant(db, row, now):
    """Skip no-longer-actionable alerts without resurrecting or exposing content."""
    if row.source == "payment":
        return await db.scalar(select(Payment.id).where(
            Payment.id == row.source_id, Payment.payment_status == "pending",
            Payment.screenshot_file_id.is_not(None), Payment.screenshot_file_id != "",
        )) is not None
    if row.source == "diagnostic":
        if _utc(row.created_at) < now - _DIAGNOSTIC_MAX_AGE:
            return False
        model = DiagnosticIncident
        query = select(model.id).where(model.id == row.source_id, model.alert_epoch == row.triage_revision)
    elif row.source == "android":
        model = AdminPwaNativeReport
        query = select(AdminPwaNativeReport.id).where(
            AdminPwaNativeReport.id == row.source_id, AdminPwaNativeReport.expires_at > now,
        )
    elif row.source == "technical":
        # The diagnostic Message contains private stack/URL/user text. The
        # sender needs an eligibility marker, never a hydrated message row.
        model = Message
        query = select(Message.id).where(
            Message.id == row.source_id, Message.role == "assistant",
            Message.content_type == "app_error_context",
            Message.created_at >= now - timedelta(days=30),
        )
    else:
        triage = (await db.execute(select(AdminPwaInboxTriage.priority,
            AdminPwaInboxTriage.status).where(
                AdminPwaInboxTriage.source == row.source,
                AdminPwaInboxTriage.source_id == row.source_id,
            ))).one_or_none()
        return triage is not None and triage.priority == "important" and triage.status != "resolved"
    # Automatic important alerts can exist before triage, but resolution
    # before dispatch makes them obsolete just like manually marked alerts.
    # The source PK and triage composite PK keep this one metadata-only read.
    query = query.outerjoin(AdminPwaInboxTriage, and_(
        AdminPwaInboxTriage.source == row.source,
        AdminPwaInboxTriage.source_id == model.id,
    )).where(or_(AdminPwaInboxTriage.status.is_(None),
                 AdminPwaInboxTriage.status != "resolved"))
    return await db.scalar(query) is not None


async def _claim_one(session_factory, settings_obj, now, worker_id):
    """Claim one due item under DB locks; never hold locks across network IO."""
    async with session_factory() as db:
        async with db.begin():
            due = (
                AdminPwaPushOutbox.attempts < _MAX_ATTEMPTS,
                or_(
                    (AdminPwaPushOutbox.state.in_(("pending", "retry"))
                     & (AdminPwaPushOutbox.next_attempt_at <= now)),
                    ((AdminPwaPushOutbox.state == "leased")
                     & (AdminPwaPushOutbox.lease_expires_at <= now)),
                ),
            )
            diagnostic_enabled = (getattr(settings_obj, "MONITORING_PUSH_ENABLED", False)
                                  and str(getattr(settings_obj, "MONITORING_MODE", "off")).strip().lower() in ("owners", "all"))
            if not diagnostic_enabled:
                due += (AdminPwaPushOutbox.source != "diagnostic",)
            candidates = (select(AdminPwaPushOutbox.id, AdminPwaPushSubscription.user_id)
                          .join(AdminPwaPushSubscription,
                                AdminPwaPushSubscription.id == AdminPwaPushOutbox.subscription_id)
                          .join(User, User.id == AdminPwaPushSubscription.user_id)
                          .where(*due, AdminPwaPushSubscription.revoked_at.is_(None),
                                 _current_pwa_owner_filter(settings_obj, now=now))
                          .order_by(case((AdminPwaPushOutbox.source == 'payment', 0),
                                         (AdminPwaPushOutbox.source == 'diagnostic', 2), else_=1),
                                    AdminPwaPushOutbox.created_at, AdminPwaPushOutbox.id)
                          .limit(24))
            for event_id, owner_id in (await db.execute(candidates)).all():
                # A candidate is not a claim. Lock the principal before targets
                # as interactive admin writers do. A busy User leaves the event
                # pending rather than blocking or taking its Outbox lock.
                owner = await db.scalar(select(User).options(
                    load_only(User.id, User.telegram_id, User.status, raiseload=True),
                ).where(User.id == owner_id).with_for_update(skip_locked=True, of=User)
                    .execution_options(populate_existing=True))
                if owner is None:
                    continue
                authorized = await _authorized_pwa_owner(db, owner, settings_obj, now=now, lock=True)
                row = await db.scalar(select(AdminPwaPushOutbox).where(
                    AdminPwaPushOutbox.id == event_id, *due,
                ).with_for_update(skip_locked=True, of=AdminPwaPushOutbox)
                    .execution_options(populate_existing=True))
                if row is None:
                    continue
                if not authorized:
                    row.state = "cancelled"
                    row.updated_at = now
                    continue
                # Match the finalizer's Outbox -> Subscription order. A claim
                # still serializes sends to the same device and holds no locks
                # across provider I/O.
                subscription = await db.get(AdminPwaPushSubscription, row.subscription_id,
                                            with_for_update=True, populate_existing=True)
                if (subscription is None or subscription.revoked_at is not None
                        or subscription.user_id != owner_id):
                    row.state = "cancelled"
                    row.updated_at = now
                    continue
                recent = await db.scalar(select(func.max(AdminPwaPushOutbox.updated_at)).where(
                    AdminPwaPushOutbox.subscription_id == subscription.id,
                    AdminPwaPushOutbox.id != row.id,
                    AdminPwaPushOutbox.attempts > 0,
                ))
                if recent is not None and (_utc(now) - _utc(recent)).total_seconds() < _DEVICE_COOLDOWN_SECONDS:
                    # Keep old lease expiry if this was a recovery, but do not
                    # suppress it: next invocation can retry after cooldown.
                    continue
                if not await _relevant(db, row, now):
                    row.state = "cancelled"
                    row.updated_at = now
                    row.next_attempt_at = None
                    continue
                kind = "reopened" if row.source == "diagnostic" and row.diagnostic_kind == "reopened" else "important"
                row.state = "leased"
                row.lease_owner = worker_id
                row.lease_expires_at = now + timedelta(seconds=_LEASE_SECONDS)
                row.updated_at = now
                row.attempts += 1
                row.next_attempt_at = None
                await db.flush()
                return row.id, subscription.id, subscription.encrypted_payload, row.source, kind
    return None


async def _finish(session_factory, *, event_id, subscription_id, worker_id, status, now):
    async with session_factory() as db:
        async with db.begin():
            row = await db.get(AdminPwaPushOutbox, event_id, with_for_update=True)
            if row is None or row.state != "leased" or row.lease_owner != worker_id:
                return "lost_lease"
            subscription = await db.get(AdminPwaPushSubscription, subscription_id,
                                        with_for_update=True)
            row.last_http_status = status
            row.updated_at = now
            row.lease_owner = None
            row.lease_expires_at = None
            row.next_attempt_at = None
            if subscription is None or subscription.revoked_at is not None:
                row.state = "cancelled"
            elif status in (200, 201, 202):
                row.state = "accepted"
            elif status in (404, 410):
                # Apple explicitly says this endpoint is no longer valid.
                subscription.revoked_at = now
                subscription.updated_at = now
                row.state = "dead"
            elif row.attempts >= _MAX_ATTEMPTS or (status is not None and 400 <= status < 500
                                                      and status not in (408, 429)):
                row.state = "dead"
            else:
                row.state = "retry"
                # Exponential, bounded retry after uncertain delivery or rate limit.
                row.next_attempt_at = now + timedelta(seconds=min(3600, 60 * (2 ** row.attempts)))
            await db.flush()
            return row.state


async def dispatch_batch(session_factory, *, settings_obj, limit=10, sender=None, now=None):
    """Process at most one event per device per invocation; no send while flag OFF.

    Explicit worker invocation is required; importing this module never starts
    a task or alters runtime startup. A known accepted response proves only
    Apple push-service acceptance, not visible device delivery.
    """
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 50:
        raise ValueError("invalid_dispatch_limit")
    config = sender_config(settings_obj)
    if config is None:
        return {"enabled": False, "claimed": 0, "accepted": 0, "retry": 0,
                "dead": 0, "cancelled": 0, "lost_lease": 0}
    private_key, subject, fernet = config
    worker_id = str(uuid4())
    results = {"enabled": True, "claimed": 0, "accepted": 0,
               "retry": 0, "dead": 0, "cancelled": 0, "lost_lease": 0}
    sent_to = set()
    for _ in range(limit):
        current = _utc(now or datetime.now(timezone.utc))
        item = await _claim_one(session_factory, settings_obj, current, worker_id)
        if item is None:
            break
        event_id, subscription_id, sealed, source, kind = item
        if subscription_id in sent_to:
            # No second send on one device during one batch, even with fake clocks.
            state = await _finish(session_factory, event_id=event_id,
                                  subscription_id=subscription_id,
                                  worker_id=worker_id, status=None, now=current)
            results[state] += 1
            break
        sent_to.add(subscription_id)
        results["claimed"] += 1
        status = None
        try:
            payload = json.loads(fernet.decrypt(sealed.encode("ascii")).decode("ascii"))
            command = SubscribeRequest.model_validate({"platform": "mac", **payload})
            if _validate_subscription(command) is None:
                raise ValueError("corrupt_subscription")
            if sender is None:
                status = await _webpush(payload, private_key, subject, source=source, kind=kind)
            else:
                status = await sender(payload, private_key, subject, source)
        except Exception as exc:
            status = _http_status(exc)
            # No endpoint, key, subject or user/message values in logs.
            logger.warning("Admin PWA Apple push provider failure; code=%s", status)
        state = await _finish(session_factory, event_id=event_id, subscription_id=subscription_id,
                              worker_id=worker_id, status=status,
                              now=_utc(now or datetime.now(timezone.utc)))
        results[state] += 1
    return results
