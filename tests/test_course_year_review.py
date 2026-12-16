"""ALR-19: the year in review, counted from the learner's own rows only."""
import json
import os
import unittest
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy import select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.api.miniapp_preferences import (
    CoursePreferencesUpdate,
    MomentAck,
    apply_course_preferences,
    create_miniapp_preferences_router,
)
from app.db.base import Base
from app.db.models.course_miniapp_event import CourseMiniAppEvent
from app.db.models.course_miniapp_profile import CourseMiniAppProfile
from app.db.models.course_progress import CourseProgress
from app.db.models.course_word_mastery import CourseWordMastery
from app.db.models.course_xp_event import CourseXpEvent
from app.services import course_moments, course_year_review as review
from app.services.course_gamification_service import CourseGamificationService
from app.services.course_miniapp_profile_service import CourseMiniAppProfileService
from tests.test_android_course_api import _isolate_analytics_sessions, _user

PG_URL = os.environ.get("SMART_REMINDER_TEST_DATABASE_URL", "")


def state(**kwargs):
    base = {"moment_state": None, "streak_target_days": None}
    base.update(kwargs)
    return SimpleNamespace(**base)


class PureRuleTests(unittest.TestCase):
    def test_the_window_runs_from_20_december_to_31_december(self):
        # ALR-30 (owner 2026-12-15): the review is gone at 00:00 on 1 January.
        self.assertIsNone(review.review_year(date(2026, 12, 19)))
        self.assertEqual(review.review_year(date(2026, 12, 20)), 2026)
        self.assertEqual(review.review_year(date(2026, 12, 31)), 2026)
        self.assertIsNone(review.review_year(date(2027, 1, 1)))
        self.assertIsNone(review.review_year(date(2027, 1, 10)))
        self.assertIsNone(review.review_year(date(2026, 6, 1)))

    def test_level_labels_follow_the_course_names(self):
        self.assertEqual(review.level_label("hsk3"), "HSK 3")
        self.assertEqual(review.level_label("HSK4A"), "HSK 4 上")
        self.assertEqual(review.level_label("hsk4b"), "HSK 4 下")
        self.assertEqual(review.level_label("nhsk2"), "HSK 3.0 N2")
        self.assertIsNone(review.level_label(None))
        self.assertIsNone(review.level_label(""))

    def test_longest_run_counts_consecutive_days_only(self):
        days = [date(2026, 3, 1), date(2026, 3, 2), date(2026, 3, 4), date(2026, 3, 5), date(2026, 3, 6)]
        self.assertEqual(review.longest_run(days), 3)
        self.assertEqual(review.longest_run([]), 0)
        self.assertEqual(review.longest_run([date(2026, 1, 1)]), 1)

    def test_persona_is_the_streak_keeper_at_14_days_else_the_main_activity(self):
        self.assertEqual(review.persona({"lessons": 1}, 14), "streak")
        self.assertEqual(review.persona({"lessons": 2, "practice": 5, "voice": 1}, 13), "practice")
        self.assertEqual(review.persona({"lessons": 3, "practice": 3}, 2), "lessons")
        self.assertEqual(review.persona({"voice": 4}, 1), "voice")
        self.assertIsNone(review.persona({}, 0))

    def test_year_reports_are_once_only_and_name_their_card(self):
        item = state()
        self.assertFalse(course_moments.year_shown(item, 2026))
        shown = course_moments.acknowledge(item, "year:2026", "shown", card="intro")
        self.assertEqual([(f["event"], f["payload"]["kind"], f["payload"]["card"]) for f in shown],
                         [("moment_shown", "year", "intro")])
        self.assertTrue(course_moments.year_shown(item, 2026))
        self.assertFalse(course_moments.year_shown(item, 2027))
        self.assertEqual(course_moments.acknowledge(item, "year:2026", "shown"), [])
        share = course_moments.acknowledge(item, "year:2026", "share", card="xp")
        self.assertEqual([(f["event"], f["payload"]["action"], f["payload"]["card"], f["dedupe"]) for f in share],
                         [("moment_completed", "share", "xp", "share:xp")])
        done = course_moments.acknowledge(item, "year:2026", "done", card="share")
        self.assertEqual([(f["event"], f["dedupe"]) for f in done], [("moment_completed", "end")])

    def test_a_lost_shown_report_is_covered_by_the_first_later_report(self):
        item = state()
        facts = course_moments.acknowledge(item, "year:2026", "close", card="days")
        self.assertEqual([f["event"] for f in facts], ["moment_shown", "moment_completed"])
        self.assertTrue(course_moments.year_shown(item, 2026))

    def test_the_report_model_accepts_only_known_keys_actions_and_cards(self):
        self.assertEqual(MomentAck.model_validate({"key": "year:2026", "action": "share", "card": "xp"}).card, "xp")
        for body in (
            {"key": "year:26", "action": "shown"},
            {"key": "year:2026", "action": "share", "card": "gems"},
            {"key": "year:2026", "action": "delete"},
            {"key": "year:2026", "action": "shown", "extra": 1},
        ):
            with self.assertRaises(ValidationError):
                MomentAck.model_validate(body)


