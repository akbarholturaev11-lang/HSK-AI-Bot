"""ALR-22: the Android widget's daily panda unlock and its special states.

Pure rules first, then the real award, snapshot and report paths on SQLite
and, when a disposable loopback database is configured, PostgreSQL.
"""
import json
import re
import unittest
from datetime import date, timedelta
from pathlib import Path

from sqlalchemy import select

from app.api.miniapp_preferences import CoursePreferencesUpdate, apply_course_preferences
from app.db.models.course_miniapp_event import CourseMiniAppEvent
from app.services import course_moments
from app.services import course_widget_looks as looks
from app.services.course_miniapp_profile_service import CourseMiniAppProfileService
from tests.test_course_streak_freeze import PG_URL, FreezeFlowChecks, _profile

DAY = date(2026, 12, 16)
ART = Path("android/app/src/main/java/com/pomp/hskai/widget/WidgetArt.kt")


class WidgetLookRuleTests(unittest.TestCase):
    def test_each_streak_day_unlocks_one_look_up_to_the_total(self):
        profile = _profile()
        for n in range(looks.LOOKS_TOTAL):
            day = DAY + timedelta(days=n)
            gained = looks.unlock_on_award(profile, day=day, streak=n + 1, previous_longest=n,
                                           previous_activity_date=day - timedelta(days=1) if n else None,
                                           first_activity_today=True)
            self.assertEqual(gained, n + 1)
        last = DAY + timedelta(days=looks.LOOKS_TOTAL)
        self.assertIsNone(looks.unlock_on_award(profile, day=last, streak=looks.LOOKS_TOTAL + 1,
                                                previous_longest=looks.LOOKS_TOTAL,
                                                previous_activity_date=last - timedelta(days=1),
                                                first_activity_today=True))
        self.assertEqual(looks.unlocked(profile), looks.LOOKS_TOTAL)
        fields = looks.snapshot_fields(profile, last, display_streak=looks.LOOKS_TOTAL + 1)["widget_looks"]
        # Nothing new today, so no unlock screen.
        self.assertEqual(fields, {"unlocked": looks.LOOKS_TOTAL, "total": looks.LOOKS_TOTAL,
                                  "newest_day": (last - timedelta(days=1)).isoformat(), "moment_key": None})

    def test_a_second_lesson_the_same_day_unlocks_nothing(self):
        profile = _profile()
        self.assertEqual(looks.unlock_on_award(profile, day=DAY, streak=1, previous_longest=0,
                                               previous_activity_date=None, first_activity_today=True), 1)
        self.assertIsNone(looks.unlock_on_award(profile, day=DAY, streak=1, previous_longest=1,
                                                previous_activity_date=DAY, first_activity_today=False))
        self.assertEqual(looks.unlocked(profile), 1)

    def test_a_learner_with_earlier_streak_days_starts_from_the_longest_streak(self):
        profile = _profile(longest_streak=5, current_streak=2, last_activity_date=DAY - timedelta(days=1))
        self.assertEqual(looks.unlocked(profile), 5)
        self.assertEqual(looks.unlock_on_award(profile, day=DAY, streak=3, previous_longest=5,
                                               previous_activity_date=DAY - timedelta(days=1),
                                               first_activity_today=True), 6)
        self.assertEqual(looks.unlocked(_profile(longest_streak=400)), looks.LOOKS_TOTAL)

    def test_the_first_lesson_ever_ends_without_the_unlock_screen(self):
        profile = _profile()
        first = dict(day=DAY, streak=1, previous_longest=0, previous_activity_date=None, first_activity_today=True)
        self.assertEqual(looks.unlock_on_award(profile, **first), 1)
        fields = looks.snapshot_fields(profile, DAY, display_streak=1)["widget_looks"]
        # The look is unlocked and the widget may draw it; only its screen waits.
        self.assertEqual(fields, {"unlocked": 1, "total": looks.LOOKS_TOTAL, "newest_day": "2026-12-16",
                                  "moment_key": None})
        looks.unlock_on_award(profile, day=DAY, streak=1, previous_longest=1, previous_activity_date=DAY,
                              first_activity_today=False)
        self.assertEqual(looks.snapshot_fields(profile, DAY, display_streak=1)["widget_looks"]["moment_key"],
                         "widget-look:2026-12-16")
        # One lesson on the first day only: the next day's own look is offered at once.
        alone = _profile()
        looks.unlock_on_award(alone, **first)
        next_day = DAY + timedelta(days=1)
        self.assertEqual(looks.unlock_on_award(alone, day=next_day, streak=2, previous_longest=1,
                                               previous_activity_date=DAY, first_activity_today=True), 2)
        self.assertEqual(looks.snapshot_fields(alone, next_day, display_streak=2)["widget_looks"]["moment_key"],
                         "widget-look:2026-12-17")

    def test_the_unlock_screen_is_offered_once_on_the_day(self):
        profile = _profile()
        looks.unlock_on_award(profile, day=DAY, streak=1, previous_longest=0,
                              previous_activity_date=None, first_activity_today=True)
        looks.unlock_on_award(profile, day=DAY, streak=1, previous_longest=1,
                              previous_activity_date=DAY, first_activity_today=False)
        fields = looks.snapshot_fields(profile, DAY, display_streak=1)["widget_looks"]
        self.assertEqual(fields["moment_key"], "widget-look:2026-12-16")
        self.assertEqual(fields["newest_day"], "2026-12-16")
        facts = course_moments.acknowledge(profile, "widget-look:2026-12-16", "shown")
        self.assertEqual(facts, [{"event": "moment_shown", "key": "widget-look:2026-12-16",
                                  "payload": {"kind": "widget_look", "unlocked": 1}}])
        self.assertIsNone(looks.snapshot_fields(profile, DAY, display_streak=1)["widget_looks"]["moment_key"])
        # Shown is recorded once; close adds the completion only.
        self.assertEqual([f["event"] for f in course_moments.acknowledge(profile, "widget-look:2026-12-16",
                                                                         "close")], ["moment_completed"])
        # Another day's key, or an unknown action, changes nothing.
        self.assertEqual(course_moments.acknowledge(profile, "widget-look:2026-12-15", "shown"), [])
        self.assertEqual(course_moments.acknowledge(profile, "widget-look:2026-12-16", "goal"), [])
        # The next day has no screen until a new look is unlocked.
        self.assertIsNone(looks.snapshot_fields(profile, DAY + timedelta(days=1),
                                                display_streak=1)["widget_looks"]["moment_key"])

    def test_the_widget_look_does_not_replace_the_pending_moment(self):
        profile = _profile()
        course_moments.plan_after_award(profile, day=DAY, streak=1, previous_streak=0,
                                        previous_activity_date=None, first_activity_today=True)
        looks.unlock_on_award(profile, day=DAY, streak=1, previous_longest=0,
                              previous_activity_date=None, first_activity_today=True)
        self.assertEqual(course_moments.pending_moment(profile, DAY)["kind"], "ignite")
        course_moments.acknowledge(profile, "widget-look:2026-12-16", "shown")
        self.assertEqual(course_moments.pending_moment(profile, DAY)["kind"], "ignite")

    def test_specials_come_only_from_server_facts(self):
        first = _profile(current_streak=1, last_activity_date=DAY)
        looks.unlock_on_award(first, day=DAY, streak=1, previous_longest=0,
                              previous_activity_date=None, first_activity_today=True)
        self.assertEqual(looks.special(first, DAY, display_streak=1), {"kind": "new_user", "streak": 1})
        self.assertIsNone(looks.special(first, DAY + timedelta(days=1), display_streak=1))

        back = _profile(current_streak=1, last_activity_date=DAY)
        looks.unlock_on_award(back, day=DAY, streak=1, previous_longest=9,
                              previous_activity_date=DAY - timedelta(days=course_moments.COMEBACK_AFTER_DAYS),
                              first_activity_today=True)
        self.assertEqual(looks.special(back, DAY, display_streak=1)["kind"], "comeback")

        restart = _profile(current_streak=1, last_activity_date=DAY)
        looks.unlock_on_award(restart, day=DAY, streak=1, previous_longest=9,
                              previous_activity_date=DAY - timedelta(days=2), first_activity_today=True)
        self.assertIsNone(looks.special(restart, DAY, display_streak=1))

        broken = _profile(current_streak=6, last_activity_date=DAY - timedelta(days=2))
        self.assertEqual(looks.special(broken, DAY, display_streak=0), {"kind": "streak_broken", "streak": 6})
        # Kept by a freeze, yesterday's lesson, or a long break: not broken.
        self.assertIsNone(looks.special(broken, DAY, display_streak=6))
        self.assertIsNone(looks.special(_profile(current_streak=6, last_activity_date=DAY - timedelta(days=1)),
                                        DAY, display_streak=6))
        long_ago = DAY - timedelta(days=course_moments.COMEBACK_AFTER_DAYS)
        self.assertIsNone(looks.special(_profile(current_streak=6, last_activity_date=long_ago),
                                        DAY, display_streak=0))

    def test_the_preferences_call_accepts_the_look_key(self):
        update = CoursePreferencesUpdate.model_validate({"moment": {"key": "widget-look:2026-12-16",
                                                                    "action": "shown"}})
        self.assertEqual(update.moment.key, "widget-look:2026-12-16")
        with self.assertRaises(Exception):
            CoursePreferencesUpdate.model_validate({"moment": {"key": "widget-look:today", "action": "shown"}})

    def test_android_unlock_order_has_the_server_total(self):
        source = ART.read_text(encoding="utf-8")
        block = source.split("val UNLOCK_ORDER", 1)[1].split(")\n", 1)[0]
        self.assertEqual(len(re.findall(r"WidgetVisualState\.\w+ to \d", block)), looks.LOOKS_TOTAL)


