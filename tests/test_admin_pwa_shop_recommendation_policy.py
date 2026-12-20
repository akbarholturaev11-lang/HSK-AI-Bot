"""Parent-owned Shop learner recommendation policy (Unified Admin §11.2).

Pure SHOW/NO_SHOW decisions plus the signed Marketing command that stores the
owner policy. The policy is hidden until the Shop bridge is authorized.
"""
import json
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from pydantic import ValidationError
from sqlalchemy import func, select

from app.admin_api import pwa_marketing as marketing
from app.admin_api.pwa_step_up import operation_digest
from app.db.models.admin_pwa_command import AdminPwaCommandAudit
from app.db.models.admin_pwa_step_up import AdminPwaStepUp
from app.db.models.bot_setting import BotSetting
from app.services.shop_recommendation_policy import (
    SHOP_RECOMMENDATION_POLICY_KEY,
    CatalogSnapshot,
    ShopRecommendationPolicy,
    SnapshotOffer,
    decide,
)
from tests import test_admin_pwa_marketing as marketing_tests
from tests import test_admin_pwa_payment_review as fixtures

NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
ON = ShopRecommendationPolicy(enabled=True)
LAKLAK = SnapshotOffer("notebook", "laklak", True, "https://laklak.tj/p/notebook")
CHINA = SnapshotOffer("board", "china_preorder", True, "https://shop.hskai.app/p/board")


def snapshot(*offers, age=timedelta(hours=1)):
    return CatalogSnapshot(revision="r1", generated_at=NOW - age, offers=tuple(offers))


def evaluate(policy=ON, **overrides):
    values = dict(now=NOW, country="TJ", snapshot=snapshot(LAKLAK, CHINA),
                  candidate_refs=["notebook"], account_created_at=NOW - timedelta(days=10),
                  last_account_shown_at=None, product_last_shown={})
    values.update(overrides)
    return decide(policy, **values)


class ShopRecommendationDecisionTests(unittest.TestCase):
    def test_default_policy_is_off_and_malformed_storage_stays_off(self):
        self.assertEqual(evaluate(ShopRecommendationPolicy()).reason, "policy_off")
        for raw in (None, "", "not json", "[]", json.dumps({"enabled": "yes"}),
                    json.dumps({"enabled": True, "new_account_hours": 10_000})):
            policy = ShopRecommendationPolicy.from_raw(raw)
            self.assertFalse(policy.enabled, raw)
            self.assertFalse(policy.china_preorder_enabled)
            self.assertEqual((policy.new_account_hours, policy.account_interval_days,
                              policy.product_repeat_days), (48, 3, 7))

    def test_eligible_tj_learner_gets_the_first_ranked_available_offer(self):
        decision = evaluate()
        self.assertTrue(decision.show)
        self.assertEqual(decision.offer, LAKLAK)
        self.assertTrue(evaluate(country="tj").show)

    def test_region_is_tj_only_and_unknown_is_no_show(self):
        for country in (None, "", "UZ", "RU", "TJK", 7):
            self.assertEqual(evaluate(country=country).reason, "region", country)

    def test_weak_evidence_and_missing_or_stale_snapshot_are_no_show(self):
        self.assertEqual(evaluate(candidate_refs=[]).reason, "no_evidence")
        self.assertEqual(evaluate(snapshot=None).reason, "snapshot_missing")
        self.assertEqual(evaluate(snapshot=snapshot(LAKLAK, age=timedelta(hours=25))).reason, "snapshot_stale")
        self.assertEqual(evaluate(snapshot=snapshot(LAKLAK, age=-timedelta(minutes=5))).reason, "snapshot_stale")
        fresh = ShopRecommendationPolicy(enabled=True, snapshot_max_age_hours=48)
        self.assertTrue(evaluate(fresh, snapshot=snapshot(LAKLAK, age=timedelta(hours=25))).show)

    def test_new_account_account_interval_and_product_repeat_caps(self):
        self.assertEqual(evaluate(account_created_at=None).reason, "new_account")
        self.assertEqual(evaluate(account_created_at=NOW - timedelta(hours=47)).reason, "new_account")
        self.assertTrue(evaluate(account_created_at=NOW - timedelta(hours=48)).show)
        self.assertEqual(evaluate(last_account_shown_at=NOW - timedelta(days=2)).reason, "account_interval")
        self.assertTrue(evaluate(last_account_shown_at=NOW - timedelta(days=3)).show)
        repeated = {"notebook": NOW - timedelta(days=6)}
        self.assertEqual(evaluate(product_last_shown=repeated).reason, "product_repeat")
        self.assertTrue(evaluate(product_last_shown={"notebook": NOW - timedelta(days=7)}).show)
        both = evaluate(ShopRecommendationPolicy(enabled=True, china_preorder_enabled=True),
                        candidate_refs=["notebook", "board"], product_last_shown=repeated)
        self.assertEqual(both.offer, CHINA)

    def test_source_flags_availability_and_destination_are_independent(self):
        self.assertEqual(evaluate(candidate_refs=["board"]).reason, "no_offer")  # China OFF by default
        china = ShopRecommendationPolicy(enabled=True, china_preorder_enabled=True)
        self.assertEqual(evaluate(china, candidate_refs=["board"]).offer, CHINA)
        no_laklak = ShopRecommendationPolicy(enabled=True, laklak_enabled=False)
        self.assertEqual(evaluate(no_laklak).reason, "no_offer")
        for offer in (SnapshotOffer("notebook", "laklak", False, LAKLAK.url),
                      SnapshotOffer("notebook", "laklak", True, "http://laklak.tj/p"),
                      SnapshotOffer("notebook", "laklak", True, "https://user:pw@laklak.tj/p"),
                      SnapshotOffer("notebook", "laklak", True, "javascript:alert(1)"),
                      SnapshotOffer("notebook", "other", True, LAKLAK.url)):
            self.assertEqual(evaluate(snapshot=snapshot(offer)).reason, "no_offer", offer)
        self.assertEqual(evaluate(candidate_refs=["unknown"]).reason, "no_offer")


