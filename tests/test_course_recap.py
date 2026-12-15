"""ALR-20/30: the month's recap, from the learner's own rows only (25th to month end, no December)."""
import json
import os
import unittest
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from pydantic import ValidationError
from sqlalchemy import select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.api.miniapp_preferences import CoursePreferencesUpdate, MomentAck, apply_course_preferences
from app.db.base import Base
from app.db.models.course_miniapp_event import CourseMiniAppEvent
from app.db.models.course_miniapp_profile import CourseMiniAppProfile
from app.db.models.course_word_mastery import CourseWordMastery
from app.db.models.course_xp_event import CourseXpEvent
from app.services import course_moments, course_recap, course_year_review
from app.services.course_gamification_service import CourseGamificationService
from app.services.course_miniapp_profile_service import CourseMiniAppProfileService
from tests.test_android_course_api import _isolate_analytics_sessions, _user

PG_URL = os.environ.get("SMART_REMINDER_TEST_DATABASE_URL", "")

MONDAY = date(2026, 12, 14)
NOV_25 = date(2026, 11, 25)  # November's recap opens; it covers 1 – 25 November


def state(**kwargs):
    base = {"moment_state": None, "streak_target_days": None, "timezone_offset_minutes": 0}
    base.update(kwargs)
    return SimpleNamespace(**base)


class PureRuleTests(unittest.TestCase):
    def test_the_month_recap_runs_from_the_25th_to_the_month_end_except_december(self):
        self.assertEqual(course_recap.period(NOV_25),
                         ("month", "month:2026-11", date(2026, 11, 1), date(2026, 11, 25)))
        self.assertEqual(course_recap.period(date(2026, 11, 30)),
                         ("month", "month:2026-11", date(2026, 11, 1), date(2026, 11, 30)))
        self.assertEqual(course_recap.period(date(2027, 2, 28))[1], "month:2027-02")
        # Before the 25th, on the 1st (gone at 00:00), on a Monday and in December: none.
        for day in (date(2026, 11, 24), date(2026, 12, 1), MONDAY, date(2026, 12, 25), date(2026, 12, 31)):
            self.assertIsNone(course_recap.period(day))

    def test_recap_reports_are_once_only_per_period_and_name_their_card(self):
        item = state()
        self.assertFalse(course_moments.recap_shown(item, "week:2026-12-07"))
        shown = course_moments.acknowledge(item, "week:2026-12-07", "shown", card="intro")
        self.assertEqual([(f["event"], f["payload"]["kind"], f["payload"]["period"], f["payload"]["card"])
                          for f in shown], [("moment_shown", "recap", "week", "intro")])
        self.assertTrue(course_moments.recap_shown(item, "week:2026-12-07"))
        self.assertFalse(course_moments.recap_shown(item, "week:2026-12-14"))
        self.assertFalse(course_moments.recap_shown(item, "month:2026-11"))
        self.assertEqual(course_moments.acknowledge(item, "week:2026-12-07", "shown"), [])
        share = course_moments.acknowledge(item, "week:2026-12-07", "share", card="xp")
        self.assertEqual([(f["event"], f["payload"]["action"], f["payload"]["card"], f["dedupe"]) for f in share],
                         [("moment_completed", "share", "xp", "share:xp")])
        # A card the recap does not have is not named.
        done = course_moments.acknowledge(item, "week:2026-12-07", "done", card="level")
        self.assertEqual([(f["event"], f["payload"]["card"], f["dedupe"]) for f in done],
                         [("moment_completed", None, "end")])
        # The month keeps its own record beside the week's.
        course_moments.acknowledge(item, "month:2026-11", "close", card="days")
        self.assertTrue(course_moments.recap_shown(item, "month:2026-11"))
        self.assertTrue(course_moments.recap_shown(item, "week:2026-12-07"))
        self.assertEqual(course_moments.acknowledge(item, "week:2026-12-07", "goal"), [])

    def test_the_year_in_review_shown_today_is_remembered_for_the_recap(self):
        item = state()
        with patch.object(CourseGamificationService, "_local_day", return_value=MONDAY):
            course_moments.acknowledge(item, "year:2026", "shown", card="intro")
        self.assertTrue(course_moments.year_shown_on(item, MONDAY))
        self.assertFalse(course_moments.year_shown_on(item, MONDAY + timedelta(days=7)))

    def test_the_report_model_accepts_recap_keys(self):
        for key in ("week:2026-12-07", "month:2026-11"):
            self.assertEqual(MomentAck.model_validate({"key": key, "action": "share", "card": "xp"}).key, key)
        for body in (
            {"key": "week:2026-12", "action": "shown"},
            {"key": "month:2026-11-01", "action": "shown"},
            {"key": "month:26-11", "action": "shown"},
            {"key": "week:2026-12-07", "action": "goal-x"},
        ):
            with self.assertRaises(ValidationError):
                MomentAck.model_validate(body)


