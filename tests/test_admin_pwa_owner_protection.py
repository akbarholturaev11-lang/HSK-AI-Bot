"""Last-owner guard checks on synthetic owner records only."""

import asyncio
from datetime import datetime, timedelta, timezone
import os
import unittest
from uuid import uuid4

import cbor2
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, rsa
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.admin_api.pwa_access_grants import CommandError
from app.admin_api.pwa_owner_protection import (
    _PG_OWNER_SECURITY_KEY, require_owner_recovery_after_revocation,
)
from app.db.base import Base
from app.db.models.admin_pwa_authority import AdminPwaAuthority
from app.db.models.admin_pwa_webauthn import AdminPwaCredential
from app.db.models.user import User
from tests.test_admin_pwa_webauthn_crypto_vectors import cose_es256_public_key

NOW = datetime(2026, 12, 17, 12, tzinfo=timezone.utc)
MODELS = (User, AdminPwaAuthority, AdminPwaCredential)


class OwnerProtectionFixtures:
    async def create_tables(self):
        async with self.engine.begin() as db:
            await db.run_sync(lambda conn: Base.metadata.create_all(
                conn, tables=[model.__table__ for model in MODELS],
            ))
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)

    async def seed(self, user_id, *, credentials=1, status="active", revoked=False, future=False):
        public_key = cose_es256_public_key(ec.generate_private_key(ec.SECP256R1()))
        async with self.sessions.begin() as db:
            db.add(User(id=user_id, status=status))
            await db.flush()
            db.add(AdminPwaAuthority(
                user_id=user_id, role="owner", granted_by_user_id=user_id,
                granted_at=NOW + timedelta(minutes=1) if future else NOW,
                revoked_at=NOW if revoked else None,
            ))
            key_ids = [str(uuid4()) for _ in range(credentials)]
            for key_id in key_ids:
                db.add(AdminPwaCredential(
                    id=key_id, user_id=user_id, credential_id=key_id.encode("ascii"),
                    public_key=public_key, user_handle=b"F" * 32,
                    sign_count=0, device_type="single_device", backed_up=False, created_at=NOW,
                ))
        return key_ids

    async def guard(self, user_id, credential_id=None):
        async with self.sessions.begin() as db:
            await require_owner_recovery_after_revocation(
                db, user_id=user_id, credential_record_id=credential_id, now=NOW,
            )

    async def assert_conflict(self, error, *, user_id, credential_id=None):
        with self.assertRaises(CommandError) as denied:
            await self.guard(user_id, credential_id)
        self.assertEqual((denied.exception.status, str(denied.exception)), (409, error))


