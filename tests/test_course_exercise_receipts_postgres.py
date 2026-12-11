"""Real locks, migration DDL and commit visibility for neutral receipts."""
import asyncio
import importlib.util
import os
import unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import func, inspect, select, text

from app.db.models.course_exercise_receipt import CourseExerciseReceipt as Receipt
from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.db.models.user import User
from app.services import course_exercise_receipt_service as receipts
from app.services.course_learning_loop_service import EXPERIMENT_ID
from tests import test_course_learning_loop_postgres as pg
from tests import test_course_exercise_receipts as fixture
from tests.test_course_learning_loop_service import STAMP


async def enrolled_schema(case):
    """A fresh schema with users 1 and 2 enrolled in `ab` on Android."""
    await pg.LearningLoopPostgresTests.asyncSetUp(case)
    case.stamp, case.clock = STAMP, 0.0
    case.cache = receipts.LearningLoopModeCache(clock=lambda: case.clock)
    async with case.sessions() as db:
        from app.services.course_learning_loop_service import CourseLearningLoopService
        for uid in (1, 2):
            user = await db.get(User, uid)
            user.status, user.payment_status, user.end_date = "active", "approved", STAMP+timedelta(days=365)
            user.language = "uz"
            await CourseLearningLoopService(db).resolve_map(user, client="android", capability=EXPERIMENT_ID, now=STAMP)
        await db.commit()


@unittest.skipUnless(pg.URL, "requires isolated local analytics test PostgreSQL")
class ProbePolicyPostgresTests(fixture.ProbePolicyTests):
    """The probe windows (GROUP BY/HAVING on receipt time) and unseen checks on real PostgreSQL (4.1)."""
    asyncTearDown = pg.LearningLoopPostgresTests.asyncTearDown

    async def asyncSetUp(self):
        await enrolled_schema(self)


@unittest.skipUnless(pg.URL, "requires isolated local analytics test PostgreSQL")
class ReceiptPostgresTests(unittest.IsolatedAsyncioTestCase):
    asyncTearDown = pg.LearningLoopPostgresTests.asyncTearDown
    service = fixture.ReceiptTests.service
    issue = fixture.ReceiptTests.issue
    act = fixture.ReceiptTests.act

    async def asyncSetUp(self):
        # Receipt mechanics on fixture items; the frozen probe policy itself
        # runs on real PostgreSQL in ProbePolicyPostgresTests.
        policy = patch.object(receipts, "probe_admissible", AsyncMock(return_value=True))
        policy.start()
        self.addCleanup(policy.stop)
        await enrolled_schema(self)

    async def test_uncommitted_receipt_and_facts_are_invisible_retry_rereads_one_winner(self):
        request = str(uuid4())
        async with self.sessions() as first:
            result = await self.service(first).issue(await first.get(User, 1), request_id=request,
                level="hsk1", lesson_order=1, language="uz", item_id="greeting.1",
                purpose="probe_immediate", client="android", capability=EXPERIMENT_ID)
            async with self.sessions() as observer:
                self.assertEqual(await observer.scalar(select(func.count()).select_from(Receipt)), 0)
                self.assertEqual(await observer.scalar(select(func.count()).select_from(Event).where(Event.event_name.like("learning_loop_receipt_%"))), 0)
            other = asyncio.create_task(self.issue(request_id=request))
            try:
                await asyncio.sleep(.1)
                self.assertFalse(other.done())
                await first.commit()
                self.assertEqual(await asyncio.wait_for(other, 5), result)
            finally:
                if not other.done():
                    await first.rollback()
                    await other
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(Receipt)), 1)
            self.assertEqual(await db.scalar(select(func.count()).select_from(Event).where(Event.event_name == "learning_loop_receipt_issued")), 1)

    async def test_reveal_answer_race_and_answer_reveal_race_have_one_frozen_first_verdict(self):
        for reveal_first in (True, False):
            with self.subTest(reveal_first=reveal_first):
                uid = 1 if reveal_first else 2
                rid = (await self.issue(uid=uid))["receipt"]["id"]
                await self.act("start", rid, uid=uid)
                async with self.sessions() as first:
                    service = self.service(first)
                    user = await first.get(User, uid)
                    args = dict(receipt_id=rid, purpose="probe_immediate", client="android")
                    if reveal_first:
                        await service.reveal(user, **args)
                        other = asyncio.create_task(self.act("answer", rid, uid=uid, answer=0))
                    else:
                        verdict = await service.answer(user, **args, answer=0)
                        other = asyncio.create_task(self.act("reveal", rid, uid=uid))
                    try:
                        await asyncio.sleep(.1)
                        self.assertFalse(other.done())
                        await first.commit()
                        result = await asyncio.wait_for(other, 5)
                        if reveal_first:
                            verdict = result
                        self.assertEqual(verdict["unaided"], not reveal_first)
                        self.assertEqual(verdict["verified"], not reveal_first)
                        self.assertEqual(await self.act("answer", rid, uid=uid, answer=0), verdict)
                    finally:
                        if not other.done():
                            await first.rollback()
                            await other

    async def test_migration_upgrade_matches_model_and_populated_downgrade_refuses(self):
        spec = importlib.util.spec_from_file_location("receipt_migration",
            Path(__file__).resolve().parents[1] / "alembic/versions/0164_course_exercise_receipts.py")
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)
        def ddl(connection, action):
            with Operations.context(MigrationContext.configure(connection)):
                getattr(migration, action)()
        async with self.engine.begin() as conn:
            await conn.run_sync(lambda con: ddl(con, "downgrade"))
            await conn.run_sync(lambda con: ddl(con, "upgrade"))
            columns = await conn.run_sync(lambda con: {value["name"] for value in inspect(con).get_columns(Receipt.__tablename__)})
            self.assertEqual(columns, set(Receipt.__table__.columns.keys()))
            indexes = await conn.run_sync(lambda con: {value["name"] for value in inspect(con).get_indexes(Receipt.__tablename__)})
            self.assertTrue({"ix_course_receipt_expiry", "uq_course_receipt_open", "uq_course_receipt_request"} <= indexes)
        rid = (await self.issue())["receipt"]["id"]
        with self.assertRaisesRegex(RuntimeError, "Refusing populated"):
            async with self.engine.begin() as conn:
                await conn.run_sync(lambda con: ddl(con, "downgrade"))
        async with self.sessions() as db:
            self.assertIsNotNone(await db.get(Receipt, rid))
            # The FK independently protects non-repository account deletion.
            await db.execute(text("DELETE FROM users WHERE id=1"))
            await db.commit()
            self.assertIsNone(await db.get(Receipt, rid, populate_existing=True))