class WidgetLookFlowChecks:
    # The freeze flow's database, users and helpers, without its tests.
    postgres = False
    asyncSetUp = FreezeFlowChecks.asyncSetUp
    asyncTearDown = FreezeFlowChecks.asyncTearDown
    award = FreezeFlowChecks.award
    snapshot = FreezeFlowChecks.snapshot
    run_days = FreezeFlowChecks.run_days

    async def test_streak_days_unlock_looks_and_the_screen_is_reported_once(self):
        start = date(2026, 12, 1)
        first = await self.award(start, "look-1")
        self.assertEqual(first["widget_looks"]["unlocked"], 1)
        self.assertIsNone(first["widget_looks"]["moment_key"])
        self.assertEqual(first["widget_special"], {"kind": "new_user", "streak": 1})
        again = await self.award(start, "look-1b")
        self.assertEqual(again["widget_looks"]["unlocked"], 1)
        self.assertEqual(again["widget_looks"]["moment_key"], "widget-look:2026-12-01")
        async with self.sessions() as session:
            await apply_course_preferences(CourseMiniAppProfileService(session), 1,
                                           CoursePreferencesUpdate.model_validate(
                                               {"moment": {"key": "widget-look:2026-12-01", "action": "shown"}}))
            await session.commit()
        self.assertIsNone((await self.snapshot(start))["widget_looks"]["moment_key"])
        second = await self.award(start + timedelta(days=1), "look-2")
        self.assertEqual(second["widget_looks"]["unlocked"], 2)
        self.assertEqual(second["widget_looks"]["moment_key"], "widget-look:2026-12-02")
        self.assertIsNone(second["widget_special"])
        async with self.sessions() as session:
            rows = (await session.execute(select(CourseMiniAppEvent).where(
                CourseMiniAppEvent.event_name == "moment_shown"))).scalars().all()
        self.assertIn({"kind": "widget_look", "unlocked": 1},
                      [json.loads(row.payload_json or "{}") for row in rows])

    async def test_a_lost_streak_shows_as_broken_until_the_next_lesson(self):
        start = date(2026, 12, 1)
        await self.run_days(start, 4)
        broken = await self.snapshot(start + timedelta(days=5))
        self.assertEqual(broken["streak"], 0)
        self.assertEqual(broken["widget_special"], {"kind": "streak_broken", "streak": 4})
        restarted = await self.award(start + timedelta(days=5), "restart")
        self.assertIsNone(restarted["widget_special"])
        self.assertEqual(restarted["widget_looks"]["unlocked"], 5)


class SQLiteWidgetLookFlowTests(WidgetLookFlowChecks, unittest.IsolatedAsyncioTestCase):
    postgres = False


@unittest.skipUnless(PG_URL, "Set disposable loopback SMART_REMINDER_TEST_DATABASE_URL")
class PostgreSQLWidgetLookFlowTests(WidgetLookFlowChecks, unittest.IsolatedAsyncioTestCase):
    postgres = True


if __name__ == "__main__":
    unittest.main()
