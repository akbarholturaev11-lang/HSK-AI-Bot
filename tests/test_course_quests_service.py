"""Quests: two chests for the plan of the day, the week with the Panda and the month badge."""
import json
import unittest
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

import app.db.models  # noqa: F401  (register every table)
from app.db.base import Base
from app.db.models.course_miniapp_event import CourseMiniAppEvent
from app.db.models.course_miniapp_profile import CourseMiniAppProfile as Profile
from app.db.models.course_progress import CourseProgress
from app.db.models.course_xp_event import CourseXpEvent as Xp
from app.db.models.user import User
from app.services import course_double_xp as double_xp
from app.services import course_year_review as year_review
from app.services.course_gamification_service import CourseGamificationService
from app.services.course_quests_service import CourseQuestsService, QuestsError, is_open
from app.services.course_today_service import CourseTodayService
from app.services.daily_plan_service import ACCESS_AD, ACCESS_LOCKED, DailyPlanService, plan_key
from app.services.learning_signals import LEARNING_ACTIVITY_TYPES, LearningSignalsService

ALI = 1
DAY = date(2026, 12, 22)  # a Tuesday
NOW = datetime(2026, 12, 22, 15, 0, tzinfo=timezone.utc)
UZ = 300  # UTC+5, so NOW is 20:00 there
PLAN = [{"t": "continue_lesson", "ref": "hsk1:5"}, {"t": "skill_drill", "skill": "characters"}, {"t": "voice_dialog"}]
OPEN = SimpleNamespace(COURSE_QUESTS_ENABLED=True, COURSE_QUESTS_ALLOWLIST="")


async def seed(sessions):
    async with sessions() as db, db.begin():
        db.add(User(id=ALI, telegram_id=1001, status="free", language="uz", level="hsk1"))
        await db.flush()
        db.add(Profile(user_id=ALI, goal="hsk_exam", daily_minutes=10, start_mode="lesson_1", daily_goal_xp=30,
                       timezone_offset_minutes=UZ, current_streak=4, longest_streak=4, xp_total=200,
                       last_activity_date=DAY - timedelta(days=1), streak_freezes=1,
                       daily_plan_key=plan_key(level="hsk1", local_day=DAY.isoformat()),
                       daily_plan_json=json.dumps(PLAN)))
        db.add(CourseProgress(user_id=ALI, level="hsk1", completed_lessons_count=4, current_step="intro",
                              waiting_for="none"))


