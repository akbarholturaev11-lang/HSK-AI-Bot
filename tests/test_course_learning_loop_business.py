"""Frozen eligibility and full, canonical, approval-time Pro outcomes."""
import json
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import AsyncMock, patch

from pydantic import ValidationError
from sqlalchemy import insert, select

from app.admin_api.pwa_analytics_learning_loop import qualified_day_report
from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.db.models.lava import LavaInvoice as Invoice
from app.db.models.payment import Payment
from app.db.models.user import User
from app.services.course_learning_loop_service import Assignment, CourseLearningLoopService, EXPERIMENT_ID
from app.services.hsk30_unlock_service import HSK30_UNLOCK_PLAN_TYPE
from app.services.lava.terms import LAVA_PAYMENT_METHOD
from tests import test_course_learning_loop_service as fixtures
from tests import test_course_learning_loop_postgres as pg
from tests import test_pwa_pro_funnel_chain as pro
from tests import test_android_pro_funnel_chain as android_pro

STAMP = fixtures.STAMP


class BusinessTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.LearningLoopTests.asyncSetUp
    asyncTearDown = fixtures.LearningLoopTests.asyncTearDown

    async def enroll(self, db, uid, at=STAMP):
        service = CourseLearningLoopService(db)
        await service.save_settings(mode="ab", veto=False, now=at)
        result = await service.resolve_map(await db.get(User, uid), client="android", capability=EXPERIMENT_ID, now=at)
        self.assertIsNotNone(result)
        a, invalid = await service._assignment(uid)
        self.assertFalse(invalid)
        return a

    async def payment(self, db, uid, at, **values):
        data = dict(user_id=uid, plan_type="1_month", amount=20, currency="USD",
            payment_status="approved", submitted_at=at - timedelta(days=1), reviewed_at=at)
        data.update(values)
        row = Payment(**data)
        db.add(row)
        await db.flush()
        return row

    async def lava(self, db, uid, at, *, status="paid", kind="first", linked=True):
        payment = await self.payment(db, uid, at, payment_method=LAVA_PAYMENT_METHOD,
            payment_status={"refunded":"refunded", "chargeback_open":"chargeback",
                            "chargeback_lost":"chargeback"}.get(status, "approved")) if linked else None
        row = Invoice(contract_id=f"synthetic-{uid}-{payment.id if payment else 'orphan'}", user_id=uid,
            plan_type="1_month", currency="USD", paid_amount=Decimal("20"), kind=kind,
            status=status, paid_at=at + timedelta(microseconds=1), payment_id=payment.id if payment else None,
            granted_days=30, granted_from=at, granted_until=at + timedelta(days=30), created_at=at)
        db.add(row)
        await db.flush()
        return row

    async def report(self, db, now=STAMP + timedelta(days=8)):
        report = await qualified_day_report(db, since=None, now=now)
        self.assertIsNone(report["analysis"])
        self.assertFalse(db.new or db.dirty or db.deleted)
        return report

    def totals(self, report, key="purchase"):
        groups = [g["business"][key] for arm in report["groups"].values() for g in arm.values()]
        return {name: sum(g[name] for g in groups) for name in groups[0] if isinstance(groups[0][name], int)}

    async def test_first_enrollment_freezes_trial_and_sales_before_later_payment(self):
        async with self.sessions() as db:
            user = await db.get(User, 1)
            user.trial_used = True
            db.add(Event(user_id=1, telegram_id=7001, source="sales_value_v1", event_name="sales_offer_assigned",
                dedupe_key="sales_value_v1:assigned", created_at=STAMP - timedelta(hours=1),
                payload_json=json.dumps(dict(experiment_id="sales_value_v1", arm="control", bucket=80,
                                             treatment_percent=50, assigned_mode="ab"))))
            await db.flush()
            original = await self.enroll(db, 1)
            self.assertEqual(original.version, 2)
            self.assertEqual(original.purchase_eligibility, "eligible")
            self.assertTrue(original.business.trial_used)
            self.assertEqual(original.business.sales_arm, "control")
            await db.commit()
            await self.payment(db, 1, STAMP + timedelta(hours=1))
            user.trial_used = False
            await db.commit()
            service = CourseLearningLoopService(db)
            await service.resolve_map(user, client="iphone_pwa", capability=EXPERIMENT_ID, now=STAMP + timedelta(days=2))
            current, invalid = await service._assignment(1)
            self.assertFalse(invalid)
            self.assertEqual(current, original)
            await db.commit()
            report = await self.report(db)
            group = report["groups"][original.arm][original.cohort]["business"]
            self.assertEqual(group["trial_subgroups"]["used"]["verified_first_paid"], 1)
            self.assertEqual(group["sales_balance"]["control"], 1)

    async def test_prior_refunds_chargebacks_and_positive_purchase_exclude_but_unlock_does_not(self):
        async with self.sessions() as db:
            for uid, status in ((1,"approved"),(2,"refunded"),(3,"chargeback")):
                await self.payment(db, uid, STAMP - timedelta(days=1), payment_status=status)
            await self.payment(db, 4, STAMP - timedelta(days=1), plan_type=HSK30_UNLOCK_PLAN_TYPE)
            await self.payment(db, 4, STAMP - timedelta(days=1), amount=0)
            for uid in (1,2,3,4):
                a = await self.enroll(db, uid)
                self.assertEqual(a.purchase_eligibility, "prior_paid" if uid < 4 else "eligible")
            await db.commit()
            totals = self.totals(await self.report(db), "eligibility")
            self.assertEqual(totals, dict(eligible=1, prior_paid=3, unknown=0))

    async def test_paid_access_without_ledger_and_orphan_grants_remain_unknown(self):
        async with self.sessions() as db:
            (await db.get(User, 1)).payment_status = "approved"  # May be a manual grant.
            await self.lava(db, 2, STAMP - timedelta(hours=1), linked=False)
            for uid in (1,2):
                a = await self.enroll(db, uid)
                self.assertEqual(a.purchase_eligibility, "unknown")
                self.assertEqual(a.business.history, "unknown")

    async def test_original_approval_half_open_window_maturity_and_account_dedupe(self):
        async with self.sessions() as db:
            for uid in (1,2,3,4):
                await self.enroll(db, uid)
            await self.payment(db, 1, STAMP, submitted_at=STAMP - timedelta(days=2), source="telegram_bot")
            await self.payment(db, 1, STAMP + timedelta(hours=20), source="pwa")
            await self.payment(db, 2, STAMP + timedelta(hours=168, microseconds=-1), source="android")
            await self.payment(db, 3, STAMP + timedelta(hours=168))
            await self.payment(db, 4, STAMP + timedelta(hours=1), payment_status="pending", reviewed_at=None)
            await db.commit()
            before = self.totals(await self.report(db, STAMP + timedelta(hours=168, microseconds=-1)))
            self.assertEqual((before["matured"],before["immature"]), (0,4))
            result = self.totals(await self.report(db, STAMP + timedelta(hours=168)))
            self.assertEqual((result["matured"],result["verified_first_paid"],result["unknown_outcome"]), (4,2,0))

    async def test_cross_surface_lava_reversals_and_restoration_keep_first_approval(self):
        async with self.sessions() as db:
            for uid, status in enumerate(("refunded","chargeback_open","chargeback_won","chargeback_lost"),1):
                await self.enroll(db, uid)
                row = await self.lava(db, uid, STAMP + timedelta(hours=1), status=status)
                if status == "chargeback_won":
                    # The restore writer changes grant dates, not reviewed_at.
                    row.granted_from = STAMP + timedelta(days=20)
                    row.granted_until = STAMP + timedelta(days=50)
            await db.commit()
            total = self.totals(await self.report(db))
            self.assertEqual(total["verified_first_paid"], 4)
            self.assertEqual(total["unlinked_attempt"], 4)
            for key in ("refunded","chargeback_open","chargeback_won","chargeback_lost"):
                self.assertEqual(total[key], 1)

    async def test_missing_grant_and_renewal_are_unknown_but_do_not_erase_a_real_first_purchase(self):
        async with self.sessions() as db:
            for uid in (1,2,3,4):
                await self.enroll(db, uid)
            await self.lava(db, 1, STAMP + timedelta(hours=1), kind="renewal")
            await self.payment(db, 2, STAMP + timedelta(hours=1), payment_method=LAVA_PAYMENT_METHOD)
            await self.lava(db, 3, STAMP + timedelta(hours=1), linked=False)
            await self.payment(db, 4, STAMP + timedelta(hours=1))
            await self.lava(db, 4, STAMP + timedelta(hours=2), kind="renewal")
            await db.commit()
            report = await self.report(db)
            total = self.totals(report)
            self.assertEqual((total["matured"],total["unknown_outcome"],total["verified_first_paid"]), (4,3,1))
            for arm in report["groups"].values():
                for group in arm.values():
                    p = group["business"]["purchase"]
                    if p["unknown_outcome"]:
                        self.assertIsNone(p["conversion_rate"])

    async def test_canonical_owner_wins_over_stale_telegram_and_null_never_joins_native(self):
        async with self.sessions() as db:
            await self.enroll(db, 1)
            await self.enroll(db, 2)
            await self.payment(db, 2, STAMP + timedelta(hours=1), user_telegram_id=7001)
            await self.payment(db, None, STAMP + timedelta(hours=1), user_telegram_id=7001)
            await self.payment(db, None, STAMP + timedelta(hours=2))
            await db.commit()
            report = await self.report(db)
            self.assertEqual(self.totals(report)["verified_first_paid"], 2)
            self.assertEqual(report["purchase_conversion"]["unresolved_owners"]["payments"], 1)
            self.assertEqual(sum(g["business"]["payments"]["verified"] for arm in report["groups"].values() for g in arm.values()), 2)
            for private in ('"user_id"','"telegram_id"','"payment_id"','"payload_json"',"Synthetic learner"):
                self.assertNotIn(private, json.dumps(report))

    async def test_later_linked_prior_history_is_unknown_without_rewriting_frozen_eligibility(self):
        async with self.sessions() as db:
            a = await self.enroll(db,2)
            await self.payment(db,None,STAMP-timedelta(days=1),user_telegram_id=8002)
            (await db.get(User,2)).telegram_id = 8002
            await db.commit()
            report = await self.report(db)
            outcome = report["groups"][a.arm][a.cohort]["business"]["purchase"]
            self.assertEqual((outcome["matured"],outcome["verified_first_paid"],outcome["unknown_outcome"]),(1,0,1))
            self.assertIsNone(outcome["conversion_rate"])
            current, invalid = await CourseLearningLoopService(db)._assignment(2)
            self.assertFalse(invalid)
            self.assertEqual(current.purchase_eligibility,"eligible")

    async def test_missing_approval_grant_and_zero_grants_are_not_paid_but_small_verified_lava_is(self):
        async with self.sessions() as db:
            for uid in (1,2,3,4):
                await self.enroll(db,uid)
            await self.payment(db,1,STAMP+timedelta(hours=1),reviewed_at=None)
            small = await self.lava(db,2,STAMP+timedelta(hours=1))
            small.paid_amount = Decimal("0.40")
            (await db.get(Payment,small.payment_id)).amount = 0  # integer rounding is not a free grant
            broken = await self.lava(db,3,STAMP+timedelta(hours=1))
            broken.granted_days = None
            await self.payment(db,4,STAMP+timedelta(hours=1),amount=0)
            await db.commit()
            total = self.totals(await self.report(db))
            self.assertEqual((total["matured"],total["verified_first_paid"],total["unknown_outcome"]),(4,1,2))

    async def test_sales_assignment_is_as_of_enrollment_and_canonical_not_future_exposure(self):
        async with self.sessions() as db:
            for uid, at in ((2,STAMP-timedelta(hours=1)),(1,STAMP+timedelta(hours=1))):
                db.add(Event(user_id=uid,telegram_id=7001 if uid==2 else None,event_name="sales_offer_assigned",source="sales_value_v1",
                    dedupe_key="sales_value_v1:assigned",created_at=at,payload_json=json.dumps(dict(
                        experiment_id="sales_value_v1",arm="control",bucket=80,treatment_percent=50,assigned_mode="ab"))))
            await db.flush()
            first = await self.enroll(db,1)
            other = await self.enroll(db,2)
            self.assertEqual(first.business.sales_arm,"unassigned")
            self.assertEqual(other.business.sales_arm,"control")
            await db.commit()
            await CourseLearningLoopService(db).resolve_map(await db.get(User,1),client="android",
                capability=EXPERIMENT_ID,now=STAMP+timedelta(days=2))
            current, invalid = await CourseLearningLoopService(db)._assignment(1)
            self.assertFalse(invalid)
            self.assertEqual(current.business.sales_arm,"unassigned")

    async def test_real_manual_review_grants_pro_and_retains_enrollment_eligibility(self):
        from app.services.admin_payment_review_service import lock_pending_payment, review_locked_payment
        from app.db.models.ai_usage import AIUsageBudget
        at = datetime.now(timezone.utc)
        async with self.sessions() as db:
            a = await self.enroll(db,1,at)
            payment = await self.payment(db,1,at,payment_status="pending",reviewed_at=None)
            await db.commit()
            await db.begin()
            payment, user = await lock_pending_payment(db,payment.id)
            with patch('app.services.ai_usage_budget_service.AIUsageBudgetService._live_or_manual_usd_rates',
                       new=AsyncMock(return_value={'tjs':10,'cny':7})):
                await review_locked_payment(db,payment=payment,user=user,decision="approve",comment="Synthetic QA")
            await db.commit()
            self.assertEqual(user.payment_status,"approved")
            self.assertIsNotNone(await db.scalar(select(AIUsageBudget).where(AIUsageBudget.payment_id==payment.id)))
            current, invalid = await CourseLearningLoopService(db)._assignment(1)
            self.assertFalse(invalid)
            self.assertEqual(current.purchase_eligibility,"eligible")
            report = await self.report(db,at+timedelta(days=8))
            self.assertEqual(report["groups"][a.arm][a.cohort]["business"]["purchase"]["verified_first_paid"],1)

    async def test_legacy_bytes_stay_unknown_and_version_two_requires_complete_frozen_fields(self):
        async with self.sessions() as db:
            original = await self.enroll(db, 1)
            row = await db.scalar(select(Event).where(Event.user_id == 1, Event.event_name == "learning_loop_assigned"))
            old = original.model_dump(mode="json")
            old.update(version=1, purchase_eligibility="unknown")
            old.pop("business")
            row.payload_json = json.dumps(old)
            await self.payment(db, 1, STAMP + timedelta(hours=1))
            await db.commit()
            a, invalid = await CourseLearningLoopService(db)._assignment(1)
            self.assertFalse(invalid)
            self.assertIsNone(a.business)
            self.assertEqual(self.totals(await self.report(db))["eligible_assigned"], 0)
            for field in ("history","trial_used","sales_arm"):
                bad = original.model_dump(mode="json")
                bad["business"].pop(field)
                with self.assertRaises(ValidationError):
                    Assignment.model_validate_json(json.dumps(bad))

    async def test_full_financial_history_beyond_5000_rows_and_30_days(self):
        start = STAMP
        async with self.sessions() as db:
            (await db.get(User, 1)).created_at = start - timedelta(days=1)
            await db.flush()
            await self.enroll(db, 1, start)
            await db.execute(insert(Payment), [dict(user_id=1, plan_type="1_month", amount=20,
                currency="USD", payment_status="approved", submitted_at=start,
                reviewed_at=start + timedelta(hours=1, seconds=i)) for i in range(5101)])
            await db.commit()
            report = await self.report(db, STAMP + timedelta(days=60))
            self.assertEqual(self.totals(report)["verified_first_paid"], 1)
            self.assertEqual(sum(g["business"]["payments"]["verified"] for arm in report["groups"].values() for g in arm.values()), 5101)


