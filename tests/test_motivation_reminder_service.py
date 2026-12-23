import asyncio
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

from app.bot.keyboards.course import course_intro_keyboard
from app.db.models.course_miniapp_event import (
    CLIENT_COURSE_MINIAPP_EVENT_NAMES,
    COURSE_MINIAPP_EVENT_NAMES,
    CourseMiniAppEvent,
)
from app.services.learner_age import alias
from app.services.motivation_reminder_service import (
    D1_RECOVERY_ASSIGNED_EVENT,
    D1_RECOVERY_EXPERIMENT,
    MotivationReminderService,
    _button,
)
from app.services.notification_template_service import (
    KEY_D1_RECOVERY,
    KEY_LESSON_UNFINISHED,
    MOTIVATION_KEYS,
    default_text,
)


class _EmptyRows:
    def all(self):
        return []

    def scalars(self):
        return self


class _Rows:
    def __init__(self, rows):
        self.rows = rows

    def all(self):
        return self.rows

    def scalars(self):
        return self


class _SequenceSession:
    def __init__(self, results):
        self.results = list(results)
        self.queries = []

    async def execute(self, query):
        self.queries.append(query)
        return self.results.pop(0)


class _CaptureSession:
    def __init__(self):
        self.queries = []

    async def execute(self, query):
        self.queries.append(query)
        return _EmptyRows()


class MotivationReminderServiceTests(unittest.TestCase):
    def test_overtaken_gap_never_claims_zero_xp(self):
        self.assertEqual(MotivationReminderService._xp_gap_to_above(120, 120), 1)
        self.assertEqual(MotivationReminderService._xp_gap_to_above(135, 120), 15)

    def test_the_one_above_is_named_only_when_the_age_rule_allows_it(self):
        async def sent_name(child_until):
            service = MotivationReminderService(None)
            service.templates = SimpleNamespace(resolve=AsyncMock(return_value={"text": "x"}))
            service._send = AsyncMock(return_value=True)
            above = SimpleNamespace(id=7, full_name="Dina Private", username="dina_private", child_until=child_until)
            me = SimpleNamespace(last_known_rank=1, motivation_overtaken_date=None, xp_total=0)
            self.assertTrue(await service._maybe_overtaken(
                None, me, SimpleNamespace(id=8), "uz", 2, [(None, above, 20), (me, None, 10)],
                datetime.now(timezone.utc).date()))
            return service._send.await_args.args[4]["name"]

        self.assertEqual(asyncio.run(sent_name(None)), "Dina Private")
        self.assertEqual(asyncio.run(sent_name(datetime.now(timezone.utc).date() + timedelta(days=9))), alias(7))

    def test_profile_offset_respects_saved_user_timezone(self):
        self.assertEqual(
            MotivationReminderService._profile_offset(
                SimpleNamespace(timezone_offset_minutes=0)
            ),
            0,
        )
        self.assertEqual(
            MotivationReminderService._profile_offset(
                SimpleNamespace(timezone_offset_minutes=300)
            ),
            300,
        )
        self.assertEqual(
            MotivationReminderService._profile_offset(
                SimpleNamespace(timezone_offset_minutes=999)
            ),
            840,
        )
        self.assertEqual(
            MotivationReminderService._profile_offset(
                SimpleNamespace(timezone_offset_minutes=None)
            ),
            300,
        )

    def test_lesson_unfinished_template_is_registered(self):
        self.assertIn(KEY_LESSON_UNFINISHED, MOTIVATION_KEYS)
        self.assertIn("{lesson}", default_text(KEY_LESSON_UNFINISHED, "uz"))

    def test_d1_recovery_template_and_server_only_events_are_registered(self):
        self.assertIn(KEY_D1_RECOVERY, MOTIVATION_KEYS)
        self.assertIn("{lesson}", default_text(KEY_D1_RECOVERY, "uz"))
        # D38: nothing writes these any more; stored rows keep their names.
        for event_name in (
            D1_RECOVERY_ASSIGNED_EVENT,
            "d1_recovery_sent",
            "d1_recovery_send_failed",
        ):
            self.assertIn(event_name, COURSE_MINIAPP_EVENT_NAMES)
            self.assertNotIn(event_name, CLIENT_COURSE_MINIAPP_EVENT_NAMES)

    def test_reminder_button_opens_miniapp(self):
        markup = _button("uz")
        self.assertIsNotNone(markup.inline_keyboard[0][0].web_app)
        self.assertIn("source=motivation_reminder", markup.inline_keyboard[0][0].web_app.url)

    def test_d1_button_opens_exact_lesson_with_autostart(self):
        markup = _button(
            "uz",
            level="hsk2",
            lesson=1,
            source=D1_RECOVERY_EXPERIMENT,
            autostart=True,
        )
        button = markup.inline_keyboard[0][0]
        self.assertEqual(button.text, "▶️ Darsga qaytish")
        self.assertIn("level=hsk2", button.web_app.url)
        self.assertIn("lesson=1", button.web_app.url)
        self.assertIn("source=d1_recovery_v1", button.web_app.url)
        self.assertIn("autostart=1", button.web_app.url)

    def test_course_block_keyboard_has_miniapp_button(self):
        markup = course_intro_keyboard("uz")
        self.assertIsNotNone(markup.inline_keyboard[-1][0].web_app)


