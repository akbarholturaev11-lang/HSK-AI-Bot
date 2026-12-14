"""Learner lifecycle on real PostgreSQL (ALR-02): the same cases, and one
statement without a per-account correlated subquery (audit B1).

Run with ANALYTICS_TEST_DATABASE_URL pointing at a disposable loopback
`*_test` PostgreSQL database.
"""
import unittest

from sqlalchemy import event as sa_event

from app.admin_api.pwa_analytics_learning import learner_lifecycle
from tests.monitoring_chain import PG_URL, pg_sessions
from tests.test_learner_lifecycle import NOW, LifecycleCases, account, ago, use


@unittest.skipUnless(PG_URL.startswith("postgresql+asyncpg://"), "set ANALYTICS_TEST_DATABASE_URL")
class LifecyclePostgresTests(LifecycleCases, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self._schema = pg_sessions(PG_URL, users=())
        self.sessions = await self._schema.__aenter__()

    async def asyncTearDown(self):
        await self._schema.__aexit__(None, None, None)

    async def test_lifecycle_is_one_statement_without_a_subplan(self):
        await self.seed(account(1, ago(days=60)), use(1, ago(hours=2)), use(1, ago(days=9)))
        async with self.sessions() as db:
            captured = []
            engine = db.get_bind()

            def record(conn, cursor, statement, parameters, context, executemany):
                captured.append((statement, parameters))

            sa_event.listen(engine, "before_cursor_execute", record)
            try:
                value = await learner_lifecycle(db, now=NOW)
            finally:
                sa_event.remove(engine, "before_cursor_execute", record)
            self.assertEqual(value["states"]["current"]["accounts"], 1)
            self.assertEqual(len(captured), 1)
            connection = await db.connection()
            plan = "\n".join(row[0] for row in (await connection.exec_driver_sql(
                "EXPLAIN " + captured[0][0], captured[0][1])).all())
            self.assertNotIn("SubPlan", plan)


if __name__ == "__main__":
    unittest.main()
