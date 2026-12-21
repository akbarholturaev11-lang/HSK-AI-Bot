"""Local-only initial owner seed tests: canonical account, no guessing or regrant."""

from contextlib import redirect_stdout
from datetime import datetime, timezone
from io import StringIO
import unittest
from unittest.mock import patch

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.base import Base
from app.db.models.admin_pwa import AdminPwaSession
from app.db.models.admin_pwa_authority import AdminPwaAuthority
from app.db.models.admin_pwa_webauthn import AdminPwaCredential
from app.db.models.user import User
from scripts import admin_authority_seed as seed


class AdminPwaAuthoritySeedTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.addAsyncCleanup(self.engine.dispose)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.sessions.begin() as db:
            db.add_all([
                User(id=1, telegram_id=9001, status="free"),
                User(id=2, telegram_id=9002, status="blocked"),
                User(id=3, status="free"),
            ])

    async def _operate(self, *, user_id=1, admin_ids=(9001,), apply=False, verified_telegram_id=None):
        async with self.sessions() as db:
            return await seed.seed_owner_authority(
                db, user_id=user_id, admin_ids=admin_ids, apply=apply,
                verified_telegram_id=verified_telegram_id,
            )

    async def _grants(self):
        async with self.sessions() as db:
            return (await db.scalars(select(AdminPwaAuthority))).all()

    async def test_dry_run_neither_grants_authority_nor_creates_login_records(self):
        self.assertEqual(await self._operate(), "would_seed")
        self.assertEqual(await self._grants(), [])
        async with self.sessions() as db:
            self.assertEqual((await db.scalars(select(AdminPwaSession))).all(), [])
            self.assertEqual((await db.scalars(select(AdminPwaCredential))).all(), [])

    async def test_verified_owner_bootstrap_is_idempotent_and_does_not_enroll(self):
        call = dict(apply=True, verified_telegram_id=9001)
        self.assertEqual(await self._operate(**call), "seeded")
        first = (await self._grants())[0]
        self.assertEqual((first.user_id, first.granted_by_user_id, first.role), (1, 1, "owner"))
        self.assertIsNone(first.revoked_at)
        self.assertEqual(await self._operate(**call), "already_active")
        self.assertEqual((await self._grants())[0].granted_at, first.granted_at)
        async with self.sessions() as db:
            self.assertEqual((await db.scalars(select(AdminPwaSession))).all(), [])
            self.assertEqual((await db.scalars(select(AdminPwaCredential))).all(), [])
            self.assertEqual((await db.get(User, 1)).status, "free")

    async def test_missing_ambiguous_unlinked_blocked_or_unverified_target_is_denied(self):
        invalid = (
            {"user_id": 404},
            {"user_id": 3},
            {"user_id": 2, "admin_ids": (9002,)},
            {"admin_ids": (9001, 9002)},
            {"admin_ids": ()},
            {"apply": True},
            {"apply": True, "verified_telegram_id": 9002},
        )
        for case in invalid:
            with self.subTest(case=case), self.assertRaises(seed.SeedRefused):
                await self._operate(**case)
            self.assertEqual(await self._grants(), [])

    async def test_revocation_history_is_not_a_second_seed_or_a_regrant(self):
        async with self.sessions.begin() as db:
            now = datetime.now(timezone.utc)
            db.add(AdminPwaAuthority(user_id=1, role="owner", granted_by_user_id=1,
                                     granted_at=now, revoked_at=now, revoke_reason="Fixture revoked"))
        with self.assertRaisesRegex(seed.SeedRefused, "history"):
            await self._operate(apply=True, verified_telegram_id=9001)
        async with self.sessions.begin() as db:
            # A different, now valid legacy identity cannot replace this retained grant.
            (await db.get(User, 2)).status = "free"
        with self.assertRaisesRegex(seed.SeedRefused, "history"):
            await self._operate(user_id=2, admin_ids=(9002,), apply=True, verified_telegram_id=9002)
        kept = await self._grants()
        self.assertEqual(len(kept), 1)
        self.assertEqual(kept[0].revoke_reason, "Fixture revoked")


class AdminPwaAuthoritySeedCliTests(unittest.TestCase):
    def test_user_id_alone_is_dry_run_and_does_not_print_identity(self):
        output = StringIO()
        with patch.object(seed, "_operate", return_value="would_seed") as operate, redirect_stdout(output):
            self.assertEqual(seed.main(["--user-id", "101"]), 0)
        operate.assert_awaited_once_with(user_id=101, apply=False, verified_telegram_id=None)
        self.assertIn("No change", output.getvalue())
        self.assertNotIn("101", output.getvalue())

    def test_noninteractive_apply_refuses_before_any_connection(self):
        with patch.object(seed.sys.stdin, "isatty", return_value=False), patch.object(seed, "_operate") as operate:
            with self.assertRaises(SystemExit) as rejected:
                seed.main(["--user-id", "101", "--apply"])
        self.assertEqual(rejected.exception.code, 2)
        operate.assert_not_called()
