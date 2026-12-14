"""SRS review evidence on real PostgreSQL (ALR-01).

What SQLite cannot show: the 0166 DDL under the Alembic naming convention,
row locks of two concurrent reports of one learner, and a real savepoint
rollback after a CHECK violation that leaves the schedule write committed.

Run with LEARNING_LOOP_TEST_DATABASE_URL or ANALYTICS_TEST_DATABASE_URL
pointing at a disposable loopback `*_test` PostgreSQL database.
"""
import asyncio
import importlib.util
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import func, inspect, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import app.db.models  # noqa: F401  (register every table)
from app.db.base import Base
from app.db.models.course_word_mastery import CourseWordMastery
from app.db.models.course_word_review_daily import CourseWordReviewDaily as Daily
from app.db.models.user import User
from app.services import course_review_evidence as evidence
from app.services.course_v3_word_index import word_position
from app.services.course_word_mastery_service import CourseWordMasteryService, local_today
from tests.test_course_learning_loop_postgres import URL
from tests.test_course_review_evidence import KnowledgeRetentionReaderCases
from tests.test_course_word_mastery_service import learner

MIGRATION = Path(__file__).resolve().parents[1] / "alembic/versions/0166_course_word_review_daily.py"
WORDS = ("你", "好", "我", "他", "她", "上午", "是", "不", "人", "大", "小", "下午", "国", "一起", "月", "年",
         "水", "火", "东西", "口", "上", "世界", "多", "少")


def load_migration():
    spec = importlib.util.spec_from_file_location("review_evidence_migration", MIGRATION)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    return migration


class PostgresSchema(unittest.IsolatedAsyncioTestCase):
    """A disposable schema with learners 1 and 2 on a loopback `*_test` database."""

    async def asyncSetUp(self):
        parsed = make_url(URL)
        if parsed.host != "127.0.0.1" or "_test" not in (parsed.database or ""):
            raise RuntimeError("review evidence tests require a loopback-only test database")
        self.schema = "srs_evidence_" + uuid4().hex
        self.engine = create_async_engine(URL, pool_size=12, connect_args={"server_settings": {
            "search_path": self.schema, "lock_timeout": "3000", "statement_timeout": "10000"}})
        async with self.engine.begin() as conn:
            await conn.execute(text("CREATE SCHEMA " + self.schema))
            await conn.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.sessions() as db:
            db.add_all([learner(1), learner(2)])
            await db.commit()
        self.today = local_today(0)
        missing = [word for word in WORDS if not word_position(word)]
        self.assertEqual(missing, [], "fixture words must be in the course vocabulary")

    async def asyncTearDown(self):
        async with self.engine.begin() as conn:
            await conn.execute(text("DROP SCHEMA " + self.schema + " CASCADE"))
        await self.engine.dispose()


