"""Signed message destinations for Admin messages (plan §16.8.1 B, O6–O8).

Telegram means the Bot chat; PWA means a current, consented learner PWA push
installation; Android means a live owned Android device that allows
notifications (Play and Direct together). A destination is eligible only when
its adapter can actually carry the message now. ``once`` keeps the single most
recently seen eligible selected destination; ``all_selected`` keeps every
eligible selected destination. Nothing ever falls back to an unselected one.
"""
from datetime import datetime, timezone
import hashlib
import json
import logging

from sqlalchemy import and_, exists, func, or_, select

from app.db.models.android_push import AndroidPushToken
from app.db.models.desktop import DesktopDevice, DesktopSession
from app.db.models.learner_pwa_push import LearnerPwaPushSubscription
from app.db.models.user import User
from app.db.models.user_client_presence import UserClientPresence

logger = logging.getLogger(__name__)
DESTINATIONS = ('telegram', 'pwa', 'android')
# Equal recency keeps one stable choice: the phone app first, then the
# installed PWA, then the Bot chat.
_TIE_ORDER = {'android': 0, 'pwa': 1, 'telegram': 2}
PWA_NOTICE_KEY = 'admin_message_pwa'
ANDROID_NOTICE_KEY = 'admin_message_android'
SCOPED_NOTICE_KEYS = (PWA_NOTICE_KEY, ANDROID_NOTICE_KEY)
# Inbox scope markers: a PWA-only row has status pwa_only; an Android-only row
# has reason android_only. Each app's inbox hides the other app's rows.
ANDROID_ONLY_REASON = 'android_only'


def _hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def _utc(value):
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def pwa_enabled(settings_obj):
    return all(getattr(settings_obj, name, False) is True
               for name in ('PWA_AUTH_ENABLED', 'PWA_PUSH_ENABLED', 'PWA_PUSH_SEND_ENABLED'))


def android_enabled(settings_obj, session=None):
    if getattr(settings_obj, 'ANDROID_PUSH_NOTICES_ENABLED', False) is not True:
        return False
    from app.services.android_push_service import AndroidPushService
    return bool(AndroidPushService(session, settings_obj).configured)


def available_destinations(settings_obj):
    """Destinations whose adapter is switched on in this deployment."""
    return tuple(d for d in DESTINATIONS if d == 'telegram' or (d == 'pwa' and pwa_enabled(settings_obj))
                 or (d == 'android' and android_enabled(settings_obj)))


def _device_owner(user_column_id, user_column_tid):
    return or_(DesktopDevice.user_id == user_column_id,
               and_(DesktopDevice.user_id.is_(None), user_column_tid > 0,
                    DesktopDevice.telegram_id == user_column_tid))


def reachable_clause(destinations, settings_obj, now=None):
    """SQL OR over the selected destinations, applied before the audience cap."""
    now = _utc(now or datetime.now(timezone.utc))
    parts = []
    if 'telegram' in destinations:
        parts.append(and_(User.telegram_id > 0, or_(
            User.bot_blocked_at.is_(None), User.bot_unblocked_at >= User.bot_blocked_at)))
    if 'pwa' in destinations and pwa_enabled(settings_obj):
        parts.append(exists(select(LearnerPwaPushSubscription.id)
            .join(DesktopDevice, DesktopDevice.id == LearnerPwaPushSubscription.device_id)
            .where(DesktopDevice.user_id == User.id, DesktopDevice.platform == 'pwa',
                   DesktopDevice.revoked_at.is_(None), LearnerPwaPushSubscription.revoked_at.is_(None),
                   exists(select(DesktopSession.id).where(
                       DesktopSession.device_id == DesktopDevice.id, DesktopSession.revoked_at.is_(None),
                       DesktopSession.expires_at > now)))
            .correlate(User)))
    if 'android' in destinations and android_enabled(settings_obj):
        parts.append(exists(select(AndroidPushToken.device_id)
            .join(DesktopDevice, DesktopDevice.id == AndroidPushToken.device_id)
            .where(_device_owner(User.id, User.telegram_id), DesktopDevice.platform == 'android',
                   DesktopDevice.revoked_at.is_(None), AndroidPushToken.notifications_allowed.is_(True))
            .correlate(User)))
    return or_(*parts) if parts else None


