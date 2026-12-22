"""Quests: the plan of the day with a chest for each finished task and for the XP goal."""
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
from app.services import course_year_review as year_review
from app.services.course_quests_service import CourseQuestsService, QuestsError, is_open
from app.services.course_today_service import CourseTodayService
from app.services.daily_plan_service import DailyPlanService, plan_key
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

    async def quests(self, now=NOW, settings=None):
        """The block of the course map, from the plan the learner already has today."""
        with self.at(now):
            async with self.sessions() as db:
                user, profile = await db.get(User, ALI), await db.scalar(select(Profile))
                progress = await db.scalar(select(CourseProgress))
                signals = await LearningSignalsService(db).load(
                    user, profile=profile, progress=progress, level="hsk1")
                tasks = CourseTodayService._stored_tasks(
                    profile, plan_key(level="hsk1", local_day=signals.local_day)) or []
                today = {**DailyPlanService.hydrate(tasks, signals), "local_day": signals.local_day}
                return await CourseQuestsService(db, settings or self.settings).payload(
                    user, profile=profile, today=today, now=now)

    async def open(self, chest, now=NOW, settings=None):
        with self.at(now):
            async with self.sessions() as db:
                result = await CourseQuestsService(db, settings or self.settings).open_chest(
                    await db.get(User, ALI), chest, now=now)
                await db.commit()
                return result

    async def refused(self, chest, code, **kwargs):
        with self.assertRaises(QuestsError) as caught:
            await self.open(chest, **kwargs)
        self.assertEqual(caught.exception.code, code)
        return caught.exception.status_code

    async def profile(self):
        async with self.sessions() as db:
            return await db.scalar(select(Profile))

    async def chest_rows(self):
        async with self.sessions() as db:
            return [(row.activity_ref, row.xp) for row in (await db.scalars(
                select(Xp).where(Xp.activity_type == "quest_chest").order_by(Xp.id))).all()]

    async def test_a_learner_without_quests_gets_no_block_and_no_chest(self):
        await self.studied(parts=5)
        closed = SimpleNamespace(COURSE_QUESTS_ENABLED=False, COURSE_QUESTS_ALLOWLIST="2, 11")
        self.assertIsNone(await self.quests(settings=closed))
        self.assertEqual(await self.refused("continue_lesson", "quests_closed", settings=closed), 404)
        self.assertEqual(await self.chest_rows(), [])
        tester = SimpleNamespace(COURSE_QUESTS_ENABLED=False, COURSE_QUESTS_ALLOWLIST="2, 1")
        self.assertEqual((await self.quests(settings=tester))["ready"], 1)

    async def test_the_block_follows_the_plan_of_the_day(self):
        view = await self.quests()
        self.assertEqual(view, {"local_day": "2026-12-22", "seconds_left": 4 * 3600, "ready": 0, "chests": {
            "goal": "locked", "continue_lesson": "locked", "skill_drill": "locked", "voice_dialog": "locked"}})
        await self.studied(xp=20, parts=5)
        await self.studied("voice", xp=10)
        view = await self.quests()
        self.assertEqual((view["ready"], view["chests"]), (3, {
            "goal": "ready", "continue_lesson": "ready", "skill_drill": "locked", "voice_dialog": "ready"}))

    async def test_no_plan_means_no_quests(self):
        """Starter 0 or a plan that failed to load: the map has no card, so there is no daily part."""
        async with self.sessions() as db:
            user, profile = await db.get(User, ALI), await db.scalar(select(Profile))
            service = CourseQuestsService(db, OPEN)
            self.assertIsNone(await service.payload(user, profile=profile, today=None))
            self.assertIsNone(await service.payload(user, profile=profile, today={"tasks": []}))

    async def test_a_task_chest_gives_its_xp_once_and_never_touches_the_streak(self):
        await self.studied(xp=20, parts=5)
        first = await self.open("continue_lesson")
        self.assertEqual((first["reward"], first["duplicate"], first["awarded_xp"]),
                         ({"type": "xp", "value": 5}, False, 5))
        self.assertEqual((first["xp"], first["daily_xp"], first["weekly_xp"]), (225, 25, 25))
        self.assertEqual(first["quests"]["chests"]["continue_lesson"], "opened")
        # A lost answer: the same reward is told again, nothing is given again.
        again = await self.open("continue_lesson")
        self.assertEqual((again["reward"], again["duplicate"], again["awarded_xp"], again["xp"]),
                         ({"type": "xp", "value": 5}, True, 0, 225))
        self.assertEqual(await self.chest_rows(), [("quest-chest:2026-12-22:continue_lesson", 5)])
        after = await self.profile()
        self.assertEqual((after.current_streak, after.longest_streak, after.last_activity_date), (4, 4, DAY))
        async with self.sessions() as db:
            events = (await db.scalars(select(CourseMiniAppEvent))).all()
        self.assertEqual({(e.event_name, json.loads(e.payload_json)["activity_type"]) for e in events},
                         {("xp_earned", "quest_chest"), ("league_points_earned", "quest_chest")})
        self.assertEqual(len(events), 2)

    async def test_the_goal_chest_gives_a_freeze_only_while_there_is_room(self):
        await self.studied(xp=30)
        result = await self.open("goal")
        self.assertEqual((result["reward"], result["xp"], result["streak_freezes"]["count"]),
                         ({"type": "freeze", "value": 1}, 230, 2))
        again = await self.open("goal")
        self.assertEqual((again["reward"], again["duplicate"], (await self.profile()).streak_freezes),
                         ({"type": "freeze", "value": 1}, True, 2))
        self.assertEqual(await self.chest_rows(), [("quest-chest:2026-12-22:goal", 0)])

    async def test_the_goal_chest_gives_xp_when_the_reserve_is_full(self):
        async with self.sessions() as db, db.begin():
            (await db.scalar(select(Profile))).streak_freezes = 2
        await self.studied(xp=30)
        result = await self.open("goal")
        self.assertEqual((result["reward"], (await self.profile()).streak_freezes), ({"type": "xp", "value": 10}, 2))

    async def test_an_unfinished_or_missing_task_opens_nothing(self):
        for chest in ("goal", "continue_lesson", "voice_dialog", "mock_exam"):
            with self.subTest(chest=chest):
                self.assertEqual(await self.refused(chest, "quest_chest_not_ready"), 409)
        self.assertEqual(await self.chest_rows(), [])

    async def test_chest_xp_can_finish_the_goal_and_the_answer_says_so(self):
        await self.studied(xp=26, parts=5)
        result = await self.open("continue_lesson")
        self.assertEqual((result["daily_xp"], result["quests"]["chests"]["goal"], result["quests"]["ready"]),
                         (31, "ready", 1))
        self.assertEqual((await self.quests())["chests"]["goal"], "ready")

    async def test_a_rebuilt_plan_does_not_give_the_chest_again(self):
        """Changing the level, goal, minutes or focus builds the plan of the day again."""
        await self.studied(xp=20, parts=5)
        await self.open("continue_lesson")
        async with self.sessions() as db, db.begin():
            (await db.scalar(select(Profile))).daily_plan_json = json.dumps([{"t": "continue_lesson", "ref": "hsk1:6"}])
        await self.studied(xp=21, parts=6)
        self.assertEqual((await self.quests())["chests"]["continue_lesson"], "opened")
        self.assertTrue((await self.open("continue_lesson"))["duplicate"])
        self.assertEqual(len(await self.chest_rows()), 1)

    async def test_the_day_ends_at_the_learners_midnight(self):
        await self.studied(xp=20, parts=5)
        before, after = NOW + timedelta(hours=3, minutes=59), NOW + timedelta(hours=4)
        self.assertEqual((await self.quests(before))["seconds_left"], 60)
        # Yesterday's chest is over, and the new day has no plan until the map builds one.
        self.assertEqual(await self.refused("continue_lesson", "quest_day_over", now=after), 409)
        async with self.sessions() as db, db.begin():
            profile = await db.scalar(select(Profile))
            profile.daily_plan_key = plan_key(level="hsk1", local_day="2026-12-23")
            profile.daily_plan_json = json.dumps([{"t": "continue_lesson", "ref": "hsk1:6"}])
        view = await self.quests(after)
        self.assertEqual((view["local_day"], view["seconds_left"], view["ready"]), ("2026-12-23", 86400, 0))
        await self.studied(xp=22, day=DAY + timedelta(days=1), parts=6)
        self.assertEqual((await self.open("continue_lesson", now=after))["reward"], {"type": "xp", "value": 5})

    async def test_a_chest_is_a_bonus_and_not_a_day_of_study(self):
        await self.studied(xp=30, parts=5)
        await self.open("continue_lesson")
        await self.open("goal")
        async with self.sessions() as db, db.begin():
            await db.execute(Xp.__table__.delete().where(Xp.activity_type == "lesson"))
        async with self.sessions() as db:
            self.assertEqual(await year_review.active_days_between(db, ALI, DAY, DAY), 0)
        self.assertNotIn("quest_chest", LEARNING_ACTIVITY_TYPES)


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
