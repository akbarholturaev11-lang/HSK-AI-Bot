"""D10 qualified-day sufficient statistics over retained canonical assignments.

Read-only and descriptive. No raw identities leave this reader. Enrollment is
validated in bounded keyset pages; XP is reduced in SQL, never truncated at the
legacy experiment reader's 5,000 rows or rolling 30-day detail limit.
"""
from datetime import datetime, timedelta, timezone

from pydantic import ValidationError
from sqlalchemy import DateTime, Integer, cast, func, literal, select, union_all

from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.db.models.course_xp_event import CourseXpEvent as XP
from app.db.models.user import User
from app.admin_api.pwa_analytics_learning_loop_business import (
    add_business, business_group, business_page, finish_business,
)
from app.services.course_learning_loop_business_service import ownership_coverage
from app.admin_api.pwa_analytics_learning_loop_safety import (
    add_safety, finish_safety, safety_group, safety_page,
)
from app.admin_api.pwa_learning_loop_analysis import allocation_integrity
from app.services.course_learning_loop_service import (
    ASSIGNED_EVENT, ASSIGNMENT_KEY, EXPERIMENT_ID, EXPERIMENT_DURATION, Assignment, _utc, assignment_bucket,
)

PAGE_SIZE = 128
# Frozen D10 source allowlist. Bonus-only XP and every passive fact are excluded.
QUALIFYING_TYPES = (
    "lesson", "section", "chapter", "book_lesson", "mistake_review",
    "training", "test", "voice", "challenge",
)


def _moments():
    return dict(accounts=0, days=0, days_squared=0, baseline_days=0,
                baseline_days_squared=0, days_baseline_product=0)


def _group():
    return {"assigned": 0, "primary": _moments(), "week_2": _moments(),
            "business": business_group(),
            "safety": safety_group(),
            "probes": _probe_group(),
            **{name: {"matured": 0, "returned": 0} for name in ("d1", "d7", "d14")}}


def _add_moments(result, days, baseline):
    result["accounts"] += 1
    result["days"] += days
    result["days_squared"] += days * days
    result["baseline_days"] += baseline
    result["baseline_days_squared"] += baseline * baseline
    result["days_baseline_product"] += days * baseline


async def _buckets(db, members, *, now):
    # At most PAGE_SIZE owners * 43 day buckets. There is no XP-row cutoff.
    cohort = union_all(*(select(literal(uid).label("owner"),
        literal(stamp, type_=DateTime(timezone=True)).label("enrolled"))
        for uid, stamp in members)).cte("loop_members")
    if db.get_bind().dialect.name == "postgresql":
        seconds = func.extract("epoch", XP.created_at - cohort.c.enrolled)
    else:
        # SQLite's date arithmetic is millisecond-resolution; production uses
        # PostgreSQL's exact timestamp interval, tested separately at boundaries.
        seconds = func.round((func.julianday(XP.created_at) - func.julianday(cohort.c.enrolled)) * 86400, 3)
    day = cast(func.floor(seconds / 86400), Integer)
    rows = (await db.execute(select(XP.user_id, day).join(cohort, cohort.c.owner == XP.user_id)
        .where(XP.activity_type.in_(QUALIFYING_TYPES), XP.created_at <= now,
               seconds >= -28 * 86400, seconds < 15 * 86400)
        .group_by(XP.user_id, day))).all()
    result = {uid: set() for uid, _ in members}
    for uid, bucket in rows:
        result[uid].add(bucket)
    return result