async def destination_targets(db, users, destinations, settings_obj, *, deliverable_telegram, now=None):
    """Return ``{user_id: {destination: (target_hash, last_seen)}}`` for eligible pairs.

    Two bounded reads at most (≤1001 accounts): PWA subscriptions and Android
    tokens, plus Mini App presence only when Telegram recency is needed.
    """
    now = _utc(now or datetime.now(timezone.utc))
    ids = [user.id for user in users]
    result = {user.id: {} for user in users}
    if not ids:
        return result
    if 'telegram' in destinations:
        seen = {}
        if len(destinations) > 1:
            seen = dict((await db.execute(select(UserClientPresence.user_id, func.max(UserClientPresence.last_seen_at))
                .where(UserClientPresence.user_id.in_(ids)).group_by(UserClientPresence.user_id))).all())
        for user in users:
            if deliverable_telegram(user):
                result[user.id]['telegram'] = (_hash(['telegram', user.id, user.telegram_id]), _utc(seen.get(user.id)))
    if 'pwa' in destinations and pwa_enabled(settings_obj):
        rows = (await db.execute(select(DesktopDevice.user_id, LearnerPwaPushSubscription.id, DesktopDevice.last_seen_at)
            .join(DesktopDevice, DesktopDevice.id == LearnerPwaPushSubscription.device_id)
            .where(DesktopDevice.user_id.in_(ids), DesktopDevice.platform == 'pwa', DesktopDevice.revoked_at.is_(None),
                   LearnerPwaPushSubscription.revoked_at.is_(None),
                   exists(select(DesktopSession.id).where(
                       DesktopSession.device_id == DesktopDevice.id, DesktopSession.revoked_at.is_(None),
                       DesktopSession.expires_at > now))))).all()
        grouped = {}
        for user_id, subscription_id, last_seen in rows:
            grouped.setdefault(user_id, []).append((str(subscription_id), _utc(last_seen)))
        for user_id, items in grouped.items():
            if user_id in result:
                stamps = [stamp for _, stamp in items if stamp is not None]
                result[user_id]['pwa'] = (_hash(['pwa', user_id, sorted(i for i, _ in items)]), max(stamps) if stamps else None)
    if 'android' in destinations and android_enabled(settings_obj):
        by_tid = {user.telegram_id: user.id for user in users if user.telegram_id and user.telegram_id > 0}
        rows = (await db.execute(select(DesktopDevice.user_id, DesktopDevice.telegram_id, DesktopDevice.id,
                                        DesktopDevice.last_seen_at)
            .join(AndroidPushToken, AndroidPushToken.device_id == DesktopDevice.id)
            .where(or_(DesktopDevice.user_id.in_(ids),
                       and_(DesktopDevice.user_id.is_(None), DesktopDevice.telegram_id.in_(list(by_tid) or [0]))),
                   DesktopDevice.platform == 'android', DesktopDevice.revoked_at.is_(None),
                   AndroidPushToken.notifications_allowed.is_(True)))).all()
        grouped = {}
        for user_id, telegram_id, device_id, last_seen in rows:
            owner = user_id if user_id is not None else by_tid.get(telegram_id)
            if owner in result:
                grouped.setdefault(owner, []).append((str(device_id), _utc(last_seen)))
        for user_id, items in grouped.items():
            stamps = [stamp for _, stamp in items if stamp is not None]
            result[user_id]['android'] = (_hash(['android', user_id, sorted(i for i, _ in items)]),
                                          max(stamps) if stamps else None)
    return result


def choose(targets, destinations, delivery):
    """Selected eligible destinations for one account, in canonical order."""
    eligible = [d for d in DESTINATIONS if d in destinations and d in targets]
    if delivery == 'once' and len(eligible) > 1:
        floor = datetime.min.replace(tzinfo=timezone.utc)
        eligible = [max(eligible, key=lambda d: (targets[d][1] or floor, -_TIE_ORDER[d]))]
    return [{'destination': d, 'target_hash': targets[d][0]} for d in eligible]


class _NothingQueued(Exception):
    pass


