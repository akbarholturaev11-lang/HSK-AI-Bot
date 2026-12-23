"""Opened Practice sections on real PostgreSQL: the same reader cases.

Run with ANALYTICS_TEST_DATABASE_URL pointing at a disposable loopback
`*_test` PostgreSQL database.
"""
import unittest

from tests.monitoring_chain import PG_URL, pg_sessions
from tests.test_practice_section_opens import PracticeUseCases


@unittest.skipUnless(PG_URL.startswith("postgresql+asyncpg://"), "set ANALYTICS_TEST_DATABASE_URL")
class PracticeUsePostgresTests(PracticeUseCases, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self._schema = pg_sessions(PG_URL, users=())
        self.sessions = await self._schema.__aenter__()

    async def asyncTearDown(self):
        await self._schema.__aexit__(None, None, None)
