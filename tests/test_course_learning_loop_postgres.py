"""Real commit visibility, first-enrollment contention and OFF fencing."""
import asyncio
import os
import unittest
from datetime import timedelta
from uuid import uuid4

from sqlalchemy import func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.base import Base
from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.db.models.user import User
from app.services.course_learning_loop_service import (
    ASSIGNED_EVENT, ASSIGNMENT_KEY, EXPERIMENT_ID, Assignment, CourseLearningLoopService, assignment_bucket,
)
from tests.test_course_learning_loop_service import STAMP

URL = os.environ.get("LEARNING_LOOP_TEST_DATABASE_URL") or os.environ.get("ANALYTICS_TEST_DATABASE_URL", "")


@unittest.skipUnless(URL, "requires isolated local LEARNING_LOOP_TEST_DATABASE_URL")
class LearningLoopPostgresTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        parsed = make_url(URL)
        if parsed.host != "127.0.0.1" or "_test" not in (parsed.database or ""):
            raise RuntimeError("learning loop tests require a loopback-only test database")
        self.schema = "learning_loop_" + uuid4().hex
        self.engine = create_async_engine(URL, connect_args={"server_settings": {
            "search_path": self.schema, "lock_timeout": "3000", "statement_timeout": "10000"}})
        async with self.engine.begin() as conn:
            await conn.execute(text("CREATE SCHEMA " + self.schema))
            await conn.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.sessions() as db:
            db.add_all([User(id=uid, telegram_id=None, level="hsk1", status="free", created_at=STAMP)
                        for uid in (1, 2)])
            await CourseLearningLoopService(db).save_settings(mode="ab", veto=False, now=STAMP)
            await db.commit()

    async def asyncTearDown(self):
        async with self.engine.begin() as conn:
            await conn.execute(text("DROP SCHEMA " + self.schema + " CASCADE"))
        await self.engine.dispose()

    async def resolve(self, stamp=STAMP):
        async with self.sessions() as db:
            data = await CourseLearningLoopService(db).resolve_map(await db.get(User, 1),
                client="android", capability=EXPERIMENT_ID, now=stamp)
            await db.commit()
            return data

    async def test_membership_is_invisible_before_commit_and_first_creation_serializes(self):
        async with self.sessions() as first:
            result = await CourseLearningLoopService(first).resolve_map(await first.get(User, 1),
                client="iphone_pwa", capability=EXPERIMENT_ID, now=STAMP)
            self.assertFalse(result["treatment_available"])
            async with self.sessions() as observer:
                self.assertEqual(await observer.scalar(select(func.count()).select_from(Event)), 0)
            other = asyncio.create_task(self.resolve(STAMP + timedelta(hours=3)))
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
            rows = (await db.scalars(select(Event))).all()
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0].created_at, STAMP)
            self.assertEqual(rows[0].user_id, 1)

    async def test_rollback_removes_assignment_and_off_waits_for_enrollment_commit(self):
        async with self.sessions() as db:
            await CourseLearningLoopService(db).resolve_map(await db.get(User, 1),
                client="android", capability=EXPERIMENT_ID, now=STAMP)
            await db.rollback()
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(Event)), 0)
        async def stop():
            async with self.sessions() as db:
                await CourseLearningLoopService(db).save_settings(mode="off", veto=True, now=STAMP)
                await db.commit()
        async with self.sessions() as first:
            await CourseLearningLoopService(first).resolve_map(await first.get(User, 1),
                client="android", capability=EXPERIMENT_ID, now=STAMP)
            stopper = asyncio.create_task(stop())
            try:
                await asyncio.sleep(.1)
                self.assertFalse(stopper.done())
                await first.commit()
                await asyncio.wait_for(stopper, 5)
            finally:
                if not stopper.done():
                    await first.rollback()
                    await stopper
        self.assertIsNone(await self.resolve())
        async with self.sessions() as db:
            self.assertIsNone(await CourseLearningLoopService(db).resolve_map(await db.get(User, 2),
                client="android", capability=EXPERIMENT_ID, now=STAMP))
            self.assertEqual(await db.scalar(select(func.count()).select_from(Event)), 1)

    async def test_unique_conflict_rereads_winner_without_poisoning_outer_transaction(self):
        bucket = assignment_bucket(1)
        winner = Assignment(arm="treatment" if bucket < 50 else "control", bucket=bucket,
            cohort="new", ab_enrolled_at=STAMP, activated_at=STAMP, client="android", access_state="free")
        async def losing_write():
            async with self.sessions() as db:
                service = CourseLearningLoopService(db)
                await service._fact(1, ASSIGNED_EVENT, ASSIGNMENT_KEY,
                    {**winner.model_dump(mode="json"), "ab_enrolled_at": (STAMP + timedelta(hours=1)).isoformat()},
                    STAMP + timedelta(hours=1))
                data, invalid = await service._assignment(1)
                self.assertFalse(invalid)
                self.assertEqual(data.ab_enrolled_at, STAMP)
                self.assertEqual(await db.scalar(select(func.count()).select_from(User)), 2)
                await db.commit()
        async with self.sessions() as first:
            await CourseLearningLoopService(first)._fact(1, ASSIGNED_EVENT, ASSIGNMENT_KEY,
                                                       winner.model_dump(mode="json"), STAMP)
            losing = asyncio.create_task(losing_write())
            try:
                await asyncio.sleep(.1)
                self.assertFalse(losing.done())
                await first.commit()
                await asyncio.wait_for(losing, 5)
            finally:
                if not losing.done():
                    await first.rollback()
                    await losing
