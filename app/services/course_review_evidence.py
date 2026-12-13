"""SRS review evidence: how each graded word review went (ALR-01).

The schedule (`course_word_mastery`) keeps only its current state. This module
adds one bounded per-learner daily aggregate per (skill, grading source, box
before the review, timing) so recall at each interval can be measured. It is
an observation: a failure here never changes or blocks the review, and it is
reported to monitoring without any word, answer or token.
"""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from app.db.models.course_word_review_daily import (
    REVIEW_EVIDENCE_RETENTION_DAYS,
    REVIEW_SOURCES,
    CourseWordReviewDaily,
)
from app.services.monitoring.backend import report_server_failure


logger = logging.getLogger(__name__)

TABLE = CourseWordReviewDaily.__table__
KEY = ("review_day", "user_id", "skill", "source", "box_before", "timing")
MONITORING_SITE = "srs_review_evidence"
# Oldest expired days removed per hourly pass; a day holds at most one row
# per learner and bucket, so a pass stays bounded.
PURGE_DAYS_PER_PASS = 3


def normalize_source(value) -> str:
    source = str(value or "").strip().lower()
    return source if source in REVIEW_SOURCES else "unspecified"


def review_timing(due_on: date | None, today: date) -> str:
    """Timing of a review of a word that already has a schedule.

    Counted in the learner's local days, like the schedule itself. A word
    without a schedule is `new` and never reaches this function.
    """
    if due_on is None:
        return "new"
    overdue = (today - due_on).days
    if overdue < 0:
        return "early"
    if overdue <= 1:
        return "due"
    if overdue <= 6:
        return "late"
    return "break"


def _dialect(session) -> str | None:
    try:
        name = session.get_bind().dialect.name
    except Exception:  # noqa: BLE001 — a test double without a real bind
        return None
    return name if name in {"postgresql", "sqlite"} else None


async def record_review_evidence(
    session,
    *,
    user_id: int,
    review_day: date,
    skill: str,
    source: str,
    buckets: dict[tuple[int, str], list[int]],
) -> bool:
    """Add review counts to the learner's daily aggregate, in a savepoint.

    `buckets` maps `(box_before, timing)` to `[correct, wrong]`. Rows are
    written in key order, so two concurrent reports of the same learner lock
    them in the same order. Returns whether the evidence was written; the
    caller's result never depends on it.
    """
    if not buckets or not user_id or not hasattr(session, "begin_nested"):
        return False
    dialect = _dialect(session)
    if dialect is None:
        return False
    rows = [
        {
            "review_day": review_day,
            "user_id": int(user_id),
            "skill": skill,
            "source": normalize_source(source),
            "box_before": int(box_before),
            "timing": timing,
            "correct_count": int(counts[0]),
            "wrong_count": int(counts[1]),
        }
        for (box_before, timing), counts in sorted(buckets.items())
        if counts[0] or counts[1]
    ]
    if not rows:
        return False
    insert = (pg_insert if dialect == "postgresql" else sqlite_insert)(TABLE).values(rows)
    statement = insert.on_conflict_do_update(
        index_elements=list(KEY),
        set_={
            "correct_count": TABLE.c.correct_count + insert.excluded.correct_count,
            "wrong_count": TABLE.c.wrong_count + insert.excluded.wrong_count,
        },
    )
    try:
        async with session.begin_nested():
            await session.execute(statement)
    except Exception:  # noqa: BLE001 — evidence never blocks the review
        # Exception text can carry SQL parameters; log the type only.
        logger.warning("SRS review evidence unavailable")
        report_server_failure("lessons", "server_exception", MONITORING_SITE)
        return False
    return True


def retention_cutoff(now: datetime) -> date:
    """First review day that is still kept."""
    return (now.astimezone(timezone.utc) - timedelta(days=REVIEW_EVIDENCE_RETENTION_DAYS)).date()


async def purge_expired_review_evidence(session, *, now: datetime, days: int = PURGE_DAYS_PER_PASS) -> int:
    """Remove the oldest expired review days, at most `days` days per call."""
    cutoff = retention_cutoff(now)
    expired = list(await session.scalars(
        select(TABLE.c.review_day)
        .where(TABLE.c.review_day < cutoff)
        .group_by(TABLE.c.review_day)
        .order_by(TABLE.c.review_day)
        .limit(max(1, min(int(days), PURGE_DAYS_PER_PASS)))
    ))
    if not expired:
        return 0
    result = await session.execute(delete(TABLE).where(TABLE.c.review_day.in_(expired)))
    return int(result.rowcount or 0)


async def cleanup_review_evidence_retention(session_factory, *, now: datetime | None = None) -> int | None:
    """One bounded pass from the existing hourly retention loop.

    A failure is reported and returns None (unknown, never a fabricated zero);
    it does not stop the other retention cleanups.
    """
    try:
        async with session_factory() as session, session.begin():
            return await purge_expired_review_evidence(session, now=now or datetime.now(timezone.utc))
    except Exception:  # noqa: BLE001
        logger.warning("SRS review evidence retention unavailable")
        report_server_failure("lessons", "server_exception", MONITORING_SITE)
        return None
