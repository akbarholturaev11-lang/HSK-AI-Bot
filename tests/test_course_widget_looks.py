"""ALR-22: the Android widget's Panda collection and its special states.

Pure rules first, then the real award, snapshot and report paths on SQLite
and, when a disposable loopback database is configured, PostgreSQL.
"""
import json
import re
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from pydantic import ValidationError
from sqlalchemy import select

from app.api.miniapp_preferences import CoursePreferencesUpdate, apply_course_preferences
from app.db.models.course_miniapp_event import CourseMiniAppEvent
from app.services import course_moments
from app.services import course_widget_looks as looks
from app.services import study_time
from app.services.course_miniapp_profile_service import CourseMiniAppProfileService
from tests.test_course_streak_freeze import PG_URL, FreezeFlowChecks, _profile

DAY = date(2026, 12, 16)
SCENES = Path("android/app/src/main/java/com/pomp/hskai/widget/WidgetScenes.kt")


def _open(profile, day=DAY, *, streak=1, before=None, last=1, first=True, hour=13, frozen=False, choose=None):
    """One award on ``day``; ``last`` is how many days ago the learner studied before it."""
    return looks.unlock_on_award(
        profile, day=day, streak=streak, previous_longest=streak - 1 if before is None else before,
        previous_activity_date=None if last is None else day - timedelta(days=last),
        first_activity_today=first, hour=hour, after_freeze=frozen,
        **({"choose": choose} if choose else {}))


def _fields(profile, day=DAY):
    return looks.snapshot_fields(profile, day, display_streak=1)["widget_looks"]


