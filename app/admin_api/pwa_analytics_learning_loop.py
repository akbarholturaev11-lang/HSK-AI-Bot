"""D10 qualified-day sufficient statistics over retained canonical assignments.

Read-only and descriptive. No raw identities leave this reader. Enrollment is
validated in bounded keyset pages; XP is reduced in SQL, never truncated at the
legacy experiment reader's 5,000 rows or rolling 30-day detail limit.
"""
from datetime import timedelta

from pydantic import ValidationError
from sqlalchemy import DateTime, Integer, cast, func, literal, select, union_all

from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.db.models.course_xp_event import CourseXpEvent as XP
from app.db.models.user import User
from app.services.course_learning_loop_service import (
    ASSIGNED_EVENT, ASSIGNMENT_KEY, EXPERIMENT_ID, Assignment, _utc, assignment_bucket,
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


async def qualified_day_report(db, *, since, now):
    """Enrollment-window ITT summaries, including zero-study and immature owners.

    This cannot recover purged memberships or certify prelaunch calibration.
    Those limits stay explicit; neither significance nor a rollout decision is
    produced. Purchase eligibility is never reconstructed from today's status.
    """
    now = _utc(now)
    groups = {arm: {cohort: _group() for cohort in ("new", "existing")}
              for arm in ("control", "treatment")}
    base = (Event.source == EXPERIMENT_ID, Event.event_name == ASSIGNED_EVENT,
            Event.created_at <= now)
    if since is not None:
        base += (Event.created_at >= _utc(since),)
    high_water = await db.scalar(select(func.max(Event.id)).where(*base)) or 0
    cursor = invalid = rows_read = 0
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
                        or assignment.model_fields_set != set(Assignment.model_fields)
                        or assignment.bucket != assignment_bucket(uid)
                        or assignment.ab_enrolled_at != _utc(created)):
                    raise ValueError("invalid_assignment")
            except (ValidationError, ValueError, TypeError):
                invalid += 1
                continue
            members.append((uid, assignment.ab_enrolled_at))
            assignments.append((uid, assignment))
        if not members:
            continue
        buckets = await _buckets(db, members, now=now)
        for uid, assignment in assignments:
            group = groups[assignment.arm][assignment.cohort]
            group["assigned"] += 1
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
    return {"version": 1, "status": "descriptive_uncalibrated", "groups": groups,
            "assignment_rows": rows_read, "invalid_assignments": invalid,
            "time_basis": "server_accepted_elapsed_24h", "since": _utc(since).isoformat() if since else None,
            "coverage": "retained_canonical_assignments; purged membership unavailable",
            "qualified_sources": list(QUALIFYING_TYPES),
            "primary_window_hours": [24, 192], "baseline_window_days": [-28, 0],
            "week_2_window_hours": [192, 360],
            "analysis": None, "purchase_conversion": None,
            "unavailable": ["preregistered_calibration", "frozen_first_purchase_eligibility",
                            "application_recall_report", "safety_report", "sales_arm_balance"]}
