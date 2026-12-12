"""Read-only retained-ledger facts for the Learning Loop business baseline.

No checkout, grant, sales allocation or access decision is made here. Financial
facts outlive account state; current access alone cannot prove a first purchase.
"""
import json

from sqlalchemy import and_, case, func, or_, select

from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.db.models.lava import LavaInvoice as Invoice
from app.db.models.payment import Payment
from app.db.models.user import User
from app.services.account_identity import owner_clause
from app.services.hsk30_unlock_service import HSK30_UNLOCK_PLAN_TYPE
from app.services.lava.terms import LAVA_PAYMENT_METHOD
from app.services.subscription_service import SUBSCRIPTION_PLAN_DURATIONS

PAID_STATUSES = ("approved", "refunded", "chargeback")
GRANTED_STATUSES = ("paid", "refunded", "chargeback_open", "chargeback_won", "chargeback_lost")
SALES_ARMS = ("control", "treatment", "unassigned", "non_ab", "unknown")


def payment_facts(*, owners, now):
    # Reuse the finance join: a non-NULL canonical owner always wins; NULL
    # Telegram identities must never join unrelated native accounts.
    from app.services.admin_miniapp_service import _payment_user_join
    pro = Payment.plan_type.in_(tuple(SUBSCRIPTION_PLAN_DURATIONS))
    positive = or_(Payment.amount > 0, Invoice.paid_amount > 0)
    manual = and_(Invoice.id.is_(None),
        func.coalesce(Payment.payment_method, "") != LAVA_PAYMENT_METHOD,
        Payment.payment_status == "approved")
    consistent_status = or_(
        and_(Invoice.status.in_(("paid", "chargeback_won")), Payment.payment_status == "approved"),
        and_(Invoice.status == "refunded", Payment.payment_status == "refunded"),
        and_(Invoice.status.in_(("chargeback_open", "chargeback_lost")), Payment.payment_status == "chargeback"))
    days = case(*[(Payment.plan_type == plan, days) for plan, days in SUBSCRIPTION_PLAN_DURATIONS.items()])
    lava = and_(Invoice.id.is_not(None), Invoice.user_id == User.id,
        Invoice.plan_type == Payment.plan_type, Invoice.currency == Payment.currency,
        Invoice.paid_amount > 0, Invoice.paid_at.is_not(None), Invoice.paid_at <= now,
        Invoice.granted_days == days, Invoice.granted_from.is_not(None),
        Invoice.granted_until > Invoice.granted_from, consistent_status,
        Payment.reviewed_at <= Invoice.paid_at)
    verified = and_(pro, Payment.reviewed_at.is_not(None), Payment.reviewed_at <= now,
        Payment.reviewed_at >= Payment.submitted_at, or_(manual, lava))
    return select(User.id.label("owner"), Payment.id.label("payment"),
        Payment.reviewed_at.label("approved"), pro.label("pro"),
        case((verified, 1), else_=0).label("verified"),
        case((Invoice.kind == "renewal", 1), else_=0).label("renewal"),
        func.coalesce(Invoice.status, "manual").label("reversal"),
        case((and_(Invoice.id.is_not(None),
            func.coalesce(Invoice.pwa_inline_attempt_id, "") == "",
            func.coalesce(Invoice.android_inline_attempt_id, "") == ""), 1), else_=0).label("unlinked")
    ).select_from(Payment).join(User, _payment_user_join()) \
        .outerjoin(Invoice, Invoice.payment_id == Payment.id) \
        .where(User.id.in_(owners), Payment.payment_status.in_(PAID_STATUSES), positive,
               Payment.plan_type != HSK30_UNLOCK_PLAN_TYPE, Payment.submitted_at <= now)


async def orphan_grants(db, *, owners, now, members=None):
    """Owned completed ledger rows with no matching financial owner stay unknown."""
    from app.services.admin_miniapp_service import _payment_user_join
    query = select(Invoice.user_id, func.count()).select_from(Invoice)
    if members is not None:
        query = query.join(members, members.c.owner == Invoice.user_id).where(or_(
            Invoice.paid_at < members.c.deadline,
            and_(Invoice.paid_at.is_(None), Invoice.created_at < members.c.deadline)))
    rows = (await db.execute(query
        .outerjoin(Payment, Payment.id == Invoice.payment_id)
        .outerjoin(User, and_(User.id == Invoice.user_id, _payment_user_join()))
        .where(Invoice.user_id.in_(owners), Invoice.status.in_(GRANTED_STATUSES),
               or_(Invoice.paid_at <= now, and_(Invoice.paid_at.is_(None), Invoice.created_at <= now)), Invoice.paid_amount > 0,
               or_(Payment.id.is_(None), User.id.is_(None)))
        .group_by(Invoice.user_id))).all()
    return dict(rows)


