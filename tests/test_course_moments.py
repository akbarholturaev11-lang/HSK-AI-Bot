"""ALR-15/16/17/18: once-only ignition, the streak goal asked at the right time, goal reached and record."""
import json
import os
import unittest
from uuid import uuid4
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import patch

from sqlalchemy import select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.api.miniapp_preferences import CoursePreferencesUpdate, apply_course_preferences
from app.db.base import Base
from app.db.models.course_miniapp_event import CourseMiniAppEvent
from app.db.models.course_miniapp_profile import CourseMiniAppProfile
from app.db.models.course_xp_event import CourseXpEvent
from app.db.models.user import User
from app.services import course_moments
from app.services.course_gamification_service import CourseGamificationService
from app.services.course_miniapp_profile_service import CourseMiniAppProfileService
from tests.test_android_course_api import _isolate_analytics_sessions, _settings, _user

DAY = date(2026, 12, 15)
PG_URL = os.environ.get("SMART_REMINDER_TEST_DATABASE_URL", "")


def profile(**kwargs):
    base = {"moment_state": None, "streak_target_days": None}
    base.update(kwargs)
    return SimpleNamespace(**base)


def plan(item, *, previous=None, streak=1, previous_streak=0, first=True, day=DAY):
    return course_moments.plan_after_award(
        item, day=day, streak=streak, previous_streak=previous_streak,
        previous_activity_date=previous, first_activity_today=first)


