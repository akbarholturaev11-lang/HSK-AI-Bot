"""Step 7.16: Monotonic revocations, final-method unlink guard, commerce-preserving
learner deletion, and Shop deletion leaving parent PRO untouched.
"""
import unittest

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db import models  # noqa: F401 - register all SQLAlchemy tables
from app.db.base import Base
from app.db.models.shared_principal import PrincipalProvider, SharedPrincipal
from app.db.models.user import User
from app.services.account_deletion_service import AccountDeletionError, AccountDeletionService
from app.services.shared_principal_service import LEARNER_PURPOSE, SHOP_PURPOSE, SharedPrincipalService
from tests.test_identity_link_service import _settings, _user, _verified


class ShopAccountRevocation716Tests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite://")
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def test_learning_deletion_leaves_retained_commerce_recoverable(self):
        async with self.sessions() as db:
            settings = _settings()
            user = _user(101, 770101, "Learner Buyer")
            db.add(user)
            await db.flush()

            psvc = SharedPrincipalService(db, settings)
            tg_proof = _verified(provider="telegram", subject="770101")
            principal = await psvc.resolve(tg_proof, purpose=SHOP_PURPOSE)
            self.assertEqual(principal.learner_user_id, 101)
            initial_epoch = principal.revocation_epoch
            await db.commit()

            dsvc = AccountDeletionService(db, settings)
            submitted = await dsvc.submit_telegram(770101)
            processed = await dsvc.process(request_id=submitted["request_id"], expected_user_id=101)

            self.assertEqual(processed["status"], "completed")
            self.assertTrue(processed["retained_commerce_recoverable"])
            self.assertEqual(processed["principal_id"], principal.id)
            self.assertEqual(processed["revocation_epoch"], initial_epoch + 1)

            # Learner row is deleted, but SharedPrincipal + active provider remain recoverable for commerce.
            self.assertIsNone(await db.get(User, 101))
            survived = await db.get(SharedPrincipal, principal.id)
            self.assertIsNotNone(survived)
            self.assertIsNone(survived.learner_user_id)
            self.assertEqual(survived.status, "active")
            self.assertEqual(survived.revocation_epoch, initial_epoch + 1)

            recovered = await psvc.resolve(tg_proof, purpose=SHOP_PURPOSE)
            self.assertEqual(recovered.id, principal.id)
            self.assertEqual(await db.scalar(select(func.count(User.id))), 0)

    async def test_monotonic_global_logout_rejects_stale_epochs_and_preserves_pro(self):
        async with self.sessions() as db:
            settings = _settings()
            psvc = SharedPrincipalService(db, settings)
            proof = _verified(provider="google", subject="g-716-pro")
            principal = await psvc.resolve(proof, purpose=SHOP_PURPOSE)
            learner, _ = await psvc.enroll(principal.id, purpose=LEARNER_PURPOSE, verified=proof)
            learner.status = "active"
            learner.payment_status = "approved"
            await db.commit()

            dsvc = AccountDeletionService(db, settings)
            out1 = await dsvc.revoke_all_sessions(principal_id=principal.id, reason="sign_out_everywhere")
            self.assertTrue(out1["ok"])
            self.assertEqual(out1["revocation_epoch"], 1)
            self.assertTrue(out1["parent_pro_untouched"])

            jumped = await dsvc.apply_monotonic_revocation(principal_id=principal.id, min_epoch=5)
            self.assertTrue(jumped["applied"])
            self.assertFalse(jumped["stale_event"])
            self.assertEqual(jumped["revocation_epoch"], 5)

            # Late stale event with epoch 3 cannot lower monotonic epoch 5.
            stale = await dsvc.apply_monotonic_revocation(principal_id=principal.id, min_epoch=3)
            self.assertFalse(stale["applied"])
            self.assertTrue(stale["stale_event"])
            self.assertEqual(stale["revocation_epoch"], 5)

            refreshed_user = await db.get(User, learner.id)
            self.assertEqual(refreshed_user.payment_status, "approved")
            self.assertEqual(refreshed_user.status, "active")

    async def test_unlink_provider_keeps_final_sign_in_method_recoverable(self):
        async with self.sessions() as db:
            settings = _settings()
            psvc = SharedPrincipalService(db, settings)
            g_proof = _verified(provider="google", subject="g-716-unlink")
            principal = await psvc.resolve(g_proof, purpose=SHOP_PURPOSE)
            dsvc = AccountDeletionService(db, settings)

            # Attach a second active provider (telegram) to the same principal.
            db.add(
                PrincipalProvider(
                    principal_id=principal.id,
                    provider="telegram",
                    subject_hash=dsvc.auth.identity_subject_hash("telegram", "880716"),
                    status="active",
                )
            )
            await db.commit()

            # Unlinking telegram succeeds because google remains active.
            unlinked = await dsvc.unlink_provider(
                principal_id=principal.id, provider="telegram", subject="880716"
            )
            self.assertTrue(unlinked["ok"])
            self.assertEqual(unlinked["remaining_active_methods"], 1)
            self.assertEqual(unlinked["revocation_epoch"], 1)

            # Attempting to unlink the final remaining method (google) is rejected.
            with self.assertRaises(AccountDeletionError) as ctx:
                await dsvc.unlink_provider(
                    principal_id=principal.id, provider="google", subject="g-716-unlink"
                )
            self.assertEqual(ctx.exception.code, "cannot_unlink_last_method")
            self.assertEqual(ctx.exception.status_code, 409)

    async def test_shop_membership_deletion_does_not_remove_parent_pro(self):
        async with self.sessions() as db:
            settings = _settings()
            psvc = SharedPrincipalService(db, settings)
            proof = _verified(provider="google", subject="g-716-shop-del")
            principal = await psvc.resolve(proof, purpose=SHOP_PURPOSE)
            learner, _ = await psvc.enroll(principal.id, purpose=LEARNER_PURPOSE, verified=proof)
            learner.status = "active"
            learner.payment_status = "approved"
            learner.questions_used = 12
            await db.commit()

            dsvc = AccountDeletionService(db, settings)
            res = await dsvc.record_shop_membership_deleted(principal_id=principal.id)
            self.assertTrue(res["ok"])
            self.assertEqual(res["scope"], "shop_membership_deleted")
            self.assertEqual(res["revocation_epoch"], 1)
            self.assertTrue(res["learner_untouched"])
            self.assertTrue(res["parent_pro_untouched"])

            still_pro = await db.get(User, learner.id)
            self.assertIsNotNone(still_pro)
            self.assertEqual(still_pro.status, "active")
            self.assertEqual(still_pro.payment_status, "approved")
            self.assertEqual(still_pro.questions_used, 12)
