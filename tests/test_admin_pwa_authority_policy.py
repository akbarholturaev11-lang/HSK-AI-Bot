"""Worker SQL eligibility and locked owner policy must agree on the same rows."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import unittest

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.admin_api.pwa_sessions import _authorized_pwa_owner, _current_pwa_owner_filter
from app.db.models.admin_pwa_authority import AdminPwaAuthority
from app.db.models.user import User


class CurrentOwnerPolicyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.addAsyncCleanup(engine.dispose)
        async with engine.begin() as db:
            await db.run_sync(User.__table__.create)
            await db.run_sync(AdminPwaAuthority.__table__.create)
        self.sessions = async_sessionmaker(engine)
        self.now = datetime.now(timezone.utc)
        self.settings = SimpleNamespace(admin_id_list=[9001, 9002, 9003])
        async with self.sessions.begin() as db:
            db.add_all([
                User(id=1, telegram_id=9001, status="active"),
                User(id=2, telegram_id=9002, status="active"),
                User(id=3, telegram_id=9003, status=" " + chr(9) + "BLOCKED" + chr(10)),
                User(id=4, telegram_id=None, status="active"),
            ])

    async def assert_owners(self, expected):
        async with self.sessions.begin() as db:
            sql_ids = (await db.scalars(select(User.id).where(
                _current_pwa_owner_filter(self.settings, now=self.now),
            ).order_by(User.id))).all()
            users = (await db.scalars(select(User).order_by(User.id))).all()
            row_ids = [user.id for user in users if await _authorized_pwa_owner(
                db, user, self.settings, now=self.now, lock=True,
            )]
        self.assertEqual(list(sql_ids), expected)
        self.assertEqual(row_ids, expected)

    async def test_default_fallback_and_explicit_singleton_rules_are_identical(self):
        await self.assert_owners([1, 2])
        self.settings.ADMIN_PWA_CANONICAL_OWNER_ENABLED = True
        await self.assert_owners([])
        self.settings.admin_id_list = [9001, 9001]
        await self.assert_owners([1])
        self.settings.ADMIN_PWA_LEGACY_OWNER_FALLBACK_ENABLED = False
        await self.assert_owners([])

    async def test_current_grant_and_history_always_take_precedence_over_legacy(self):
        self.settings.ADMIN_PWA_CANONICAL_OWNER_ENABLED = True
        self.settings.admin_id_list = [9001]
        async with self.sessions.begin() as db:
            db.add(AdminPwaAuthority(user_id=4, role="owner", granted_by_user_id=4,
                                     granted_at=self.now + timedelta(days=1)))
        await self.assert_owners([])
        async with self.sessions.begin() as db:
            (await db.get(AdminPwaAuthority, 4)).granted_at = self.now
        await self.assert_owners([4])
        self.settings.ADMIN_PWA_CANONICAL_OWNER_ENABLED = False
        await self.assert_owners([])
        self.settings.admin_id_list = [9001, 9004]
        async with self.sessions.begin() as db:
            (await db.get(User, 4)).telegram_id = 9004
        await self.assert_owners([4])
        async with self.sessions.begin() as db:
            (await db.get(AdminPwaAuthority, 4)).revoked_at = self.now
        await self.assert_owners([])
