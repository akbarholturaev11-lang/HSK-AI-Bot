"""ALR-21: the daily goal beat.

The award reports ``daily_goal_reached`` ({goal, xp}) only on the award that
first takes today's XP to the learner's daily goal. Pure rule first, then the
real award on SQLite and, when a disposable loopback database is configured,
PostgreSQL.
"""
import unittest
from datetime import date, timedelta
from types import SimpleNamespace

from app.services.course_gamification_service import CourseGamificationService
from tests.test_course_streak_freeze import PG_URL, FreezeFlowChecks

DAY = date(2026, 12, 16)


def _profile(goal=None, minutes=None):
    return SimpleNamespace(daily_goal_xp=goal, daily_minutes=minutes)


class DailyGoalRuleTests(unittest.TestCase):
    crossed = staticmethod(CourseGamificationService.daily_goal_crossed)

    def test_the_award_that_crosses_the_goal_reports_the_server_numbers(self):
        self.assertEqual(self.crossed(_profile(50), daily_xp=60, earned=20), {"goal": 50, "xp": 60})
        self.assertEqual(self.crossed(_profile(50), daily_xp=50, earned=20), {"goal": 50, "xp": 50})

    def test_below_the_goal_or_already_past_it_reports_nothing(self):
        self.assertIsNone(self.crossed(_profile(50), daily_xp=40, earned=20))
        self.assertIsNone(self.crossed(_profile(50), daily_xp=80, earned=20))
        self.assertIsNone(self.crossed(_profile(50), daily_xp=50, earned=0))

    def test_the_automatic_goal_comes_from_the_daily_minutes(self):
        goal = CourseGamificationService.daily_goal_crossed(_profile(None, 10), daily_xp=500, earned=500)
        self.assertIsNotNone(goal)
        self.assertGreater(goal["goal"], 0)
        self.assertEqual(goal["xp"], 500)


class DailyGoalFlowChecks:
    """The freeze tests' database harness, without their test methods."""
    postgres = False
    asyncSetUp = FreezeFlowChecks.asyncSetUp
    asyncTearDown = FreezeFlowChecks.asyncTearDown
    award = FreezeFlowChecks.award
    set_profile = FreezeFlowChecks.set_profile

    async def test_raising_the_goal_after_a_crossing_cannot_replay_the_beat(self):
        await self.set_profile(daily_goal_xp=30)
        await self.award(DAY, "first")
        self.assertEqual((await self.award(DAY, "cross"))["daily_goal_reached"], {"goal": 30, "xp": 45})
        await self.set_profile(daily_goal_xp=60)
        raised = await self.award(DAY, "raised")
        self.assertEqual(raised["daily_xp"], 65)
        self.assertIsNone(raised["daily_goal_reached"])
        tomorrow = DAY + timedelta(days=1)
        await self.award(tomorrow, "next-first")
        await self.award(tomorrow, "next-second")
        self.assertEqual((await self.award(tomorrow, "next-cross"))["daily_goal_reached"], {"goal": 60, "xp": 65})

    async def test_streak_bonus_is_included_for_both_ways_to_cross(self):
        for i, goal in enumerate((20, 50)):
            day = DAY + timedelta(days=i * 10)
            await self.set_profile(current_streak=6, last_activity_date=day - timedelta(days=1),
                                   streak_target_days=7, daily_goal_xp=goal)
            result = await self.award(day, f"bonus-{i}")
            self.assertEqual(result["daily_goal_reached"], {"goal": goal, "xp": 60})
            self.assertEqual(result["daily_xp"], 60)

    async def test_the_beat_comes_once_on_the_crossing_lesson_and_again_the_next_day(self):
        await self.set_profile(daily_goal_xp=30)
        first = await self.award(DAY, "goal-1")
        self.assertLess(first["daily_xp"], 30)
        self.assertIsNone(first["daily_goal_reached"])
        second = await self.award(DAY, "goal-2")
        self.assertGreaterEqual(second["daily_xp"], 30)
        self.assertEqual(second["daily_goal_reached"], {"goal": 30, "xp": second["daily_xp"]})
        third = await self.award(DAY, "goal-3")
        self.assertIsNone(third["daily_goal_reached"])
        duplicate = await self.award(DAY, "goal-2")
        self.assertFalse(duplicate.get("daily_goal_reached"))
        next_day = DAY + timedelta(days=1)
        self.assertIsNone((await self.award(next_day, "goal-4"))["daily_goal_reached"])
        reached = await self.award(next_day, "goal-5")
        self.assertEqual(reached["daily_goal_reached"], {"goal": 30, "xp": reached["daily_xp"]})


class SQLiteDailyGoalFlowTests(DailyGoalFlowChecks, unittest.IsolatedAsyncioTestCase):
    postgres = False


@unittest.skipUnless(PG_URL, "Set disposable loopback SMART_REMINDER_TEST_DATABASE_URL")
class PostgreSQLDailyGoalFlowTests(DailyGoalFlowChecks, unittest.IsolatedAsyncioTestCase):
    postgres = True


if __name__ == "__main__":
    unittest.main()
