"""ALR-06: the old Admin Mini App shows the course streak the learner sees.

The legacy bot daily-practice counter (``users.daily_practice_streak``) is a
separate bot feature and never reset on a missed day, so the admin card used
to show a different streak than the learner.
"""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.models.course_miniapp_profile import CourseMiniAppProfile
from app.db.models.user import User


class AdminCourseStreakSourceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from tests.test_main_imports import MainModuleImportTests
        self.main = MainModuleImportTests._import_main()
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:", poolclass=StaticPool)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        self.now = datetime.now(timezone.utc)
        # Learners at UTC+5 (Tashkent): their local day may differ from UTC.
        local_today = (self.now + timedelta(minutes=300)).date()
        async with self.sessions() as session:
            session.add_all([
                User(id=uid, telegram_id=1000 + uid, full_name=f"Learner {uid}", language="uz",
                     status="free", payment_status="none", created_at=self.now,
                     last_active_at=self.now - timedelta(minutes=uid), daily_practice_streak=9)
                for uid in (1, 2, 3, 4)
            ])
            session.add_all([
                # Studied today: the learner sees 4.
                CourseMiniAppProfile(user_id=1, current_streak=4, longest_streak=4,
                                     last_activity_date=local_today, timezone_offset_minutes=300),
                # Studied yesterday, not yet today: still 7.
                CourseMiniAppProfile(user_id=2, current_streak=7, longest_streak=7,
                                     last_activity_date=local_today - timedelta(days=1),
                                     timezone_offset_minutes=300),
                # Missed a whole day: the stored 12 is broken and the learner sees 0.
                CourseMiniAppProfile(user_id=3, current_streak=12, longest_streak=12,
                                     last_activity_date=local_today - timedelta(days=2),
                                     timezone_offset_minutes=300),
                # User 4 never opened the course: no profile.
            ])
            await session.commit()
        self.expected = {1: 4, 2: 7, 3: 0, 4: 0}
        self.patches = [
            patch.object(self.main, "async_session_maker", self.sessions),
            patch.object(self.main, "_admin_miniapp_user_id", return_value=777),
            patch.object(self.main, "_admin_auth_error", return_value=None),
            patch.object(self.main, "bot", SimpleNamespace(send_message=AsyncMock())),
            patch.object(self.main, "invalidate_block_cache", Mock()),
        ]
        for item in self.patches:
            item.start()
        app = FastAPI()
        app.add_api_route("/users/search", self.main.admin_miniapp_users_search, methods=["POST"])
        app.add_api_route("/users/detail", self.main.admin_miniapp_user_detail, methods=["POST"])
        self.client = AsyncClient(transport=ASGITransport(app=app), base_url="https://admin.test")

    async def asyncTearDown(self):
        await self.client.aclose()
        for item in reversed(self.patches):
            item.stop()
        await self.engine.dispose()

    async def _profile_count(self) -> int:
        async with self.sessions() as session:
            return int(await session.scalar(select(func.count(CourseMiniAppProfile.id))) or 0)

    async def test_user_list_cards_show_the_course_streak_not_the_bot_counter(self):
        response = await self.client.post("/users/search", json={"query": "learner"})
        self.assertEqual(response.status_code, 200, response.text)
        cards = {row["account_id"]: row["streak"] for row in response.json()["users"]}
        self.assertEqual(cards, self.expected)
        self.assertEqual(await self._profile_count(), 3, "an admin read must not create profiles")

    async def test_user_detail_shows_the_same_course_streak(self):
        for uid, streak in self.expected.items():
            with self.subTest(user_id=uid):
                response = await self.client.post("/users/detail", json={"user_id": uid})
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(response.json()["user"]["streak"], streak)
        self.assertEqual(await self._profile_count(), 3, "an admin read must not create profiles")

    async def test_list_card_and_learner_snapshot_agree(self):
        from app.services.course_gamification_service import CourseGamificationService
        response = await self.client.post("/users/search", json={"query": "learner"})
        cards = {row["account_id"]: row["streak"] for row in response.json()["users"]}
        async with self.sessions() as session:
            for uid in (1, 2, 3):
                user = await session.get(User, uid)
                snapshot = await CourseGamificationService(session).snapshot(user)
                with self.subTest(user_id=uid):
                    self.assertEqual(cards[uid], snapshot["streak"])

    async def test_shared_lookup_uses_one_read_and_does_not_create_missing_profiles(self):
        from sqlalchemy import event
        from app.services.course_gamification_service import CourseGamificationService

        statements = []

        def record(conn, cursor, statement, *args):
            statements.append(statement)

        event.listen(self.engine.sync_engine, "before_cursor_execute", record)
        try:
            async with self.sessions() as session:
                self.assertEqual(
                    await CourseGamificationService.visible_streaks_for_users(
                        session, [], now=self.now,
                    ), {},
                )
                self.assertEqual(statements, [])
                self.assertEqual(
                    await CourseGamificationService.visible_streaks_for_users(
                        session, [1, 2, 3, 4, 1], now=self.now,
                    ), {1: 4, 2: 7, 3: 0},
                )
        finally:
            event.remove(self.engine.sync_engine, "before_cursor_execute", record)
        self.assertEqual(len(statements), 1, statements)
        self.assertTrue(statements[0].lstrip().upper().startswith("SELECT "))
        self.assertEqual(await self._profile_count(), 3)

    async def test_search_reads_all_profiles_in_one_statement(self):
        statements: list[str] = []
        from sqlalchemy import event

        def record(conn, cursor, statement, *args):
            if "course_miniapp_profiles" in statement:
                statements.append(statement)

        event.listen(self.engine.sync_engine, "before_cursor_execute", record)
        try:
            response = await self.client.post("/users/search", json={"query": "learner"})
        finally:
            event.remove(self.engine.sync_engine, "before_cursor_execute", record)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(len(statements), 1, statements)


if __name__ == "__main__":
    unittest.main()