@unittest.skipUnless(pg.URL, "requires isolated local LEARNING_LOOP_TEST_DATABASE_URL")
class BusinessPostgresTests(BusinessTests):
    async def asyncSetUp(self):
        await pg.LearningLoopPostgresTests.asyncSetUp(self)
        async with self.sessions() as db:
            (await db.get(User,1)).telegram_id = 7001
            db.add_all([User(id=uid,telegram_id=None,level="hsk1",status="free",created_at=STAMP)
                        for uid in (3,4)])
            await db.commit()

    asyncTearDown = pg.LearningLoopPostgresTests.asyncTearDown


@unittest.skipUnless(pro.URL.startswith("postgresql+asyncpg://"), "requires isolated analytics PostgreSQL")
class BusinessPaymentChainTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = pro.PwaProFunnelChainTests.asyncSetUp
    asyncTearDown = pro.PwaProFunnelChainTests.asyncTearDown
    pwa_headers = pro.PwaProFunnelChainTests.pwa_headers
    native_headers = android_pro.AndroidProFunnelChainTests.native_headers
    webhook = pro.PwaProFunnelChainTests.webhook

    async def prove_purchase(self, transport):
        from fastapi import FastAPI
        from httpx import ASGITransport, AsyncClient
        from types import SimpleNamespace
        from app.admin_api.pwa_analytics_transport import create_admin_pwa_analytics_router
        from app.admin_api.pwa_sessions import ADMIN_PWA_COOKIE_NAME
        from tests.lava_fakes import payment_webhook, refund_webhook
        headers = await (self.native_headers() if transport == "android" else self.pwa_headers())
        enrolled = datetime.now(timezone.utc)
        async with self.sessions() as db:
            service = CourseLearningLoopService(db)
            await service.save_settings(mode="ab",veto=False,now=enrolled)
            await service.resolve_map(await db.get(User,2),client="iphone_pwa" if transport=="android" else "android",
                capability=EXPERIMENT_ID,now=enrolled)
            a, invalid = await service._assignment(2)
            self.assertFalse(invalid)
            self.assertEqual(a.purchase_eligibility,"eligible")
            await db.commit()
        body = {"plan_type":"1_month","email":"loop-chain@example.com"}
        # Deliberately omit attempt correlation: a verified account purchase
        # cannot disappear just because no inline attempt can be reconstructed.
        started = await self.client.post(f"/api/v3/{transport}/subscription/lava/start",headers=headers,json=body)
        self.assertEqual(started.status_code,200,started.text)
        contract = started.json()["payment_url"].rsplit("/",1)[1]
        self.fake.complete(contract)
        await self.webhook(payment_webhook("payment.success",contract,email=body["email"]))
        admin = FastAPI()
        admin.include_router(create_admin_pwa_analytics_router(session_factory=self.sessions,settings_obj=SimpleNamespace(
            ADMIN_PWA_ENABLED=True,ADMIN_PWA_PUBLIC_ORIGIN=pro.ADMIN_ORIGIN,admin_id_list=[pro.ADMIN_TELEGRAM_ID])))
        async with AsyncClient(transport=ASGITransport(app=admin),base_url=pro.ADMIN_ORIGIN) as client:
            response = await client.post("/api/admin/v1/analytics",json={"section":"experiments","platform":"overall","period":"all_time"},
                headers={"Origin":pro.ADMIN_ORIGIN,"Cookie":ADMIN_PWA_COOKIE_NAME+"="+pro.ADMIN_COOKIE})
        self.assertEqual(response.status_code,200,response.text)
        live = response.json()["metrics"]["learning_loop"]["outcomes"]["groups"][a.arm][a.cohort]["business"]
        self.assertEqual((live["purchase"]["eligible_assigned"],live["purchase"]["immature"],live["payments"]["verified"]),(1,1,1))
        for refund in (False,True):
            if refund:
                await self.webhook(refund_webhook(email=body["email"]))
            async with self.sessions() as db:
                report = await qualified_day_report(db,since=None,now=enrolled+timedelta(days=8))
                outcome = report["groups"][a.arm][a.cohort]["business"]["purchase"]
                self.assertEqual((outcome["matured"],outcome["verified_first_paid"],outcome["unlinked_attempt"]),(1,1,1))
                self.assertEqual(outcome["refunded"],int(refund))
                self.assertIsNone(report["analysis"])
        for private in (contract,body["email"],'"user_id"','"payment_id"'):
            self.assertNotIn(private,json.dumps(response.json()))

    async def test_pwa_paid_grant_and_refund_reach_immutable_account_outcome(self):
        await self.prove_purchase("pwa")

    async def test_android_paid_grant_and_refund_reach_immutable_account_outcome(self):
        await self.prove_purchase("android")