class QuestsRules:
    """The rules, run on SQLite here and on PostgreSQL in test_course_quests_postgres.py."""

    settings = OPEN

    def at(self, now):
        """The learner's local day at `now` for the parts that read the clock themselves."""
        day = (now + timedelta(minutes=UZ)).date().isoformat()
        return patch("app.services.learning_signals.local_day_key", return_value=day)

    async def studied(self, kind="lesson", xp=20, day=DAY, parts=None):
        """What a finished activity leaves behind."""
        async with self.sessions() as db, db.begin():
            profile = await db.scalar(select(Profile).where(Profile.user_id == ALI))
            profile.last_activity_date, profile.xp_total = day, profile.xp_total + xp
            db.add(Xp(user_id=ALI, activity_type=kind, activity_ref=f"{kind}:{day}:{xp}", xp=xp, activity_date=day,
                      week_start=day - timedelta(days=day.weekday())))
            if parts is not None:
                (await db.scalar(select(CourseProgress))).completed_lessons_count = parts

    async def change(self, **fields):
        async with self.sessions() as db, db.begin():
            profile = await db.scalar(select(Profile))
            for name, value in fields.items():
                setattr(profile, name, value)

    async def plan(self, tasks, day=DAY):
        await self.change(daily_plan_key=plan_key(level="hsk1", local_day=day.isoformat()),
                          daily_plan_json=json.dumps(tasks))

    async def quests(self, now=NOW, settings=None, access=None):
        """What the course map does: keep the last plan, read (or build) today's, add the block."""
        with self.at(now):
            async with self.sessions() as db, db.begin():
                user, profile = await db.get(User, ALI), await db.scalar(select(Profile))
                progress = await db.scalar(select(CourseProgress))
                service = CourseQuestsService(db, settings or self.settings)
                await service.keep_last_plan(user, profile=profile, progress=progress, now=now)
                signals = await LearningSignalsService(db).load(
                    user, profile=profile, progress=progress, level="hsk1")
                key = plan_key(level="hsk1", local_day=signals.local_day)
                tasks = CourseTodayService._stored_tasks(profile, key)
                if tasks is None:
                    tasks = [{"t": "continue_lesson", "ref": f"hsk1:{signals.current_part}"}, *PLAN[1:]]
                    profile.daily_plan_key, profile.daily_plan_json = key, json.dumps(tasks)
                today = {**DailyPlanService.hydrate(tasks, signals, access=access), "local_day": signals.local_day}
                return await service.payload(user, profile=profile, today=today, now=now)

    async def chest(self, now=NOW, **kwargs):
        waiting = (await self.quests(now, **kwargs))["chest"]
        return waiting and (waiting["day"][-2:], waiting["chest"], waiting["yesterday"])

    async def open(self, chest, day=DAY, now=NOW, settings=None):
        with self.at(now):
            async with self.sessions() as db:
                result = await CourseQuestsService(db, settings or self.settings).open_chest(
                    await db.get(User, ALI), chest, day, now=now)
                await db.commit()
                return result

    async def refused(self, chest, code="quest_chest_not_ready", **kwargs):
        with self.assertRaises(QuestsError) as caught:
            await self.open(chest, **kwargs)
        self.assertEqual(caught.exception.code, code)
        return caught.exception.status_code

    async def profile(self):
        async with self.sessions() as db:
            return await db.scalar(select(Profile))

    async def chest_rows(self):
        async with self.sessions() as db:
            return [(row.activity_ref.removeprefix("quest-chest:"), row.xp) for row in (await db.scalars(
                select(Xp).where(Xp.activity_type == "quest_chest").order_by(Xp.id))).all()]

    async def earned_before(self, *refs, xp=5):
        """Chests opened on earlier days: ("2026-12-01", "first"), ..."""
        async with self.sessions() as db, db.begin():
            for day, chest in refs:
                day = date.fromisoformat(day)
                db.add(Xp(user_id=ALI, activity_type="quest_chest", activity_ref=f"quest-chest:{day}:{chest}", xp=xp,
                          activity_date=day, week_start=day - timedelta(days=day.weekday())))

    # ---- who has it ----

    async def test_a_learner_without_quests_gets_no_block_and_no_chest(self):
        await self.studied(parts=5)
        closed = SimpleNamespace(COURSE_QUESTS_ENABLED=False, COURSE_QUESTS_ALLOWLIST="2, 11")
        self.assertIsNone(await self.quests(settings=closed))
        self.assertIsNone(await self.quests(NOW + timedelta(days=1), settings=closed))
        self.assertIsNone((await self.profile()).moment_state)
        self.assertEqual(await self.refused("first", "quests_closed", settings=closed), 404)
        self.assertEqual(await self.chest_rows(), [])

    async def test_a_listed_tester_has_it_while_the_switch_is_off(self):
        await self.studied(parts=5)
        tester = SimpleNamespace(COURSE_QUESTS_ENABLED=False, COURSE_QUESTS_ALLOWLIST="2, 1")
        self.assertEqual(await self.chest(settings=tester), ("22", "first", False))

    async def test_no_plan_means_no_quests(self):
        """Starter 0 or a plan that failed to load: the map has no card, so there is no way in."""
        async with self.sessions() as db:
            user, profile = await db.get(User, ALI), await db.scalar(select(Profile))
            service = CourseQuestsService(db, OPEN)
            self.assertIsNone(await service.payload(user, profile=profile, today=None))
            self.assertIsNone(await service.payload(user, profile=profile, today={"tasks": []}))

    # ---- the two chests of the day ----

    async def test_the_first_finished_task_and_then_the_whole_plan(self):
        self.assertIsNone(await self.chest())
        await self.studied(xp=20, parts=5)
        self.assertEqual(await self.chest(), ("22", "first", False))
        self.assertEqual((await self.open("first"))["rewards"], [{"type": "xp", "value": 5}])
        self.assertIsNone(await self.chest())
        await self.studied("training", xp=10)
        self.assertIsNone(await self.chest())  # the second of three brings nothing
        await self.studied("voice", xp=11)
        self.assertEqual(await self.chest(), ("22", "all", False))
        self.assertEqual((await self.open("all"))["rewards"], [{"type": "freeze", "value": 1}])
        self.assertIsNone(await self.chest())
        self.assertEqual(await self.chest_rows(), [("2026-12-22:first", 5), ("2026-12-22:all", 0)])

    async def test_a_locked_task_or_one_behind_an_ad_does_not_hold_the_last_chest_back(self):
        await self.studied(parts=5)
        for access in ({"voice": ACCESS_LOCKED, "training_test": ACCESS_AD},
                       {"voice": ACCESS_AD, "training_test": ACCESS_LOCKED}):
            with self.subTest(access=access):
                self.assertEqual(await self.chest(access=access), ("22", "both", False))
                await self.change(moment_state=None)
        self.assertEqual(await self.chest(access={"voice": ACCESS_LOCKED}), ("22", "first", False))

    async def test_an_earned_chest_stays_when_a_task_opens_again(self):
        await self.studied(parts=5)
        locked = {"voice": ACCESS_LOCKED, "training_test": ACCESS_LOCKED}
        self.assertEqual(await self.chest(access=locked), ("22", "both", False))
        self.assertEqual(await self.chest(), ("22", "both", False))

    async def test_nothing_finished_is_no_chest_even_when_everything_is_locked(self):
        everything = {"lesson": ACCESS_LOCKED, "voice": ACCESS_LOCKED, "training_test": ACCESS_LOCKED}
        self.assertIsNone(await self.chest(access=everything))

    async def test_a_day_with_one_task_gives_both_rewards_in_one_opening(self):
        await self.plan(PLAN[:1])
        await self.studied(xp=20, parts=5)
        self.assertEqual(await self.chest(), ("22", "both", False))
        result = await self.open("both")
        self.assertEqual((result["rewards"], result["awarded_xp"], result["quests"]["month"]["opened"]),
                         ([{"type": "xp", "value": 5}, {"type": "freeze", "value": 1}], 5, 2))
        self.assertEqual(await self.chest_rows(), [("2026-12-22:first", 5), ("2026-12-22:all", 0)])

    async def test_a_full_reserve_turns_the_freeze_into_xp(self):
        await self.change(streak_freezes=2)
        await self.plan(PLAN[:1])
        await self.studied(xp=20, parts=5)
        await self.quests()
        result = await self.open("all")
        self.assertEqual((result["rewards"], (await self.profile()).streak_freezes), ([{"type": "xp", "value": 10}], 2))

    async def test_a_repeated_request_tells_the_same_reward_and_gives_nothing(self):
        await self.studied(xp=20, parts=5)
        await self.quests()
        first = await self.open("first")
        self.assertEqual((first["duplicate"], first["awarded_xp"], first["xp"], first["daily_xp"], first["weekly_xp"]),
                         (False, 5, 225, 25, 25))
        again = await self.open("first")
        self.assertEqual((again["rewards"], again["duplicate"], again["awarded_xp"], again["xp"]),
                         (first["rewards"], True, 0, 225))
        await self.studied("training", xp=10)
        await self.studied("voice", xp=11)
        await self.quests()
        for duplicate in (False, True):
            result = await self.open("all")
            self.assertEqual((result["rewards"], result["duplicate"], result["streak_freezes"]["count"]),
                             ([{"type": "freeze", "value": 1}], duplicate, 2))
        self.assertEqual(len(await self.chest_rows()), 2)

    async def test_a_chest_that_was_not_earned_opens_nothing(self):
        await self.studied(xp=20, parts=5)
        await self.quests()
        for chest, day in (("all", DAY), ("both", DAY), ("week", DAY), ("week", DAY - timedelta(days=1)),
                           ("first", DAY - timedelta(days=1)), ("first", DAY + timedelta(days=1))):
            with self.subTest(chest=chest, day=day):
                self.assertEqual(await self.refused(chest, day=day), 409)
        self.assertEqual(await self.chest_rows(), [])
        self.assertEqual(await self.chest(), ("22", "first", False))

    async def test_a_plan_built_again_during_the_day_keeps_and_does_not_repeat_a_chest(self):
        """Changing the level, goal, minutes or focus builds the plan of the day again."""
        await self.studied(xp=20, parts=5)
        await self.quests()
        rebuilt = [{"t": "continue_lesson", "ref": "hsk1:6"}, {"t": "voice_dialog"}]
        await self.plan(rebuilt)
        self.assertEqual(await self.chest(), ("22", "first", False))  # earned in the old plan
        await self.open("first")
        await self.studied(xp=21, parts=6)
        self.assertIsNone(await self.chest())
        self.assertTrue((await self.open("first"))["duplicate"])
        self.assertEqual(len(await self.chest_rows()), 1)

    async def test_a_chest_never_touches_the_streak_and_is_not_a_day_of_study(self):
        await self.plan(PLAN[:1])
        await self.studied(xp=20, parts=5)
        await self.quests()
        await self.open("both")
        after = await self.profile()
        self.assertEqual((after.current_streak, after.longest_streak, after.last_activity_date), (4, 4, DAY))
        async with self.sessions() as db:
            events = (await db.scalars(select(CourseMiniAppEvent))).all()
        self.assertEqual([(e.event_name, json.loads(e.payload_json)["xp"]) for e in events],
                         [("xp_earned", 5), ("league_points_earned", 5)])
        async with self.sessions() as db, db.begin():
            await db.execute(Xp.__table__.delete().where(Xp.activity_type == "lesson"))
        async with self.sessions() as db:
            self.assertEqual(await year_review.active_days_between(db, ALI, DAY, DAY), 0)
            snapshot = await CourseGamificationService(db).snapshot(await db.get(User, ALI), activity_date=DAY)
        self.assertEqual((snapshot["week_activity_dates"], snapshot["daily_xp"]), ([], 5))
        # The home-screen calendar reads the same days: a chest never paints one as studied.
        self.assertNotIn("studied", [row["kind"] for row in snapshot["recent_days"]])
        self.assertNotIn("quest_chest", LEARNING_ACTIVITY_TYPES)

    # ---- midnight ----

    async def test_a_chest_seen_but_not_opened_waits_after_midnight(self):
        await self.studied(xp=20, parts=5)
        late, early = NOW + timedelta(hours=3, minutes=59), NOW + timedelta(hours=4)
        locked = {"voice": ACCESS_LOCKED, "training_test": ACCESS_LOCKED}
        self.assertEqual(await self.chest(late, access=locked), ("22", "both", False))
        self.assertEqual(await self.chest(early), ("22", "both", True))
        # It also stays while the new day earns its own, and it comes first.
        await self.studied(xp=22, day=DAY + timedelta(days=1), parts=6)
        self.assertEqual(await self.chest(early), ("22", "both", True))
        opened = await self.open("both", now=early)
        self.assertEqual((opened["day"], opened["daily_xp"], opened["quests"]["chest"]),
                         ("2026-12-22", 22, {"day": "2026-12-23", "chest": "first", "yesterday": False}))
        self.assertEqual((await self.open("first", day=DAY + timedelta(days=1), now=early))["daily_xp"], 27)
        self.assertIsNone(await self.chest(early))

    async def test_a_day_finished_without_coming_back_to_course_still_gives_its_chest(self):
        """The app was closed on the result screen: no map saw the finished task that day."""
        await self.studied(xp=20, parts=5)
        self.assertEqual(await self.chest(NOW + timedelta(days=1)), ("22", "first", True))
        await self.open("first", now=NOW + timedelta(days=1))
        self.assertIsNone(await self.chest(NOW + timedelta(days=1)))
        self.assertIsNone(await self.chest(NOW + timedelta(days=2)))

    async def test_a_chest_from_before_yesterday_is_not_called_yesterdays(self):
        await self.studied(xp=20, parts=5)
        self.assertEqual(await self.chest(NOW + timedelta(days=5)), ("22", "first", False))

    async def test_a_day_without_study_or_an_opened_one_leaves_nothing(self):
        self.assertIsNone(await self.chest(NOW + timedelta(days=1)))
        await self.plan(PLAN)
        await self.studied(xp=20, parts=5)
        await self.quests()
        await self.open("first")
        self.assertIsNone(await self.chest(NOW + timedelta(days=1)))
        self.assertNotIn("quests", (await self.profile()).moment_state)

    async def test_the_day_is_the_learners_own(self):
        await self.change(timezone_offset_minutes=-600)
        await self.plan(PLAN[:1], day=DAY)
        await self.studied(xp=20, parts=5)
        honolulu = datetime(2026, 12, 23, 9, 59, tzinfo=timezone.utc)
        with patch(f"{__name__}.UZ", -600):
            self.assertEqual(await self.chest(honolulu), ("22", "both", False))
            view = await self.quests(honolulu + timedelta(minutes=1))
        self.assertEqual((view["local_day"], view["chest"]["yesterday"]), ("2026-12-23", True))

    async def test_only_the_last_days_are_kept(self):
        kept = {f"2026-12-{day:02d}": ["first"] for day in range(1, 12)}
        await self.change(moment_state=json.dumps({"shown": "x", "quests": kept}))
        await self.studied(parts=5)
        await self.quests()
        state = json.loads((await self.profile()).moment_state)
        self.assertEqual((state["shown"], sorted(state["quests"])[0], len(state["quests"])), ("x", "2026-12-06", 7))

    # ---- the week with the Panda ----

    async def award(self, ref, kind="lesson", base=20):
        async with self.sessions() as db, db.begin():
            return await CourseGamificationService(db).award(
                await db.get(User, ALI), activity_type=kind, activity_ref=ref, base_xp=base)

    async def lesson(self, ref, day=DAY, settings=None, **kwargs):
        with patch.object(CourseGamificationService, "_local_day", return_value=day), \
                patch.object(double_xp, "settings", settings or OPEN):
            return await self.award(ref, **kwargs)

    async def test_a_lesson_today_doubles_only_the_first_lesson_of_tomorrow(self):
        first = await self.lesson("part:5")
        # 20 for the lesson, 5 for the day; the day before had no lesson.
        self.assertEqual((first["awarded_xp"], first["double_xp"]), (25, {"xp": 0, "tomorrow": True}))
        self.assertEqual((await self.quests())["double"], {"state": "locked", "seconds_left": 4 * 3600})
        self.assertNotIn("double_xp", await self.lesson("part:6"))
        tomorrow, later = DAY + timedelta(days=1), NOW + timedelta(days=1)
        self.assertEqual((await self.quests(later))["double"]["state"], "ready")
        # A drill does not use it up.
        self.assertNotIn("double_xp", await self.lesson("drill", day=tomorrow, kind="training", base=10))
        doubled = await self.lesson("part:7", day=tomorrow)
        self.assertEqual((doubled["awarded_xp"], doubled["double_xp"], doubled["daily_xp"]),
                         (40, {"xp": 20, "tomorrow": True}, 55))
        again = await self.lesson("part:7", day=tomorrow)
        self.assertEqual((again["awarded_xp"], again["duplicate"], "double_xp" in again), (0, True, False))
        self.assertEqual((await self.quests(later))["double"]["state"], "locked")
        self.assertEqual((await self.profile()).xp_total, 200 + 25 + 20 + 15 + 40)
        async with self.sessions() as db:
            told = [json.loads(row.payload_json) for row in (await db.scalars(select(CourseMiniAppEvent).where(
                CourseMiniAppEvent.event_name == "xp_earned").order_by(CourseMiniAppEvent.id))).all()]
        self.assertEqual([row["xp"] for row in told if row["activity_type"] == "tomorrow_reward"], [20])

    async def test_a_missed_day_ends_it(self):
        await self.lesson("part:5")
        after = await self.lesson("part:6", day=DAY + timedelta(days=2))
        self.assertEqual(after["double_xp"], {"xp": 0, "tomorrow": True})

    async def test_the_first_lesson_ever_opens_tomorrows(self):
        self.assertTrue((await self.lesson("foundation", kind="foundation", base=30))["double_xp"]["tomorrow"])
        self.assertEqual((await self.lesson("part:1", day=DAY + timedelta(days=1)))["double_xp"]["xp"], 20)

    async def test_the_second_half_can_reach_the_goal_of_the_day(self):
        await self.studied(day=DAY - timedelta(days=1))
        await self.change(daily_goal_xp=45)
        self.assertEqual((await self.lesson("part:5"))["daily_goal_reached"], {"goal": 45, "xp": 45})

    async def test_without_quests_no_lesson_is_doubled_or_asked_about(self):
        await self.studied(day=DAY - timedelta(days=1))
        with patch.object(double_xp, "state", side_effect=AssertionError("asked")):
            closed = await self.lesson("part:5", settings=SimpleNamespace())
        self.assertEqual((closed["awarded_xp"], "double_xp" in closed), (25, False))

    async def test_the_week_adds_the_learners_xp_to_the_pandas_pace(self):
        await self.studied(xp=100, day=DAY - timedelta(days=2))  # Sunday: another week
        await self.studied(xp=60, day=DAY - timedelta(days=1))
        view = (await self.quests())["week"]
        self.assertEqual(view, {"start": "2026-12-21", "goal": 7 * 20 + 5 * 30, "me": 60, "panda": 40, "pace": 20,
                                "chest": "locked", "seconds_left": 5 * 86400 + 4 * 3600})

    async def test_the_week_chest_is_given_once_and_not_counted_for_the_month(self):
        await self.studied(xp=250)
        self.assertEqual((await self.quests())["week"]["chest"], "ready")
        for duplicate in (False, True):
            result = await self.open("week", day=date(2026, 12, 21))
            self.assertEqual((result["rewards"], result["duplicate"], result["badge"]),
                             ([{"type": "xp", "value": 20}], duplicate, None))
        self.assertEqual((result["quests"]["week"]["chest"], result["quests"]["week"]["me"],
                          result["quests"]["month"]["opened"]), ("opened", 270, 0))
        self.assertEqual(await self.chest_rows(), [("2026-12-21:week", 20)])

    async def test_a_finished_week_waits_for_its_chest_and_then_the_new_one_starts(self):
        await self.earned_before(("2026-12-21", "first"))
        await self.studied(xp=250)
        monday = NOW + timedelta(days=6)
        view = (await self.quests(monday))["week"]
        self.assertEqual((view["start"], view["me"], view["panda"], view["chest"], view["seconds_left"]),
                         ("2026-12-21", 255, 140, "ready", 0))
        after = (await self.open("week", day=date(2026, 12, 21), now=monday))["quests"]["week"]
        # The reward belongs to the week it was earned in.
        self.assertEqual((after["start"], after["me"], after["panda"], after["chest"]), ("2026-12-28", 0, 20, "locked"))

    async def test_a_week_before_quests_opened_for_the_learner_has_no_chest(self):
        await self.studied(xp=900)
        self.assertEqual((await self.quests(NOW + timedelta(days=6)))["week"]["start"], "2026-12-28")

    # ---- the month ----

    async def test_the_twentieth_chest_of_the_month_brings_the_badge_once(self):
        days = [f"2026-12-{day:02d}" for day in range(1, 11)]
        chests = [(day, chest) for day in days for chest in ("first", "all")][:18]
        await self.earned_before(("2026-11-30", "all"), *chests)
        await self.studied(xp=20, parts=5)
        month = (await self.quests())["month"]
        self.assertEqual(month, {"month": "2026-12", "opened": 18, "goal": 20, "seconds_left": 9 * 86400 + 4 * 3600})
        self.assertIsNone((await self.open("first"))["badge"])
        await self.studied("training", xp=10)
        await self.studied("voice", xp=11)
        await self.quests()
        for _ in range(2):  # a lost answer tells it again
            self.assertEqual((await self.open("all"))["badge"], "2026-12")
        self.assertEqual((await self.quests())["month"]["opened"], 20)
        self.assertIsNone((await self.open("first"))["badge"])

    async def test_both_chests_can_cross_the_line_together(self):
        await self.earned_before(*[(f"2026-12-{day:02d}", "first") for day in range(1, 20)])
        await self.plan(PLAN[:1])
        await self.studied(xp=20, parts=5)
        await self.quests()
        result = await self.open("both")
        self.assertEqual((result["badge"], result["quests"]["month"]["opened"]), ("2026-12", 21))

    async def test_the_last_chest_of_a_month_counts_for_that_month(self):
        last = date(2026, 12, 31)
        await self.plan(PLAN, day=last)
        await self.studied(xp=20, day=last, parts=5)
        await self.earned_before(*[(f"2026-12-{day:02d}", "first") for day in range(1, 20)])
        new_year = datetime(2026, 12, 31, 20, 0, tzinfo=timezone.utc)
        self.assertEqual((await self.quests(new_year))["month"]["opened"], 0)
        result = await self.open("first", day=last, now=new_year)
        self.assertEqual((result["badge"], result["quests"]["month"]["month"], result["quests"]["month"]["opened"]),
                         ("2026-12", "2027-01", 0))


class QuestsServiceTests(QuestsRules, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        engine = create_async_engine("sqlite+aiosqlite:///:memory:", poolclass=StaticPool,
                                     connect_args={"check_same_thread": False})
        self.addAsyncCleanup(engine.dispose)
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(engine, expire_on_commit=False)
        await seed(self.sessions)


class QuestsSwitchTests(unittest.TestCase):
    def test_quests_are_closed_until_the_switch_or_the_list_opens_them(self):
        from app.config import Settings

        fields = Settings.model_fields
        self.assertEqual((fields["COURSE_QUESTS_ENABLED"].default, fields["COURSE_QUESTS_ALLOWLIST"].default),
                         (False, ""))
        self.assertFalse(is_open(SimpleNamespace(), 1))
        self.assertFalse(is_open(SimpleNamespace(COURSE_QUESTS_ALLOWLIST=""), 1))
        self.assertTrue(is_open(OPEN, 1))


if __name__ == "__main__":
    unittest.main()