class ShopRecommendationMarketingTests(fixtures.PaymentFixtures, unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.AdminPwaPaymentReviewTests.asyncSetUp
    asyncTearDown = fixtures.AdminPwaPaymentReviewTests.asyncTearDown
    prepare_marketing = marketing_tests.AdminPwaMarketingTests.prepare_marketing
    proof_marketing = marketing_tests.AdminPwaMarketingTests.proof_marketing
    execute_marketing = marketing_tests.AdminPwaMarketingTests.execute_marketing

    CHANGE = {"kind": "shop_recommendations", "enabled": True, "laklak_enabled": True,
              "china_preorder_enabled": False, "new_account_hours": 48,
              "account_interval_days": 3, "product_repeat_days": 7, "snapshot_max_age_hours": 24}

    def bridge(self, enabled=True):
        return patch("app.admin_api.pwa_shop_bridge.shop_bridge_configured", return_value=enabled)

    async def read(self):
        async with self.sessions() as db:
            return await marketing.read_marketing(db, session_cookie=fixtures.COOKIE,
                request=marketing.MarketingReadRequest(), settings_obj=self.settings)

    async def test_policy_is_absent_and_refused_until_the_shop_bridge_is_authorized(self):
        with self.bridge(False):
            self.assertNotIn("shop_recommendations", await self.read())
            with self.assertRaisesRegex(marketing.CommandError, "not_found"):
                await self.prepare_marketing(self.CHANGE)
        with self.bridge(True):
            policy = (await self.read())["shop_recommendations"]
        self.assertFalse(policy["enabled"])
        self.assertEqual(policy["allowed_countries"], ["TJ"])
        self.assertEqual((policy["laklak_enabled"], policy["china_preorder_enabled"]), (True, False))
        self.assertEqual(policy["target"], "shop_recommendations")
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(BotSetting).where(
                BotSetting.key == SHOP_RECOMMENDATION_POLICY_KEY)), 0)

    async def test_signed_policy_save_is_cas_bound_audited_and_not_replayed(self):
        with self.bridge(True):
            command = await self.prepare_marketing(self.CHANGE)
            self.assertEqual(command.operation()["target"], "shop_recommendations")
            proof = await self.proof_marketing(command, signed=True)
            result = await self.execute_marketing(command, proof)
            self.assertTrue(result["result"]["enabled"])
            self.assertIsNotNone(result["result"]["saved_at"])
            with self.assertRaisesRegex(marketing.CommandError, "step_up_denied"):
                await self.execute_marketing(command, proof)
            # A stale confirmation cannot overwrite the newer stored policy.
            stale = marketing.MarketingCommand.model_validate(
                {**command.model_dump(), "change": {**self.CHANGE, "enabled": False}})
            with self.assertRaisesRegex(marketing.CommandError, "confirmation_changed"):
                await self.execute_marketing(stale, await self.proof_marketing(stale))
            self.assertTrue((await self.read())["shop_recommendations"]["enabled"])
        async with self.sessions() as db:
            stored = await db.scalar(select(BotSetting.value).where(
                BotSetting.key == SHOP_RECOMMENDATION_POLICY_KEY))
            self.assertTrue(ShopRecommendationPolicy.from_raw(stored).enabled)
            self.assertEqual((await db.get(AdminPwaStepUp, proof)).status, "consumed")
            audit = await db.get(AdminPwaCommandAudit, result["command_id"])
            self.assertEqual((audit.action, audit.target), ("marketing.update", "shop_recommendations"))
            self.assertEqual(audit.payload_hash, operation_digest(**command.operation()))

    async def test_bridge_withdrawn_before_execute_refuses_without_spending_the_proof(self):
        with self.bridge(True):
            command = await self.prepare_marketing(self.CHANGE)
            proof = await self.proof_marketing(command)
        with self.bridge(False), self.assertRaisesRegex(marketing.CommandError, "not_found"):
            await self.execute_marketing(command, proof)
        async with self.sessions() as db:
            self.assertEqual((await db.get(AdminPwaStepUp, proof)).status, "verified")
            self.assertEqual(await db.scalar(select(func.count()).select_from(BotSetting).where(
                BotSetting.key == SHOP_RECOMMENDATION_POLICY_KEY)), 0)

    async def test_premium_qr_and_milestone_policies_share_the_gated_signed_command(self):
        qr = {"kind": "premium_qr_offer", "enabled": True, "discount_percent": 30, "offer_hours": 96,
              "free_enabled": True, "trial_enabled": False, "pro_enabled": False, "max_claims": 500}
        milestones = {"kind": "shop_milestones", "enabled": True, "streak_days": [30, 7],
                      "xp_totals": [1000], "level_completion": False}
        with self.bridge(False):
            read = await self.read()
            self.assertFalse({"premium_qr_offer", "shop_milestones"} & set(read))
            for change in (qr, milestones):
                with self.assertRaisesRegex(marketing.CommandError, "not_found"):
                    await self.prepare_marketing(change)
        with self.bridge(True):
            defaults = await self.read()
            self.assertFalse(defaults["premium_qr_offer"]["enabled"])
            self.assertFalse(defaults["shop_milestones"]["enabled"])
            for change in (qr, milestones):
                command = await self.prepare_marketing(change)
                # One real WebAuthn signature per test key; the second proof is a stored one.
                result = await self.execute_marketing(command, await self.proof_marketing(command, signed=change is qr))
                self.assertTrue(result["result"]["enabled"])
            saved = await self.read()
        self.assertEqual(saved["premium_qr_offer"]["discount_percent"], 30)
        self.assertEqual(saved["shop_milestones"]["streak_days"], [7, 30])
        from app.services.shop_milestones import MILESTONE_POLICY_KEY, MilestonePolicy
        from app.services.shop_premium_qr import PREMIUM_QR_POLICY_KEY, PremiumQrPolicy
        async with self.sessions() as db:
            stored = {row.key: row.value for row in (await db.scalars(select(BotSetting))).all()}
            audits = (await db.scalars(select(AdminPwaCommandAudit.target))).all()
        self.assertEqual(PremiumQrPolicy.from_raw(stored[PREMIUM_QR_POLICY_KEY]).max_claims, 500)
        self.assertFalse(MilestonePolicy.from_raw(stored[MILESTONE_POLICY_KEY]).level_completion)
        self.assertEqual(sorted(audits), ["premium_qr_offer", "shop_milestones"])
        for bad in ({**qr, "discount_percent": 95}, {**qr, "max_claims": 0}, {**milestones, "streak_days": [8]},
                    {**milestones, "xp_totals": [1000, 1000]}, {**milestones, "streak_days": "7"}):
            with self.assertRaises(ValidationError, msg=bad):
                marketing.PrepareMarketing.model_validate({"change": bad})

    def test_strict_input_rejects_coercion_bounds_and_unknown_fields(self):
        for change in ({**self.CHANGE, "new_account_hours": "48"},
                       {**self.CHANGE, "new_account_hours": 721},
                       {**self.CHANGE, "account_interval_days": 0},
                       {**self.CHANGE, "product_repeat_days": True},
                       {**self.CHANGE, "snapshot_max_age_hours": 169},
                       {**self.CHANGE, "enabled": 1},
                       {**self.CHANGE, "allowed_countries": ["UZ"]},
                       {key: value for key, value in self.CHANGE.items() if key != "laklak_enabled"}):
            with self.assertRaises(ValidationError, msg=change):
                marketing.PrepareMarketing.model_validate({"change": change})


if __name__ == "__main__":
    unittest.main()
