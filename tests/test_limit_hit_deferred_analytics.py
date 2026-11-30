import asyncio
import os
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.models.conversion_funnel_event import ConversionFunnelEvent
from app.db.models.user import User
from app.repositories.user_repo import UserRepository
from app.services.entitlements import actions as A
from app.services.entitlements.engine import (
    EntitlementEngine,
    _PENDING_LIMIT_HIT_TASKS,
)
from app.services.entitlements.lesson_access import LessonAccessService

PG_URL = os.environ.get("PWA_PARITY_TEST_DATABASE_URL", "")


class DeferredLimitHitTelemetryTests(unittest.IsolatedAsyncioTestCase):
    async def test_slow_write_finishes_after_user_facing_deadline(self):
        done = asyncio.Event()
        cancelled = False
        written = []

        async def slow_record_once(**kwargs):
            nonlocal cancelled
            try:
                await asyncio.sleep(0.03)
                written.append(kwargs)
                done.set()
                return True
            except asyncio.CancelledError:
                cancelled = True
                raise

        with patch(
            "app.services.entitlements.engine.LIMIT_HIT_ANALYTICS_TIMEOUT_SECONDS",
            0.001,
        ), patch(
            "app.services.entitlements.engine.ConversionFunnelService"
        ) as service:
            service.return_value.record_once = AsyncMock(side_effect=slow_record_once)
            await EntitlementEngine(None)._record_limit_hit(
                SimpleNamespace(id=42, telegram_id=None), "practice.recognition"
            )
            self.assertFalse(done.is_set())
            await asyncio.wait_for(done.wait(), timeout=1)

        self.assertFalse(cancelled)
        self.assertEqual(len(written), 1)
        self.assertEqual(written[0]["event_name"], "limit_hit")
        self.assertEqual(written[0]["user_id"], 42)

    async def test_background_write_has_hard_timeout(self):
        cancelled = asyncio.Event()

        async def never_finishes(**kwargs):
            try:
                await asyncio.sleep(5)
            except asyncio.CancelledError:
                cancelled.set()
                raise

        with patch(
            "app.services.entitlements.engine.LIMIT_HIT_ANALYTICS_TIMEOUT_SECONDS",
            0.001,
        ), patch(
            "app.services.entitlements.engine.LIMIT_HIT_ANALYTICS_WRITE_TIMEOUT_SECONDS",
            0.02,
        ), patch(
            "app.services.entitlements.engine.ConversionFunnelService"
        ) as service:
            service.return_value.record_once = AsyncMock(side_effect=never_finishes)
            await EntitlementEngine(None)._record_limit_hit(
                SimpleNamespace(id=43, telegram_id=None), "lesson.start"
            )
            await asyncio.wait_for(cancelled.wait(), timeout=1)
            await asyncio.sleep(0)
        self.assertFalse(any(task.done() is False for task in _PENDING_LIMIT_HIT_TASKS))

    async def test_backlog_cap_does_not_block_limit_decision(self):
        with patch(
            "app.services.entitlements.engine.LIMIT_HIT_ANALYTICS_MAX_PENDING", 0
        ), patch(
            "app.services.entitlements.engine.ConversionFunnelService"
        ) as service:
            await EntitlementEngine(None)._record_limit_hit(
                SimpleNamespace(id=44, telegram_id=None), "lesson.start"
            )
            service.assert_not_called()

    def test_lesson_start_records_limit_hit_in_its_own_transaction(self):
        # _start_lesson_for_user commits after every decision, so a denial's
        # limit_hit lands with that commit (NXT-001 4.2).
        source = Path("app/api/miniapp_entitlements.py").read_text(encoding="utf-8")
        body = source.split("async def _start_lesson_for_user(", 1)[1].split("@router.post", 1)[0]
        consume = body.split("consume=True,", 1)[1]
        self.assertTrue(consume.lstrip().startswith("limit_hit_in_transaction=True,"))
        self.assertIn("await session.commit()", consume)