async def ownership_coverage(db, *, since, now):
    # These are calendar-span coverage diagnostics, not experiment accounts.
    # An unowned fact cannot be assigned to an arm or imputed as a nonpurchase.
    if since is None:
        return {"payments": None, "ledger_grants": None}
    from app.services.admin_miniapp_service import _payment_user_join
    payments = await db.scalar(select(func.count()).select_from(Payment).outerjoin(User, _payment_user_join())
        .where(User.id.is_(None), Payment.payment_status.in_(PAID_STATUSES), Payment.amount > 0,
            Payment.plan_type.in_(tuple(SUBSCRIPTION_PLAN_DURATIONS)),
            or_(and_(Payment.reviewed_at >= since, Payment.reviewed_at <= now),
                and_(Payment.reviewed_at.is_(None), Payment.submitted_at >= since, Payment.submitted_at <= now))))
    grants = await db.scalar(select(func.count()).select_from(Invoice).outerjoin(User, User.id == Invoice.user_id)
        .where(User.id.is_(None), Invoice.status.in_(GRANTED_STATUSES), Invoice.paid_amount > 0,
               or_(and_(Invoice.paid_at >= since, Invoice.paid_at <= now),
                   and_(Invoice.paid_at.is_(None), Invoice.created_at >= since, Invoice.created_at <= now))))
    return {"payments": int(payments), "ledger_grants": int(grants)}


async def _sales_arm(db, user, *, now):
    from app.services.course_sales_experiment_service import SALES_EXPERIMENT_ID, SALES_OFFER_ASSIGNED_EVENT
    rows = (await db.execute(select(Event.source, Event.dedupe_key,
        func.substr(Event.payload_json, 1, 4097)).where(
        owner_clause(Event, user, telegram_column="telegram_id"),
        Event.event_name == SALES_OFFER_ASSIGNED_EVENT, Event.created_at <= now)
        .order_by(Event.id).limit(2))).all()
    if not rows:
        return "unassigned"
    if len(rows) != 1:
        return "unknown"
    source, key, payload = rows[0]
    try:
        data = json.loads(payload or "")
        if (len(payload) > 4096 or source != SALES_EXPERIMENT_ID
                or key != SALES_EXPERIMENT_ID + ":assigned"
                or data.get("experiment_id") != SALES_EXPERIMENT_ID
                or type(data.get("bucket")) is not int or not 0 <= data["bucket"] < 100
                or type(data.get("treatment_percent")) is not int
                or data["treatment_percent"] not in (0, 50, 90, 100)
                or data.get("arm") != ("treatment" if data["bucket"] < data["treatment_percent"] else "control")
                or data.get("assigned_mode") not in ("ab", "treatment")):
            return "unknown"
        return data["arm"] if data["assigned_mode"] == "ab" else "non_ab"
    except (ValueError, TypeError, AttributeError):
        return "unknown"


async def business_baseline(db, user, *, now):
    """Called once under the allocation User lock, never for OFF/shadow/retries."""
    facts = payment_facts(owners=[user.id], now=now).subquery()
    prior, unknown = (await db.execute(select(
        func.count().filter(facts.c.pro),
        func.count().filter(facts.c.verified == 0)))).one()
    orphan = await orphan_grants(db, owners=[user.id], now=now)
    # A positive retained purchase proves prior-paid even when an old approval
    # timestamp is missing. Such history cannot prove a conversion window.
    eligibility = "prior_paid" if prior else "unknown" if (
        unknown or orphan or user.payment_status == "approved") else "eligible"
    return eligibility, dict(history="unknown" if unknown or orphan or (
        not prior and user.payment_status == "approved") else "retained_ledger",
        trial_used=user.trial_used, sales_arm=await _sales_arm(db, user, now=now))
