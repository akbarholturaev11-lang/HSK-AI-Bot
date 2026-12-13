"""Observed retained guardrail facts, never a certification of absent harm."""
from datetime import timedelta
import math

from sqlalchemy import DateTime, Float, and_, case, func, literal, select, union_all

from app.admin_api.pwa_analytics_learning import owner
from app.db.models.ai_usage import AIUsageEvent as Usage
from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.db.models.course_xp_event import CourseXpEvent as XP
from app.db.models.message import Message
from app.db.models.user import User
from app.services.course_learning_loop_service import FALLBACK_EVENT, RUN_SOURCE

PROGRESSION_TYPES = ("lesson", "section", "chapter", "book_lesson")
FALLBACK_REASONS = ("capability_missing", "activation_conflict", "invalid_assignment",
                    "start_expired", "start_failed", "render_failed", "answer_unavailable")
WINDOW_HOURS = 192


def safety_group():
    return dict(matured=0, immature=0, progressed_accounts=0,
        progression_events={key:0 for key in PROGRESSION_TYPES},
        observed_error_facts=0, observed_error_accounts=0, observed_fallback_accounts=0,
        fallback_facts={key:0 for key in FALLBACK_REASONS}, unknown_fallback_facts=0,
        recorded_usage_rows=0, recorded_usage_accounts=0, unpriced_or_invalid_usage_rows=0,
        recorded_usage_estimate_usd=None)


async def safety_page(db, assignments, *, now):
    mature = [(uid,a) for uid,a in assignments if now-a.ab_enrolled_at >= timedelta(hours=WINDOW_HOURS)]
    if not mature:
        return {}
    members = union_all(*(select(literal(uid).label("owner"),
        literal(a.ab_enrolled_at,type_=DateTime(timezone=True)).label("enrolled"),
        literal(a.ab_enrolled_at+timedelta(hours=WINDOW_HOURS),type_=DateTime(timezone=True)).label("deadline"))
        for uid,a in mature)).cte("safety_members")
    def window(column):
        return (column>=members.c.enrolled,column<members.c.deadline,column<=now)
    result = {uid:{} for uid,_ in mature}
    progression = (await db.execute(select(XP.user_id,XP.activity_type,func.count())
        .join(members,members.c.owner==XP.user_id).where(XP.activity_type.in_(PROGRESSION_TYPES),*window(XP.created_at))
        .group_by(XP.user_id,XP.activity_type))).all()
    for uid,kind,count in progression:
        result[uid].setdefault("progression",{})[kind] = count
    errors = (await db.execute(select(Message.user_id,func.count())
        .join(members,members.c.owner==Message.user_id).where(Message.role=="assistant",
            Message.content_type=="app_error_context",*window(Message.created_at)).group_by(Message.user_id))).all()
    for uid,count in errors:
        result[uid]["errors"] = count
    # Import after module initialization: the parent reader owns this same
    # bounded extraction for server-written, answer-free fields.
    from app.admin_api.pwa_analytics_learning_loop import _evidence_value
    reason = _evidence_value(db,"reason")
    fallbacks = (await db.execute(select(Event.user_id,reason,func.count())
        .join(members,members.c.owner==Event.user_id).where(Event.source==RUN_SOURCE,
            Event.event_name.in_((FALLBACK_EVENT,"learning_loop_receipt_fallback")),*window(Event.created_at))
        .group_by(Event.user_id,reason))).all()
    for uid,reason,count in fallbacks:
        result[uid].setdefault("fallbacks",{})[reason if reason in FALLBACK_REASONS else "unknown"] = count
    finite = and_(Usage.cost_usd>=0,Usage.cost_usd<literal(float("inf"),type_=Float))
    priced = and_(finite,Usage.billing_tier.in_(("free","paid_estimate","legacy_estimate")))
    usages = (await db.execute(select(User.id,func.count(),
        func.count().filter(~priced),func.coalesce(func.sum(case((priced,Usage.cost_usd),else_=0)),0))
        .select_from(Usage).join(User,owner(Usage,telegram_column="user_telegram_id"))
        .join(members,members.c.owner==User.id).where(*window(Usage.created_at)).group_by(User.id))).all()
    for uid,count,unknown,cost in usages:
        result[uid]["usage"] = (count,unknown,float(cost))
    return result


def add_safety(group, assignment, facts, *, now):
    if now-assignment.ab_enrolled_at<timedelta(hours=WINDOW_HOURS):
        group["immature"] += 1
        return
    group["matured"] += 1
    progression = facts.get("progression",{})
    group["progressed_accounts"] += int(bool(progression))
    for kind,count in progression.items():
        group["progression_events"][kind] += count
    errors = facts.get("errors",0)
    group["observed_error_facts"] += errors
    group["observed_error_accounts"] += int(errors>0)
    fallbacks = facts.get("fallbacks",{})
    group["observed_fallback_accounts"] += int(bool(fallbacks))
    for reason,count in fallbacks.items():
        if reason=="unknown":
            group["unknown_fallback_facts"] += count
        else:
            group["fallback_facts"][reason] += count
    count,unknown,cost = facts.get("usage",(0,0,0.0))
    group["recorded_usage_rows"] += count
    group["recorded_usage_accounts"] += int(count>0)
    group["unpriced_or_invalid_usage_rows"] += unknown
    if count:
        if not math.isfinite(cost):
            group["unpriced_or_invalid_usage_rows"] += count-unknown
        else:
            group["recorded_usage_estimate_usd"] = (group["recorded_usage_estimate_usd"] or 0.0)+cost


def finish_safety(group):
    cost = group["recorded_usage_estimate_usd"]
    if group["unpriced_or_invalid_usage_rows"] or (cost is not None and not math.isfinite(cost)):
        group["recorded_usage_estimate_usd"] = None
