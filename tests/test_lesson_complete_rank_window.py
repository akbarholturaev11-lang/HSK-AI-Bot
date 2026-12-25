"""NXT-001 4.1: lesson completion reads the rank and its neighbours, not the whole league.

`CourseGamificationService.rank_window` must give exactly what the full
`leaderboard` gives for the user: the same rank, the same rank-up decision and
the same neighbour rows, for leagues of 1, 5 and 500 learners with ties. The
completion route must use it and never read every learner.

SQLite runs always. Set PWA_PARITY_TEST_DATABASE_URL to repeat every check on
real PostgreSQL in a disposable schema.
"""
import json
import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import event, select, text, update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

import app.main as main
from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.models.course_miniapp_profile import CourseMiniAppProfile
from app.db.models.course_progress import CourseProgress
from app.db.models.course_xp_event import CourseXpEvent
from app.db.models.user import User
from app.services.course_gamification_service import CourseGamificationService
from app.services.course_lesson_completion_proof import issue_lesson_completion_proof

PG_URL = os.environ.get("PWA_PARITY_TEST_DATABASE_URL", "")
TARGET = 1  # the learner who completes lessons; starts at the bottom


class RankWindowChecks:
    postgres = False

    engine = None

    async def asyncTearDown(self):
        await self.drop()

    async def drop(self):
        if self.engine is None:
            return
        if self.postgres:
            async with self.engine.begin() as connection:
                await connection.execute(text("DROP SCHEMA IF EXISTS " + self.schema + " CASCADE"))
        await self.engine.dispose()
        self.engine = None

    async def fresh(self):
        """A new empty database, so nothing from an earlier league (completions,
        achievements, analytics) changes what the next completion writes."""
        await self.drop()
        if self.postgres:
            self.schema = "rank_window_" + uuid4().hex
            self.engine = create_async_engine(
                PG_URL, connect_args={"server_settings": {"search_path": self.schema}})
            async with self.engine.begin() as connection:
                await connection.execute(text("CREATE SCHEMA " + self.schema))
        else:
            self.engine = create_async_engine("sqlite+aiosqlite:///:memory:", poolclass=StaticPool)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)

    async def league(self, size):
        """A fresh database with `size` learners. Weekly XP repeats in steps of 20,
        so many tie; every seventh learner has no XP this week, and every eleventh
        has no progress row."""
        await self.fresh()
        today = datetime.now(timezone.utc).date()
        week = today - timedelta(days=today.weekday())
        async with self.sessions() as session:
            end = datetime.now(timezone.utc) + timedelta(days=30)
            for uid in range(1, size + 1):
                paid = uid == TARGET or uid % 5 == 0
                session.add(User(id=uid, telegram_id=50_000 + uid, full_name=f"Learner {uid}",
                                 language="uz", level="hsk1", status="active" if paid else "free",
                                 payment_status="paid" if paid else None,
                                 end_date=end if paid else None))
            await session.flush()
            events = []
            for uid in range(1, size + 1):
                session.add(CourseMiniAppProfile(user_id=uid, xp_total=37 * uid, timezone_offset_minutes=0,
                                                 display_name=None if uid % 3 else f"Name {uid}"))
                if uid % 11:
                    session.add(CourseProgress(user_id=uid, level="hsk1",
                                               completed_lessons_count=0 if uid == TARGET else uid % 9,
                                               current_step="intro", waiting_for="none"))
                if uid != TARGET and uid % 7:
                    events.append(dict(user_id=uid, activity_type="lesson", activity_ref=f"seed:{uid}",
                                       xp=20 * (uid % 4), activity_date=week, week_start=week))
            await session.flush()
            if events:
                await session.execute(CourseXpEvent.__table__.insert(), events)
            await session.commit()

    async def full(self, session, uid):
        """What the old completion code read: the whole leaderboard and its slice."""
        user = await session.get(User, uid)
        board = await CourseGamificationService(session).leaderboard(user)
        rows = board["leaderboard"]
        mine = next(i for i, row in enumerate(rows) if row["is_current_user"])
        return board["rank"], rows[max(0, mine - 1):mine + 2]

    async def test_rank_and_neighbours_match_the_full_leaderboard(self):
        for size in (1, 5, 500):
            await self.league(size)
            for uid in sorted({1, 2, 7, 11, size // 2, size - 1, size} & set(range(1, size + 1))):
                with self.subTest(size=size, user=uid):
                    async with self.sessions() as session:
                        expected_rank, expected_rows = await self.full(session, uid)
                        user = await session.get(User, uid)
                        service = CourseGamificationService(session)
                        self.assertEqual(await service.rank_window(user), (expected_rank, []))
                        self.assertEqual(await service.rank_window(user, neighbours=True),
                                         (expected_rank, expected_rows))

    async def test_rank_up_decision_and_board_match_across_an_award(self):
        for size in (1, 5, 500):
            await self.league(size)
            for step in range(3):
                with self.subTest(size=size, award=step):
                    async with self.sessions() as session:
                        user = await session.get(User, TARGET)
                        service = CourseGamificationService(session)
                        old_before, _ = await self.full(session, TARGET)
                        new_before, _ = await service.rank_window(user)
                        await service.award(user, activity_type="lesson",
                                            activity_ref=f"climb:{size}:{step}", base_xp=40, level="hsk1")
                        old_after, old_rows = await self.full(session, TARGET)
                        new_after, new_rows = await service.rank_window(user, neighbours=True)
                        await session.commit()
                    self.assertEqual((new_before, new_after), (old_before, old_after))
                    self.assertEqual(0 < new_after < new_before, 0 < old_after < old_before)
                    self.assertEqual(new_rows, old_rows)
            if size > 1:
                self.assertLess(old_after, size, "the learner climbed past tied learners")

    async def test_rank_window_records_the_first_known_rank_like_leaderboard(self):
        await self.league(5)
        async with self.sessions() as session:
            user = await session.get(User, 3)
            rank, _ = await CourseGamificationService(session).rank_window(user)
            await session.commit()
        async with self.sessions() as session:
            stored = (await session.execute(
                select(CourseMiniAppProfile.last_known_rank).where(CourseMiniAppProfile.user_id == 3)
            )).scalar_one()
        self.assertGreater(rank, 0)
        self.assertEqual(stored, rank)

    async def test_a_finished_lesson_can_be_studied_again_through_the_route(self):
        await self.league(2)
        self.assertEqual((await self.complete(1))[0]["gamification"]["streak"], 1)
        retry, _, _ = await self.complete(1)
        self.assertEqual((retry["duplicate"], retry["gamification"]["awarded_xp"]), (True, 0))
        async with self.sessions() as session:
            long_ago = datetime.now(timezone.utc) - timedelta(days=9)
            await session.execute(update(CourseXpEvent).where(CourseXpEvent.user_id == TARGET).values(
                created_at=long_ago, activity_date=long_ago.date()))
            await session.execute(update(CourseMiniAppProfile).where(CourseMiniAppProfile.user_id == TARGET).values(
                last_activity_date=long_ago.date()))
            await session.commit()
        again, _, reads = await self.complete(1)
        self.assertEqual((again["duplicate"], again["completed_lessons_count"], reads), (False, 1, []))
        self.assertEqual((again["gamification"]["awarded_xp"], again["gamification"]["streak_updated"]), (10, True))

    async def complete(self, order):
        """One real V3 completion, as the Telegram route runs it.

        Returns the body, the statement count of the whole completion and, for
        each rank read, (neighbours, statements it issued, rows it returned)."""
        statements, reads = [], []
        original = CourseGamificationService.rank_window

        def count(conn, cursor, statement, parameters, context, executemany):
            statements.append(statement)

        async def rank_window(service, user, **kwargs):
            start = len(statements)
            rank, board = await original(service, user, **kwargs)
            reads.append((kwargs.get("neighbours", False), len(statements) - start, len(board)))
            return rank, board

        async with self.sessions() as session:
            user = await main.UserRepository(session).get_by_telegram_id_for_update(50_000 + TARGET)
            payload = {"lesson_id": order, "level": "hsk1", "mistakes": [],
                       "completion_proof": issue_lesson_completion_proof(
                           user_id=TARGET, level="hsk1", lesson_order=order, secret=main.settings.BOT_TOKEN)}
            event.listen(self.engine.sync_engine, "before_cursor_execute", count)
            try:
                with patch.object(CourseGamificationService, "leaderboard",
                                  side_effect=AssertionError("lesson completion read the whole league")), \
                     patch.object(CourseGamificationService, "rank_window", rank_window):
                    response = await main._v3_complete_lesson_for_canonical_actor(
                        session, user, payload, lesson_order=order, lesson_session_id=None,
                        lesson_mistakes=[], telegram_id=50_000 + TARGET, analytics_client="telegram")
            finally:
                event.remove(self.engine.sync_engine, "before_cursor_execute", count)
        self.assertEqual(response.status_code, 200)
        return json.loads(response.body), len(statements), reads

    async def test_completion_reads_only_the_rank_window_and_keeps_the_celebration(self):
        totals = {}
        for size in (5, 500):
            await self.league(size)
            async with self.sessions() as session:
                expected_before, _ = await self.full(session, TARGET)
            body, total, reads = await self.complete(1)
            async with self.sessions() as session:
                expected_after, expected_rows = await self.full(session, TARGET)
            rank_up = 0 < expected_after < expected_before
            with self.subTest(size=size):
                self.assertTrue(body["ok"])
                self.assertEqual((body["rank_before"], body["rank_after"]), (expected_before, expected_after))
                self.assertEqual(body["rank_up_board"], expected_rows if rank_up else [])
                if size == 500:
                    self.assertTrue(rank_up, "the fixture must exercise the rank-up board")
                    self.assertEqual(len(body["rank_up_board"]), 3)
                # The query guard: one read before the award, one with the
                # neighbours after it, each at most three statements and three
                # rows, whatever the league size.
                self.assertEqual([neighbours for neighbours, _, _ in reads], [False, True])
                for _, issued, rows in reads:
                    self.assertLessEqual(issued, 3)
                    self.assertLessEqual(rows, 3)
            totals[size] = total
        self.assertEqual(totals[5], totals[500], "the completion's statement count must not grow with the league")


class SQLiteRankWindowTests(RankWindowChecks, unittest.IsolatedAsyncioTestCase):
    pass


@unittest.skipUnless(PG_URL.startswith("postgresql+asyncpg://"), "PWA_PARITY_TEST_DATABASE_URL not set")
class PostgreSQLRankWindowTests(RankWindowChecks, unittest.IsolatedAsyncioTestCase):
    postgres = True


if __name__ == "__main__":
    unittest.main()
