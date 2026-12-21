"""NXT-020 business economics: read-only metrics with honest labels (§9.2).

Every value is labelled ``actual`` (from a recorded money fact), ``estimate``
(a stored estimate, never an invoice) or ``unknown`` (not recorded). No value
is guessed, currencies are never added together, and a ratio with a missing or
zero denominator is ``None`` (unavailable), never zero. Nothing here writes.

Sources (planning §16.9): approved payments (Lava payments are Payment rows
too, so Lava invoices are not counted again), owner manual expenses in the
portfolio ledger, paid partner payouts, stored AI usage cost estimates and
partner referrals with their first paid time.
"""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from sqlalchemy import func, select

from app.db.models.ai_usage import AIUsageEvent
from app.db.models.partner import PartnerPayout, PartnerReferral
from app.db.models.payment import Payment
from app.db.models.portfolio import PortfolioTransaction
from app.db.models.user import User
from app.services.admin_miniapp_service import _payment_user_join
from app.services.payment_amounts import payment_amount

ACTUAL, ESTIMATE, UNKNOWN = "actual", "estimate", "unknown"
MAX_ROWS = 50_000
_CURRENCY_ALIASES = {"somoni": "TJS", "сомони": "TJS", "tjs": "TJS", "usd": "USD", "$": "USD",
                     "cny": "CNY", "yuan": "CNY", "юань": "CNY", "¥": "CNY", "rub": "RUB", "uzs": "UZS"}
# Recorded nowhere unless the owner enters them as manual expenses.
NOT_RECORDED = ("server_and_api_invoices", "advertising_spend", "owner_time")


def currency_code(value) -> str:
    key = str(value or "").strip()
    return _CURRENCY_ALIASES.get(key.lower(), key.upper() or "UNKNOWN")


