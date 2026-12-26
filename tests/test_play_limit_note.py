"""One Telegram message for a Google Play learner whose free lessons of the day are used, and nothing else."""
import json
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from aiogram.exceptions import TelegramForbiddenError
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, update

from app.api.android_course import create_android_course_router
from app.bot.utils.i18n import t
from app.db.models.course_miniapp_event import CourseMiniAppEvent
from app.db.models.course_miniapp_profile import CourseMiniAppProfile
from app.db.models.user import User
from app.repositories.bot_setting_repo import BotSettingRepository
from app.services import play_limit_note, pro_offer
from app.services.android_course_service import AndroidCourseService
from app.services.course_miniapp_profile_service import CourseMiniAppProfileService
from app.services.entitlements.limits_config import ENTITLEMENT_LIMITS_KEY
from tests import test_pro_offer_doors as doors


class PlayLimitNoteTests(unittest.IsolatedAsyncioTestCase):
    asyncTearDown = doors.OfferTransportTests.asyncTearDown
    headers = doors.OfferTransportTests.headers
    events = doors.OfferTransportTests.events

    async def asyncSetUp(self):
        await doors.OfferTransportTests.asyncSetUp(self)
        await self.client.aclose()
        self.settings.PRO_OFFER_DOORS = "play_telegram"
        self.bot = SimpleNamespace(send_message=AsyncMock())
        app = FastAPI()
        app.include_router(create_android_course_router(
            session_factory=self.sessions, settings_obj=self.settings, bot=self.bot))
        self.client = AsyncClient(transport=ASGITransport(app=app), base_url=doors.ORIGIN)
        async with self.sessions() as session:
            await CourseMiniAppProfileService(session).get_or_create(1)
            await session.commit()
        await self.limit(2)
        foundation = patch.object(AndroidCourseService, "_require_foundation_complete", AsyncMock())
        foundation.start()
        self.addCleanup(foundation.stop)

    async def limit(self, lessons, window="daily"):
        async with self.sessions() as session:
            await BotSettingRepository(session).set(ENTITLEMENT_LIMITS_KEY, json.dumps({
                "version": 1, "plans": {"FREE": {"lesson.start": {"limit": lessons, "window": window}}}}))
            await session.commit()

    async def change(self, model=User, **values):
        async with self.sessions() as session:
            await session.execute(update(model).values(**values))
            await session.commit()

    async def finish(self, lesson, host="play", **change):
        headers = {**self.headers(host), **change}
        response = await self.client.post(
            "/api/v3/android/course/complete", json={"lesson_order": lesson, "event_id": f"android:{lesson:032x}"},
            headers={k: v for k, v in headers.items() if v is not None})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertNotIn("note", response.text)  # the app is told nothing about it

    async def spend(self):
        """The day's only free lesson is used, and the message is still to come."""
        await self.limit(1)
        with patch.object(play_limit_note, "send", AsyncMock()):
            await self.finish(1)

    async def send(self):
        return await play_limit_note.send(self.sessions, self.settings, self.bot, 1)

    async def test_the_last_free_lesson_of_the_day_sends_one_message(self):
        await self.finish(1)
        self.bot.send_message.assert_not_awaited()  # a free lesson is left
        await self.finish(2)
        self.bot.send_message.assert_awaited_once()
        sent = self.bot.send_message.await_args.kwargs
        self.assertEqual(sent["chat_id"], 1001)
        self.assertEqual(sent["text"], t("play_limit_note_trial", "uz"))  # this learner never had the free Pro
        button = sent["reply_markup"].inline_keyboard[0][0]
        self.assertEqual(button.text, "Bepul olish")
        self.assertIn("tab=profile", button.web_app.url)
        await self.finish(2)  # the same answer asked for again
        self.assertEqual(self.bot.send_message.await_count, 1)
        shown, = await self.events()
        self.assertEqual((shown.event_name, json.loads(shown.payload_json)), ("pro_offer_shown", {
            "door": "limit_note", "moment": "limit_reached", "offer": "trial", "client": "android_play"}))

    async def test_other_clients_and_a_closed_switch_say_nothing_and_ask_nothing(self):
        await self.limit(1)
        for doors_open, host, change in (
                ("", "play", {}), ("lesson_limit,play_button", "play", {}),
                ("play_telegram", "direct", {}), ("play_telegram", "play", {"X-HSK-Android-Channel": None})):
            self.settings.PRO_OFFER_DOORS = doors_open
            with patch.object(play_limit_note, "send", AsyncMock()) as send:
                async with self.sessions() as session:
                    await session.execute(CourseMiniAppEvent.__table__.delete())
                    await session.commit()
                await self.finish(1, host, **change)
            send.assert_not_awaited()
            self.assertFalse(play_limit_note.wanted(self.settings, 1, {**self.headers(host), **change}.get(
                "X-HSK-Android-Channel")), (doors_open, host))
        self.settings.PRO_OFFER_DOORS, self.settings.PRO_OFFER_ALLOWLIST = "", "1"
        self.assertTrue(play_limit_note.wanted(self.settings, 1, "play"))
        self.assertFalse(play_limit_note.wanted(self.settings, 2, "play"))

    async def test_once_in_three_days(self):
        await self.spend()
        self.assertTrue(await self.send())
        self.assertFalse(await self.send())
        for age, again in ((timedelta(days=2, hours=23), False), (timedelta(days=3, minutes=1), True)):
            moment = datetime.now(timezone.utc) - age
            async with self.sessions() as session:
                await session.execute(update(CourseMiniAppEvent).where(
                    CourseMiniAppEvent.event_name == play_limit_note.EVENT).values(
                    created_at=moment, dedupe_key=f"{play_limit_note.KEY}{moment:%F}"))
                await session.commit()
            self.assertIs(await self.send(), again, age)

    async def test_the_price_after_the_free_pro_was_used(self):
        await self.spend()
        with patch.object(pro_offer, "trial_unused", AsyncMock(return_value=False)):
            self.assertTrue(await self.send())
        sent = self.bot.send_message.await_args.kwargs
        self.assertEqual(sent["text"], t("play_limit_note", "uz"))
        button = sent["reply_markup"].inline_keyboard[0][0]
        self.assertEqual(button.text, "Pro olish")
        self.assertIn("subscription.html", button.web_app.url)
        self.assertIn("source=play_limit_note", button.web_app.url)

    async def test_who_is_left_alone(self):
        await self.spend()
        now = datetime.now(timezone.utc)
        cases = (
            ("Pro", User, {"status": "active", "payment_status": "approved", "end_date": now + timedelta(days=9)},
             {"status": "free", "payment_status": "none", "end_date": None}),
            ("no Telegram", User, {"telegram_id": -5}, {"telegram_id": 1001}),
            ("blocked the bot", User, {"bot_blocked_at": now}, {"bot_blocked_at": None}),
            ("reminders off", CourseMiniAppProfile, {"notifications_enabled": False}, {"notifications_enabled": True}))
        for name, model, values, back in cases:
            with self.subTest(name):
                await self.change(model, **values)
                self.assertFalse(await self.send())
                await self.change(model, **back)
        await self.limit(0, "lifetime")  # «tomorrow» would not be true
        self.assertFalse(await self.send())
        for lessons in (0, 3):  # closed altogether; two lessons are left
            await self.limit(lessons)
            self.assertFalse(await self.send(), lessons)
        self.assertFalse(await play_limit_note.send(self.sessions, self.settings, self.bot, 999))
        self.bot.send_message.assert_not_awaited()
        self.assertEqual(await self.events(), [])
        await self.limit(1)
        self.assertTrue(await self.send())  # and the same learner otherwise gets it

    async def test_a_message_that_did_not_arrive_is_not_counted(self):
        await self.spend()
        self.bot.send_message.side_effect = TimeoutError
        self.assertFalse(await self.send())
        self.assertEqual(await self.events(), [])
        self.bot.send_message.side_effect = TelegramForbiddenError(method=None, message="blocked")
        self.assertFalse(await self.send())
        self.assertEqual(await self.events(), [])
        self.bot.send_message.side_effect = None
        self.assertFalse(await self.send())  # the block is remembered
        async with self.sessions() as session:
            self.assertIsNotNone(await session.scalar(select(User.bot_blocked_at)))
        await self.change(bot_blocked_at=None)
        self.assertTrue(await self.send())

    async def test_a_failure_never_reaches_the_finished_lesson(self):
        await self.limit(1)
        with patch.object(play_limit_note, "_claim", AsyncMock(side_effect=RuntimeError)), \
                patch("app.services.monitoring.backend.report_server_failure") as report, \
                self.assertLogs("app.services.play_limit_note", "ERROR"):
            await self.finish(1)
        report.assert_called_once_with("notifications", "server_exception", "play_limit_note")

    def test_the_words_exist_in_every_language_and_name_no_length(self):
        for key in ("play_limit_note", "play_limit_note_button", "play_limit_note_trial", "play_limit_note_trial_button"):
            texts = {lang: t(key, lang) for lang in ("uz", "ru", "tj")}
            self.assertEqual(len(set(texts.values())), 3, texts)
            for text in texts.values():
                self.assertNotRegex(text, r"\d", key)


if __name__ == "__main__":
    unittest.main()