class DecisionTests(unittest.TestCase):
    def test_first_streak_asks_the_goal_only_when_onboarding_did_not(self):
        self.assertEqual(plan(profile())["trigger"], "first")
        self.assertTrue(plan(profile())["ask_goal"])
        self.assertFalse(plan(profile(streak_target_days=7))["ask_goal"])

    def test_a_break_is_restart_until_the_smart_long_break_threshold(self):
        restart = plan(profile(streak_target_days=30), previous=DAY - timedelta(days=7), previous_streak=12)
        comeback = plan(profile(streak_target_days=30), previous=DAY - timedelta(days=8), previous_streak=12)
        self.assertEqual((restart["trigger"], comeback["trigger"]), ("restart", "comeback"))
        # A new streak after a break is a new commitment: the goal is asked again.
        self.assertTrue(restart["ask_goal"] and comeback["ask_goal"])
        self.assertEqual(comeback["previous_streak"], 12)
        self.assertEqual(course_moments.COMEBACK_AFTER_DAYS, 8)

    def test_continuing_streak_or_a_later_award_today_plans_nothing(self):
        self.assertIsNone(plan(profile(), streak=2, previous=DAY - timedelta(days=1)))
        self.assertIsNone(plan(profile(), first=False))

    def test_pending_is_for_its_own_local_day_only(self):
        item = profile(streak_target_days=14)
        plan(item)
        moment = course_moments.pending_moment(item, DAY)
        self.assertEqual(moment["key"], "ignite:2026-12-15")
        self.assertEqual((moment["goal"]["current"], moment["goal"]["choices"]), (14, [7, 14, 30, 50]))
        self.assertIsNone(course_moments.pending_moment(item, DAY + timedelta(days=1)))

    def test_shown_is_once_only_and_completion_records_the_goal(self):
        item = profile()
        plan(item)
        key = "ignite:2026-12-15"
        shown = course_moments.acknowledge(item, key, "shown")
        self.assertEqual([f["event"] for f in shown], ["moment_shown"])
        self.assertIsNone(course_moments.pending_moment(item, DAY))
        self.assertEqual(course_moments.acknowledge(item, key, "shown"), [])
        # Another award the same day cannot bring it back.
        self.assertIsNone(plan(item))
        item.streak_target_days = 30
        done = course_moments.acknowledge(item, key, "goal")
        self.assertEqual(done, [{"event": "moment_completed", "key": key,
                                 "payload": {"kind": "ignite", "action": "goal", "goal": 30}}])

    def test_a_lost_shown_report_is_covered_by_the_completion(self):
        item = profile()
        plan(item)
        facts = course_moments.acknowledge(item, "ignite:2026-12-15", "close")
        self.assertEqual([f["event"] for f in facts], ["moment_shown", "moment_completed"])
        self.assertIsNone(course_moments.pending_moment(item, DAY))

    def test_foreign_stale_or_malformed_reports_change_nothing(self):
        item = profile()
        plan(item)
        before = item.moment_state
        for key, action in (("ignite:2026-12-14", "shown"), ("ignite:2026-12-15", "jump"),
                            ("goal:2026-12-15", "shown"), (None, "shown")):
            with self.subTest(key=key, action=action):
                self.assertEqual(course_moments.acknowledge(item, key, action), [])
                self.assertEqual(item.moment_state, before)

    def test_corrupt_state_is_read_as_empty(self):
        item = profile(moment_state="{not json")
        self.assertIsNone(course_moments.pending_moment(item, DAY))
        self.assertEqual(plan(item)["trigger"], "first")
        self.assertIn("pending", json.loads(item.moment_state))

    def test_goal_bonus_is_due_only_on_the_day_the_streak_reaches_the_goal(self):
        item = profile(streak_target_days=7)
        self.assertEqual(course_moments.goal_bonus(item, day=DAY, streak=7, first_activity_today=True),
                         ("streak-goal:2026-12-09:7", 35))
        for streak, first in ((6, True), (8, True), (7, False)):
            with self.subTest(streak=streak, first=first):
                self.assertIsNone(course_moments.goal_bonus(item, day=DAY, streak=streak, first_activity_today=first))
        self.assertIsNone(course_moments.goal_bonus(profile(), day=DAY, streak=7, first_activity_today=True))
        self.assertEqual(course_moments.GOAL_XP, {7: 35, 14: 140, 30: 210, 50: 350})
        plan(item)
        self.assertEqual(course_moments.pending_moment(item, DAY)["goal"]["xp"],
                         {"7": 35, "14": 140, "30": 210, "50": 350})

    def test_goal_reached_is_planned_only_when_its_xp_is_credited(self):
        item = profile(streak_target_days=7)
        # Day 7 of a first run: no goal XP credited here, so no goal moment and the record waits for 7+ beyond.
        self.assertEqual(course_moments.plan_milestone(
            item, day=DAY, streak=7, previous_longest=7, first_activity_today=True, goal_days=None, goal_xp=0), None)
        reached = course_moments.plan_milestone(
            item, day=DAY, streak=7, previous_longest=6, first_activity_today=True, goal_days=7, goal_xp=35)
        self.assertEqual((reached["kind"], reached["key"], reached["xp"], reached["next_choices"]),
                         ("goal_reached", "goal-reached:2026-12-09:7", 35, [14, 30, 50]))
        moment = course_moments.pending_moment(item, DAY)
        self.assertEqual(moment["goal"]["choices"], [14, 30, 50])
        self.assertEqual(moment["goal"]["xp"], {"14": 140, "30": 210, "50": 350})
        self.assertIsNone(course_moments.pending_moment(item, DAY + timedelta(days=1)))
        top = course_moments.plan_milestone(
            profile(streak_target_days=50), day=DAY, streak=50, previous_longest=60,
            first_activity_today=True, goal_days=50, goal_xp=350)
        self.assertEqual(top["next_choices"], [])

    def test_record_is_once_per_streak_run_from_seven_days(self):
        item = profile()
        self.assertIsNone(course_moments.plan_milestone(
            item, day=DAY, streak=6, previous_longest=5, first_activity_today=True))
        self.assertIsNone(course_moments.plan_milestone(
            item, day=DAY, streak=8, previous_longest=8, first_activity_today=True))
        self.assertIsNone(course_moments.plan_milestone(
            item, day=DAY, streak=9, previous_longest=3, first_activity_today=False))
        record = course_moments.plan_milestone(
            item, day=DAY, streak=9, previous_longest=8, first_activity_today=True)
        self.assertEqual((record["kind"], record["key"], record["previous_longest"]),
                         ("record", "record:2026-12-15:9", 8))
        # The same run does not beat its own record again the next day.
        self.assertIsNone(course_moments.plan_milestone(
            item, day=DAY + timedelta(days=1), streak=10, previous_longest=9, first_activity_today=True))
        # A later run that beats it is a new record.
        later = course_moments.plan_milestone(
            item, day=DAY + timedelta(days=40), streak=11, previous_longest=10, first_activity_today=True)
        self.assertEqual(later["key"], "record:2027-01-24:11")

    def test_goal_day_is_not_also_a_record(self):
        item = profile(streak_target_days=14)
        moment = course_moments.plan_milestone(
            item, day=DAY, streak=14, previous_longest=13, first_activity_today=True, goal_days=14, goal_xp=140)
        self.assertEqual(moment["kind"], "goal_reached")

    def test_milestone_reports_are_once_only(self):
        item = profile(streak_target_days=7)
        course_moments.plan_milestone(item, day=DAY, streak=7, previous_longest=6,
                                      first_activity_today=True, goal_days=7, goal_xp=35)
        key = "goal-reached:2026-12-09:7"
        self.assertEqual(course_moments.acknowledge(item, key, "share"), [])
        shown = course_moments.acknowledge(item, key, "shown")
        self.assertEqual(shown[0]["payload"], {"kind": "goal_reached", "streak": 7, "xp": 35})
        self.assertIsNone(course_moments.pending_moment(item, DAY))
        self.assertEqual(course_moments.acknowledge(item, key, "shown"), [])
        item.streak_target_days = 14
        done = course_moments.acknowledge(item, key, "goal")
        self.assertEqual(done[0]["payload"], {"kind": "goal_reached", "action": "goal", "goal": 14})
        record = profile()
        course_moments.plan_milestone(record, day=DAY, streak=9, previous_longest=8, first_activity_today=True)
        self.assertEqual(course_moments.acknowledge(record, "record:2026-12-15:9", "goal"), [])
        closed = course_moments.acknowledge(record, "record:2026-12-15:9", "close")
        self.assertEqual([f["event"] for f in closed], ["moment_shown", "moment_completed"])
        self.assertEqual(course_moments.acknowledge(record, "record:2026-12-15:8", "close"), [])

    def test_acknowledgement_rides_on_the_preferences_model(self):
        payload = CoursePreferencesUpdate.model_validate({"moment": {"key": "ignite:2026-12-15", "action": "shown"}})
        self.assertEqual(payload.moment.action, "shown")
        for good in ("goal-reached:2026-12-09:7", "record:2026-12-15:9"):
            self.assertEqual(CoursePreferencesUpdate.model_validate(
                {"moment": {"key": good, "action": "close"}}).moment.key, good)
        for bad in ({"key": "ignite:15-12-2026", "action": "shown"}, {"key": "ignite:2026-12-15", "action": "x"},
                    {"key": "ignite:2026-12-15", "action": "shown", "extra": 1},
                    {"key": "goal-reached:2026-12-09", "action": "shown"}, {"key": "record:2026-12-15:x", "action": "shown"}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                CoursePreferencesUpdate.model_validate({"moment": bad})


class AwardFlowChecks:
    postgres = False

    async def asyncSetUp(self):
        self.admin = None
        if self.postgres:
            url = make_url(PG_URL)
            if (url.drivername != "postgresql+asyncpg" or url.host not in {"127.0.0.1", "localhost", "::1"}
                    or not (url.database or "").startswith("smart_reminder_qa") or url.query):
                raise RuntimeError("Use a loopback disposable smart_reminder_qa database")
            self.schema = "course_moments_" + uuid4().hex
            self.admin = create_async_engine(url)
            async with self.admin.begin() as connection:
                await connection.execute(text(f'CREATE SCHEMA "{self.schema}"'))
            self.engine = create_async_engine(url, connect_args={"server_settings": {"search_path": self.schema}})
        else:
            self.engine = create_async_engine("sqlite+aiosqlite:///:memory:", poolclass=StaticPool)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        _isolate_analytics_sessions(self, self.sessions)
        async with self.sessions() as session:
            session.add(_user(1, 1001, "Moments"))
            await session.commit()

    async def asyncTearDown(self):
        await self.engine.dispose()
        if self.admin is not None:
            async with self.admin.begin() as connection:
                await connection.execute(text(f'DROP SCHEMA "{self.schema}" CASCADE'))
            await self.admin.dispose()

    async def award(self, day, ref):
        async with self.sessions() as session:
            user = await session.get(User, 1)
            service = CourseGamificationService(session)
            with patch.object(CourseGamificationService, "_local_day", return_value=day):
                snapshot = await service.award(user, activity_type="lesson", activity_ref=ref, base_xp=20)
            await session.commit()
            return snapshot

    async def snapshot(self, day):
        async with self.sessions() as session:
            user = await session.get(User, 1)
            with patch.object(CourseGamificationService, "_local_day", return_value=day):
                return await CourseGamificationService(session).snapshot(user)

    async def acknowledge(self, body):
        async with self.sessions() as session:
            service = CourseMiniAppProfileService(session)
            await apply_course_preferences(service, 1, CoursePreferencesUpdate.model_validate(body))
            await session.commit()

    async def events(self):
        async with self.sessions() as session:
            rows = (await session.execute(select(CourseMiniAppEvent).where(
                CourseMiniAppEvent.event_name.in_(("moment_shown", "moment_completed")))
                .order_by(CourseMiniAppEvent.id))).scalars().all()
            return [(row.event_name, json.loads(row.payload_json or "{}")) for row in rows]

    async def test_first_day_comeback_and_goal_end_to_end(self):
        first = await self.award(DAY, "lesson:1")
        moment = first["moment"]
        self.assertEqual((first["streak"], moment["kind"], moment["trigger"], moment["ask_goal"]),
                         (1, "ignite", "first", True))
        # The course map path (a later snapshot) still carries it until shown.
        self.assertEqual((await self.snapshot(DAY))["moment"]["key"], "ignite:2026-12-15")
        # Until a client reports it shown, a later award the same day still carries it.
        self.assertEqual((await self.award(DAY, "lesson:2"))["moment"]["key"], "ignite:2026-12-15")
        await self.acknowledge({"moment": {"key": "ignite:2026-12-15", "action": "shown"}})
        self.assertIsNone((await self.snapshot(DAY))["moment"])
        await self.acknowledge({"streak_target_days": 7, "moment": {"key": "ignite:2026-12-15", "action": "goal"}})
        # A continuing streak gets the ordinary flame screen, no moment.
        self.assertIsNone((await self.award(DAY + timedelta(days=1), "lesson:3"))["moment"])
        comeback = (await self.award(DAY + timedelta(days=13), "lesson:4"))["moment"]
        self.assertEqual((comeback["trigger"], comeback["previous_streak"], comeback["ask_goal"],
                          comeback["goal"]["current"]), ("comeback", 2, True, 7))
        await self.acknowledge({"streak_target_days": 14, "moment": {"key": comeback["key"], "action": "goal"}})
        async with self.sessions() as session:
            saved = (await session.execute(select(CourseMiniAppProfile))).scalar_one()
            self.assertEqual(saved.streak_target_days, 14)
        self.assertEqual(await self.events(), [
            ("moment_shown", {"kind": "ignite", "trigger": "first", "ask_goal": True}),
            ("moment_completed", {"kind": "ignite", "action": "goal", "goal": 7}),
            ("moment_shown", {"kind": "ignite", "trigger": "comeback", "ask_goal": True}),
            ("moment_completed", {"kind": "ignite", "action": "goal", "goal": 14}),
        ])

    async def test_reaching_the_goal_credits_its_xp_once(self):
        await self.award(DAY, "lesson:0")
        await self.acknowledge({"streak_target_days": 7, "moment": {"key": "ignite:2026-12-15", "action": "goal"}})
        for offset in range(1, 6):
            self.assertEqual((await self.award(DAY + timedelta(days=offset), f"lesson:{offset}"))["goal_xp"], 0)
        reached = await self.award(DAY + timedelta(days=6), "lesson:6")
        self.assertEqual((reached["streak"], reached["goal_xp"], reached["awarded_xp"]), (7, 35, 60))
        again = await self.award(DAY + timedelta(days=6), "lesson:6b")
        self.assertEqual(again["goal_xp"], 0)
        async with self.sessions() as session:
            rows = (await session.execute(select(CourseXpEvent).where(
                CourseXpEvent.activity_type == "streak_goal"))).scalars().all()
            self.assertEqual([(r.activity_ref, r.xp) for r in rows], [("streak-goal:2026-12-15:7", 35)])
            saved = (await session.execute(select(CourseMiniAppProfile))).scalar_one()
            self.assertEqual(saved.xp_total, 7 * 25 + 20 + 35)

    async def test_android_reports_through_the_same_helper(self):
        """ALR-16/17 Android parity: the APK acknowledges the same server moment."""
        from app.services.android_course_service import AndroidCourseService
        from app.services.desktop_auth_service import DesktopAuthService

        await self.award(DAY, "lesson:1")
        async with self.sessions() as session:
            auth = DesktopAuthService(session, _settings())
            started = await auth.start_link(platform="android", app_version="1.0.0", installation_key="m" * 48)
            await auth.approve_link(display_code=started["display_code"], telegram_id=1001)
            token = (await auth.poll_link(link_request_id=started["link_request_id"],
                                          polling_secret=started["polling_secret"]))["access_token"]
            android = AndroidCourseService(session, _settings())
            await android.set_study_preferences(token, moment=SimpleNamespace(key="ignite:2026-12-15", action="shown"))
            result = await android.set_study_preferences(
                token, streak_target_days=50, moment=SimpleNamespace(key="ignite:2026-12-15", action="goal"))
        self.assertEqual(result["streak_target_days"], 50)
        self.assertIsNone((await self.snapshot(DAY))["moment"])
        # The Mini App reporting the same key afterwards records nothing new.
        await self.acknowledge({"moment": {"key": "ignite:2026-12-15", "action": "close"}})
        self.assertEqual(await self.events(), [
            ("moment_shown", {"kind": "ignite", "trigger": "first", "ask_goal": True}),
            ("moment_completed", {"kind": "ignite", "action": "goal", "goal": 50}),
        ])

    async def test_repeated_completion_is_recorded_once(self):
        await self.award(DAY, "lesson:1")
        body = {"moment": {"key": "ignite:2026-12-15", "action": "close"}}
        await self.acknowledge(body)
        await self.acknowledge(body)
        self.assertEqual([name for name, _ in await self.events()], ["moment_shown", "moment_completed"])


    async def test_goal_reached_then_next_goal_then_record(self):
        """ALR-18 end to end: the goal's XP and its moment, a larger goal, then a record."""
        await self.award(DAY, "lesson:0")
        await self.acknowledge({"streak_target_days": 7, "moment": {"key": "ignite:2026-12-15", "action": "goal"}})
        for offset in range(1, 6):
            self.assertIsNone((await self.award(DAY + timedelta(days=offset), f"lesson:{offset}"))["moment"])
        reached = await self.award(DAY + timedelta(days=6), "lesson:6")
        moment = reached["moment"]
        self.assertEqual((reached["goal_xp"], moment["kind"], moment["key"], moment["xp"], moment["next_choices"]),
                         (35, "goal_reached", "goal-reached:2026-12-15:7", 35, [14, 30, 50]))
        self.assertEqual((await self.snapshot(DAY + timedelta(days=6)))["moment"]["key"], moment["key"])
        await self.acknowledge({"moment": {"key": moment["key"], "action": "shown"}})
        await self.acknowledge({"streak_target_days": 14, "moment": {"key": moment["key"], "action": "goal"}})
        self.assertIsNone((await self.snapshot(DAY + timedelta(days=6)))["moment"])
        # Day 8 beats the longest streak (7) in this run: a record, once.
        record = (await self.award(DAY + timedelta(days=7), "lesson:7"))["moment"]
        self.assertEqual((record["kind"], record["key"], record["streak"], record["previous_longest"]),
                         ("record", "record:2026-12-22:8", 8, 7))
        await self.acknowledge({"moment": {"key": record["key"], "action": "close"}})
        self.assertIsNone((await self.award(DAY + timedelta(days=8), "lesson:8"))["moment"])
        self.assertEqual(await self.events(), [
            ("moment_shown", {"kind": "ignite", "trigger": "first", "ask_goal": True}),
            ("moment_completed", {"kind": "ignite", "action": "goal", "goal": 7}),
            ("moment_shown", {"kind": "goal_reached", "streak": 7, "xp": 35}),
            ("moment_completed", {"kind": "goal_reached", "action": "goal", "goal": 14}),
            ("moment_shown", {"kind": "record", "streak": 8}),
            ("moment_completed", {"kind": "record", "action": "close", "goal": 14}),
        ])


class SQLiteAwardFlowTests(AwardFlowChecks, unittest.IsolatedAsyncioTestCase):
    pass


@unittest.skipUnless(PG_URL, "Set disposable loopback SMART_REMINDER_TEST_DATABASE_URL")
class PostgreSQLAwardFlowTests(AwardFlowChecks, unittest.IsolatedAsyncioTestCase):
    postgres = True


if __name__ == "__main__":
    unittest.main()
