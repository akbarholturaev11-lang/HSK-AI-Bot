"""Owner-only key removal with synthetic records and real local assertions."""
import asyncio
import base64
from datetime import datetime, timezone
import os
import unittest
from uuid import uuid4

from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event, select

from app.admin_api import pwa_passkey_management as keys
from app.admin_api.pwa_step_up import begin_step_up, verify_step_up
from app.db.models.admin_pwa_authority import AdminPwaAuthority
from app.db.models.admin_pwa_command import AdminPwaCommandAudit
from app.db.models.admin_pwa_step_up import AdminPwaStepUp
from app.db.models.admin_pwa_webauthn import AdminPwaCredential
from app.db.models.user import User
from tests import test_admin_pwa_payment_review as fixtures
from tests import test_admin_pwa_settings_postgres as pg
from tests.test_admin_pwa_webauthn_crypto_vectors import (
    CRED_ID, HANDLE, b64, cose_es256_public_key, make_assertion,
)


class KeyFixtures(fixtures.PaymentFixtures):
    async def setup_owner(self):
        self.settings.ADMIN_PWA_CANONICAL_OWNER_ENABLED = True
        self.settings.ADMIN_PWA_LEGACY_OWNER_FALLBACK_ENABLED = False
        self.settings.admin_id_list = []
        now = datetime.now(timezone.utc)
        async with self.sessions.begin() as db:
            user = await db.get(User, 101)
            user.telegram_id = None
            db.add(AdminPwaAuthority(user_id=user.id, role="owner", granted_at=now,
                                     granted_by_user_id=user.id))
            old = await db.scalar(select(AdminPwaCredential).where(AdminPwaCredential.user_id == user.id))
            self.original_key_id = old.id

    async def second_key(self):
        key_id, raw_id = str(uuid4()), b"synthetic-second-owner-key"
        key = ec.generate_private_key(ec.SECP256R1())
        async with self.sessions.begin() as db:
            db.add(AdminPwaCredential(
                id=key_id, user_id=101, credential_id=raw_id,
                public_key=cose_es256_public_key(key), user_handle=HANDLE,
                device_type="single_device", sign_count=0, backed_up=False,
                created_at=datetime.now(timezone.utc),
            ))
        return key_id, raw_id, key

    async def request(self, name, payload, *, cookie=fixtures.COOKIE, origin="https://hskai.app"):
        app = FastAPI()
        app.include_router(keys.create_admin_pwa_passkey_management_router(
            settings_obj=self.settings, session_factory=self.sessions,
        ))
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://hskai.app",
                               cookies={keys.ADMIN_PWA_COOKIE_NAME: cookie} if cookie else {},
                               headers={"Origin": origin}) as client:
            return await client.post(f"/api/admin/v1/auth/passkeys/{name}", json=payload)

    async def proof(self, key_id, *, signer=None, raw=CRED_ID, accepted=True, count=1):
        plan = await self.request("prepare-revoke", {"credential_record_id": key_id})
        self.assertEqual(plan.status_code, 200, plan.text)
        async with self.sessions() as db:
            start = await begin_step_up(db, session_cookie=fixtures.COOKIE,
                                        settings_obj=self.settings, **plan.json()["operation"])
        self.assertIsNotNone(start)
        expected_ids = [row["id"] for row in start.options["allowCredentials"]]
        self.assertEqual(len(expected_ids), 1)
        self.assertEqual(b64(raw) in expected_ids, accepted)
        assertion = make_assertion(
            signer or self.key, challenge=base64.urlsafe_b64decode(start.options["challenge"] + "="),
            sign_count=count,
        )
        assertion["id"] = assertion["rawId"] = b64(raw)
        async with self.sessions() as db:
            self.assertIs(await verify_step_up(
                db, session_cookie=fixtures.COOKIE, step_up_id=start.step_up_id,
                credential=assertion, settings_obj=self.settings,
            ), accepted)
        return start.step_up_id

    async def write(self, key_id, step_id):
        return await self.request("revoke", {"credential_record_id": key_id, "step_up_id": step_id})


