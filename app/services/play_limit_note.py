"""One Telegram message when a Google Play learner has used the day's last free lesson.

The Play build cannot offer Pro on its own limit screen, so the offer is made
outside the app, in the learner's Telegram chat. Every other client shows the
limit itself and stays silent in Telegram (owner decision 2026-09-29); this is
the only exception (owner, 2026-12-26). The app shows nothing about the message.

It runs after the lesson's answer has left, so it can neither slow nor fail it.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from sqlalchemy import delete, select

from app.bot.keyboards.subscription import subscription_miniapp_button
from app.bot.utils.course_miniapp import course_v3_miniapp_url
from app.bot.utils.i18n import t
from app.db.models.course_miniapp_event import CourseMiniAppEvent
from app.db.models.course_miniapp_profile import CourseMiniAppProfile
from app.db.models.user import User
from app.services import pro_offer
from app.services.account_identity import actual_telegram_id
from app.services.bot_block_status_service import BotBlockStatusService
from app.services.course_miniapp_analytics_service import CourseMiniAppAnalyticsService
from app.services.entitlements.lesson_access import LessonAccessService
from app.services.entitlements.limits_config import WINDOW_DAILY

logger = logging.getLogger(__name__)

SOURCE = "play_limit_note"
EVENT, KEY = "pro_offer_shown", "pro-offer:play-note:"
PAUSE = timedelta(days=3)


def wanted(settings_obj, user_id: int | None, channel: str | None) -> bool:
    """No query: only a build that names itself Play, and only with the switch open."""
    return (user_id is not None and channel is not None
            and pro_offer.android_client(channel) == pro_offer.ANDROID_PLAY
            and pro_offer.is_open(settings_obj, user_id, pro_offer.PLAY_NOTE))


def _button(lang: str, offer: str) -> InlineKeyboardMarkup:
    if offer == pro_offer.TRIAL:  # the free Pro card lives in the Mini App's profile
        button = InlineKeyboardButton(text=t("play_limit_note_trial_button", lang),
                                      web_app=WebAppInfo(url=course_v3_miniapp_url(lang, tab="profile")))
    else:
        button = subscription_miniapp_button(lang, source=SOURCE, mode="subscription",
                                             text=t("play_limit_note_button", lang))
    return InlineKeyboardMarkup(inline_keyboard=[[button]])


async def _claim(session, user) -> tuple[str, str] | None:
    """The offer and the key of the row that holds the pause; None where nothing is due."""
    if actual_telegram_id(user) is None or BotBlockStatusService.is_bot_blocked(user):
        return None
    now = datetime.now(timezone.utc)
    if await session.scalar(select(CourseMiniAppEvent.id).where(
            CourseMiniAppEvent.user_id == user.id, CourseMiniAppEvent.event_name == EVENT,
            CourseMiniAppEvent.dedupe_key.startswith(KEY), CourseMiniAppEvent.created_at > now - PAUSE).limit(1)):
        return None
    if await session.scalar(select(CourseMiniAppProfile.notifications_enabled).where(
            CourseMiniAppProfile.user_id == user.id)) is False:
        return None
    # A lesson of its own number: no earlier reservation may answer for the allowance.
    status = await LessonAccessService(session).status(user, level=user.level, lesson_order=0, completed=-1)
    # «Tomorrow» is true only for a daily limit, and None means lessons are not counted (Pro, free course).
    if status.get("window") != WINDOW_DAILY or status.get("remaining") is None or status["remaining"] > 0:
        return None
    offer = pro_offer.decide(state=status.get("state"), trial_unused=await pro_offer.trial_unused(session, user))
    if offer == pro_offer.NONE:
        return None
    key = f"{KEY}{now.date().isoformat()}"
    row = await CourseMiniAppAnalyticsService(session).record_server_event(
        event_name=EVENT, user_id=user.id, source="pro_offer", dedupe_key=key,
        payload={"door": "limit_note", "moment": pro_offer.LIMIT_REACHED, "offer": offer,
                 "client": pro_offer.ANDROID_PLAY})
    return (offer, key) if row.get("recorded") else None


async def send(session_factory, settings_obj, bot, user_id: int) -> bool:
    """Best effort. The pause is written first, so two lessons at once cannot send twice."""
    try:
        async with session_factory() as session:
            user = await session.get(User, int(user_id))
            due = await _claim(session, user) if user is not None else None
            await session.commit()
            if due is None:
                return False
            offer, key = due
            lang = user.language if user.language in ("uz", "ru", "tj") else "ru"
            blocks, telegram_id = BotBlockStatusService(session), actual_telegram_id(user)
            try:
                await bot.send_message(
                    chat_id=telegram_id, parse_mode="HTML", reply_markup=_button(lang, offer),
                    text=t("play_limit_note_trial" if offer == pro_offer.TRIAL else "play_limit_note", lang))
            except Exception as exc:  # noqa: BLE001 - nothing was said, so nothing may count as shown
                logger.info("Play limit note could not be delivered", exc_info=True)
                await session.execute(delete(CourseMiniAppEvent).where(
                    CourseMiniAppEvent.user_id == int(user_id), CourseMiniAppEvent.event_name == EVENT,
                    CourseMiniAppEvent.dedupe_key == key))
                await blocks.handle_send_exception(telegram_id, exc, reason=SOURCE)
                await session.commit()
                return False
            await blocks.handle_send_success(user, reason=SOURCE)
            await session.commit()
            return True
    except Exception:  # noqa: BLE001 - the lesson is already saved and answered
        logger.exception("Play limit note failed")
        from app.services.monitoring.backend import report_server_failure

        report_server_failure("notifications", "server_exception", "play_limit_note")
        return False