class MotivationReminderServiceQueryTests(unittest.IsolatedAsyncioTestCase):
    async def test_reminders_are_not_limited_to_paid_active_users(self):
        session = _CaptureSession()

        await MotivationReminderService(session).send_due_reminders(SimpleNamespace())

        compiled = str(session.queries[0].compile(compile_kwargs={"literal_binds": True}))
        self.assertIn("blocked", compiled)
        self.assertIn("last_active_at", compiled)
        self.assertIn("bot_blocked_at", compiled)
        self.assertNotIn("users.status = 'active'", compiled)

class D1RecoveryDeliveryTests(unittest.IsolatedAsyncioTestCase):
    @staticmethod
    def _state(now):
        started = CourseMiniAppEvent(
            telegram_id=10,
            event_name="lesson_started",
            source="course_v3",
            level="hsk1",
            lesson_id=5,
            lesson_order=1,
            session_id="lesson-session",
            created_at=now - timedelta(hours=25),
        )
        return {
            "assignment": None,
            "assigned_at": None,
            "arm": None,
            "started": started,
            "last_activity_at": now - timedelta(hours=25),
        }

class _CommitSession(_SequenceSession):
    def __init__(self, results):
        super().__init__(results)
        self.commit = AsyncMock()


class MotivationReminderServiceSmartOnlyTests(unittest.IsolatedAsyncioTestCase):
    async def test_no_study_nudge_is_sent_any_more(self):
        # D38: a learner with an unfinished goal, a live streak and nothing in
        # the rating gets no bot message here; Smart is the only study reminder.
        now = datetime.now(timezone.utc)
        profile = SimpleNamespace(user_id=7, xp_total=40, last_known_rank=None, notifications_enabled=True,
                                  timezone_offset_minutes=0, current_streak=3,
                                  last_activity_date=now.date() - timedelta(days=1), daily_minutes=10,
                                  motivation_goal_date=None, motivation_streak_date=None)
        user = SimpleNamespace(id=7, telegram_id=7007, language="uz", status="free")
        session = _CommitSession([_Rows([(profile, user)]), _Rows([(7, 0)])])
        bot = SimpleNamespace(send_message=AsyncMock(), send_photo=AsyncMock(), send_video=AsyncMock())

        await MotivationReminderService(session).send_due_reminders(bot)

        bot.send_message.assert_not_awaited()
        bot.send_photo.assert_not_awaited()
        self.assertEqual(profile.last_known_rank, 1)   # the rating baseline is still kept
        self.assertEqual(len(session.queries), 2)      # no D1, goal or unfinished-lesson reads
        session.commit.assert_awaited_once()


class MotivationReminderServiceRankChangeTests(unittest.TestCase):
    def test_rank_passed_is_not_a_chat_notification_template(self):
        self.assertNotIn("rating_passed", MOTIVATION_KEYS)


if __name__ == "__main__":
    unittest.main()