@unittest.skipUnless(PG_URL.startswith("postgresql+asyncpg://"), "PWA_PARITY_TEST_DATABASE_URL not set")
class LessonStartLimitHitPostgreSQLTests(unittest.IsolatedAsyncioTestCase):
    """NXT-001 4.2: a denied lesson start must not wait for its limit_hit write.

    The start locks the user's row. On a second connection the limit_hit row,
    which references that user, waits for the lock until the start commits,
    so every denied start spent the whole 350 ms budget for nothing. In the
    start's own transaction it lands with the commit, once a day, even for two
    denied starts at the same moment.
    """

    async def asyncSetUp(self):
        self.schema = "limit_hit_" + uuid4().hex
        self.engine = create_async_engine(
            PG_URL, connect_args={"server_settings": {"search_path": self.schema}})
        async with self.engine.begin() as connection:
            await connection.execute(text("CREATE SCHEMA " + self.schema))
            await connection.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.sessions() as session:
            for uid in (1, 2):
                session.add(User(id=uid, telegram_id=7000 + uid, full_name="Learner",
                                 language="uz", level="hsk1", status="free"))
            await session.commit()

    async def asyncTearDown(self):
        if _PENDING_LIMIT_HIT_TASKS:
            await asyncio.wait(set(_PENDING_LIMIT_HIT_TASKS), timeout=5)
        async with self.engine.begin() as connection:
            await connection.execute(text("DROP SCHEMA IF EXISTS " + self.schema + " CASCADE"))
        await self.engine.dispose()

    async def start(self, telegram_id, order):
        """One start as `_start_lesson_for_user` runs it: lock, decide, commit."""
        async with self.sessions() as session:
            user = await UserRepository(session).get_by_telegram_id_for_update(telegram_id)
            started = time.perf_counter()
            result = await LessonAccessService(session).status(
                user, level="hsk1", lesson_order=order, completed=order - 1, consume=True,
                limit_hit_in_transaction=True)
            elapsed = time.perf_counter() - started
            await session.commit()
        return result, elapsed

    async def first_denied_order(self, telegram_id):
        for order in range(1, 11):
            result, elapsed = await self.start(telegram_id, order)
            if not result["allowed"]:
                return order, result, elapsed
        self.fail("the free lesson limit must be reached")

    async def hits(self):
        async with self.sessions() as session:
            rows = (await session.execute(
                select(ConversionFunnelEvent).where(ConversionFunnelEvent.event_name == "limit_hit")
                .order_by(ConversionFunnelEvent.user_id)
            )).scalars().all()
        return [(row.user_id, row.telegram_id, row.source.split(":")[0]) for row in rows]

    async def test_a_denied_start_returns_at_once_and_records_limit_hit_once(self):
        # A long budget makes any wait on the second connection unmistakable.
        with patch("app.services.conversion_funnel_service.async_session_maker", self.sessions), \
             patch("app.services.entitlements.engine.LIMIT_HIT_ANALYTICS_TIMEOUT_SECONDS", 3):
            order, result, elapsed = await self.first_denied_order(7001)
            self.assertEqual(result["error"], "free_feature_limit_reached")
            self.assertLess(elapsed, 1.0)
            self.assertFalse(_PENDING_LIMIT_HIT_TASKS)
            # Recorded with the commit, before the response.
            self.assertEqual(await self.hits(), [(1, 7001, A.LESSON_START)])
            again, _ = await self.start(7001, order)
            self.assertFalse(again["allowed"])
        self.assertEqual(await self.hits(), [(1, 7001, A.LESSON_START)])

    async def test_two_denied_starts_at_once_record_one_limit_hit(self):
        with patch("app.services.conversion_funnel_service.async_session_maker", self.sessions):
            order, _, _ = await self.first_denied_order(7002)
            async with self.sessions() as session:
                await session.execute(text("DELETE FROM conversion_funnel_events"))
                await session.commit()
            results = await asyncio.gather(self.start(7002, order), self.start(7002, order))
        self.assertEqual([result["allowed"] for result, _ in results], [False, False])
        self.assertEqual(await self.hits(), [(2, 7002, A.LESSON_START)])

if __name__ == "__main__":
    unittest.main()