async def qualified_day_report(db, *, since, now, formal_t0=None):
    """Enrollment-window ITT summaries, including zero-study and immature owners.

    This cannot recover purged memberships or certify prelaunch calibration.
    Those limits stay explicit; neither significance nor a rollout decision is
    produced. Purchase eligibility is never reconstructed from today's status.
    """
    now = _utc(now)
    groups = {arm: {cohort: _group() for cohort in ("new", "existing")}
              for arm in ("control", "treatment")}
    formal_counts = {arm: {cohort: {phase: {mode: {"scored": 0, "correct": 0} for mode in PROBE_MODES}
        for phase in PROBE_WINDOWS} for cohort in ("new", "existing")} for arm in groups}
    invalid_window = 0
    base = (Event.source == EXPERIMENT_ID, Event.event_name == ASSIGNED_EVENT,
            Event.created_at <= now)
    if since is not None:
        base += (Event.created_at >= _utc(since),)
    high_water = await db.scalar(select(func.max(Event.id)).where(*base)) or 0
    cursor = invalid = rows_read = unknown_probe_facts = 0
    earliest = None
    while cursor < high_water:
        rows = (await db.execute(select(Event.id, Event.user_id, Event.dedupe_key,
            func.substr(Event.payload_json, 1, 4097), Event.created_at).join(User, User.id == Event.user_id)
            .where(*base, Event.id > cursor, Event.id <= high_water)
            .order_by(Event.id).limit(PAGE_SIZE))).all()
        if not rows:
            break
        cursor = rows[-1][0]
        members, assignments = [], []
        for _, uid, key, payload, created in rows:
            rows_read += 1
            try:
                assignment = Assignment.model_validate_json(payload)
                if (len(payload) > 4096 or key != ASSIGNMENT_KEY
                        or not assignment.complete()
                        or assignment.bucket != assignment_bucket(uid)
                        or assignment.ab_enrolled_at != _utc(created)):
                    raise ValueError("invalid_assignment")
            except (ValidationError, ValueError, TypeError):
                invalid += 1
                continue
            if formal_t0 is not None and (assignment.activated_at != _utc(formal_t0)
                    or not _utc(formal_t0) <= assignment.ab_enrolled_at < _utc(formal_t0)+EXPERIMENT_DURATION):
                invalid_window += 1
            members.append((uid, assignment.ab_enrolled_at))
            assignments.append((uid, assignment))
            earliest = min(earliest, assignment.ab_enrolled_at) if earliest else assignment.ab_enrolled_at
        if not members:
            continue
        buckets = await _buckets(db, members, now=now)
        payments = await business_page(db, assignments, now=now)
        safety = await safety_page(db, assignments, now=now)
        values = await _probe_page(db, assignments, now=now, formal=formal_t0 is not None)
        probe_rows, unknown = values[:2]
        if formal_t0 is not None:
            for row in values[2]:
                target = formal_counts[row["arm"]][row["cohort"]][row["phase"]][row["mode"]]
                target["scored"] += int(row["scored"])
                target["correct"] += int(row["correct"])
        unknown_probe_facts += unknown
        for row in probe_rows:
            target = groups[row["arm"]][row["cohort"]]["probes"][row["phase"]][row["mode"]]
            for key in target:
                target[key] += int(row[key])
        for uid, assignment in assignments:
            group = groups[assignment.arm][assignment.cohort]
            group["assigned"] += 1
            add_business(group["business"], assignment, payments.get(uid, {}), now=now)
            add_safety(group["safety"], assignment, safety.get(uid, {}), now=now)
            age = now - assignment.ab_enrolled_at
            days = buckets[uid]
            baseline = sum(-28 <= day < 0 for day in days)
            if age >= timedelta(hours=192):
                _add_moments(group["primary"], sum(1 <= day < 8 for day in days), baseline)
            if age >= timedelta(hours=360):
                _add_moments(group["week_2"], sum(8 <= day < 15 for day in days), baseline)
            for name, bucket, hours in (("d1", 1, 48), ("d7", 7, 192), ("d14", 14, 360)):
                if age >= timedelta(hours=hours):
                    group[name]["matured"] += 1
                    group[name]["returned"] += int(bucket in days)
    for cohorts in groups.values():
        for group in cohorts.values():
            finish_business(group["business"])
            finish_safety(group["safety"])
            for modes in group["probes"].values():
                for probe in modes.values():
                    total, scored, correct = probe["eligible"], probe["scored"], probe["correct"]
                    probe["unscored"] = total - scored
                    probe["responder_accuracy"] = correct / scored if scored else None
                    probe["missing_bounds"] = {"worst": correct / total if total else None,
                        "best": (correct + total - scored) / total if total else None}
                    probe["all_assigned_demonstrated_lower_bound"] = (probe["demonstrated_accounts"] / group["assigned"]
                        if group["assigned"] else None)
    result = {"version": 1, "status": "descriptive_uncalibrated", "groups": groups,
            "assignment_rows": rows_read, "invalid_assignments": invalid,
            "unknown_probe_facts": unknown_probe_facts,
            "probe_coverage": "observed eligible units; missing legacy metadata unavailable; nonreturn is not forgetting",
            "probe_policy": "learning_loop_probe_v1",
            "probe_response_windows": {"immediate": "first unaided application; no response-time inference",
                                       "next_day": [24,48], "next_week": [144,192]},
            "time_basis": "server_accepted_elapsed_24h", "since": _utc(since).isoformat() if since else None,
            "coverage": "retained_canonical_assignments; purged membership unavailable",
            "qualified_sources": list(QUALIFYING_TYPES),
            "primary_window_hours": [24, 192], "baseline_window_days": [-28, 0],
            "week_2_window_hours": [192, 360],
            "safety_window_hours": [0,192],
            "safety_coverage": {
                "progression": "accepted canonical XP refs by kind; completion is not mastery",
                "technical": "observed retained legacy Mini App error context and loop fallbacks; no complete cross-platform error or save-error rate",
                "cost": "stored priced AI usage estimates; absent or invalid/unpriced usage is unknown; TTS/media and infrastructure unmeasured",
                "latency": None, "satisfaction": None, "save_failure_rate": None,
                "runtime_source_score_access_reward_equivalence": None, "total_cost": None},
            "analysis": None,
            "allocation_integrity": allocation_integrity(groups,invalid_assignments=invalid),
            "purchase_conversion": {"status": "descriptive_uncalibrated", "window_hours": [0, 168],
                "denominator": "mature baseline-eligible canonical accounts; attempts remain separate",
                "eligibility_policy": "retained financial ledger frozen at enrollment; legacy unknown",
                "approval_time": "original verified approval and Pro grant; never submission or restoration",
                "reversals": "current ledger state; original purchase remains visible",
                "unresolved_owners": await ownership_coverage(db, since=earliest, now=now),
                "owner_coverage_scope": "unowned financial facts in enrollment calendar span; separate grains, not arm denominators",
                "history_coverage": "retained canonical account; production reconciliation required"},
            "unavailable": ["preregistered_calibration", "complete_safety_assessment"]}
    if formal_t0 is not None:
        result.update(formal_invalid_window=invalid_window, formal_probe_accounts=formal_counts)
    return result