class TelegramRouteTests(unittest.IsolatedAsyncioTestCase):
    def client(self):
        @asynccontextmanager
        async def session():
            yield SimpleNamespace()

        app = FastAPI()
        app.include_router(create_miniapp_preferences_router(
            session_factory=session,
            settings_obj=SimpleNamespace(BOT_TOKEN="123:test"),
            profile_service_factory=lambda s: SimpleNamespace(),
        ))
        return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")

    async def test_unsigned_requests_are_refused(self):
        async with self.client() as client:
            response = await client.post("/api/v3/year-review")
        self.assertEqual((response.status_code, response.json()["error"]), (401, "invalid_telegram_init_data"))

    async def test_a_signed_learner_gets_their_own_review(self):
        found = {"year": 2026, "days": 4}
        with patch("app.api.miniapp_preferences.extract_verified_webapp_user_id", return_value=55), \
                patch("app.api.miniapp_preferences.UserRepository",
                      return_value=SimpleNamespace(get_by_telegram_id=AsyncMock(return_value=SimpleNamespace(id=9)))), \
                patch("app.services.course_year_review.review_for", AsyncMock(return_value=found)) as review_for:
            async with self.client() as client:
                response = await client.post("/api/v3/year-review", headers={"X-Telegram-Init-Data": "signed"})
        self.assertEqual(response.json(), {"ok": True, "review": found})
        self.assertEqual(review_for.await_args.args[1], 9)
        self.assertEqual(response.headers["cache-control"], "no-store")

    async def test_an_unknown_learner_is_sent_to_start_first(self):
        with patch("app.api.miniapp_preferences.extract_verified_webapp_user_id", return_value=55), \
                patch("app.api.miniapp_preferences.UserRepository",
                      return_value=SimpleNamespace(get_by_telegram_id=AsyncMock(return_value=None))):
            async with self.client() as client:
                response = await client.post("/api/v3/year-review", headers={"X-Telegram-Init-Data": "signed"})
        self.assertEqual((response.status_code, response.json()["error"]), (403, "access_start_first"))


