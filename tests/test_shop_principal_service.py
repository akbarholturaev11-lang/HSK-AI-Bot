import unittest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db import models
from app.db.base import Base
from app.db.models.user import User
from app.db.models.user_identity import UserIdentity
from app.db.models.shared_principal import SharedPrincipal, PrincipalProvider
from app.services.shared_principal_service import SharedPrincipalService, PrincipalError, SHOP_PURPOSE, LEARNER_PURPOSE
from tests.test_identity_link_service import _settings, _verified, _user


class PrincipalServiceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite://")
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def test_shop_google_and_telegram_create_no_learner_or_side_effects(self):
        async with self.sessions() as db:
            svc = SharedPrincipalService(db, _settings())
            for provider, subject in (("google", "google-buyer"), ("telegram", "925001")):
                verified = _verified(provider=provider, subject=subject)
                first = await svc.resolve(verified, purpose=SHOP_PURPOSE)
                again = await svc.resolve(verified, purpose=SHOP_PURPOSE)
                self.assertEqual(first.id, again.id)
                self.assertIsNone(first.learner_user_id)
                with self.assertRaises(PrincipalError):
                    await svc.enroll(first.id, purpose=SHOP_PURPOSE)
            self.assertEqual(await db.scalar(select(func.count(User.id))), 0)
            self.assertEqual(await db.scalar(select(func.count(UserIdentity.id))), 0)
            for name in ("referrals", "smart_reminder_jobs", "conversion_funnel_events"):
                self.assertEqual(await db.scalar(select(func.count()).select_from(Base.metadata.tables[name])), 0)

    async def test_intentional_enrollment_once_and_existing_pro_unchanged(self):
        async with self.sessions() as db:
            svc = SharedPrincipalService(db, _settings())
            proof = _verified(subject="buyer")
            principal = await svc.resolve(proof, purpose=SHOP_PURPOSE)
            user, created = await svc.enroll(principal.id, purpose=LEARNER_PURPOSE, verified=proof)
            self.assertTrue(created)
            user.status = "active"
            user.payment_status = "approved"
            user.questions_used = 3
            same, created = await svc.enroll(principal.id, purpose=LEARNER_PURPOSE, verified=proof)
            self.assertFalse(created)
            self.assertEqual((same.id,same.status,same.payment_status,same.questions_used), (user.id,"active","approved",3))
            self.assertEqual((await svc.resolve(proof, purpose=SHOP_PURPOSE)).id, principal.id)
            self.assertEqual(await db.scalar(select(func.count(User.id))), 1)

    async def test_existing_verified_identity_reuses_learner_and_rejects_tombstone(self):
        async with self.sessions() as db:
            user = _user(17, 9123, "Existing")
            db.add(user)
            await db.flush()
            svc = SharedPrincipalService(db, _settings())
            proof = _verified(provider="telegram", subject="9123")
            principal = await svc.resolve(proof, purpose=SHOP_PURPOSE)
            self.assertEqual(principal.learner_user_id,17)
            principal.status = "deleted"
            await db.flush()
            with self.assertRaises(PrincipalError):
                await svc.resolve(proof, purpose=SHOP_PURPOSE)
            self.assertEqual(await db.scalar(select(func.count(User.id))), 1)

    async def test_purpose_is_not_link_or_delete_and_email_never_resolves(self):
        async with self.sessions() as db:
            svc = SharedPrincipalService(db, _settings())
            one = await svc.resolve(_verified(subject="a"), purpose=SHOP_PURPOSE)
            two = await svc.resolve(_verified(subject="b"), purpose=SHOP_PURPOSE)
            self.assertNotEqual(one.id,two.id)
            for purpose in ("account_link", "account_delete", "shop_bot_updates_pairing", "admin_session"):
                with self.assertRaises(PrincipalError):
                    await svc.resolve(_verified(), purpose=purpose)
