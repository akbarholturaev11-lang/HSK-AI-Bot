"""Subscription and limit notices: the Android app first, Telegram second.

A learner with the Android app installed (and notifications allowed there)
gets these notices on the phone. Telegram is the fallback, used when:

* the learner has no Android install that reported notifications as allowed,
  or runs a build that predates account notices;
* no phone accepted the FCM message;
* the phone answered that it cannot show the notice;
* the phone did not confirm showing it within ``ANDROID_CONFIRM_TIMEOUT``.

FCM accepting a message only means Google took it, so the phone has to confirm.
Until then the row stays ``android_pending`` and ``send_due_fallbacks`` (run by
the minute scheduler) sends the stored Telegram copy once the deadline passes.
A phone that reads the notice after that is told not to show it, so the
learner never gets the same notice twice.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from aiogram.types import InlineKeyboardMarkup
from sqlalchemy import select

from app.config import settings
from app.services.account_identity import actual_telegram_id, owner_clause
from app.db.models.account_notice_delivery import AccountNoticeDelivery
from app.db.models.android_push import AndroidPushToken
from app.db.models.desktop import DesktopDevice
from app.db.models.user import User
from app.services.android_push_service import AndroidPushService, AndroidPushTarget
from app.services.bot_block_status_service import BotBlockStatusService
from app.services.course_notification_service import (
    TITLE_BY_KEY,
    clean_notification_text,
    notification_title,
)


logger = logging.getLogger(__name__)

PUSH_KIND = "account_notice"
ANDROID_CONFIRM_TIMEOUT = timedelta(minutes=10)
# A phone that has started showing the notice gets this much longer before the
# Telegram copy goes out, so a slow post does not become two messages.
CLAIM_GRACE = timedelta(minutes=2)
FALLBACK_BATCH = 100
APP_TITLE = "HSK AI"

STATUS_PENDING = "android_pending"
STATUS_SHOWN = "android_shown"
STATUS_TELEGRAM = "telegram_sent"
STATUS_FAILED = "telegram_failed"

# What deliver() reports back to the caller.
OUTCOME_ANDROID = "android"
OUTCOME_TELEGRAM = "telegram"
OUTCOME_FAILED = "failed"
OUTCOME_SKIPPED = "skipped"
DELIVERED = frozenset({OUTCOME_ANDROID, OUTCOME_TELEGRAM})

ACTIONS = frozenset({"subscription", "course"})


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def phone_copy(key: str, lang: str, text: str) -> tuple[str, str]:
    """Title and body for the phone, from the Telegram text.

    Telegram notices open with a bold headline line; that becomes the title.
    A one-line notice keeps its text as the body under the feed title for its
    key, or under the app name when the key has no title of its own.
    """
    cleaned = clean_notification_text(text)
    first, _, rest = cleaned.partition("\n")
    rest = rest.strip()
    if rest:
        return first.strip()[:160], rest
    title = notification_title(key, lang) if key in TITLE_BY_KEY else APP_TITLE
    return title[:160], first.strip() or title


@dataclass(frozen=True)
class TelegramNotice:
    """The exact Telegram message, kept so it can be sent after a delay."""

    text: str
    reply_markup: InlineKeyboardMarkup | None = None
    parse_mode: str | None = None
    media_type: str | None = None
    media_file_id: str | None = None
    disable_web_page_preview: bool | None = None

    def to_payload(self) -> dict[str, Any]:
        return {
            "text": self.text,
            "reply_markup": (
                self.reply_markup.model_dump(mode="json", exclude_none=True)
                if self.reply_markup is not None
                else None
            ),
            "parse_mode": self.parse_mode,
            "media_type": self.media_type,
            "media_file_id": self.media_file_id,
            "disable_web_page_preview": self.disable_web_page_preview,
        }

    @classmethod
    def from_payload(cls, payload: Any) -> "TelegramNotice":
        data = payload if isinstance(payload, dict) else {}
        markup = data.get("reply_markup")
        return cls(
            text=str(data.get("text") or ""),
            reply_markup=InlineKeyboardMarkup.model_validate(markup) if markup else None,
            parse_mode=data.get("parse_mode"),
            media_type=data.get("media_type"),
            media_file_id=data.get("media_file_id"),
            disable_web_page_preview=data.get("disable_web_page_preview"),
        )

    async def send(self, bot, chat_id: int) -> None:
        # Only the arguments the original call used are passed, so a delayed
        # copy is the same Telegram request as an immediate one.
        options: dict[str, Any] = {}
        if self.reply_markup is not None:
            options["reply_markup"] = self.reply_markup
        if self.parse_mode:
            options["parse_mode"] = self.parse_mode
        if self.media_type == "photo" and self.media_file_id:
            await bot.send_photo(
                chat_id=chat_id, photo=self.media_file_id, caption=self.text, **options
            )
            return
        if self.media_type == "video" and self.media_file_id:
            await bot.send_video(
                chat_id=chat_id, video=self.media_file_id, caption=self.text, **options
            )
            return
        if self.disable_web_page_preview is not None:
            options["disable_web_page_preview"] = self.disable_web_page_preview
        await bot.send_message(chat_id=chat_id, text=self.text, **options)


class NotificationDeliveryService:
    def __init__(self, session, settings_obj=settings):
        self.session = session
        self.settings = settings_obj
        self.push = AndroidPushService(session, settings_obj)

    @property
    def android_enabled(self) -> bool:
        return bool(getattr(self.settings, "ANDROID_PUSH_NOTICES_ENABLED", False)) and (
            self.push.configured
        )

    async def _android_targets(self, telegram_id: int, *, limit: int | None = None) -> list[tuple[str, str]]:
        if not self.android_enabled:
            return []
        query = select(AndroidPushToken.token, AndroidPushToken.device_id).join(
            DesktopDevice, AndroidPushToken.device_id == DesktopDevice.id).where(
                owner_clause(DesktopDevice, telegram_id, telegram_column="telegram_id"),
                DesktopDevice.platform == "android", DesktopDevice.revoked_at.is_(None),
                AndroidPushToken.notifications_allowed.is_(True))
        if limit is not None:
            if type(limit) is not int or not 1 <= limit <= 8:
                raise ValueError("Invalid reviewed notice device bound")
            query = query.order_by(AndroidPushToken.updated_at.desc(), AndroidPushToken.device_id).limit(limit)
        rows = (await self.session.execute(query)).all()
        return [(str(token), str(device_id)) for token, device_id in rows]

    async def reachable(self, user) -> bool:
        """Whether any channel can carry a notice to this learner now.

        A learner who blocked the bot is still reachable through the app.
        """
        if actual_telegram_id(user) and not BotBlockStatusService.is_bot_blocked(user):
            return True
        if await self._android_targets(user):
            return True
        if (
            getattr(self.settings, "PWA_AUTH_ENABLED", False) is True
            and getattr(self.settings, "PWA_PUSH_ENABLED", False) is True
            and type(getattr(user, "id", None)) is int
        ):
            try:
                from app.services.learner_pwa_push import active_subscriptions
                return bool(await active_subscriptions(self.session, user.id))
            except Exception:  # noqa: BLE001 - push reachability cannot block current delivery policy
                logger.warning("Learner PWA push reachability unavailable")
        return False

    async def _deliver_without_android(self, bot, user, *, key, lang, telegram,
                                       reason, title, body, action, release_before_io):
        """Persist the existing account notice only for an active PWA subscriber."""
        if not (
            getattr(self.settings, "PWA_AUTH_ENABLED", False) is True
            and getattr(self.settings, "PWA_PUSH_ENABLED", False) is True
            and type(getattr(user, "id", None)) is int
        ):
            return await self._send_telegram(
                bot, user, telegram, reason=reason, release_before_io=release_before_io,
            )
        row = None
        try:
            from app.services.learner_pwa_push import active_subscriptions, enqueue_event
            async with self.session.begin_nested():
                if await active_subscriptions(self.session, user.id, limit=1):
                    lang = lang if lang in ("uz", "ru", "tj") else "ru"
                    phone_title, phone_body = phone_copy(key, lang, telegram.text)
                    now = datetime.now(timezone.utc)
                    row = AccountNoticeDelivery(
                        user_id=user.id, telegram_id=actual_telegram_id(user), key=str(key)[:64],
                        language=lang,
                        title=clean_notification_text(title, 160) if title else phone_title,
                        body=clean_notification_text(body) if body else phone_body,
                        action=action if action in ACTIONS else "subscription",
                        status=STATUS_PENDING, android_targets=0, android_blocked=0,
                        telegram_payload=telegram.to_payload(),
                        reason=str(reason or "account_notice")[:40], created_at=now,
                        fallback_due_at=None,
                    )
                    self.session.add(row)
                    await self.session.flush()
                    await enqueue_event(
                        self.session, user_id=user.id, source="account",
                        source_id=row.id, language=lang, now=now,
                    )
        except Exception:  # noqa: BLE001 - Telegram behavior remains available if Push storage fails
            logger.warning("Learner PWA push account notice persistence unavailable")
            return await self._send_telegram(
                bot, user, telegram, reason=reason, release_before_io=release_before_io,
            )
        if row is None:
            return await self._send_telegram(
                bot, user, telegram, reason=reason, release_before_io=release_before_io,
            )
        await self.session.commit()

        outcome = await self._send_telegram(
            bot, user, telegram, reason=reason, release_before_io=release_before_io,
        )
        row.status = STATUS_TELEGRAM if outcome == OUTCOME_TELEGRAM else STATUS_FAILED
        row.telegram_sent_at = datetime.now(timezone.utc) if outcome == OUTCOME_TELEGRAM else None
        await self.session.commit()
        return outcome

    async def deliver(
        self,
        bot,
        user,
        *,
        key: str,
        lang: str,
        telegram: TelegramNotice,
        reason: str,
        title: str | None = None,
        body: str | None = None,
        action: str = "subscription",
        release_before_io: bool = False,
    ) -> str:
        """Send one notice; returns android, telegram, failed or skipped.

        ``android`` means a phone accepted it and Telegram waits for the
        phone's confirmation; the caller should treat it as delivered.
        """
        telegram_id = actual_telegram_id(user)
        targets = (await self._android_targets(user, limit=8) if release_before_io
                   else await self._android_targets(user))
        if not targets:
            return await self._deliver_without_android(
                bot, user, key=key, lang=lang, telegram=telegram, reason=reason,
                title=title, body=body, action=action,
                release_before_io=release_before_io,
            )

        lang = lang if lang in ("uz", "ru", "tj") else "ru"
        phone_title, phone_body = phone_copy(key, lang, telegram.text)
        now = datetime.now(timezone.utc)
        row = AccountNoticeDelivery(
            user_id=getattr(user, "id", None),
            telegram_id=telegram_id,
            key=str(key)[:64],
            language=lang,
            title=clean_notification_text(title, 160) if title else phone_title,
            body=clean_notification_text(body) if body else phone_body,
            action=action if action in ACTIONS else "subscription",
            status=STATUS_PENDING,
            android_targets=len(targets),
            android_blocked=0,
            telegram_payload=telegram.to_payload(),
            reason=str(reason or "account_notice")[:40],
            created_at=now,
            fallback_due_at=None if release_before_io else now + ANDROID_CONFIRM_TIMEOUT,
        )
        self.session.add(row)
        await self.session.flush()
        if (
            getattr(self.settings, "PWA_AUTH_ENABLED", False) is True
            and getattr(self.settings, "PWA_PUSH_ENABLED", False) is True
            and type(row.user_id) is int
        ):
            try:
                from app.services.learner_pwa_push import enqueue_event
                async with self.session.begin_nested():
                    await enqueue_event(
                        self.session, user_id=row.user_id, source="account",
                        source_id=row.id, language=lang, now=now,
                    )
            except Exception:  # noqa: BLE001 - never block Android/Telegram delivery
                logger.warning("Learner PWA push enqueue unavailable for account notice")
        # The phone reads the notice back as soon as the push lands, which can
        # be before the caller finishes its loop, so the row is committed now.
        await self.session.commit()

        results = await self.push.send_batch(
            [
                AndroidPushTarget(
                    token=token,
                    device_id=device_id,
                    data={"kind": PUSH_KIND, "notice_id": row.id, "device_id": device_id},
                )
                for token, device_id in targets
            ],
            ttl_seconds=int(ANDROID_CONFIRM_TIMEOUT.total_seconds()),
        )
        accepted = sum(1 for result in results if result.accepted)
        if accepted:
            row.android_targets = accepted
            if release_before_io:
                # Unknown/cancelled FCM attempts retain no automatic TG fallback.
                row.fallback_due_at = now + ANDROID_CONFIRM_TIMEOUT
            return OUTCOME_ANDROID
        # No phone took it, so waiting would only delay the Telegram copy.
        return await self._fall_back(bot, row, user=user, release_before_io=release_before_io)

    async def _send_telegram(self, bot, user, notice: TelegramNotice, *, reason: str, release_before_io: bool = False) -> str:
        if bot is None or not actual_telegram_id(user) or BotBlockStatusService.is_bot_blocked(user):
            return OUTCOME_SKIPPED
        blocks = BotBlockStatusService(self.session)
        if release_before_io:
            # Opt-in caller owns a dedicated notice session, with its outer claim committed.
            await self.session.commit()
        try:
            await notice.send(bot, int(user.telegram_id))
        except Exception as exc:  # noqa: BLE001 - a failed chat must not stop the batch
            await blocks.handle_send_exception(int(user.telegram_id), exc, reason=reason)
            return OUTCOME_FAILED
        await blocks.handle_send_success(user, reason=reason)
        return OUTCOME_TELEGRAM

    async def _fall_back(self, bot, row: AccountNoticeDelivery, *, user=None, release_before_io: bool = False) -> str:
        if user is None:
            user = (
                await self.session.execute(
                    select(User).where(User.id == row.user_id) if row.user_id else
                    select(User).where(User.telegram_id == row.telegram_id) if row.telegram_id else
                    select(User).where(User.id.is_(None))
                )
            ).scalar_one_or_none()
        now = datetime.now(timezone.utc)
        row.fallback_due_at = None
        if user is None:
            row.status = STATUS_FAILED
            return OUTCOME_FAILED
        if release_before_io:
            row.status = STATUS_FAILED
        outcome = await self._send_telegram(
            bot, user, TelegramNotice.from_payload(row.telegram_payload), reason=row.reason, release_before_io=release_before_io
        )
        if outcome == OUTCOME_TELEGRAM:
            row.status = STATUS_TELEGRAM
            row.telegram_sent_at = now
        else:
            row.status = STATUS_FAILED
        return outcome

    async def dispatch_queued_fixes(self, bot, *, now: datetime | None = None) -> int:
        """Dispatch durable admin-fixed notices before regular Telegram fallbacks.

        The admin transaction creates the outbox row. Claiming it here is
        committed before FCM so the phone can read it immediately. A worker
        crash after claim still leaves a safe delayed Telegram fallback.
        """
        now = now or datetime.now(timezone.utc)
        rows = (await self.session.execute(
            select(AccountNoticeDelivery)
            .where(AccountNoticeDelivery.status == "fix_queued")
            .order_by(AccountNoticeDelivery.id)
            .limit(25)
            .with_for_update(skip_locked=True)
        )).scalars().all()
        claimed = 0
        for row in rows:
            user = await self.session.get(User, row.user_id) if row.user_id else None
            if user is None:
                row.status = STATUS_FAILED
                await self.session.commit()
                continue
            targets = await self._android_targets(user, limit=8)
            if targets:
                row.status = STATUS_PENDING
                row.android_targets = len(targets)
                row.fallback_due_at = now + ANDROID_CONFIRM_TIMEOUT
                await self.session.commit()
                try:
                    results = await self.push.send_batch([
                        AndroidPushTarget(
                            token=token, device_id=device_id,
                            data={"kind": PUSH_KIND, "notice_id": row.id, "device_id": device_id},
                        )
                        for token, device_id in targets
                    ], ttl_seconds=int(ANDROID_CONFIRM_TIMEOUT.total_seconds()))
                except Exception:
                    # The committed pending row still falls back through the
                    # normal retry scheduler. Never requeue a duplicate.
                    logger.warning("Reporter fix FCM dispatch failed")
                    continue
                accepted = sum(1 for result in results if result.accepted)
                if accepted:
                    row.android_targets = accepted
                    await self.session.commit()
                    claimed += 1
                    continue
            # No eligible device or no FCM acceptance: deliver only to the
            # canonical user's Telegram account, with existing block handling.
            await self._fall_back(bot, row, user=user)
            await self.session.commit()
            claimed += 1
        return claimed

    async def send_due_fallbacks(self, bot, *, now: datetime | None = None) -> int:
        """Telegram copies for notices no phone confirmed in time."""
        now = now or datetime.now(timezone.utc)
        await self.dispatch_queued_fixes(bot, now=now)
        rows = (
            await self.session.execute(
                select(AccountNoticeDelivery)
                .where(
                    AccountNoticeDelivery.status == STATUS_PENDING,
                    AccountNoticeDelivery.fallback_due_at <= now,
                )
                .order_by(AccountNoticeDelivery.fallback_due_at, AccountNoticeDelivery.id)
                .limit(FALLBACK_BATCH)
            )
        ).scalars().all()
        sent = 0
        for row in rows:
            if await self._fall_back(bot, row) == OUTCOME_TELEGRAM:
                sent += 1
        if rows:
            await self.session.commit()
        return sent

    async def _owned(self, notice_id: int, telegram_id: int) -> AccountNoticeDelivery | None:
        return (await self.session.execute(
            select(AccountNoticeDelivery).where(
                AccountNoticeDelivery.id == int(notice_id),
                owner_clause(AccountNoticeDelivery, telegram_id, telegram_column="telegram_id"),
            )
        )).scalar_one_or_none()

    async def claim(self, notice_id: int, *, telegram_id: int) -> dict[str, Any] | None:
        """The notice for the phone to show, or ``show: False`` if too late.

        None means the notice does not exist for this account.
        """
        row = await self._owned(notice_id, telegram_id)
        if row is None:
            return None
        show = row.status in (STATUS_PENDING, STATUS_SHOWN)
        if row.status == STATUS_PENDING:
            now = datetime.now(timezone.utc)
            due = _as_utc(row.fallback_due_at)
            # A phone that is already showing it holds Telegram back a little.
            if due is not None and due < now + CLAIM_GRACE:
                row.fallback_due_at = now + CLAIM_GRACE
            await self.session.commit()
        payload: dict[str, Any] = {"id": int(row.id), "show": show}
        if show:
            payload.update(
                {
                    "key": row.key,
                    "title": row.title,
                    "body": row.body,
                    "action": row.action if row.action in ACTIONS else "subscription",
                    # Old clients ignore this optional hint and retain the
                    # neutral course route; new clients open the update flow.
                    "update_required": str(row.reason or "").startswith("android_update_"),
                }
            )
        return payload

    async def acknowledge(
        self,
        notice_id: int,
        *,
        telegram_id: int,
        device_id: str,
        shown: bool,
    ) -> bool:
        row = await self._owned(notice_id, telegram_id)
        if row is None:
            return False
        device = (await self.session.execute(
            select(DesktopDevice.id).where(
                DesktopDevice.id == str(device_id),
                owner_clause(DesktopDevice, telegram_id, telegram_column="telegram_id"),
            )
        )).scalar_one_or_none()
        if device is None:
            return False
        now = datetime.now(timezone.utc)
        if shown:
            if row.status in (STATUS_PENDING, STATUS_SHOWN):
                row.status = STATUS_SHOWN
                row.fallback_due_at = None
                row.android_shown_at = row.android_shown_at or now
        else:
            # This phone cannot show notices; later ones go straight to Telegram.
            token = await self.session.get(AndroidPushToken, str(device_id))
            if token is not None:
                token.notifications_allowed = False
                token.updated_at = now
            if row.status == STATUS_PENDING:
                row.android_blocked = int(row.android_blocked or 0) + 1
                if row.android_blocked >= int(row.android_targets or 1) and row.telegram_payload is not None:
                    # Every phone said no: the next scheduler tick sends Telegram.
                    # Android-only Admin messages have no Telegram copy at all.
                    row.fallback_due_at = now
        await self.session.commit()
        return True