class OwnerKeyManagementTests(KeyFixtures, unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.AdminPwaPaymentReviewTests.asyncSetUp
    asyncTearDown = fixtures.AdminPwaPaymentReviewTests.asyncTearDown

    async def test_owner_lists_safe_metadata_and_cannot_prepare_last_key(self):
        await self.setup_owner()
        reply = await self.request("list", {})
        self.assertEqual(reply.status_code, 200, reply.text)
        visible = reply.json()
        self.assertEqual(set(visible), {"ok", "keys", "has_more", "telegram_pairing_configured"})
        self.assertFalse(visible["telegram_pairing_configured"])
        self.assertEqual(len(visible["keys"]), 1)
        self.assertEqual(set(visible["keys"][0]), {"id", "device_type", "created_at"})
        self.assertNotIn(b64(CRED_ID), reply.text)
        outcome = await self.request("prepare-revoke", {"credential_record_id": self.original_key_id})
        self.assertEqual((outcome.status_code, outcome.json()["error"]), (409, "admin_pwa_last_passkey"))
        self.assertEqual((await self.request("list", {}, cookie=None)).status_code, 401)
        self.assertEqual((await self.request("list", {}, origin="https://fixture.invalid")).status_code, 403)
        self.settings.ADMIN_PWA_CANONICAL_OWNER_ENABLED = False
        self.assertEqual((await self.request("list", {})).status_code, 404)

    async def test_legacy_fallback_alone_never_authorizes_key_management(self):
        self.settings.ADMIN_PWA_CANONICAL_OWNER_ENABLED = True
        reply = await self.request("list", {})
        self.assertEqual(reply.status_code, 403)
        async with self.sessions() as db:
            key_id = await db.scalar(select(AdminPwaCredential.id).where(AdminPwaCredential.user_id == 101))
        async with self.sessions() as db:
            self.assertIsNone(await begin_step_up(
                db, session_cookie=fixtures.COOKIE, settings_obj=self.settings,
                **keys._operation(key_id),
            ))
        async with self.sessions() as db:
            self.assertIsNotNone(await begin_step_up(
                db, session_cookie=fixtures.COOKIE, settings_obj=self.settings,
                action="payments.review", target="1", payload={"fixture": True},
            ))

    async def test_other_key_must_sign_exact_revoke_and_one_audit_persists(self):
        await self.setup_owner()
        target_id, target_raw, target_signer = await self.second_key()
        same = await self.proof(target_id, signer=target_signer, raw=target_raw, accepted=False)
        self.assertEqual((await self.write(target_id, same)).status_code, 403)
        signed = await self.proof(target_id)
        self.assertEqual((await self.write(self.original_key_id, signed)).status_code, 403)
        response = await self.write(target_id, signed)
        self.assertEqual((response.status_code, response.json().get("status")), (200, "revoked"))
        self.assertEqual((await self.write(target_id, signed)).status_code, 403)
        async with self.sessions() as db:
            target = await db.get(AdminPwaCredential, target_id)
            original = await db.get(AdminPwaCredential, self.original_key_id)
            proof = await db.get(AdminPwaStepUp, signed)
            audits = (await db.scalars(select(AdminPwaCommandAudit))).all()
            self.assertIsNotNone(target.revoked_at)
            self.assertIsNone(original.revoked_at)
            self.assertEqual(proof.status, "consumed")
            self.assertEqual([(row.action, row.target, row.actor_user_id) for row in audits],
                             [("owner.passkey.revoke", target_id, 101)])
        async with self.sessions() as db:
            # This new canonical-only action does not open any old writer.
            self.assertIsNone(await begin_step_up(
                db, session_cookie=fixtures.COOKIE, settings_obj=self.settings,
                action="payments.review", target="1", payload={"fixture": True},
            ))


@unittest.skipUnless(os.environ.get("ADMIN_PWA_TEST_DATABASE_URL"),
                     "requires disposable PostgreSQL")
class OwnerKeyManagementPostgresTests(KeyFixtures, unittest.IsolatedAsyncioTestCase):
    asyncSetUp = pg.AdminPwaSettingsPostgresTests.asyncSetUp
    asyncTearDown = pg.AdminPwaSettingsPostgresTests.asyncTearDown

    async def test_target_credential_precedes_user_lock_and_consumption_is_atomic(self):
        await self.setup_owner()
        target_id, _, _ = await self.second_key()
        proof = await self.proof(target_id)
        reached = asyncio.Event()

        def observe(conn, cursor, statement, parameters, context, executemany):
            if ("FROM admin_pwa_credentials" in statement and "FOR UPDATE" in statement
                    and " OR " in statement):
                reached.set()

        event.listen(self.engine.sync_engine, "before_cursor_execute", observe)
        writer = None
        try:
            async with self.sessions.begin() as browser_key:
                await browser_key.scalar(select(AdminPwaCredential.id).where(
                    AdminPwaCredential.id == target_id,
                ).with_for_update())
                writer = asyncio.create_task(self.write(target_id, proof))
                await asyncio.wait_for(reached.wait(), timeout=5)
                self.assertFalse(writer.done())
                # A browser holding the target key can still lock its User
                # while revocation waits for that key, so login cannot deadlock.
                self.assertEqual(await browser_key.scalar(select(User.id).where(
                    User.id == 101,
                ).with_for_update(nowait=True)), 101)
            outcome = await asyncio.wait_for(writer, timeout=6)
            self.assertEqual(outcome.status_code, 200, outcome.text)
        finally:
            event.remove(self.engine.sync_engine, "before_cursor_execute", observe)
            if writer is not None and not writer.done():
                writer.cancel()
                await asyncio.gather(writer, return_exceptions=True)

    async def test_both_inflight_removals_cannot_leave_zero_keys(self):
        await self.setup_owner()
        target_id, target_raw, target_signer = await self.second_key()
        first = await self.proof(target_id)
        second = await self.proof(self.original_key_id, signer=target_signer, raw=target_raw)
        outcomes = await asyncio.gather(self.write(target_id, first), self.write(self.original_key_id, second))
        self.assertEqual(sorted(reply.status_code for reply in outcomes), [200, 403])
        async with self.sessions() as db:
            usable = (await db.scalars(select(AdminPwaCredential).where(
                AdminPwaCredential.user_id == 101, AdminPwaCredential.revoked_at.is_(None),
            ))).all()
            self.assertEqual(len(usable), 1)
            audits = (await db.scalars(select(AdminPwaCommandAudit))).all()
            self.assertEqual(len(audits), 1)