class WidgetLookRuleTests(unittest.TestCase):
    def test_seventeen_streak_days_open_the_daily_scenes_in_order(self):
        profile = _profile()
        for n in range(17):
            day = DAY + timedelta(days=n)
            self.assertEqual(_open(profile, day, streak=n + 1, last=1 if n else None), n + 4)
            self.assertEqual((_fields(profile, day)["newest"], _fields(profile, day)["newest_day"]),
                             (n + 4, day.isoformat()))
        last = DAY + timedelta(days=17)
        self.assertIsNone(_open(profile, last, streak=18))
        # Nothing new today, so no unlock screen; every scene kept its own day.
        self.assertEqual(_fields(profile, last), {
            "unlocked": 17, "total": 20, "newest": 20, "newest_day": (last - timedelta(days=1)).isoformat(),
            "open": {str(n + 4): (DAY + timedelta(days=n)).isoformat() for n in range(17)}, "moment_key": None})

    def test_a_second_lesson_the_same_day_opens_nothing(self):
        profile = _profile()
        self.assertEqual(_open(profile, last=None), 4)
        self.assertIsNone(_open(profile, last=0, first=False, before=1))
        self.assertEqual(list(looks.opened(profile)), [4])

    def test_nobody_loses_the_looks_of_before(self):
        for kept, scenes in ((0, 0), (1, 1), (5, 5), (16, 16), (17, 17), (19, 17)):
            with self.subTest(kept=kept):
                profile = _profile(longest_streak=kept)
                course_moments._store(profile, {"widget": {"n": kept, "day": DAY.isoformat(),
                                                           "shown": "widget-look:" + DAY.isoformat()}})
                fields = _fields(profile)
                self.assertEqual(fields["open"], {str(n + 4): None for n in range(scenes)})
                # Their days were not kept then, and nothing is announced again.
                self.assertEqual((fields["unlocked"], fields["newest"], fields["newest_day"], fields["moment_key"]),
                                 (scenes, None, None, None))
                gained = _open(profile, DAY + timedelta(days=1), streak=kept + 5, hour=13)
                self.assertEqual(gained, None if scenes == 17 else scenes + 4)
        # Streak days from before the looks existed count too.
        self.assertEqual(len(looks.opened(_profile(longest_streak=5))), 5)
        self.assertEqual(len(looks.opened(_profile(longest_streak=400))), 17)
        early = _profile(longest_streak=5, current_streak=2, last_activity_date=DAY - timedelta(days=1))
        self.assertEqual(_open(early, streak=3, before=5), 9)

    def test_the_hours_of_the_special_lessons(self):
        for hour, scene in ((0, 7), (5, 7), (6, 1), (11, 1), (12, 7), (17, 7), (18, 2), (23, 2), (None, 7)):
            with self.subTest(hour=hour):
                self.assertEqual(_open(_profile(longest_streak=3), streak=4, hour=hour), scene)
        self.assertEqual(_open(_profile(longest_streak=3), streak=4, frozen=True), 3)

    def test_a_special_scene_needs_four_days_and_no_milestone(self):
        for streak, scene in ((1, 4), (2, 5), (3, 6), (4, 1), (6, 1), (7, 10), (8, 1), (13, 1), (14, 17),
                              (15, 1), (30, None), (31, 1), (50, None), (100, None), (365, None), (400, None), (401, 1)):
            with self.subTest(streak=streak):
                self.assertEqual(_open(_profile(longest_streak=streak - 1), streak=streak, hour=8, frozen=True,
                                       choose=min), scene)

    def test_a_special_scene_goes_first_and_the_days_own_one_waits_a_day(self):
        profile = _profile(longest_streak=4)
        self.assertEqual(_open(profile, streak=5, hour=7), 1)
        self.assertEqual(list(looks.opened(profile)), [1, 4, 5, 6, 7])
        # Once is enough: the next morning brings the scene that waited.
        self.assertEqual(_open(profile, DAY + timedelta(days=1), streak=6, hour=7), 8)
        self.assertEqual(_fields(profile, DAY + timedelta(days=1))["open"]["1"], DAY.isoformat())

    def test_one_of_several_at_random_and_the_other_another_time(self):
        offered = []

        def choose(scenes):
            offered.append(list(scenes))
            return scenes[-1]

        profile = _profile(longest_streak=4)
        self.assertEqual(_open(profile, streak=5, hour=9, frozen=True, choose=choose), 3)
        self.assertEqual(_open(profile, DAY + timedelta(days=1), streak=6, hour=9, choose=choose), 1)
        self.assertEqual(offered, [[1, 3], [1]])

    def test_a_later_lesson_of_the_day_can_be_the_special_one(self):
        """«Study in the evening» is true for a learner whose day began before it."""
        profile = _profile(longest_streak=4)
        self.assertEqual(_open(profile, streak=5, hour=14), 8)
        self.assertEqual(_open(profile, streak=5, before=5, last=0, first=False, hour=20), 2)
        self.assertEqual(list(looks.opened(profile)), [2, 4, 5, 6, 7, 8])
        self.assertEqual(_fields(profile)["moment_key"], "widget-look:2026-12-16:2")
        self.assertIsNone(_open(profile, streak=5, before=5, last=0, first=False, hour=21))
        self.assertEqual(_open(profile, DAY + timedelta(days=1), streak=6, hour=20), 9)

    def test_all_twenty_open_in_the_end(self):
        profile, day = _profile(), DAY
        for streak in range(1, 40):
            _open(profile, day, streak=streak, last=1 if streak > 1 else None,
                  hour=(8, 13, 20)[streak % 3], frozen=streak == 12)
            day += timedelta(days=1)
        self.assertEqual(list(looks.opened(profile)), list(range(1, 21)))
        self.assertEqual(_fields(profile)["unlocked"], looks.LOOKS_TOTAL)

    def test_the_first_lesson_ever_ends_without_the_unlock_screen(self):
        profile = _profile()
        self.assertEqual(_open(profile, last=None), 4)
        # The scene is open and the widget may draw it; only its screen waits.
        self.assertEqual(_fields(profile), {"unlocked": 1, "total": 20, "open": {"4": "2026-12-16"}, "newest": 4,
                                            "newest_day": "2026-12-16", "moment_key": None})
        _open(profile, last=0, first=False, before=1)
        self.assertEqual(_fields(profile)["moment_key"], "widget-look:2026-12-16:4")
        # One lesson on the first day only: the next day's own scene is offered at once.
        alone, next_day = _profile(), DAY + timedelta(days=1)
        _open(alone, last=None)
        self.assertEqual(_open(alone, next_day, streak=2), 5)
        self.assertEqual(_fields(alone, next_day)["moment_key"], "widget-look:2026-12-17:5")

    def test_the_unlock_screen_is_offered_once_on_the_day(self):
        profile = _profile()
        key = "widget-look:2026-12-16:5"
        _open(profile, streak=2)
        self.assertEqual(_fields(profile)["moment_key"], key)
        self.assertEqual(course_moments.acknowledge(profile, key, "shown"),
                         [{"event": "moment_shown", "key": key, "payload": {"kind": "widget_look", "scene": 5}}])
        self.assertIsNone(_fields(profile)["moment_key"])
        # Shown is recorded once; close adds the completion only.
        self.assertEqual([f["event"] for f in course_moments.acknowledge(profile, key, "close")], ["moment_completed"])
        # Another day's or scene's key, or an unknown action, changes nothing.
        for other, action in ((key[:-3] + "5:5", "shown"), (key[:-1] + "6", "shown"), (key[:-2], "shown"), (key, "goal")):
            self.assertEqual(course_moments.acknowledge(profile, other, action), [], (other, action))
        # The next day has no screen until a new scene is open.
        self.assertIsNone(_fields(profile, DAY + timedelta(days=1))["moment_key"])

    def test_a_damaged_state_opens_what_the_streak_earned(self):
        for widget in ([], "x", {"n": "7", "got": [], "new": 9}, {"n": None, "got": "x"}, {"new": "x", "got": {"x": 1}}):
            with self.subTest(widget=widget):
                profile = _profile(longest_streak=2)
                course_moments._store(profile, {"widget": widget})
                self.assertEqual(list(_fields(profile)["open"]), ["4", "5"])
                self.assertEqual(_open(profile, streak=3), 6)

    def test_the_widget_look_does_not_replace_the_pending_moment(self):
        profile = _profile()
        course_moments.plan_after_award(profile, day=DAY, streak=1, previous_streak=0,
                                        previous_activity_date=None, first_activity_today=True)
        _open(profile, last=None)
        self.assertEqual(course_moments.pending_moment(profile, DAY)["kind"], "ignite")
        course_moments.acknowledge(profile, "widget-look:2026-12-16:4", "shown")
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
        update = CoursePreferencesUpdate.model_validate({"moment": {"key": "widget-look:2026-12-16:12",
                                                                    "action": "shown"}})
        self.assertEqual(update.moment.key, "widget-look:2026-12-16:12")
        for key in ("widget-look:today", "widget-look:2026-12-16", "widget-look:2026-12-16:120"):
            with self.subTest(key=key), self.assertRaises(ValidationError):
                CoursePreferencesUpdate.model_validate({"moment": {"key": key, "action": "shown"}})

    def test_android_draws_the_servers_twenty_scenes(self):
        numbers = [int(n) for n in re.findall(r"^\s+(\d+) to R\.drawable\.widget_scene_\1,",
                                              SCENES.read_text(encoding="utf-8"), re.M)]
        self.assertEqual(numbers, list(range(1, looks.LOOKS_TOTAL + 1)))
        for n in numbers:
            self.assertTrue(Path(f"android/app/src/main/res/drawable/widget_scene_{n}.xml").is_file(), n)