PROBE_WINDOWS = {"immediate": None, "next_day": (24, 48), "next_week": (144, 192)}
PROBE_MODES = ("recognition_choice", "listening_choice", "tiles")
PROBE_STAGES = tuple("learning_loop_receipt_" + stage for stage in ("issued", "shown", "revealed", "answered"))


def _probe_group():
    return {phase: {mode: dict(eligible=0, offered=0, issued=0, shown=0, responded=0,
        helped=0, scored=0, correct=0, out_of_window=0, unknown_anchor=0,
        closed=0, demonstrated_accounts=0) for mode in PROBE_MODES} for phase in PROBE_WINDOWS}


def _evidence_value(db, name, kind="text"):
    """Closed server fields only; malformed legacy JSON never reaches a cast."""
    from sqlalchemy import BigInteger, case
    if db.get_bind().dialect.name == "postgresql":
        pattern = (f'"{name}":([0-9]{{1,18}})([,}}])' if kind == "integer" else
                   f'"{name}":(true|false)([,}}])' if kind == "boolean" else
                   f'"{name}":"([a-z0-9_]{{1,64}})"')
        value = func.substring(Event.payload_json, literal(pattern))
        return cast(value, BigInteger) if kind == "integer" else value
    value = func.json_extract(Event.payload_json, f"$.{name}")
    expected = ("integer",) if kind == "integer" else ("true", "false") if kind == "boolean" else ("text",)
    return case((func.json_valid(Event.payload_json) == 1,
        case((func.json_type(Event.payload_json, f"$.{name}").in_(expected), value))))