def _phone_body(text):
    from app.services.course_notification_service import clean_notification_text
    return clean_notification_text(text, 3500)


async def deliver_pwa(session_factory, *, user_id, language, text, settings_obj, now=None,
                      key=PWA_NOTICE_KEY, action='course', reason='admin_message'):
    """Write the PWA-only inbox row and its push outbox events atomically.

    No provider IO happens here; the existing push worker sends later. Returns
    ``attempted`` (handed on) or ``skipped`` (no current installation).
    """
    from app.db.models.account_notice_delivery import AccountNoticeDelivery
    from app.services.learner_pwa_push import active_subscriptions, enqueue_event
    if not pwa_enabled(settings_obj):
        return 'skipped'
    stamp = _utc(now or datetime.now(timezone.utc))
    try:
        async with session_factory() as db:
            async with db.begin():
                if not await active_subscriptions(db, user_id, now=stamp, limit=1):
                    return 'skipped'
                notice = AccountNoticeDelivery(
                    user_id=user_id, key=key, language=language, title='HSK AI',
                    body=_phone_body(text), action=action, status='pwa_only', reason=reason,
                    created_at=stamp)
                db.add(notice)
                await db.flush()
                if not await enqueue_event(db, user_id=user_id, source='account', source_id=notice.id,
                                           language=language, now=stamp):
                    raise _NothingQueued()
    except _NothingQueued:
        return 'skipped'
    return 'attempted'


async def deliver_android(session_factory, *, user_id, language, text, settings_obj, now=None,
                          key=ANDROID_NOTICE_KEY, action='course'):
    """Store the Android-only notice, then ask FCM outside the transaction.

    The row has no Telegram payload or fallback time, so neither the
    scheduler nor a refusing phone can turn it into a Bot message. A notice
    that no phone accepted is removed again and reported as ``skipped``.
    """
    from sqlalchemy import delete
    from app.db.models.account_notice_delivery import AccountNoticeDelivery
    from app.services.account_identity import actual_telegram_id
    from app.services.android_push_service import AndroidPushService, AndroidPushTarget
    from app.services.notification_delivery_service import (
        ANDROID_CONFIRM_TIMEOUT, PUSH_KIND, STATUS_PENDING, NotificationDeliveryService)
    import asyncio
    if not android_enabled(settings_obj):
        return 'skipped'
    stamp = _utc(now or datetime.now(timezone.utc))
    async with session_factory() as db:
        async with db.begin():
            user = await db.get(User, user_id)
            if user is None:
                return 'skipped'
            targets = await NotificationDeliveryService(db, settings_obj)._android_targets(user, limit=8)
            if not targets:
                return 'skipped'
            notice = AccountNoticeDelivery(
                user_id=user.id, telegram_id=actual_telegram_id(user), key=key, language=language,
                title='HSK AI', body=_phone_body(text), action=action, status=STATUS_PENDING,
                android_targets=len(targets), android_blocked=0, telegram_payload=None, reason=ANDROID_ONLY_REASON,
                created_at=stamp, fallback_due_at=None)
            db.add(notice)
            await db.flush()
            notice_id = notice.id
    try:
        async with session_factory() as db:
            results = await asyncio.wait_for(AndroidPushService(db, settings_obj).send_batch([
                AndroidPushTarget(token=token, device_id=device_id,
                                  data={'kind': PUSH_KIND, 'notice_id': notice_id, 'device_id': device_id})
                for token, device_id in targets], ttl_seconds=int(ANDROID_CONFIRM_TIMEOUT.total_seconds())), timeout=8)
    except Exception:
        logger.warning('Admin scoped Android message outcome requires operator review')
        return 'uncertain'
    accepted = sum(1 for result in results if result.accepted)
    async with session_factory() as db:
        async with db.begin():
            if accepted:
                row = await db.get(AccountNoticeDelivery, notice_id)
                if row is not None:
                    row.android_targets = accepted
            else:
                await db.execute(delete(AccountNoticeDelivery).where(AccountNoticeDelivery.id == notice_id,
                                                                     AccountNoticeDelivery.status == STATUS_PENDING))
    return 'attempted' if accepted else 'skipped'