class ReviewChecks:
    postgres = False

    async def asyncSetUp(self):
        self.admin = None
        if self.postgres:
            url = make_url(PG_URL)
            if (url.drivername != "postgresql+asyncpg" or url.host not in {"127.0.0.1", "localhost", "::1"}
                    or not (url.database or "").startswith("smart_reminder_qa") or url.query):
                raise RuntimeError("Use a loopback disposable smart_reminder_qa database")
            self.schema = "course_year_review_" + uuid4().hex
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
            session.add(_user(1, 1001, "Year"))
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

    async def word(self, zh, created, *, skill="recognition", user_id=1):
        async with self.sessions() as session:
            session.add(CourseWordMastery(
                user_id=user_id, skill=skill, zh=zh, box=1, due_on=created.date(),
                last_result_at=created, created_at=created, updated_at=created))
            await session.commit()

    async def build(self, year=2026, offset=0):
        async with self.sessions() as session:
            return await review.build(session, 1, year, timezone_offset_minutes=offset)

    async def test_every_number_comes_from_the_learners_own_rows(self):
        await self.xp([
            (date(2026, 3, 1), "lesson", 20), (date(2026, 3, 2), "lesson", 20),
            (date(2026, 3, 2), "training", 10), (date(2026, 3, 3), "test", 15),
            (date(2026, 5, 9), "voice", 5),
            # A bonus adds XP but is no day studied.
            (date(2026, 3, 9), "streak_goal", 35),
            # Other years and other learners are not counted.
            (date(2025, 12, 31), "lesson", 20), (date(2027, 1, 1), "lesson", 20),
        ])
        await self.xp([(date(2026, 4, 1), "lesson", 99)], user_id=2)
        await self.word("你好", datetime(2026, 2, 1, 9, tzinfo=timezone.utc))
        await self.word("你好", datetime(2026, 2, 1, 9, tzinfo=timezone.utc), skill="pronunciation")
        await self.word("谢谢", datetime(2026, 7, 1, 9, tzinfo=timezone.utc))
        await self.word("再见", datetime(2025, 7, 1, 9, tzinfo=timezone.utc))
        await self.word("朋友", datetime(2026, 7, 1, 9, tzinfo=timezone.utc), user_id=2)
        async with self.sessions() as session:
            session.add(CourseProgress(user_id=1, level="hsk4a"))
            await session.commit()

        facts = await self.build()
        self.assertEqual(facts, {
            "year": 2026, "key": "year:2026", "days": 4, "lessons": 2,
            "xp": 20 + 20 + 10 + 15 + 5 + 35, "words": 2, "longest_streak": 3,
            "level": "HSK 4 上", "top_month": 3, "persona": "lessons",  # two lessons tie two practices
        })

    async def test_a_new_learner_gets_zeros_not_estimates(self):
        facts = await self.build()
        self.assertEqual((facts["days"], facts["lessons"], facts["xp"], facts["words"], facts["longest_streak"]),
                         (0, 0, 0, 0, 0))
        self.assertEqual((facts["level"], facts["top_month"], facts["persona"]), (None, None, None))

    async def test_words_follow_the_learners_own_new_year(self):
        # 31 Dec 23:30 in UTC is already 1 January in Tashkent (UTC+5).
        await self.word("新年", datetime(2026, 12, 31, 23, 30, tzinfo=timezone.utc))
        await self.word("旧年", datetime(2025, 12, 31, 20, 0, tzinfo=timezone.utc))
        self.assertEqual((await self.build(offset=0))["words"], 1)
        self.assertEqual((await self.build(offset=300))["words"], 1)
        self.assertEqual((await self.build(2027, offset=300))["words"], 1)

    async def test_fourteen_days_in_a_row_make_the_streak_keeper(self):
        start = date(2026, 6, 1)
        await self.xp([(start + timedelta(days=n), "voice", 5) for n in range(14)])
        facts = await self.build()
        self.assertEqual((facts["longest_streak"], facts["persona"]), (14, "streak"))

    async def home(self, day, current=None, item=None):
        async with self.sessions() as session:
            return await review.home_moment(session, 1, item or state(), day, current)

    async def test_the_home_offers_the_review_in_its_window_after_three_days(self):
        await self.xp([(date(2026, 4, 1), "lesson", 20), (date(2026, 4, 2), "lesson", 20),
                       (date(2026, 4, 3), "streak_goal", 35)])
        self.assertIsNone(await self.home(date(2026, 12, 21)))
        await self.xp([(date(2026, 4, 5), "test", 15)])
        self.assertEqual(await self.home(date(2026, 12, 21)), {"kind": "year", "key": "year:2026", "year": 2026})
        self.assertEqual((await self.home(date(2026, 12, 31)))["key"], "year:2026")
        self.assertIsNone(await self.home(date(2026, 12, 19)))
        self.assertIsNone(await self.home(date(2027, 1, 1)))
        # Today's ignition goes first; a review already shown is not offered again.
        ignite = {"kind": "ignite", "key": "ignite:2026-12-21"}
        self.assertIs(await self.home(date(2026, 12, 21), current=ignite), ignite)
        item = state()
        course_moments.acknowledge(item, "year:2026", "shown")
        self.assertIsNone(await self.home(date(2026, 12, 22), item=item))

    async def test_the_badge_stays_for_the_whole_window_after_the_review_was_shown(self):
        await self.xp([(date(2026, 4, 1), "lesson", 20), (date(2026, 4, 2), "lesson", 20),
                       (date(2026, 4, 5), "test", 15)])
        item = state()
        async with self.sessions() as session:
            first = await review.home_state(session, 1, item, date(2026, 12, 20), None)
            offer = {"kind": "year", "key": "year:2026", "year": 2026}
            self.assertEqual(first, {"moment": offer, "recap_badge": offer})
            course_moments.acknowledge(item, "year:2026", "shown")
            # Shown once: it no longer opens by itself but stays on the map.
            self.assertEqual(await review.home_state(session, 1, item, date(2026, 12, 31), None),
                             {"moment": None, "recap_badge": offer})
            # Gone at 00:00 on 1 January; December has no monthly recap.
            self.assertEqual(await review.home_state(session, 1, item, date(2027, 1, 1), None),
                             {"moment": None, "recap_badge": None})
            self.assertEqual((await review.home_state(session, 1, item, date(2026, 12, 26), None))["recap_badge"],
                             offer)

    async def test_review_for_reads_today_in_the_learners_time_and_stores_nothing(self):
        await self.xp([(date(2026, 4, 1), "lesson", 20)])
        async with self.sessions() as session:
            with patch.object(CourseGamificationService, "_local_day", return_value=date(2026, 7, 1)):
                self.assertIsNone(await review.review_for(session, 1))
            with patch.object(CourseGamificationService, "_local_day", return_value=date(2027, 1, 2)):
                self.assertIsNone(await review.review_for(session, 1))
            with patch.object(CourseGamificationService, "_local_day", return_value=date(2026, 12, 28)):
                facts = await review.review_for(session, 1)
            self.assertEqual((facts["year"], facts["days"]), (2026, 1))
            self.assertIsNone(await session.scalar(select(CourseMiniAppProfile.id)))

    async def test_reports_ride_on_the_preferences_call_and_dedupe(self):
        async with self.sessions() as session:
            service = CourseMiniAppProfileService(session)
            for body in (
                {"moment": {"key": "year:2026", "action": "shown", "card": "intro"}},
                {"moment": {"key": "year:2026", "action": "shown", "card": "intro"}},
                {"moment": {"key": "year:2026", "action": "share", "card": "xp"}},
                {"moment": {"key": "year:2026", "action": "share", "card": "xp"}},
                {"moment": {"key": "year:2026", "action": "share", "card": "words"}},
                {"moment": {"key": "year:2026", "action": "done", "card": "share"}},
                {"moment": {"key": "year:2026", "action": "close", "card": "share"}},
            ):
                await apply_course_preferences(service, 1, CoursePreferencesUpdate.model_validate(body))
                await session.commit()
            rows = (await session.execute(select(CourseMiniAppEvent).where(
                CourseMiniAppEvent.event_name.in_(("moment_shown", "moment_completed")))
                .order_by(CourseMiniAppEvent.id))).scalars().all()
            facts = [(row.event_name, json.loads(row.payload_json or "{}")) for row in rows]
            item = await session.scalar(select(CourseMiniAppProfile).where(CourseMiniAppProfile.user_id == 1))
            self.assertTrue(course_moments.year_shown(item, 2026))
        self.assertEqual([(name, payload.get("action"), payload.get("card")) for name, payload in facts], [
            ("moment_shown", None, "intro"),
            ("moment_completed", "share", "xp"),
            ("moment_completed", "share", "words"),
            ("moment_completed", "done", "share"),
        ])
        self.assertTrue(all(payload["kind"] == "year" for _, payload in facts))


class SQLiteReviewTests(ReviewChecks, unittest.IsolatedAsyncioTestCase):
    postgres = False


@unittest.skipUnless(PG_URL, "SMART_REMINDER_TEST_DATABASE_URL is not set")
class PostgreSQLReviewTests(ReviewChecks, unittest.IsolatedAsyncioTestCase):
    postgres = True


if __name__ == "__main__":
    unittest.main()