class LastOwnerProtectionTests(OwnerProtectionFixtures, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.addAsyncCleanup(self.engine.dispose)
        await self.create_tables()

    async def test_last_owner_and_its_last_passkey_blocked_without_mutation(self):
        key, = await self.seed(1)
        await self.assert_conflict("admin_pwa_last_owner", user_id=1)
        await self.assert_conflict("admin_pwa_last_passkey", user_id=1, credential_id=key)
        async with self.sessions() as db:
            self.assertIsNone((await db.get(AdminPwaAuthority, 1)).revoked_at)
            self.assertIsNone((await db.get(AdminPwaCredential, key)).revoked_at)

    async def test_second_active_passkey_can_be_removed_but_not_someone_elses(self):
        key, extra = await self.seed(1, credentials=2)
        other, = await self.seed(2)
        await self.guard(1, key)
        await self.guard(1, extra)
        await self.guard(1)
        await self.assert_conflict("admin_pwa_passkey_target_changed", user_id=1, credential_id=other)

    async def test_blocked_revoked_future_and_unenrolled_do_not_count_as_fallback(self):
        key, = await self.seed(1)
        await self.seed(2, status="blocked")
        await self.seed(3, revoked=True)
        await self.seed(4, future=True)
        await self.assert_conflict("admin_pwa_last_owner", user_id=1)
        await self.seed(5, credentials=0)
        await self.assert_conflict("admin_pwa_last_passkey", user_id=1)
        await self.assert_conflict("admin_pwa_last_passkey", user_id=1, credential_id=key)

    async def test_revoked_backup_and_stale_target_do_not_appear_as_available(self):
        key, extra = await self.seed(1, credentials=2)
        async with self.sessions.begin() as db:
            (await db.get(AdminPwaCredential, extra)).revoked_at = NOW
        await self.assert_conflict("admin_pwa_last_passkey", user_id=1, credential_id=key)
        await self.assert_conflict("admin_pwa_passkey_target_changed", user_id=1, credential_id=extra)
        await self.assert_conflict("admin_pwa_owner_target_changed", user_id=999)

    async def test_corrupted_or_unsupported_backup_never_counts(self):
        target, backup = await self.seed(1, credentials=2)
        async with self.sessions() as db:
            public_key = (await db.get(AdminPwaCredential, backup)).public_key
        mismatched_algorithm = cbor2.loads(public_key)
        mismatched_algorithm[3] = -257  # Valid EC point, unsupported RSA/EC pairing.
        cases = (
            {"credential_id": b""},
            {"credential_id": b"A" * 1025},
            {"user_handle": b""},
            {"user_handle": b"F" * 31},
            {"public_key": b""},
            {"public_key": b"not-a-cose-key"},
            {"public_key": cbor2.dumps(mismatched_algorithm)},
            {"sign_count": -1},
            {"sign_count": (1 << 32) - 1},
        )
        for fields in cases:
            with self.subTest(fields=tuple(fields)):
                async with self.sessions.begin() as db:
                    row = await db.get(AdminPwaCredential, backup)
                    row.credential_id = backup.encode("ascii")
                    row.user_handle = b"F" * 32
                    row.public_key = public_key
                    row.sign_count = 0
                    for field, value in fields.items():
                        setattr(row, field, value)
                await self.assert_conflict("admin_pwa_last_passkey", user_id=1, credential_id=target)

        # A corrupt entry must not hide a distinct, truly usable fallback.
        await self.seed(2)
        await self.guard(1, target)
        await self.guard(1)

    async def test_other_registration_key_families_remain_supported(self):
        target, backup = await self.seed(1, credentials=2)
        ed25519_public = ed25519.Ed25519PrivateKey.generate().public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw,
        )
        rsa_numbers = rsa.generate_private_key(public_exponent=65537, key_size=2048).public_key().public_numbers()
        public_keys = (
            cbor2.dumps({1: 1, 3: -8, -1: 6, -2: ed25519_public}),
            cbor2.dumps({1: 3, 3: -257, -1: rsa_numbers.n.to_bytes(256, "big"),
                         -2: rsa_numbers.e.to_bytes(3, "big")}),
        )
        for public_key in public_keys:
            async with self.sessions.begin() as db:
                (await db.get(AdminPwaCredential, backup)).public_key = public_key
            await self.guard(1, target)

    async def test_rsa_constructor_acceptance_does_not_waive_the_rs256_minimum(self):
        target, backup = await self.seed(1, credentials=2)
        for bits in (256, 1024):
            with self.subTest(bits=bits):
                n = (1 << (bits - 1)) + 19
                self.assertEqual(rsa.RSAPublicNumbers(65537, n).public_key().key_size, bits)
                async with self.sessions.begin() as db:
                    row = await db.get(AdminPwaCredential, backup)
                    row.public_key = cbor2.dumps({
                        1: 3, 3: -257, -1: n.to_bytes(bits // 8, "big"), -2: (65537).to_bytes(3, "big"),
                    })
                await self.assert_conflict("admin_pwa_last_passkey", user_id=1, credential_id=target)

    async def test_requires_a_caller_owned_transaction(self):
        await self.seed(1)
        async with self.sessions() as db:
            with self.assertRaisesRegex(RuntimeError, "explicit transaction"):
                await require_owner_recovery_after_revocation(db, user_id=1, now=NOW)


@unittest.skipUnless(os.getenv("ADMIN_PWA_TEST_DATABASE_URL"), "requires disposable local PostgreSQL")
class LastOwnerPostgresTests(OwnerProtectionFixtures, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        url = os.environ["ADMIN_PWA_TEST_DATABASE_URL"]
        schema = "owner_protection_test_" + uuid4().hex
        server = create_async_engine(url)
        self.addAsyncCleanup(server.dispose)
        async with server.begin() as db:
            await db.execute(text(f"CREATE SCHEMA {schema}"))

        async def drop_isolated_schema():
            async with server.begin() as db:
                await db.execute(text(f"DROP SCHEMA {schema} CASCADE"))

        self.addAsyncCleanup(drop_isolated_schema)
        self.engine = create_async_engine(
            url, connect_args={"server_settings": {
                "search_path": schema, "lock_timeout": "5000", "statement_timeout": "8000",
            }},
        )
        self.addAsyncCleanup(self.engine.dispose)
        await self.create_tables()

    async def apply_fixture_change(self, *, user_id, credential_id=None):
        try:
            async with self.sessions.begin() as db:
                await require_owner_recovery_after_revocation(
                    db, user_id=user_id, credential_record_id=credential_id, now=NOW,
                )
                # Fixture-only update models a future independently signed command.
                if credential_id is None:
                    row = await db.get(AdminPwaAuthority, user_id)
                else:
                    row = await db.get(AdminPwaCredential, credential_id)
                row.revoked_at = NOW
        except CommandError as error:
            return error.status
        return 200

    async def test_simultaneous_revocations_cannot_remove_both_active_owners(self):
        await self.seed(1)
        await self.seed(2)
        results = await asyncio.wait_for(asyncio.gather(
            self.apply_fixture_change(user_id=1),
            self.apply_fixture_change(user_id=2),
        ), timeout=12)
        self.assertCountEqual(results, [200, 409])
        async with self.sessions() as db:
            remaining = await db.scalar(select(func.count()).select_from(AdminPwaAuthority).where(
                AdminPwaAuthority.revoked_at.is_(None),
            ))
            self.assertEqual(remaining, 1)

    async def test_owner_removal_and_another_owners_key_removal_serialize_together(self):
        await self.seed(1)
        other_key, = await self.seed(2)
        # Either removal is safe alone. Together they would leave no usable key.
        locked, release = asyncio.Event(), asyncio.Event()

        async def hold_owner_removal():
            async with self.sessions.begin() as db:
                await require_owner_recovery_after_revocation(db, user_id=1, now=NOW)
                (await db.get(AdminPwaAuthority, 1)).revoked_at = NOW
                await db.flush()
                locked.set()
                await release.wait()
            return 200

        tasks = [asyncio.create_task(hold_owner_removal())]
        try:
            await asyncio.wait_for(locked.wait(), timeout=4)
            tasks.append(asyncio.create_task(self.apply_fixture_change(user_id=2, credential_id=other_key)))
            # Observe the other transaction waiting on the actual same PG lock,
            # rather than letting scheduling accidentally test two serial calls.
            async with self.sessions() as observer:
                waiting = False
                for _ in range(100):
                    waiting = await observer.scalar(text(
                        "SELECT EXISTS (SELECT 1 FROM pg_locks WHERE locktype = 'advisory' "
                        "AND database = (SELECT oid FROM pg_database WHERE datname = current_database()) "
                        "AND classid = 0 AND objid = :key AND NOT granted)"
                    ), {"key": _PG_OWNER_SECURITY_KEY})
                    if waiting:
                        break
                    await asyncio.sleep(0.02)
                self.assertTrue(waiting, "mixed key removal did not contend on the owner-security lock")
        finally:
            release.set()
            results = await asyncio.wait_for(asyncio.gather(*tasks), timeout=12)
        self.assertEqual(results, [200, 409])
        async with self.sessions() as db:
            active_keys = await db.scalar(select(func.count()).select_from(AdminPwaCredential)
                .join(AdminPwaAuthority, AdminPwaAuthority.user_id == AdminPwaCredential.user_id)
                .where(AdminPwaAuthority.revoked_at.is_(None), AdminPwaCredential.revoked_at.is_(None)))
            self.assertEqual(active_keys, 1)

    async def test_corrupted_backup_does_not_allow_removing_the_last_valid_passkey(self):
        key, extra = await self.seed(1, credentials=2)
        async with self.sessions.begin() as db:
            backup = await db.get(AdminPwaCredential, extra)
            backup.public_key = b"invalid-stored-cose"
        await self.assert_conflict("admin_pwa_last_passkey", user_id=1, credential_id=key)
        async with self.sessions() as db:
            self.assertIsNone((await db.get(AdminPwaCredential, key)).revoked_at)

    async def test_simultaneous_removals_cannot_remove_both_remaining_passkeys(self):
        key, extra = await self.seed(1, credentials=2)
        results = await asyncio.wait_for(asyncio.gather(
            self.apply_fixture_change(user_id=1, credential_id=key),
            self.apply_fixture_change(user_id=1, credential_id=extra),
        ), timeout=12)
        self.assertCountEqual(results, [200, 409])
        async with self.sessions() as db:
            remaining = await db.scalar(select(func.count()).select_from(AdminPwaCredential).where(
                AdminPwaCredential.revoked_at.is_(None),
            ))
            self.assertEqual(remaining, 1)