class RecapChecks:
    postgres = False

    async def asyncSetUp(self):
        self.admin = None
        if self.postgres:
            url = make_url(PG_URL)
            if (url.drivername != "postgresql+asyncpg" or url.host not in {"127.0.0.1", "localhost", "::1"}
                    or not (url.database or "").startswith("smart_reminder_qa") or url.query):
                raise RuntimeError("Use a loopback disposable smart_reminder_qa database")
            self.schema = "course_recap_" + uuid4().hex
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
            session.add(_user(1, 1001, "Recap"))
            session.add(_user(2, 1002, "Other"))
            await session.commit()

    async def asyncTearDown(self):
        await self.engine.dispose()
        if self.admin is not None:
            async with self.admin.begin() as connection:
                await connection.execute(text(f'DROP SCHEMA "{self.schema}" CASCADE'))
            await self.admin.dispose()

    async def xp(self, rows, user_id=1):
        async with self.sessions() as session:
            for index, (day, kind, amount) in enumerate(rows):
                session.add(CourseXpEvent(
                    user_id=user_id, activity_type=kind, activity_ref=f"{kind}:{day}:{index}:{uuid4().hex[:6]}",
                    xp=amount, activity_date=day, week_start=day - timedelta(days=day.weekday())))
            await session.commit()

    async def word(self, zh, created, *, user_id=1):
        async with self.sessions() as session:
            session.add(CourseWordMastery(
                user_id=user_id, skill="recognition", zh=zh, box=1, due_on=created.date(),
                last_result_at=created, created_at=created, updated_at=created))
            await session.commit()

    async def home(self, day, current=None, item=None):
        async with self.sessions() as session:
            return await course_year_review.home_moment(session, 1, item or state(), day, current)

    async def state_at(self, day, item):
        async with self.sessions() as session:
            return await course_year_review.home_state(session, 1, item, day, None)

    async def test_the_month_recap_carries_only_the_learners_own_numbers(self):
        await self.xp([
            (date(2026, 11, 2), "lesson", 20), (date(2026, 11, 3), "lesson", 20),
            (date(2026, 11, 3), "training", 10), (date(2026, 11, 20), "test", 15),
            # A bonus adds XP but is no day studied.
            (date(2026, 11, 21), "streak_goal", 35),
            # The days around the month so far and other learners are not counted.
            (date(2026, 10, 31), "lesson", 20), (date(2026, 11, 26), "lesson", 20),
        ])
        await self.xp([(date(2026, 11, 9), "lesson", 99)], user_id=2)
        await self.word("你好", datetime(2026, 11, 9, 9, tzinfo=timezone.utc))
        await self.word("谢谢", datetime(2026, 11, 26, 9, tzinfo=timezone.utc))
        await self.word("朋友", datetime(2026, 11, 9, 9, tzinfo=timezone.utc), user_id=2)
        self.assertEqual(await self.home(NOV_25), {
            "kind": "recap", "key": "month:2026-11", "period": "month",
            "start": "2026-11-01", "end": "2026-11-25",
            "days": 3, "lessons": 2, "xp": 20 + 20 + 10 + 15 + 35, "words": 1, "longest_streak": 2,
        })

    async def test_the_month_recap_is_gone_at_00_00_on_the_first(self):
        await self.xp([(date(2027, 1, 4), "lesson", 20), (date(2027, 1, 20), "voice", 5),
                       (date(2027, 1, 26), "lesson", 20)])
        self.assertIsNone(await self.home(date(2027, 1, 24)))
        found = await self.home(date(2027, 1, 31))
        self.assertEqual((found["key"], found["start"], found["end"], found["days"]),
                         ("month:2027-01", "2027-01-01", "2027-01-31", 3))
        self.assertIsNone(await self.home(date(2027, 2, 1)))

    async def test_one_day_studied_is_no_recap(self):
        await self.xp([(date(2026, 11, 9), "lesson", 20), (date(2026, 11, 10), "streak_goal", 35)])
        self.assertIsNone(await self.home(NOV_25))

    async def test_shown_once_it_opens_no_more_but_stays_as_the_badge_until_the_month_ends(self):
        await self.xp([(date(2026, 11, 8), "lesson", 20), (date(2026, 11, 9), "lesson", 20)])
        item = state()
        first = await self.state_at(NOV_25, item)
        self.assertEqual(first["moment"]["key"], "month:2026-11")
        self.assertEqual(first["recap_badge"], first["moment"])
        course_moments.acknowledge(item, "month:2026-11", "shown", card="intro")
        later = await self.state_at(date(2026, 11, 30), item)
        self.assertIsNone(later["moment"])
        self.assertEqual((later["recap_badge"]["key"], later["recap_badge"]["end"]), ("month:2026-11", "2026-11-30"))
        self.assertEqual(await self.state_at(date(2026, 12, 1), item), {"moment": None, "recap_badge": None})
        # Today's own moment goes first; the badge stays beside it.
        ignite = {"kind": "ignite", "key": "ignite:2026-11-26"}
        async with self.sessions() as session:
            both = await course_year_review.home_state(session, 1, state(), date(2026, 11, 26), ignite)
        self.assertIs(both["moment"], ignite)
        self.assertEqual(both["recap_badge"]["key"], "month:2026-11")

    async def test_december_has_the_year_in_review_not_a_month(self):
        await self.xp([(date(2026, 12, 22), "lesson", 20), (date(2026, 12, 23), "lesson", 20)])
        # Two December days but under three days in the year: nothing at all.
        self.assertEqual(await self.state_at(date(2026, 12, 28), state()), {"moment": None, "recap_badge": None})
        await self.xp([(date(2026, 4, 1), "lesson", 20)])
        year = {"kind": "year", "key": "year:2026", "year": 2026}
        self.assertEqual(await self.state_at(date(2026, 12, 28), state()), {"moment": year, "recap_badge": year})

    async def test_reports_ride_on_the_preferences_call_and_dedupe(self):
        async with self.sessions() as session:
            service = CourseMiniAppProfileService(session)
            for body in (
                {"moment": {"key": "week:2026-12-07", "action": "shown", "card": "intro"}},
                {"moment": {"key": "week:2026-12-07", "action": "shown", "card": "intro"}},
                {"moment": {"key": "week:2026-12-07", "action": "share", "card": "xp"}},
                {"moment": {"key": "week:2026-12-07", "action": "share", "card": "xp"}},
                {"moment": {"key": "week:2026-12-07", "action": "done", "card": "share"}},
            ):
                await apply_course_preferences(service, 1, CoursePreferencesUpdate.model_validate(body))
                await session.commit()
            rows = (await session.execute(select(CourseMiniAppEvent).where(
                CourseMiniAppEvent.event_name.in_(("moment_shown", "moment_completed")))
                .order_by(CourseMiniAppEvent.id))).scalars().all()
            facts = [(row.event_name, json.loads(row.payload_json or "{}")) for row in rows]
            item = await session.scalar(select(CourseMiniAppProfile).where(CourseMiniAppProfile.user_id == 1))
            self.assertTrue(course_moments.recap_shown(item, "week:2026-12-07"))
        self.assertEqual([(name, payload.get("action"), payload.get("card")) for name, payload in facts], [
            ("moment_shown", None, "intro"),
            ("moment_completed", "share", "xp"),
            ("moment_completed", "done", "share"),
        ])
        self.assertTrue(all(payload["kind"] == "recap" and payload["period"] == "week" for _, payload in facts))


class SQLiteRecapTests(RecapChecks, unittest.IsolatedAsyncioTestCase):
    postgres = False


@unittest.skipUnless(PG_URL, "SMART_REMINDER_TEST_DATABASE_URL is not set")
class PostgreSQLRecapTests(RecapChecks, unittest.IsolatedAsyncioTestCase):
    postgres = True


if __name__ == "__main__":
    unittest.main()