def _money(value) -> Decimal:
    try:
        return Decimal(str(value or 0)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        return Decimal("0.00")


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _totals(rows) -> dict[str, str]:
    totals: dict[str, Decimal] = defaultdict(Decimal)
    for currency, amount in rows:
        totals[currency_code(currency)] += _money(amount)
    return {key: str(value) for key, value in sorted(totals.items())}


async def cash_flow(db, *, since: datetime, now: datetime) -> dict:
    """Actual receipts and outflows per currency for [since, now)."""
    since, now = _utc(since), _utc(now)
    moment = func.coalesce(Payment.reviewed_at, Payment.submitted_at)
    approved = (await db.execute(select(Payment).where(
        Payment.payment_status == "approved", moment >= since, moment < now).limit(MAX_ROWS + 1))).scalars().all()
    if len(approved) > MAX_ROWS:
        return {"available": False, "reason": "detail_limited"}
    receipts = _totals((row.currency, payment_amount(row)) for row in approved)
    expenses = _totals((await db.execute(select(
        func.coalesce(PortfolioTransaction.original_currency, "USD"),
        func.coalesce(PortfolioTransaction.original_amount, PortfolioTransaction.amount_usd)).where(
        PortfolioTransaction.transaction_type == "expense", PortfolioTransaction.source == "manual_expense",
        PortfolioTransaction.created_at >= since, PortfolioTransaction.created_at < now))).all())
    payouts = _totals((await db.execute(select(PartnerPayout.local_currency, PartnerPayout.local_amount).where(
        PartnerPayout.status == "paid", PartnerPayout.reviewed_at >= since,
        PartnerPayout.reviewed_at < now))).all())
    # A refund or chargeback has no recorded date: shown, never subtracted from this period.
    reversed_rows = (await db.execute(select(Payment).where(
        Payment.payment_status.in_(("refunded", "chargeback"))).limit(MAX_ROWS + 1))).scalars().all()
    reversed_totals = _totals((row.currency, payment_amount(row)) for row in reversed_rows[:MAX_ROWS])
    ai_cost = (await db.execute(select(func.coalesce(func.sum(AIUsageEvent.cost_usd), 0)).where(
        AIUsageEvent.created_at >= since, AIUsageEvent.created_at < now))).scalar_one()
    currencies = sorted(set(receipts) | set(expenses) | set(payouts))
    net = {code: str(_money(receipts.get(code, 0)) - _money(expenses.get(code, 0)) - _money(payouts.get(code, 0)))
           for code in currencies}
    return {
        "available": True, "since": since.isoformat(), "until": now.isoformat(),
        "receipts": {"label": ACTUAL, "by_currency": receipts, "source": "payments approved"},
        "manual_expenses": {"label": ACTUAL, "by_currency": expenses, "source": "portfolio manual_expense"},
        "partner_payouts": {"label": ACTUAL, "by_currency": payouts, "source": "partner_payouts paid"},
        "net_by_currency": {"label": ACTUAL, "by_currency": net,
                            "note": "receipts − manual expenses − paid partner payouts; currencies never added"},
        "refunds_and_chargebacks": {"label": UNKNOWN, "by_currency": reversed_totals,
                                    "note": "no refund date is recorded, so it is not assigned to a period"},
        "ai_cost_usd": {"label": ESTIMATE, "value": str(_money(ai_cost)),
                        "note": "stored usage cost estimate, not a provider invoice"},
        "not_recorded": list(NOT_RECORDED),
    }


async def revenue_ltv_by_cohort(db, *, cohorts: list[tuple[datetime, datetime]]) -> list[dict]:
    """Revenue to date per registration cohort; observed horizon only, no prediction.

    Contribution LTV stays unknown: variable costs are not attributed per account
    beyond the AI usage estimate.
    """
    result = []
    for start, end in cohorts:
        start, end = _utc(start), _utc(end)
        registered = (await db.execute(select(func.count(User.id)).where(
            User.created_at >= start, User.created_at < end))).scalar_one()
        rows = (await db.execute(select(Payment, User.id).join(User, _payment_user_join()).where(
            Payment.payment_status == "approved", User.created_at >= start, User.created_at < end)
            .limit(MAX_ROWS + 1))).all()
        if len(rows) > MAX_ROWS:
            result.append({"cohort_start": start.isoformat(), "available": False, "reason": "detail_limited"})
            continue
        payers = {user_id for _, user_id in rows}
        revenue = _totals((payment.currency, payment_amount(payment)) for payment, _ in rows)
        per = lambda n: {code: (str(_money(Decimal(value) / n)) if n else None) for code, value in revenue.items()}
        result.append({
            "cohort_start": start.isoformat(), "cohort_end": end.isoformat(), "available": True,
            "registered_accounts": registered, "paying_accounts": len(payers),
            "revenue_by_currency": {"label": ACTUAL, "by_currency": revenue},
            "revenue_per_registered": {"label": ACTUAL, "by_currency": per(registered)},
            "revenue_per_paying": {"label": ACTUAL, "by_currency": per(len(payers))},
            "contribution_ltv": {"label": UNKNOWN, "note": "variable costs are not attributed per account"},
        })
    return result


async def partner_cac(db, *, since: datetime, now: datetime) -> dict:
    """Partner channel CAC = paid partner payouts / partner-referred first payers."""
    since, now = _utc(since), _utc(now)
    spend = (await db.execute(select(func.coalesce(func.sum(PartnerPayout.amount_usd), 0)).where(
        PartnerPayout.status == "paid", PartnerPayout.reviewed_at >= since,
        PartnerPayout.reviewed_at < now))).scalar_one()
    customers = (await db.execute(select(func.count(PartnerReferral.id)).where(
        PartnerReferral.first_paid_at >= since, PartnerReferral.first_paid_at < now))).scalar_one()
    spend = _money(spend)
    return {
        "label": ACTUAL, "channel": "partners", "spend_usd": str(spend), "first_paying_customers": customers,
        "cac_usd": str(_money(spend / customers)) if customers else None,
        "note": "paid partner payouts only; other acquisition spend is not recorded",
    }


CATEGORIES = ("fixed", "variable", "acquisition", "investment")


async def expenses_by_category(db, *, since: datetime, now: datetime) -> dict[str, dict[str, str]]:
    """Manual expenses per category and currency; NULL category = ``uncategorized``."""
    since, now = _utc(since), _utc(now)
    rows = (await db.execute(select(
        func.coalesce(PortfolioTransaction.expense_category, "uncategorized"),
        func.coalesce(PortfolioTransaction.original_currency, "USD"),
        func.coalesce(PortfolioTransaction.original_amount, PortfolioTransaction.amount_usd)).where(
        PortfolioTransaction.transaction_type == "expense", PortfolioTransaction.source == "manual_expense",
        PortfolioTransaction.created_at >= since, PortfolioTransaction.created_at < now))).all()
    grouped: dict[str, list] = defaultdict(list)
    for category, currency, amount in rows:
        grouped[category if category in CATEGORIES else "uncategorized"].append((currency, amount))
    return {key: _totals(values) for key, values in sorted(grouped.items())}


async def owner_time(db, *, since: datetime, now: datetime) -> dict:
    """Owner hours (actual input) and their optional value (economic, not cash)."""
    since, now = _utc(since), _utc(now)
    rows = (await db.execute(select(PortfolioTransaction.created_at, PortfolioTransaction.hours,
                                    PortfolioTransaction.original_amount, PortfolioTransaction.original_currency).where(
        PortfolioTransaction.transaction_type == "time", PortfolioTransaction.source == "owner_time",
        PortfolioTransaction.created_at >= since, PortfolioTransaction.created_at < now)
        .order_by(PortfolioTransaction.created_at.desc()))).all()
    hours = sum((_money(row.hours) for row in rows), Decimal("0.00"))
    value = _totals((row.original_currency, _money(row.hours) * _money(row.original_amount))
                    for row in rows if row.original_amount is not None and row.original_currency)
    unvalued = sum((_money(row.hours) for row in rows if row.original_amount is None), Decimal("0.00"))
    weeks = [{"week_start": _utc(row.created_at).date().isoformat(), "hours": str(_money(row.hours)),
              "hourly_value": (f"{_money(row.original_amount)} {currency_code(row.original_currency)}"
                               if row.original_amount is not None else None)} for row in rows[:12]]
    return {"label": ACTUAL, "hours": str(hours), "unvalued_hours": str(unvalued),
            "value_by_currency": {"label": ESTIMATE, "by_currency": value,
                                  "note": "owner time is an economic cost, never cash"},
            "weeks": weeks}


async def first_paying_customers(db, *, since: datetime, now: datetime) -> int:
    """Canonical accounts whose first approved payment falls in [since, now)."""
    since, now = _utc(since), _utc(now)
    moment = func.coalesce(Payment.reviewed_at, Payment.submitted_at)
    first = select(User.id.label("account"), func.min(moment).label("first_at")).select_from(Payment).join(
        User, _payment_user_join()).where(Payment.payment_status == "approved").group_by(User.id).subquery()
    return (await db.execute(select(func.count()).select_from(first).where(
        first.c.first_at >= since, first.c.first_at < now))).scalar_one()


def _ratio(numerator: Decimal, denominator: Decimal) -> str | None:
    return str(_money(numerator / denominator)) if denominator > 0 else None


async def period_economics(db, *, since: datetime, now: datetime) -> dict:
    """ROI, break-even, fully loaded CAC and economic profit per currency.

    Each needs the owner's expense categories (§9.3); with no categorized
    figure the metric is unavailable (None), never a guessed zero.
    """
    flow = await cash_flow(db, since=since, now=now)
    if not flow.get("available"):
        return {"available": False, "reason": flow.get("reason")}
    categories = await expenses_by_category(db, since=since, now=now)
    time = await owner_time(db, since=since, now=now)
    customers = await first_paying_customers(db, since=since, now=now)
    moment = func.coalesce(Payment.reviewed_at, Payment.submitted_at)
    payer_rows = (await db.execute(select(Payment.currency, User.id).join(User, _payment_user_join()).where(
        Payment.payment_status == "approved", moment >= _utc(since), moment < _utc(now)))).all()
    payers: dict[str, set] = defaultdict(set)
    for currency, account in payer_rows:
        payers[currency_code(currency)].add(account)
    receipts = flow["receipts"]["by_currency"]
    payouts = flow["partner_payouts"]["by_currency"]
    currencies = sorted(set(receipts) | set(payouts) | {c for values in categories.values() for c in values})
    get = lambda group, code: _money(categories.get(group, {}).get(code, 0))
    rows = {}
    for code in currencies:
        revenue = _money(receipts.get(code, 0))
        payout = _money(payouts.get(code, 0))
        fixed, variable, acquisition, investment = (get(name, code) for name in CATEGORIES)
        uncategorized = get("uncategorized", code)
        operating = fixed + variable + acquisition + uncategorized + payout
        contribution = (revenue - variable) / len(payers[code]) if payers[code] else Decimal("0")
        break_even = None
        if fixed > 0 and contribution > 0:
            break_even = math.ceil(fixed / contribution)
        time_value = _money(time["value_by_currency"]["by_currency"].get(code, 0))
        rows[code] = {
            "roi_percent": _ratio((revenue - operating - investment) * 100, investment),
            "break_even_paying_accounts": break_even,
            "contribution_per_paying": str(_money(contribution)) if payers[code] else None,
            "full_cac": _ratio(acquisition + payout, Decimal(customers)),
            "cash_profit": str(revenue - operating - investment),
            "economic_profit": str(revenue - operating - investment - time_value),
            "uncategorized_expenses": str(uncategorized),
        }
    return {"available": True, "label": ACTUAL, "first_paying_customers": customers,
            "expenses_by_category": categories, "owner_time": time, "by_currency": rows,
            "notes": {"roi": "period ROI: (receipts − all costs) ÷ investment; return is not attributed per investment",
                      "break_even": "fixed costs ÷ contribution per paying account (receipts − variable costs)",
                      "full_cac": "(acquisition expenses + paid partner payouts) ÷ first-time paying accounts",
                      "uncategorized": "uncategorized expenses count as costs but cannot be split; categorize them"}}
