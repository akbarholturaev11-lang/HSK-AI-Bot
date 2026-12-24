"""Streak countdown: who may see the running clock tonight (OpenSpec `streak-countdown`)."""
from datetime import datetime, time, timedelta, timezone
from types import SimpleNamespace
import unittest

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import Settings
from app.db.models.smart_reminder import SmartReminderPreference
from app.services import streak_countdown as countdown

NOW = datetime(2026, 12, 23, 18, 0, tzinfo=timezone.utc)


def settings(enabled=True, users="5, 7"):
    return SimpleNamespace(ANDROID_STREAK_COUNTDOWN_ENABLED=enabled, ANDROID_STREAK_COUNTDOWN_ALLOWED_USERS=users)


class StreakCountdownRuleTests(unittest.TestCase):
    def test_it_is_off_until_the_owner_opens_it(self):
        fields = Settings.model_fields
        self.assertIs(fields["ANDROID_STREAK_COUNTDOWN_ENABLED"].default, False)
        self.assertEqual(fields["ANDROID_STREAK_COUNTDOWN_ALLOWED_USERS"].default, "")
        self.assertFalse(countdown.is_open(SimpleNamespace(), 5))

    def test_the_flag_and_the_allowlist_are_both_needed(self):
        self.assertTrue(countdown.is_open(settings(), 5))
        self.assertTrue(countdown.is_open(settings(users="*"), 9))
        for closed in (settings(enabled=False), settings(enabled=False, users="*"), settings(users=""),
                       settings(users="55"), settings(users="x,,")):
            self.assertFalse(countdown.is_open(closed, 5))

    def test_quiet_hours_close_the_evening_only_when_they_touch_the_last_hour(self):
        for start, end, quiet in ((None, None, False), (time(22), time(7), True), (time(23), time(7), True),
                                  (time(23, 30), time(7), True), (time(21), time(23), False),
                                  (time(21), time(23, 1), True), (time(0), time(7), False),
                                  (time(13), time(15), False), (time(0, 30), time(0, 15), True)):
            with self.subTest(start=start, end=end):
                self.assertIs(countdown.quiet_tonight(start, end), quiet)


class StreakCountdownPreferenceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with self.engine.begin() as connection:
            await connection.run_sync(SmartReminderPreference.__table__.create)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def tonight(self, options=None, **preference):
        async with self.sessions() as session:
            if preference:
                session.add(SmartReminderPreference(user_id=5, **preference))
                await session.flush()
            return await countdown.open_tonight(session, options or settings(), 5, now=NOW)

    async def test_nothing_is_read_while_it_is_closed(self):
        self.assertFalse(await countdown.open_tonight(None, settings(enabled=False), 5, now=NOW))

    async def test_a_learner_without_preferences_may_see_it(self):
        self.assertTrue(await self.tonight())

    async def test_reminders_switched_off_do_not_close_the_widget(self):
        self.assertTrue(await self.tonight(master_enabled=False))

    async def test_a_rest_closes_it_until_it_is_over(self):
        self.assertFalse(await self.tonight(pause_until=NOW + timedelta(days=2)))
        self.assertTrue(await self.tonight(pause_until=NOW - timedelta(hours=1)))

    async def test_quiet_hours_at_night_close_it(self):
        self.assertFalse(await self.tonight(quiet_start=time(22), quiet_end=time(7)))

    async def test_a_phone_is_told_the_rest_as_it_is_kept(self):
        async with self.sessions() as session:
            self.assertEqual((await countdown.read_rest(session, 5)).wire(),
                             {"pause_until_ms": None, "quiet_start": None, "quiet_end": None})
            session.add(SmartReminderPreference(user_id=5, pause_until=NOW, quiet_start=time(22, 30), quiet_end=time(7)))
            await session.flush()
            self.assertEqual((await countdown.read_rest(session, 5)).wire(),
                             {"pause_until_ms": 1798048800000, "quiet_start": "22:30", "quiet_end": "07:00"})


if __name__ == "__main__":
    unittest.main()