async def _probe_page(db, assignments, *, now, formal=False):
    """Full SQL unit reduction for one bounded canonical owner page.

    Issuing again or changing locale never creates another objective unit.
    Plans are offers; issue/start/answer never stand in for a shown ack. Helped
    or missing responses remain unknown in the worst/best bounds, not wrong.
    """
    from sqlalchemy import BigInteger, and_, case, or_, true
    from app.services.course_learning_loop_service import PLAN_EVENT
    members = union_all(*(select(literal(uid).label("owner"), literal(a.arm).label("arm"),
        literal(a.cohort).label("cohort"), literal(a.ab_enrolled_at, type_=DateTime(timezone=True)).label("enrolled"),
        literal(a.activated_at+EXPERIMENT_DURATION, type_=DateTime(timezone=True)).label("stops"))
        for uid, a in assignments)).cte("probe_members")
    # PostgreSQL otherwise inlines each regex at every aggregate/condition.
    # Parse each owned candidate once and share it with the unknown counter.
    fields = {**{key:"text" for key in ("probe_unit", "probe_window", "response_mode", "purpose", "probe")},
              "probe_anchor_us":"integer", **{key:"boolean" for key in ("unaided", "correct", "verified")}}
    evidence = (select(members.c.owner, members.c.arm, members.c.cohort, members.c.enrolled, members.c.stops,
        Event.event_name.label("stage"), Event.created_at.label("accepted"),
        *(_evidence_value(db, key, kind).label(key) for key, kind in fields.items()))
        .select_from(Event).join(members, members.c.owner == Event.user_id)
        .where(Event.source == EXPERIMENT_ID, Event.event_name.in_((PLAN_EVENT, *PROBE_STAGES)),
               Event.created_at >= members.c.enrolled, Event.created_at <= now)
        .cte("probe_evidence").prefix_with("MATERIALIZED", dialect="postgresql"))
    e = evidence.c
    unit, phase, mode = e.probe_unit, e.probe_window, e.response_mode
    anchor, purpose, plan_probe = e.probe_anchor_us, e.purpose, e.probe
    is_plan = e.stage == PLAN_EVENT
    is_issued = e.stage == "learning_loop_receipt_issued"
    is_answer = e.stage == "learning_loop_receipt_answered"
    relevant = or_(and_(is_plan, plan_probe.in_(("placed", "not_placed"))),
                   and_(e.stage.in_(PROBE_STAGES), purpose.in_(("probe_immediate", "probe_delayed"))))
    valid = and_(func.length(unit) == 64, phase.in_(tuple(PROBE_WINDOWS)), mode.in_(PROBE_MODES))
    # The digest is server-written; reject non-hex values rather than pooling
    # corrupt/legacy units. Regex replacement is portable through length.
    if db.get_bind().dialect.name == "postgresql":
        valid = and_(valid, unit.op("~")("^[0-9a-f]{64}$"))
        accepted_us = cast(func.extract("epoch", e.accepted) * 1000000, BigInteger)
        truth = literal("true")
    else:
        valid = and_(valid, ~unit.op("GLOB")("*[^0-9a-f]*"))
        accepted_us = cast(func.round((func.julianday(e.accepted) - 2440587.5) * 86400000000, -3), BigInteger)
        truth = literal(1)
    in_window = or_(phase == "immediate", *(
        and_(phase == name, anchor.is_not(None), accepted_us >= anchor + low * 3600000000,
             accepted_us < anchor + high * 3600000000)
        for name, window in PROBE_WINDOWS.items() if window is not None for low, high in (window,)))
    unaided, correct, verified = e.unaided, e.correct, e.verified
    def seen(condition):
        return func.max(case((condition, 1), else_=0))
    assessed = and_(is_answer, unaided == truth, in_window)
    units = (select(e.owner, e.arm, e.cohort, e.enrolled, e.stops, unit.label("unit"),
        phase.label("phase"), mode.label("mode"),
        seen(or_(is_plan, is_issued)).label("eligible"),
        seen(and_(is_plan, plan_probe == "placed")).label("offered"),
        seen(is_issued).label("issued"),
        seen(e.stage == "learning_loop_receipt_shown").label("shown"),
        seen(is_answer).label("responded"),
        seen(or_(e.stage == "learning_loop_receipt_revealed", and_(is_answer, unaided != truth))).label("helped"),
        seen(and_(assessed, correct == truth, verified == truth)).label("success"),
        seen(and_(assessed, correct != truth, verified != truth)).label("failure"),
        seen(and_(is_answer, ~in_window)).label("out_of_window"),
        func.min(case((is_issued, anchor))).label("anchor"),
        func.min(anchor).label("formal_anchor"),
        func.min(case((or_(is_plan, is_issued), e.accepted))).label("first_eligible"))
        .select_from(evidence).where(relevant, valid)
        .group_by(e.owner, e.arm, e.cohort, e.enrolled, e.stops, unit, phase, mode)).cte("probe_units")
    u = units.c
    # A partial/corrupt lifecycle with no eligibility/issue is never a denominator.
    known = u.success + u.failure == 1
    success = and_(u.success == 1, u.failure == 0)
    now_us = (_utc(now) - datetime(1970, 1, 1, tzinfo=timezone.utc)) // timedelta(microseconds=1)
    closed = or_(*(and_(u.phase == name, u.anchor.is_not(None), now_us >= u.anchor + high * 3600000000)
                   for name, window in PROBE_WINDOWS.items() if window is not None for _, high in (window,)))
    sums = [func.sum(u[key]).label(key) for key in ("eligible", "offered", "issued", "shown", "responded", "helped", "out_of_window")]
    summary = (select(u.arm, u.cohort, u.phase, u.mode, *sums,
        func.sum(case((known, 1), else_=0)).label("scored"),
        func.sum(case((success, 1), else_=0)).label("correct"),
        func.sum(case((u.anchor.is_(None), 1), else_=0)).label("unknown_anchor"),
        func.sum(case((closed, 1), else_=0)).label("closed"),
        func.count(func.distinct(case((success, u.owner)))).label("demonstrated_accounts"))
        .where(u.eligible == 1).group_by(u.arm, u.cohort, u.phase, u.mode)).cte("probe_summary")
    coverage = (select(func.count().label("unknown")).select_from(evidence)
        .where(relevant, or_(~valid, unit.is_(None), phase.is_(None), mode.is_(None)))).cte("probe_coverage")
    statement = select(summary, coverage.c.unknown, literal(0).label("formal_record"))\
        .select_from(coverage.outerjoin(summary, true()))
    if formal:
        # Select before looking at response/score/help: exactly one first
        # eligible unit per randomized account, phase and mode. Never treat
        # repeated probes as independently randomized experiment participants.
        ranked = (select(units, func.row_number().over(partition_by=(u.owner, u.phase, u.mode),
            order_by=(u.first_eligible, u.unit)).label("position"))
            .where(u.eligible == 1)).cte("first_probe_units")
        r = ranked.c
        def microseconds(column):
            return (cast(func.extract("epoch", column)*1000000, BigInteger)
                if db.get_bind().dialect.name == "postgresql" else
                cast(func.round((func.julianday(column)-2440587.5)*86400000000, -3), BigInteger))
        in_anchor_window = and_(r.formal_anchor.is_not(None), r.formal_anchor >= microseconds(r.enrolled),
            r.formal_anchor < microseconds(r.stops), r.first_eligible < r.stops)
        scored = and_(in_anchor_window, r.success+r.failure == 1)
        formal_summary = (select(r.arm, r.cohort, r.phase, r.mode,
            func.sum(case((scored, 1), else_=0)).label("scored"),
            func.sum(case((and_(scored, r.success == 1), 1), else_=0)).label("correct"))
            .where(r.position == 1).group_by(r.arm, r.cohort, r.phase, r.mode)).cte("formal_probe_summary")
        formal_statement = select(*(formal_summary.c[c.key] if c.key in formal_summary.c
            else cast(literal(None), c.type) for c in summary.c),
            coverage.c.unknown, literal(1).label("formal_record"))\
            .select_from(coverage.outerjoin(formal_summary, true()))
        statement = union_all(statement, formal_statement)
    rows = (await db.execute(statement)).mappings().all()
    # Coverage always supplies one row, even when every unit is invalid/absent.
    normal = [{key:value for key, value in row.items() if key not in ("unknown", "formal_record")}
              for row in rows if row["arm"] is not None and not row["formal_record"]]
    result = (normal, int(rows[0]["unknown"]))
    if formal:
        selected = [{key:row[key] for key in ("arm", "cohort", "phase", "mode", "scored", "correct")}
                    for row in rows if row["arm"] is not None and row["formal_record"]]
        return (*result, selected)
    return result
