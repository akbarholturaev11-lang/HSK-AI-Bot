"""Enrollment-relative Pro outcomes; account and attempt denominators stay apart."""
from datetime import timedelta

from sqlalchemy import DateTime, and_, func, literal, or_, select, union_all

from app.services.course_learning_loop_business_service import SALES_ARMS, orphan_grants, payment_facts


def _purchase():
    return dict(eligible_assigned=0, matured=0, immature=0, verified_first_paid=0,
                unknown_outcome=0, refunded=0, chargeback_open=0,
                chargeback_won=0, chargeback_lost=0, unlinked_attempt=0)


def business_group():
    return {"eligibility": {key: 0 for key in ("eligible", "prior_paid", "unknown")},
            "trial_balance": {key: 0 for key in ("used", "unused", "unknown")},
            "history_unknown": 0, "sales_balance": {key: 0 for key in SALES_ARMS},
            "purchase": _purchase(),
            "trial_subgroups": {key: _purchase() for key in ("used", "unused", "unknown")},
            "sales_subgroups": {key: _purchase() for key in SALES_ARMS},
            "payments": dict(verified=0, unknown=0, renewals=0, orphan_grants=0,
                             refunded=0, chargeback_open=0, chargeback_won=0, chargeback_lost=0)}


async def business_page(db, assignments, *, now):
    """SQL reduces all retained financial rows to at most one row per owner."""
    members = union_all(*(select(literal(uid).label("owner"),
        literal(a.ab_enrolled_at, type_=DateTime(timezone=True)).label("enrolled"),
        literal(a.ab_enrolled_at + timedelta(hours=168), type_=DateTime(timezone=True)).label("deadline"))
        for uid, a in assignments)).cte("business_members")
    facts = payment_facts(owners=[uid for uid, _ in assignments], now=now).cte("business_payments")
    in_window = and_(facts.c.approved >= members.c.enrolled, facts.c.approved < members.c.deadline)
    possible = or_(facts.c.approved.is_(None), facts.c.approved < members.c.deadline)
    rows = (await db.execute(select(facts.c.owner,
        func.count().filter(and_(in_window, facts.c.verified == 1)).label("verified"),
        func.count().filter(and_(possible, facts.c.verified == 0)).label("unknown"),
        func.count().filter(and_(in_window, facts.c.renewal == 1)).label("renewals"),
        *[func.count().filter(and_(in_window, facts.c.verified == 1, facts.c.reversal == status)).label(status)
          for status in ("refunded", "chargeback_open", "chargeback_won", "chargeback_lost")]
    ).join(members, members.c.owner == facts.c.owner).group_by(facts.c.owner))).mappings().all()
    result = {row["owner"]: dict(row) for row in rows}
    ranked = select(facts, func.row_number().over(partition_by=facts.c.owner,
        order_by=(facts.c.approved, facts.c.payment)).label("rank")).where(
        facts.c.verified == 1, facts.c.renewal == 0).subquery()
    firsts = (await db.execute(select(ranked).where(ranked.c.rank == 1))).mappings().all()
    for row in firsts:
        result.setdefault(row["owner"], {})["first"] = dict(row)
    for uid, count in (await orphan_grants(db, owners=[uid for uid, _ in assignments], now=now, members=members)).items():
        result.setdefault(uid, {})["orphan_grants"] = count
    return result


def add_business(group, assignment, facts, *, now):
    eligibility = assignment.purchase_eligibility
    baseline = assignment.business
    sales = baseline.sales_arm if baseline else "unknown"
    trial = ("used" if baseline.trial_used else "unused") if baseline else "unknown"
    group["eligibility"][eligibility] += 1
    group["history_unknown"] += int(baseline is None or baseline.history == "unknown")
    group["sales_balance"][sales] += 1
    group["trial_balance"][trial] += 1
    for key in group["payments"]:
        group["payments"][key] += facts.get(key, 0)
    if eligibility != "eligible":
        return
    for target in (group["purchase"], group["trial_subgroups"][trial], group["sales_subgroups"][sales]):
        target["eligible_assigned"] += 1
        if now < assignment.ab_enrolled_at + timedelta(hours=168):
            target["immature"] += 1
            continue
        target["matured"] += 1
        first = facts.get("first")
        at = first["approved"] if first else None
        if at is not None and at.tzinfo is None:
            at = at.replace(tzinfo=assignment.ab_enrolled_at.tzinfo)
        # Contradictory later-linked history cannot change the frozen baseline
        # or silently turn into a nonpurchase. Renewals never become first buys.
        if (facts.get("unknown") or facts.get("orphan_grants") or (facts.get("renewals") and (
                at is None or at >= assignment.ab_enrolled_at + timedelta(hours=168)))
                or (at is not None and at < assignment.ab_enrolled_at)):
            target["unknown_outcome"] += 1
            continue
        if at is not None and at < assignment.ab_enrolled_at + timedelta(hours=168):
            target["verified_first_paid"] += 1
            if first["reversal"] in ("refunded", "chargeback_open", "chargeback_won", "chargeback_lost"):
                target[first["reversal"]] += 1
            target["unlinked_attempt"] += first["unlinked"]


def finish_business(group):
    for target in (group["purchase"], *group["trial_subgroups"].values(), *group["sales_subgroups"].values()):
        total, paid, unknown = target["matured"], target["verified_first_paid"], target["unknown_outcome"]
        target["conversion_rate"] = paid / total if total and not unknown else None
        target["missing_bounds"] = {"worst": paid / total if total else None,
            "best": (paid + unknown) / total if total else None}
