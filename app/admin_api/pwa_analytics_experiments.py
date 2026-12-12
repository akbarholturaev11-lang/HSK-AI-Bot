"""Lazy bounded reuse of the existing experiment estimators; no rollout decisions."""
from datetime import timedelta
from sqlalchemy import func, select
from app.admin_api.pwa_analytics_learning import PAYLOAD_LIMIT, bounded_rows, owner
from app.admin_api.pwa_metrics import _window
from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.db.models.conversion_funnel_event import ConversionFunnelEvent as Funnel
from app.db.models.message import Message
from app.db.models.payment import Payment
from app.db.models.user import User
from app.services.admin_miniapp_service import (
    _d1_recovery_experiment, _matured_notification_open_proxy, _payment_user_join,
    _sales_value_experiment, SALES_VALUE_MEANINGFUL_EVENTS,
)
from app.services.course_learning_loop_service import (
    allocation_counts, CourseLearningLoopService, EXPERIMENT_DURATION, FINAL_REPORT_DELAY, _utc,
)
from app.admin_api.pwa_analytics_learning_loop import qualified_day_report
from app.admin_api.pwa_learning_loop_analysis import fixed_horizon_aggregate_analysis


async def learning_loop_outcomes(db, *, since, now):
    """Current diagnostics plus a separately scoped fixed-window assessment.

    Primary/secondary contrasts are withheld until the original lock, regardless
    of the UI period. The daily snapshot/export keeps its original generation
    and reconciliation dates; the operational final export is archived once.
    """
    now = _utc(now)
    config = await CourseLearningLoopService(db).get_settings()
    # Once ready, all_time diagnostics share the final source cutoff. Do not
    # scan the entire experiment twice inside the existing eight-second reader.
    cutoff = None
    if since is None and config and config.policy_version == 1 and config.activated_at:
        try:
            lock = _utc(config.activated_at)+FINAL_REPORT_DELAY
            if now >= lock:
                cutoff = lock
        except OverflowError:
            pass
    report = await qualified_day_report(db, since=since, now=cutoff or now,
        **({'formal_t0': _utc(config.activated_at)} if cutoff else {}))
    window = {"policy_version": config.policy_version if config else None,
        "activated_at": None, "stops_at": None, "report_at": None,
        "diagnostics_at": (cutoff or now).isoformat(), "phase": "not_started", "reason": None}
    report["evaluation_window"] = window
    if config is None:
        window.update(phase="unavailable", reason="invalid_settings")
        return report
    if config.activated_at is None:
        return report
    if config.policy_version != 1:
        window.update(phase="unavailable", reason="legacy_policy")
        return report
    try:
        t0 = _utc(config.activated_at)
        stop, lock = t0+EXPERIMENT_DURATION, t0+FINAL_REPORT_DELAY
    except OverflowError:
        window.update(phase="unavailable", reason="invalid_settings")
        return report
    window.update(activated_at=t0.isoformat(), stops_at=stop.isoformat(), report_at=lock.isoformat())
    window["phase"] = ("ready" if now >= lock else "follow_up" if now >= stop else
        "not_started" if now < t0 else "paused" if config.mode != "ab" or config.veto else "running")
    if now < lock:
        return report
    # This intentionally differs from current/period diagnostics: all enrolled
    # accounts and a fixed source cutoff, not a responder or recent-month subset.
    frozen = report if cutoff else await qualified_day_report(db, since=None, now=lock, formal_t0=t0)
    invalid_window = frozen.pop('formal_invalid_window')
    formal_probes = frozen.pop('formal_probe_accounts')
    if (frozen["invalid_assignments"] or invalid_window
            or frozen["allocation_integrity"]["investigate"]):
        window["reason"] = "allocation_integrity"
        return report
    try:
        analysis = fixed_horizon_aggregate_analysis(frozen, formal_probes)
    except (ValueError, KeyError, TypeError):
        window["reason"] = "invalid_totals"
        return report
    analysis.update(activated_at=t0.isoformat(), source_cutoff=lock.isoformat(),
                    reconciled_at=now.isoformat())
    report["analysis"] = analysis
    return report


