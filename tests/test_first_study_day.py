"""Starter 0 is the first study day (owner, 2026-12-23).

One server rule for Telegram, the iPhone PWA and Android: the first completion
takes the ordinary award path once, so the streak starts, and the day-1 screen
is offered exactly once whatever is sent again.
"""
import unittest
from datetime import date, datetime, timedelta
from unittest.mock import AsyncMock, patch

from sqlalchemy import select

from app.db.models.course_miniapp_event import CourseMiniAppEvent
from app.db.models.course_xp_event import CourseXpEvent
from app.config import settings
from app.db.models.user import User
from app.services import course_moments, study_time
from app.services.course_gamification_service import CourseGamificationService
from app.services.course_miniapp_profile_service import CourseMiniAppProfileService
from app.services.course_year_review import period_facts
from tests.test_course_streak_freeze import PG_URL, FreezeFlowChecks

DAY = date(2026, 12, 21)


class FirstStudyDayChecks:
    postgres = False
    asyncTearDown = FreezeFlowChecks.asyncTearDown
    award = FreezeFlowChecks.award
    snapshot = FreezeFlowChecks.snapshot
    profile = FreezeFlowChecks.profile

    async def asyncSetUp(self):
        await FreezeFlowChecks.asyncSetUp(self)
        async with self.sessions() as session:
            (await session.get(User, 1)).level = "beginner"
            await session.commit()

    async def finish(self, day=DAY, event_id="finish", source="course_v3", ok=True):
        async with self.sessions() as session:
            with patch.object(CourseGamificationService, "_local_day", return_value=day):
                result = await CourseMiniAppProfileService(session).complete_foundation(
                    await session.get(User, 1), foundation_id="starter0_hsk1", foundation_version=1,
                    event_id=event_id, source=source)
            self.assertIs(result["ok"], ok)
            await (session.commit() if ok else session.rollback())
            return result

    async def shown(self, key):
        async with self.sessions() as session:
            profile = await CourseMiniAppProfileService(session).get_or_create(1)
            course_moments.acknowledge(profile, key, "shown")
            await session.commit()

    async def rows(self):
        async with self.sessions() as session:
            return (await session.execute(select(CourseXpEvent).where(CourseXpEvent.user_id == 1)
                                          .order_by(CourseXpEvent.id))).scalars().all()

    async def test_finishing_starter_zero_starts_the_streak_and_offers_the_day_one_screen(self):
        result = await self.finish()
        self.assertFalse(result["duplicate"])
        self.assertTrue(result["foundation"]["completed"])
        award = result["gamification"]
        # A finished part's own XP and the day's first-lesson bonus: no new number.
        self.assertEqual((award["awarded_xp"], award["xp"], award["daily_xp"]), (25, 25, 25))
        self.assertEqual((award["streak"], award["streak_updated"], award["previous_streak"]), (1, True, 0))
        self.assertEqual(award["week_activity_dates"], [DAY.isoformat()])
        self.assertEqual((award["moment"]["kind"], award["moment"]["trigger"], award["moment"]["key"]),
                         ("ignite", "first", "ignite:2026-12-21"))
        # Nothing else ends the very first lesson: the widget look's screen waits.
        self.assertEqual(award["widget_looks"]["unlocked"], 1)
        self.assertIsNone(award["widget_looks"]["moment_key"])
        rows = await self.rows()
        self.assertEqual([(row.activity_type, row.activity_ref, row.xp) for row in rows],
                         [("foundation", "foundation:starter0_hsk1:v1", 25)])

    async def test_sending_it_again_from_any_client_credits_nothing_and_shows_once(self):
        first = await self.finish(source="android_course")
        key = first["gamification"]["moment"]["key"]
        # The answer was lost: the same or another device still gets the screen.
        for event_id, source in (("finish", "android_course"), ("other", "pwa_course_v3"), ("third", "course_v3")):
            again = await self.finish(event_id=event_id, source=source)
            self.assertTrue(again["duplicate"])
            self.assertEqual((again["gamification"]["awarded_xp"], again["gamification"]["xp"]), (0, 25))
            self.assertFalse(again["gamification"]["streak_updated"])
            self.assertEqual(again["gamification"]["moment"]["key"], key)
        await self.shown(key)
        self.assertIsNone((await self.finish(event_id="fourth"))["gamification"]["moment"])
        self.assertIsNone((await self.finish(day=DAY + timedelta(days=1), event_id="fifth"))["gamification"]["moment"])
        self.assertEqual(len(await self.rows()), 1)
        async with self.sessions() as session:
            events = (await session.execute(select(CourseMiniAppEvent).where(
                CourseMiniAppEvent.event_name == "foundation_completed"))).scalars().all()
        self.assertEqual(len(events), 1)

    async def test_the_day_one_screen_after_starter_zero_offers_tomorrows_time(self):
        """ALR-31 on the same screen: the lesson that lit the streak is Starter 0 itself."""
        evening = datetime(2026, 12, 21, 19, 47)
        with (patch.object(settings, "SMART_REMINDER_ENABLED", True),
              patch.object(study_time, "local_now", return_value=evening)):
            first = await self.finish()
            again = await self.finish(event_id="other", source="pwa_course_v3")
        for result in (first, again):
            self.assertEqual(result["gamification"]["moment"]["study_time"], {"time": "19:40"})
        with patch.object(settings, "SMART_REMINDER_ENABLED", False):
            quiet = await self.finish(event_id="third")
        self.assertNotIn("study_time", quiet["gamification"]["moment"])

    async def test_the_next_lesson_neither_repeats_the_screen_nor_counts_the_day_twice(self):
        key = (await self.finish())["gamification"]["moment"]["key"]
        await self.shown(key)
        second = await self.award(DAY, "v3-part:hsk1:1:complete")
        self.assertEqual((second["awarded_xp"], second["streak"], second["streak_updated"]), (20, 1, False))
        self.assertIsNone(second["moment"])
        self.assertEqual(second["week_activity_dates"], [DAY.isoformat()])
        # The day's next lesson is where the first widget look is announced.
        self.assertEqual(second["widget_looks"]["moment_key"], "widget-look:2026-12-21:4")
        tomorrow = await self.award(DAY + timedelta(days=1), "v3-part:hsk1:2:complete")
        self.assertEqual((tomorrow["streak"], tomorrow["moment"]), (2, None))

    async def test_the_optional_starter_continues_an_existing_streak(self):
        await self.award(DAY - timedelta(days=1), "v3-part:hsk1:1:complete")
        award = (await self.finish())["gamification"]
        self.assertEqual((award["streak"], award["streak_updated"], award["moment"]), (2, True, None))
        # Later the same day it is one more activity, not another day.
        self.assertEqual((await self.award(DAY, "v3-part:hsk1:2:complete"))["streak"], 2)

    async def test_an_unsaved_completion_starts_no_streak(self):
        with patch("app.services.course_miniapp_analytics_service.CourseMiniAppAnalyticsService.record_server_event",
                   new=AsyncMock(return_value={"ok": False})):
            failed = await self.finish(ok=False)
        self.assertEqual(failed["error"], "foundation_save_failed")
        self.assertNotIn("gamification", failed)
        self.assertEqual(await self.rows(), [])
        self.assertEqual((await self.snapshot(DAY))["streak"], 0)

    async def test_reviews_count_the_day_but_not_a_course_lesson(self):
        await self.finish()
        async with self.sessions() as session:
            facts = await period_facts(session, 1, DAY, DAY)
        self.assertEqual((facts["days"], facts["lessons"], facts["xp"]), (1, 0, 25))


class SQLiteFirstStudyDayTests(FirstStudyDayChecks, unittest.IsolatedAsyncioTestCase):
    pass


@unittest.skipUnless(PG_URL, "Disposable PostgreSQL URL is not configured")
class PostgreSQLFirstStudyDayTests(FirstStudyDayChecks, unittest.IsolatedAsyncioTestCase):
    postgres = True


if __name__ == "__main__":
    unittest.main()
