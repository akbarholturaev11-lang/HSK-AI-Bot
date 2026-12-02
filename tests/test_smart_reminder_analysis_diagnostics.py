"""PostgreSQL-only phase and timeout diagnostics for Smart analytics."""
import asyncio
import os
import unittest
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError, TimeoutError as SQLAlchemyTimeoutError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.services.smart_reminder_analysis import WORKER_LOCK_TIMEOUT_MS, WORKER_STATEMENT_TIMEOUT_MS
from app.services.smart_reminder_analysis_diagnostics import (
    diagnostic_scope, mark_owner_lock_acquired, reason_for, set_phase, timing_fields, transaction,
)


PG_URL = os.environ.get("SMART_REMINDER_TEST_DATABASE_URL", "")


@unittest.skipUnless(PG_URL, "Set disposable loopback SMART_REMINDER_TEST_DATABASE_URL")
class PostgreSQLAnalysisDiagnosticTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        url = make_url(PG_URL)
        if (url.drivername != "postgresql+asyncpg" or
                url.host not in {"127.0.0.1", "localhost", "::1"} or
                not (url.database or "").startswith("smart_reminder_qa") or url.query):
            raise RuntimeError("Use a loopback disposable smart_reminder_qa database")
        self.engine = create_async_engine(url)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def test_statement_timeout_reports_source_phase_and_sanitized_timing(self):
        async with self.sessions() as session:
            with diagnostic_scope("statement_test") as diagnostic:
                with self.assertRaises(DBAPIError):
                    async with transaction(session) as tx:
                        await tx.execute(text(f"SET LOCAL statement_timeout = '{WORKER_STATEMENT_TIMEOUT_MS}ms'"))
                        set_phase("source_history")
                        await tx.execute(text("SELECT pg_sleep(2)"))
        self.assertEqual((diagnostic.sqlstate, diagnostic.failure_phase), ("57014", "source_history"))
        self.assertEqual(reason_for(diagnostic, "failure"), "statement_timeout")
        self.assertGreaterEqual(diagnostic.sql_ms, WORKER_STATEMENT_TIMEOUT_MS - 250)
        fields = timing_fields(diagnostic, reason_for(diagnostic, "failure"))
        self.assertIn("failure_phase=source_history", fields)
        self.assertNotIn("pg_sleep", fields)
        self.assertNotIn("SELECT", fields)

    async def test_lock_timeout_reports_lock_phase_and_transaction_recovers(self):
        lock_key = int(uuid4().int % (2**62))
        blocker = self.sessions()
        try:
            await blocker.begin()
            await blocker.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": lock_key})
            async with self.sessions() as session:
                with diagnostic_scope("lock_test") as diagnostic:
                    with self.assertRaises(DBAPIError):
                        async with transaction(session) as tx:
                            await tx.execute(text(f"SET LOCAL statement_timeout = '{WORKER_STATEMENT_TIMEOUT_MS}ms'"))
                            await tx.execute(text(f"SET LOCAL lock_timeout = '{WORKER_LOCK_TIMEOUT_MS}ms'"))
                            set_phase("source_locks")
                            await tx.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": lock_key})
            self.assertEqual((diagnostic.sqlstate, diagnostic.failure_phase), ("55P03", "source_locks"))
            self.assertEqual(reason_for(diagnostic, "failure"), "lock_timeout")
            async with self.sessions() as recovered:
                self.assertEqual(await recovered.scalar(text("SELECT 1")), 1)
        finally:
            await blocker.rollback()
            await blocker.close()

    async def test_pool_checkout_wait_is_separately_measured_and_classified(self):
        pool_engine = create_async_engine(PG_URL, pool_size=1, max_overflow=0, pool_timeout=0.1)
        pool_sessions = async_sessionmaker(pool_engine, expire_on_commit=False)
        try:
            async with pool_engine.connect():
                async with pool_sessions() as session:
                    with diagnostic_scope("pool_test") as diagnostic:
                        with self.assertRaises(SQLAlchemyTimeoutError):
                            async with transaction(session):
                                self.fail("pool checkout unexpectedly succeeded")
            self.assertEqual(diagnostic.failure_phase, "connection_checkout")
            self.assertGreaterEqual(diagnostic.pool_wait_ms, 80)
            self.assertEqual(reason_for(diagnostic, "failure"), "pool_wait_timeout")
        finally:
            await pool_engine.dispose()

    async def test_worker_cancellation_rolls_back_and_releases_connection(self):
        async with self.sessions() as session:
            with diagnostic_scope("cancel_test") as diagnostic:
                async def operation():
                    async with transaction(session) as tx:
                        await tx.execute(text("SET LOCAL statement_timeout = '3s'"))
                        mark_owner_lock_acquired()
                        set_phase("source_history")
                        await tx.execute(text("SELECT pg_sleep(2)"))

                with self.assertRaises(asyncio.TimeoutError):
                    await asyncio.wait_for(operation(), timeout=0.1)
        self.assertEqual(diagnostic.failure_phase, "source_history")
        self.assertGreaterEqual(diagnostic.owner_lock_held_ms, 80)
        async with self.sessions() as recovered:
            self.assertEqual(await recovered.scalar(text("SELECT 1")), 1)