def numeric_tree(value):
    """Only estimator-owned numeric fields; never raw payload text or identity."""
    if value is None or isinstance(value,(int,float,bool)):
        return value
    if isinstance(value,dict):
        return {key:numeric_tree(v) for key,v in value.items() if isinstance(v,(dict,list,int,float,bool)) or v is None}
    if isinstance(value,list):return [numeric_tree(v) for v in value if not isinstance(v,str)]
    return None


async def experiment_metrics(db, *, since, now):
    enrollment_since = since
    since=since or now-timedelta(days=30)
    learning_loop = await allocation_counts(db, since=since, now=now)
    learning_loop["outcomes"] = await learning_loop_outcomes(db, since=enrollment_since, now=now)
    columns=(Event.event_name,User.id,Event.source,Event.level,Event.lesson_id,Event.lesson_order,
        func.substr(Event.payload_json,1,PAYLOAD_LIMIT+1),Event.created_at)
    base=select(*columns).select_from(Event).join(User,owner(Event))
    assignments=await bounded_rows(db,base.where(Event.event_name.in_(('sales_offer_assigned','d1_recovery_assigned')),
        *_window(Event.created_at,since,now)).order_by(Event.created_at,Event.id),payload_index=6)
    if assignments is None:return {'sales':None,'recovery':None,'notification':None,'since':since.isoformat(),
                                 'learning_loop':learning_loop}
    ids={row[1] for row in assignments}
    course=[];funnel=[];payments=[];errors=[];blocks=[]
    if ids:
        earliest=min(row[7] for row in assignments)
        names=tuple(SALES_VALUE_MEANINGFUL_EVENTS|{'sales_bridge_seen','sales_bridge_cta','sales_offer_seen','sales_offer_dismissed',
            'paywall_seen','foundation_completed','d1_recovery_sent','d1_recovery_send_failed','miniapp_opened',
            'lesson_completed','book_lesson_completed'})
        course=await bounded_rows(db,base.where(User.id.in_(ids),Event.event_name.in_(names),
            *_window(Event.created_at,earliest,now)).order_by(Event.created_at,Event.id),payload_index=6)
        funnel=await bounded_rows(db,select(Funnel.event_name,User.id,Funnel.payment_id,
            func.substr(Funnel.payload_json,1,PAYLOAD_LIMIT+1),Funnel.created_at)
            .select_from(Funnel).join(User,owner(Funnel)).where(User.id.in_(ids),
                Funnel.event_name.in_(('checkout_opened','payment_screenshot_submitted','payment_approved')),
                *_window(Funnel.created_at,earliest,now)).order_by(Funnel.created_at,Funnel.id),payload_index=3)
        payments=await bounded_rows(db,select(Payment.id,User.id,Payment.payment_status,Payment.amount,Payment.currency,
            Payment.base_amount,Payment.reviewed_at,Payment.submitted_at).join(User,_payment_user_join())
            .where(User.id.in_(ids),Payment.submitted_at<=now))
        errors=await bounded_rows(db,select(Message.user_id,Message.created_at).where(Message.user_id.in_(ids),
            Message.content_type=='app_error_context',*_window(Message.created_at,earliest,now)))
        blocks=await bounded_rows(db,select(User.id,User.bot_blocked_at).where(User.id.in_(ids)))
    valid=all(v is not None for v in (course,funnel,payments,errors,blocks))
    sales=_sales_value_experiment(assignments+course,funnel,payments,now=now,error_rows=errors) if valid else None
    recovery=_d1_recovery_experiment(assignments+course,blocks,now=now) if valid else None
    sent=await bounded_rows(db,select(User.id,Event.created_at).select_from(Event).join(User,owner(Event))
        .where(Event.event_name=='motivation_lesson_unfinished_sent',*_window(Event.created_at,since,now)))
    opens=await bounded_rows(db,select(User.id,Event.created_at).select_from(Event).join(User,owner(Event))
        .where(Event.event_name=='miniapp_opened',Event.source=='motivation_reminder',*_window(Event.created_at,since,now))) if sent else []
    notification=_matured_notification_open_proxy(sent,opens,now=now) if sent is not None and opens is not None else None
    return {'sales':numeric_tree(sales),'recovery':numeric_tree(recovery),'notification':numeric_tree(notification),
        'learning_loop':learning_loop,
        'since':since.isoformat(),'scope':'selected assignments; all_time detail rolling 30 days; existing mature ITT estimators',
        'sales_status':sales['status'] if sales else None,'detail_limit':5000}