@unittest.skipUnless(URL, "requires isolated local LEARNING_LOOP_TEST_DATABASE_URL")
class ReviewEvidencePostgresTests(PostgresSchema):
    async def apply(self, db, words, *, user_id=1, correct=True, source="practice"):
        user = await db.get(User, user_id)
        return await CourseWordMasteryService(db).apply_results(
            user, skill="recognition", source=source,
            results=[{"hanzi": word, "correct": correct} for word in words])

    async def seed(self, words, *, box, due_on, user_id=1):
        async with self.sessions() as db:
            db.add_all([CourseWordMastery(user_id=user_id, skill="recognition", zh=word, box=box, due_on=due_on,
                                          correct_count=box, wrong_count=0,
                                          last_result_at=datetime.now(timezone.utc)) for word in words])
            await db.commit()

    async def evidence(self, user_id=1):
        async with self.sessions() as db:
            rows = (await db.execute(select(Daily).where(Daily.user_id == user_id))).scalars().all()
        return {(row.source, row.box_before, row.timing): (row.correct_count, row.wrong_count) for row in rows}

    async def test_migration_matches_the_model_refuses_populated_downgrade_and_cascades(self):
        migration = load_migration()

        def ddl(connection, action):
            context = MigrationContext.configure(connection, opts={"target_metadata": Base.metadata})
            with Operations.context(context):
                getattr(migration, action)()

        def shape(connection):
            inspector = inspect(connection)
            table = Daily.__tablename__
            return {
                "columns": {c["name"]: (str(c["type"]), c["nullable"]) for c in inspector.get_columns(table)},
                "pk": inspector.get_pk_constraint(table),
                "fks": [(fk["name"], fk["referred_table"], fk["options"].get("ondelete"))
                        for fk in inspector.get_foreign_keys(table)],
                "checks": {c["name"] for c in inspector.get_check_constraints(table)},
                "indexes": inspector.get_indexes(table),
            }

        async with self.engine.begin() as conn:
            from_model = await conn.run_sync(shape)
            await conn.run_sync(lambda con: ddl(con, "downgrade"))
            await conn.run_sync(lambda con: ddl(con, "upgrade"))
            from_migration = await conn.run_sync(shape)
        self.assertEqual(from_migration, from_model)
        self.assertEqual(from_model["checks"], {f"ck_course_word_review_daily_{name}"
                                                for name in ("skill", "source", "timing", "box_before", "counts")})
        self.assertEqual(from_model["pk"]["constrained_columns"],
                         ["review_day", "user_id", "skill", "source", "box_before", "timing"])
        self.assertEqual(from_model["fks"], [("fk_course_word_review_daily_user_id_users", "users", "CASCADE")])
        # The primary key leads with the day, so the retention delete needs no extra index.
        self.assertEqual(from_model["indexes"], [])

        async with self.sessions() as db:
            self.assertEqual(await self.apply(db, ["你"]), 1)
            await db.commit()
        with self.assertRaisesRegex(RuntimeError, "Refusing populated"):
            async with self.engine.begin() as conn:
                await conn.run_sync(lambda con: ddl(con, "downgrade"))
        self.assertEqual(await self.evidence(), {("practice", 0, "new"): (1, 0)})

        # Account deletion outside the repository still removes the evidence.
        async with self.sessions() as db:
            await db.execute(text("DELETE FROM users WHERE id=1"))
            await db.commit()
            self.assertEqual(await db.scalar(select(func.count()).select_from(Daily)), 0)

    async def test_a_second_report_waits_for_the_first_and_both_are_counted(self):
        reported = patch.object(evidence, "report_server_failure")
        report = reported.start()
        self.addCleanup(reported.stop)
        await self.seed(["东西", "口"], box=2, due_on=self.today)

        first = self.sessions()
        second = self.sessions()
        try:
            self.assertEqual(await self.apply(first, ["你", "东西"]), 2)

            # Same learner, day and buckets, distinct words: the upsert must
            # wait on the first open transaction, then add to its counts.
            waiting = asyncio.create_task(self.apply(second, ["口", "好"], correct=False))
            await asyncio.sleep(0.5)
            self.assertFalse(waiting.done(), "the second upsert should wait on the first row lock")
            await first.commit()
            self.assertEqual(await asyncio.wait_for(waiting, 5), 2)
            await second.commit()
        finally:
            await first.close()
            await second.close()

        self.assertEqual(await self.evidence(), {
            ("practice", 0, "new"): (1, 1),
            ("practice", 2, "due"): (1, 1),
        })
        report.assert_not_called()

    async def test_many_concurrent_reports_in_mixed_order_never_deadlock_or_lose_counts(self):
        reported = patch.object(evidence, "report_server_failure")
        report = reported.start()
        self.addCleanup(reported.stop)
        seeded = WORDS[12:20]
        await self.seed(seeded, box=1, due_on=self.today - timedelta(days=3))
        fresh = WORDS[:12]

        async def report_once(index):
            # Each request: one late box-1 review and one or two new words, in
            # alternating order, so lock order would differ without sorting.
            words = [seeded[index], fresh[index]] if index % 2 else [fresh[index], seeded[index]]
            if index < 4:
                words.append(fresh[8 + index])
            async with self.sessions() as db:
                written = await self.apply(db, words)
                await asyncio.sleep(0.05)
                await db.commit()
                return written

        written = await asyncio.wait_for(asyncio.gather(*(report_once(i) for i in range(8))), 20)
        self.assertEqual(sum(written), 20)
        self.assertEqual(await self.evidence(), {
            ("practice", 0, "new"): (12, 0),
            ("practice", 1, "late"): (8, 0),
        })
        report.assert_not_called()

    async def test_check_violation_rolls_back_only_the_savepoint(self):
        with patch.object(evidence, "normalize_source", return_value="tampered"), \
             patch.object(evidence, "report_server_failure") as report, \
             self.assertLogs(evidence.logger, level="WARNING") as logs:
            async with self.sessions() as db:
                self.assertEqual(await self.apply(db, ["你", "好"]), 2)
                # The outer transaction is still usable after the savepoint rollback.
                self.assertEqual(await db.scalar(select(func.count()).select_from(CourseWordMastery)), 2)
                await db.commit()

        async with self.sessions() as db:
            boxes = dict((await db.execute(select(CourseWordMastery.zh, CourseWordMastery.box))).all())
        self.assertEqual(boxes, {"你": 1, "好": 1})
        self.assertEqual(await self.evidence(), {})
        report.assert_called_once_with("lessons", "server_exception", "srs_review_evidence")
        self.assertNotIn("你", " ".join(logs.output))
        self.assertNotIn("tampered", " ".join(logs.output))

        # The next report of the same learner is recorded normally.
        async with self.sessions() as db:
            self.assertEqual(await self.apply(db, ["你"], correct=False), 1)
            await db.commit()
        self.assertEqual(await self.evidence(), {("practice", 1, "early"): (0, 1)})

    async def test_retention_pass_removes_only_expired_days_in_bounded_steps(self):
        now = datetime(2026, 12, 13, 12, tzinfo=timezone.utc)
        cutoff = evidence.retention_cutoff(now)
        days = [cutoff - timedelta(days=n) for n in (5, 4, 3, 2, 1)] + [cutoff, cutoff + timedelta(days=1)]
        async with self.sessions() as db:
            db.add_all([Daily(review_day=day, user_id=uid, skill="recognition", source="practice", box_before=0,
                              timing="new", correct_count=1, wrong_count=0) for day in days for uid in (1, 2)])
            await db.commit()

        self.assertEqual(await evidence.cleanup_review_evidence_retention(self.sessions, now=now), 6)
        self.assertEqual(await evidence.cleanup_review_evidence_retention(self.sessions, now=now), 4)
        self.assertEqual(await evidence.cleanup_review_evidence_retention(self.sessions, now=now), 0)
        async with self.sessions() as db:
            kept = set(await db.scalars(select(Daily.review_day).distinct()))
        self.assertEqual(kept, {cutoff, cutoff + timedelta(days=1)})



@unittest.skipUnless(URL, "requires isolated local LEARNING_LOOP_TEST_DATABASE_URL")
class KnowledgeRetentionReaderPostgresTests(KnowledgeRetentionReaderCases, PostgresSchema):
    """The Admin reader's grouped SQL, FILTER counts and numeric mean on PostgreSQL."""

    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.factory = self.sessions


if __name__ == "__main__":
    unittest.main()
