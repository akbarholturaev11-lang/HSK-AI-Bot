"""NXT-020 economics (§9.2): actual / estimate / unknown, zero vs unknown, currencies apart."""
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.models.ai_usage import AIUsageEvent
from app.db.models.partner import Partner, PartnerPayout, PartnerReferral
from app.db.models.payment import Payment
from app.db.models.portfolio import PortfolioTransaction
from app.db.models.user import User
from app.services import business_economics as economics

NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
SINCE = NOW - timedelta(days=30)


class BusinessEconomicsTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:", poolclass=StaticPool)
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def seed(self):
        old = NOW - timedelta(days=90)
        async with self.sessions() as db:
            db.add_all([
                User(id=1, telegram_id=101, status="active", created_at=NOW - timedelta(days=10)),
                User(id=2, telegram_id=102, status="active", created_at=NOW - timedelta(days=10)),
                User(id=3, telegram_id=103, status="free", created_at=NOW - timedelta(days=10)),
                User(id=4, telegram_id=104, status="active", created_at=old),
            ])
            db.add_all([
                Payment(user_id=1, plan_type="1_month", amount=100, currency="somoni", payment_status="approved",
                        submitted_at=NOW - timedelta(days=2), reviewed_at=NOW - timedelta(days=2)),
                Payment(user_id=2, plan_type="1_month", amount=10, currency="USD", payment_status="approved",
                        submitted_at=NOW - timedelta(days=3), reviewed_at=NOW - timedelta(days=3)),
                # A Lava payment is one Payment row: counted once, in its local amount.
                Payment(user_id=2, plan_type="1_month", amount=9, currency="TJS", payment_method="lava", local_amount="95.50",
                        local_currency="TJS", payment_status="approved",
                        submitted_at=NOW - timedelta(days=1), reviewed_at=NOW - timedelta(days=1)),
                # Outside the window, still revenue of the older cohort.
                Payment(user_id=4, plan_type="1_month", amount=200, currency="TJS", payment_status="approved",
                        submitted_at=old, reviewed_at=old),
                Payment(user_id=3, plan_type="1_month", amount=50, currency="TJS", payment_status="refunded",
                        submitted_at=NOW - timedelta(days=5), reviewed_at=NOW - timedelta(days=5)),
                Payment(user_id=3, plan_type="1_month", amount=70, currency="TJS", payment_status="pending",
                        submitted_at=NOW - timedelta(days=1)),
            ])
            db.add(PortfolioTransaction(transaction_type="expense", source="manual_expense", amount_usd=3.0,
                                        original_amount=30.0, original_currency="TJS",
                                        created_at=NOW - timedelta(days=4)))
            db.add(Partner(id=1, user_telegram_id=900, status="active", promotion_channel="qa",
                           audience_size="1", contact_username="qa"))
            # The open-payout index is partial on PostgreSQL only; a second partner
            # keeps this SQLite fixture valid.
            db.add(Partner(id=2, user_telegram_id=901, status="active", promotion_channel="qa",
                           audience_size="1", contact_username="qa2"))
            await db.flush()
            db.add(PartnerPayout(partner_id=1, amount_usd=Decimal("12.00"), exchange_rate=Decimal("10.5"),
                                 local_amount=Decimal("126.00"), local_currency="TJS", status="paid",
                                 payment_method="card", account_details="qa", reviewed_at=NOW - timedelta(days=6)))
            db.add(PartnerPayout(partner_id=2, amount_usd=Decimal("50.00"), exchange_rate=Decimal("10.5"),
                                 local_amount=Decimal("525.00"), local_currency="TJS", status="pending",
                                 payment_method="card", account_details="qa"))
            db.add_all([PartnerReferral(partner_id=1, invited_user_telegram_id=101, first_paid_at=NOW - timedelta(days=2)),
                        PartnerReferral(partner_id=1, invited_user_telegram_id=102, first_paid_at=NOW - timedelta(days=3)),
                        PartnerReferral(partner_id=1, invited_user_telegram_id=103)])
            db.add(AIUsageEvent(user_id=1, source="qa", model="qa", cost_usd=0.75, created_at=NOW - timedelta(days=1)))
            await db.commit()

    async def test_empty_data_is_not_zero_and_ratios_are_unavailable(self):
        async with self.sessions() as db:
            flow = await economics.cash_flow(db, since=SINCE, now=NOW)
            cac = await economics.partner_cac(db, since=SINCE, now=NOW)
        self.assertEqual(flow["receipts"]["by_currency"], {})
        self.assertEqual(flow["net_by_currency"]["by_currency"], {})
        self.assertEqual(flow["ai_cost_usd"]["label"], "estimate")
        self.assertIn("advertising_spend", flow["not_recorded"])
        self.assertIsNone(cac["cac_usd"])
        self.assertEqual(cac["first_paying_customers"], 0)

    async def test_cash_flow_keeps_currencies_apart_and_labels_every_line(self):
        await self.seed()
        async with self.sessions() as db:
            flow = await economics.cash_flow(db, since=SINCE, now=NOW)
        self.assertEqual(flow["receipts"]["by_currency"], {"TJS": "195.50", "USD": "10.00"})
        self.assertEqual(flow["manual_expenses"]["by_currency"], {"TJS": "30.00"})
        self.assertEqual(flow["partner_payouts"]["by_currency"], {"TJS": "126.00"})
        self.assertEqual(flow["net_by_currency"]["by_currency"], {"TJS": "39.50", "USD": "10.00"})
        self.assertEqual(flow["refunds_and_chargebacks"]["label"], "unknown")
        self.assertEqual(flow["refunds_and_chargebacks"]["by_currency"], {"TJS": "50.00"})
        self.assertEqual(flow["ai_cost_usd"], {"label": "estimate", "value": "0.75",
                                               "note": "stored usage cost estimate, not a provider invoice"})
        self.assertEqual({flow[key]["label"] for key in ("receipts", "manual_expenses", "partner_payouts")}, {"actual"})

    async def test_cohort_revenue_and_partner_cac(self):
        await self.seed()
        async with self.sessions() as db:
            recent, older = await economics.revenue_ltv_by_cohort(db, cohorts=[
                (NOW - timedelta(days=30), NOW), (NOW - timedelta(days=120), NOW - timedelta(days=30))])
            cac = await economics.partner_cac(db, since=SINCE, now=NOW)
        self.assertEqual((recent["registered_accounts"], recent["paying_accounts"]), (3, 2))
        self.assertEqual(recent["revenue_by_currency"]["by_currency"], {"TJS": "195.50", "USD": "10.00"})
        self.assertEqual(recent["revenue_per_registered"]["by_currency"], {"TJS": "65.17", "USD": "3.33"})
        self.assertEqual(recent["revenue_per_paying"]["by_currency"], {"TJS": "97.75", "USD": "5.00"})
        self.assertEqual(recent["contribution_ltv"]["label"], "unknown")
        self.assertEqual((older["registered_accounts"], older["paying_accounts"]), (1, 1))
        self.assertEqual(older["revenue_by_currency"]["by_currency"], {"TJS": "200.00"})
        self.assertEqual((cac["spend_usd"], cac["first_paying_customers"], cac["cac_usd"]), ("12.00", 2, "6.00"))

    def test_currency_codes_are_normalized_and_never_merged(self):
        self.assertEqual(economics.currency_code("somoni"), "TJS")
        self.assertEqual(economics.currency_code("usd"), "USD")
        self.assertEqual(economics.currency_code(""), "UNKNOWN")
        self.assertEqual(economics._totals([("TJS", 1), ("USD", 2), ("tjs", 3)]), {"TJS": "4.00", "USD": "2.00"})


if __name__ == "__main__":
    unittest.main()