class WidgetLookFlowChecks:
    # The freeze flow's database, users and helpers, without its tests.
    postgres = False
    award = FreezeFlowChecks.award
    snapshot = FreezeFlowChecks.snapshot
    run_days = FreezeFlowChecks.run_days
    set_profile = FreezeFlowChecks.set_profile

    async def asyncSetUp(self):
        await FreezeFlowChecks.asyncSetUp(self)
        self.at(13)

    def at(self, hour):
        """The learner's local clock; the special scenes read its hour."""
        if getattr(self, "clock", None):
            self.clock.stop()
        self.clock = patch.object(study_time, "local_now", return_value=datetime(2026, 12, 1, hour, 30))
        self.clock.start()

    async def asyncTearDown(self):
        self.clock.stop()
        await FreezeFlowChecks.asyncTearDown(self)

    async def test_streak_days_unlock_looks_and_the_screen_is_reported_once(self):
        start = date(2026, 12, 1)
        first = await self.award(start, "look-1")
        self.assertEqual(first["widget_looks"]["unlocked"], 1)
        self.assertIsNone(first["widget_looks"]["moment_key"])
        self.assertEqual(first["widget_special"], {"kind": "new_user", "streak": 1})
        again = await self.award(start, "look-1b")
        self.assertEqual(again["widget_looks"]["unlocked"], 1)
        self.assertEqual(again["widget_looks"]["moment_key"], "widget-look:2026-12-01:4")
        async with self.sessions() as session:
            await apply_course_preferences(CourseMiniAppProfileService(session), 1,
                                           CoursePreferencesUpdate.model_validate(
                                               {"moment": {"key": "widget-look:2026-12-01:4", "action": "shown"}}))
            await session.commit()
        self.assertIsNone((await self.snapshot(start))["widget_looks"]["moment_key"])
        second = await self.award(start + timedelta(days=1), "look-2")
        self.assertEqual(second["widget_looks"]["unlocked"], 2)
        self.assertEqual(second["widget_looks"]["moment_key"], "widget-look:2026-12-02:5")
        self.assertIsNone(second["widget_special"])
        async with self.sessions() as session:
            rows = (await session.execute(select(CourseMiniAppEvent).where(
                CourseMiniAppEvent.event_name == "moment_shown"))).scalars().all()
        self.assertIn({"kind": "widget_look", "scene": 4},
                      [json.loads(row.payload_json or "{}") for row in rows])

    async def test_an_evening_lesson_and_a_return_after_a_freeze_open_their_scenes(self):
        start = date(2026, 12, 1)
        await self.run_days(start, 3)
        self.at(19)
        evening = await self.award(start + timedelta(days=3), "evening")
        self.assertEqual(evening["widget_looks"]["newest"], 2)
        # A repeated answer of the same lesson opens nothing more.
        self.assertEqual((await self.award(start + timedelta(days=3), "evening"))["widget_looks"]["unlocked"], 4)
        self.at(13)
        await self.set_profile(streak_freezes=1)
        back = await self.award(start + timedelta(days=5), "back")
        self.assertEqual((back["freeze_used"], back["streak"], back["widget_looks"]["newest"]), (1, 5, 3))
        self.assertEqual(back["widget_looks"]["open"], {
            "2": "2026-12-04", "3": "2026-12-06", "4": "2026-12-01", "5": "2026-12-02", "6": "2026-12-03"})
        # The scene those two days would have opened comes now.
        self.assertEqual((await self.award(start + timedelta(days=6), "next"))["widget_looks"]["newest"], 7)

    async def test_a_lost_streak_shows_as_broken_until_the_next_lesson(self):
        start = date(2026, 12, 1)
        await self.run_days(start, 4)
        await self.set_profile(streak_freezes=0)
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
