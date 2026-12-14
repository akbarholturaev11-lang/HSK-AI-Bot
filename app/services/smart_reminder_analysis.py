"""Source-derived analysis; never dispatch authority, causal or display proof.

Capture owns a separate transaction after delivery commits. Optional source
hooks/retention are disabled by default. Canonical learning/delivery sources
are retained; only explicitly Smart-owned technical traces use D21 expiry.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import asyncio
import hashlib
import logging
import math

from sqlalchemy import and_, delete, func, or_, select, text, tuple_
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from app.db.models.account_deletion import AccountDeletionRequest
from app.db.models.course_miniapp_event import (
    CourseMiniAppEvent, SMART_PRACTICE_SOURCE, SMART_PRACTICE_STARTED, SMART_PRACTICE_SCORED,
)
from app.db.models.smart_reminder import SmartReminderAndroidGrant, SmartReminderAttempt, SmartReminderJob
from app.db.models.smart_reminder_analysis import (
    SITUATION_STAGES, SmartReminderAnalysisCheckpoint, SmartReminderAnalysisEvent,
    SmartReminderAnalysisMonthly, SmartReminderAnalysisSituationMonthly, SmartReminderReservationObservation,
)
from app.db.models.user import User
from app.services.smart_reminder_policy import _aware_utc, day_window
from app.services.smart_reminder_messages import situation_of
from app.services.smart_reminder_preferences import _utc
from app.services.smart_reminder_shadow_queue import QUEUE_VERSION, ReservationObservation
from app.services.smart_reminder_analysis_diagnostics import (
    diagnostic_scope, mark_owner_lock_acquired, reason_for, set_phase, slow_timing_fields,
    timing_fields, transaction,
)

EVENT = SmartReminderAnalysisEvent.__table__
MONTHLY = SmartReminderAnalysisMonthly.__table__
SITUATION_MONTHLY = SmartReminderAnalysisSituationMonthly.__table__
RESERVATION = SmartReminderReservationObservation.__table__
CHECKPOINT = SmartReminderAnalysisCheckpoint.__table__
RAW_RETENTION = timedelta(days=90)  # Owner D21; not operational grant/day/OFF retention.
RECONCILIATION_RECHECK = timedelta(hours=6)
WORKER_STATEMENT_TIMEOUT_MS = 1500
WORKER_LOCK_TIMEOUT_MS = 750
RETURN_WINDOW = timedelta(hours=24)  # Owner-selected elapsed measurement window, not cadence.
MAX_BATCH = 128  # Bounded work, not product cadence or experiment calibration.
UNAVAILABLE_OUTCOMES = ("verified_shown", "read", "opened", "attributed_server_learning")
logger = logging.getLogger(__name__)


class AnalysisOwnerBusy(Exception):
    """Optional projection deferred; never a missing owner or measured zero."""


# Reviewed server reasons only. Unknown/new codes require a source review,
# never persist arbitrary job text into analysis.
SHADOW_CADENCE_REASONS = frozenset({
    "shadow_candidate", "cadence_owner_unknown", "cadence_window_invalid", "cadence_owner_mismatch",
    "cadence_ledger_conflict", "cadence_ledger_invalid", "account_day_already_owned", "cadence_ledger_incomplete",
    "cadence_calibration_unconfigured", "weekly_budget_window_incomplete", "cadence_timezone_changed",
    "weekly_study_budget", "cadence_source_coverage_limited", "sparse_learning_history", "learning_coverage_unknown",
    "delivery_outcome_unknown", "outcome_window_incomplete", "outcome_observation_pending", "reactivation_stopped",
    "cadence_time_out_of_range", "personal_cadence_cooldown",
})
SHADOW_REFUSAL_REASONS = frozenset({
    "admin_study_disabled",
    "master_off", "channel_mode_unknown", "manual_channel_unavailable", "consent_or_permission_unavailable",
    "course_context_changed", "paused", "timezone_unknown", "course_day_mismatch", "goal_completed", "plan_completed",
    "progress_unknown", "course_completed", "foundation_required", "target_inaccessible", "personal_time_unknown",
    "personal_quiet", "local_time_nonexistent", "local_time_ambiguous", "paused_at_personal_time", "personal_time_passed",
    "queue_history_incomplete", "shadow_preference_changed", "shadow_context_changed",
    "d1_assignment_unknown", "d1_holdout_active", "study_off", "device_revoked", "session_logout", "refresh_reuse",
    "android_study_capability_lost",
})
RESERVATION_REFUSALS = SHADOW_REFUSAL_REASONS | {"queue_expiry_outside_day", "account_day_already_owned"}
COMMON_GUARD_REASONS = (SHADOW_REFUSAL_REASONS | SHADOW_CADENCE_REASONS | {
    "legacy_contact_unknown", "legacy_study_already_attempted", "routing_held", "routing_review_expired",
}) - {"shadow_candidate"}
TERMINAL_GUARD_REASONS = {
    "android": COMMON_GUARD_REASONS | {"android_job_expired", "android_study_unavailable",
        "personal_quiet_clock_uncertain", "android_expired_before_response", "client_declined_before_post"},
    "telegram": COMMON_GUARD_REASONS | {"telegram_expired", "telegram_content_owner_changed",
        "telegram_content_target_invalid", "telegram_template_disabled", "telegram_template_invalid"},
    "pwa": COMMON_GUARD_REASONS | {"pwa_job_not_due", "pwa_preference_changed", "pwa_review_unavailable",
        "pwa_study_unavailable", "pwa_capability_unavailable", "pwa_job_not_claimable",
        "pwa_lease_outcome_unknown", "admin_study_disabled"},
}
# Missing-calibration is an early native gate, with no terminal source write.
ANDROID_GUARD_CAPTURE = TERMINAL_GUARD_REASONS["android"] - {"cadence_calibration_unconfigured"}


def _shadow_stage(job):
    if (job["selected_channel"] is not None or job["selected_device_id"] is not None or job["lease_token"] is not None):
        return None
    reason, state = job["reason_code"], job["state"]
    if state == "completed" and reason in SHADOW_CADENCE_REASONS:
        return "shadow_candidate" if reason == "shadow_candidate" else "shadow_suppressed"
    if (state == "cancelled" and reason in SHADOW_REFUSAL_REASONS) or (state == "expired" and reason == "shadow_expired"):
        return "shadow_suppressed"


@dataclass(frozen=True)
class AnalysisSourcePage:
    sources: tuple[tuple[int, str], ...]
    has_more: bool


@dataclass(frozen=True)
class TargetLearningEvidence:
    """Partial temporal study/report evidence; never causal or inactivity proof."""
    reason: str
    boundary_at: datetime | None = None
    learned_at: datetime | None = None
    coverage_limits: tuple[str, ...] = (
        "reviewed_learning_sources_only", "independent_open_unavailable",
        "causal_attribution_unavailable", "negative_learning_coverage_unknown",
    )
    reported_open_at: datetime | None = None
    first_study_at: datetime | None = None
    first_study_after_report_at: datetime | None = None
    verified_study_count: int | None = None
    first_active_study_at: datetime | None = None
    first_active_study_after_report_at: datetime | None = None


@dataclass(frozen=True)
class ReturnLearningEvidence:
    """Positive temporal contact evidence; never causal or complete coverage."""
    reason: str
    contact_at: datetime | None = None
    window_end_at: datetime | None = None
    first_study_at: datetime | None = None
    verified_study_count: int | None = None
    window_elapsed: bool | None = None
    coverage_limits: tuple[str, ...] = (
        "reviewed_learning_sources_only", "negative_learning_coverage_unknown",
        "causal_attribution_unavailable", "primary_cohort_metrics_unavailable",
    )


def _event_key(source_id, stage):
    return hashlib.sha256(("smart-analysis-v1:" + source_id + ":" + stage).encode()).hexdigest()


def oldest_month(now):
    """Current UTC month and eleven earlier buckets; never unbounded history."""
    serial = now.year * 12 + now.month - 1 - 11
    year, month = divmod(serial, 12)
    return now.date().replace(year=year, month=month + 1, day=1)


class SmartReminderAnalysisService:
    def __init__(self, sessions, *, clock=None):
        self.sessions = sessions
        self.clock = clock or (lambda: datetime.now(timezone.utc))

    def now(self):
        return _aware_utc(self.clock())

    async def target_learning(self, user_id, job_id):
        """Internal partial source projection; never a policy or causal window."""
        return await self._owned_learning(user_id, job_id, return_window=False)

    async def return_learning(self, user_id, job_id):
        """Internal 24-hour positive study projection, independent of tapping."""
        return await self._owned_learning(user_id, job_id, return_window=True)

    async def _owned_learning(self, user_id, job_id, *, return_window):
        unavailable = ReturnLearningEvidence if return_window else TargetLearningEvidence
        if (type(user_id) is not int or user_id <= 0 or not isinstance(job_id, str) or
                not 1 <= len(job_id) <= 36):
            raise ValueError("Owned Smart job identity required")
        async with self.sessions.begin() as session:
            with session.no_autoflush:
                if session.bind.dialect.name == "postgresql":
                    await session.execute(text("SET LOCAL statement_timeout = '5000'"))
                owner = (await session.execute(select(User.id, User.status).where(
                    User.id == user_id).with_for_update())).one_or_none()
                if owner is None or owner.status == "blocked" or await session.scalar(
                        select(AccountDeletionRequest.id).where(AccountDeletionRequest.status == "submitted",
                            or_(AccountDeletionRequest.user_id == user_id,
                                AccountDeletionRequest.active_user_id == user_id)).limit(1)) is not None:
                    return unavailable("learning_owner_unavailable")
                job = (await session.execute(select(SmartReminderJob.__table__).where(
                    SmartReminderJob.user_id == user_id, SmartReminderJob.id == job_id))).mappings().one_or_none()
                if job is None:
                    return unavailable("learning_job_unavailable")
                attempts = (await session.execute(select(SmartReminderAttempt.__table__).where(
                    SmartReminderAttempt.job_id == job_id).order_by(SmartReminderAttempt.id)
                    .limit(MAX_BATCH + 1))).mappings().all()
                grants = (await session.execute(select(SmartReminderAndroidGrant.__table__).where(
                    SmartReminderAndroidGrant.user_id == user_id, SmartReminderAndroidGrant.job_id == job_id)
                    .limit(MAX_BATCH + 1))).mappings().all() if job["selected_channel"] == "android" else []
                reader = self._return_evidence if return_window else self._learning_evidence
                return (await reader(session, job, attempts, grants, self.now()))[0]

    @staticmethod
    def _contact_scope(job, attempts, grants, now):
        """Identical original contact proof for local-day and 24-hour analysis."""
        from app.services.smart_reminder_policy_context import _LESSON_REF
        def unavailable(reason):
            return None, None, {}, reason
        channel = job["selected_channel"]
        if channel not in {"android", "telegram", "pwa"} or not (
                job["policy_version"].startswith("smart-pwa-v1") if channel == "pwa" else
                job["policy_version"].startswith("smart-" + channel + "-v1:")):
            return unavailable("learning_source_unsupported")
        reference = f"v3-part:{job['course_key']}:{job['lesson_order']}:complete"
        if _LESSON_REF.fullmatch(reference) is None:
            return unavailable("learning_target_unavailable")
        try:
            start, end = day_window(job["timezone_name"], job["local_day"].isoformat())
        except (KeyError, TypeError, ValueError):
            return unavailable("learning_window_unavailable")
        if (start != _utc(job["day_start_utc"]) or end != _utc(job["day_end_utc"]) or
                end <= now - RAW_RETENTION or now < start):
            return unavailable("learning_window_unavailable")
        if len(attempts) > MAX_BATCH or len(grants) > MAX_BATCH:
            return unavailable("learning_source_over_limit")
        boundaries = {}
        for attempt in attempts:
            if (attempt["channel"] != channel or attempt["grant_epoch"] != job["grant_epoch"] or
                    attempt["started_at"] is None or attempt["resolved_at"] is None):
                continue
            at, resolved = _utc(attempt["started_at"]), _utc(attempt["resolved_at"])
            if (not now - RAW_RETENTION < at <= resolved <= now or
                    not start <= at < end or
                    not _utc(job["scheduled_at"]) <= at < _utc(job["expires_at"]) or
                    not _utc(job["created_at"]) <= _utc(attempt["prepared_at"]) <= at < _utc(attempt["expires_at"])):
                continue
            if channel in {"telegram", "pwa"} and attempt["state"] == "provider_accepted":
                boundaries[attempt["id"]] = at
            elif channel == "android" and attempt["state"] == "client_posted_unverified":
                if any(g["attempt_id"] == attempt["id"] and
                        g["device_id"] == attempt["device_id"] == job["selected_device_id"] and
                        g["policy_version"] == job["policy_version"] and g["grant_epoch"] == job["grant_epoch"] and
                        g["preference_revision"] == job["preference_revision"] and
                        _utc(g["expires_at"]) == _utc(attempt["expires_at"]) and g["receipt_id"] is not None and
                        g["receipt_outcome"] == "client_posted_unverified" and g["received_at"] is not None and
                        at == _utc(g["issued_at"]) <= _utc(g["received_at"]) == resolved for g in grants):
                    boundaries[attempt["id"]] = at
        if not boundaries:
            return unavailable("learning_contact_unconfirmed")
        return start, end, boundaries, None

    async def _learning_evidence(self, session, job, attempts, grants, now, *, completed_parts=None):
        """Reuse the same owned, locked source scope for projection and capture."""
        from app.services.smart_reminder_policy_context import read_scored_activity, read_verified_learning
        start, end, boundaries, reason = self._contact_scope(job, attempts, grants, now)
        if reason is not None:
            return TargetLearningEvidence(reason), ()
        channel = job["selected_channel"]
        reference = f"v3-part:{job['course_key']}:{job['lesson_order']}:complete"
        boundary = min(boundaries.values())
        learning_args = {"completed_parts": completed_parts} if completed_parts is not None else {}
        evidence = await read_verified_learning(session, job["user_id"], level=job["course_key"],
            history_since=start, observed_at=min(now, end), **learning_args)
        studies = tuple(sorted((s for s in evidence.studies if boundary < s.accepted_at < end and
            s.accepted_at <= now), key=lambda s: (s.accepted_at, s.reference)))
        keys = {_event_key(aid, "client_reported_open"): at for aid, at in boundaries.items()}
        reports = (await session.execute(select(EVENT.c.event_key, EVENT.c.occurred_at, EVENT.c.expires_at).where(
            EVENT.c.user_id == job["user_id"], EVENT.c.job_id == job["id"], EVENT.c.stage == "client_reported_open",
            EVENT.c.channel == channel, EVENT.c.reason_code == "authenticated_client_report",
            EVENT.c.event_key.in_(tuple(keys)), EVENT.c.occurred_at >= boundary, EVENT.c.occurred_at < end,
            EVENT.c.occurred_at <= now, EVENT.c.expires_at > now).limit(MAX_BATCH))).all()
        valid_reports = [_utc(r.occurred_at) for r in reports if keys[r.event_key] <= _utc(r.occurred_at) and
            _utc(r.expires_at) == _utc(r.occurred_at) + RAW_RETENTION]
        reported = min(valid_reports) if valid_reports else None
        activity = await read_scored_activity(session, job["user_id"], level=job["course_key"],
            history_since=boundary, observed_at=min(now, end))
        active = sorted({s.accepted_at for s in studies} | {
            at for at in activity.times if boundary < at < end and at <= now})
        active_after_report = [at for at in active if reported is not None and at > reported]
        targets = [s.accepted_at for s in studies if s.reference == reference]
        after_report = [s.accepted_at for s in studies if reported is not None and s.accepted_at > reported]
        limits = tuple(sorted(set(TargetLearningEvidence("").coverage_limits) |
            set(evidence.coverage_limits) | set(activity.coverage_limits)))
        return TargetLearningEvidence("verified_target_learning_after_attempt" if targets else
            "target_learning_unavailable", boundary, min(targets) if targets else None, limits,
            reported_open_at=reported, first_study_at=studies[0].accepted_at if studies else None,
            first_study_after_report_at=min(after_report) if after_report else None,
            verified_study_count=len(studies) if studies else None,
            first_active_study_at=active[0] if active else None,
            first_active_study_after_report_at=active_after_report[0] if active_after_report else None), studies

    async def _return_evidence(self, session, job, attempts, grants, now, *, completed_parts=None):
        from app.services.smart_reminder_policy_context import read_scored_activity, read_verified_learning
        start, _day_end, boundaries, reason = self._contact_scope(job, attempts, grants, now)
        if reason is not None:
            return ReturnLearningEvidence(reason), ()
        boundary = min(boundaries.values())
        end = boundary + RETURN_WINDOW
        observed = min(now, end)
        learning_args = {"completed_parts": completed_parts} if completed_parts is not None else {}
        learning = await read_verified_learning(session, job["user_id"], level=job["course_key"],
            history_since=start, observed_at=observed, evidence_at=now, **learning_args)
        activity = await read_scored_activity(session, job["user_id"], level=job["course_key"],
            history_since=boundary, observed_at=observed)
        studies = tuple(sorted((s for s in learning.studies if boundary < s.accepted_at <= observed),
            key=lambda s: (s.accepted_at, s.reference)))
        active = sorted({s.accepted_at for s in studies} | {
            at for at in activity.times if boundary < at <= observed})
        limits = tuple(sorted(set(ReturnLearningEvidence("").coverage_limits) |
            set(learning.coverage_limits) | set(activity.coverage_limits)))
        return ReturnLearningEvidence("verified_study_within_24h" if active else "return_learning_unavailable",
            contact_at=boundary, window_end_at=end, first_study_at=active[0] if active else None,
            verified_study_count=len(studies) if studies else None, window_elapsed=now >= end,
            coverage_limits=limits), studies

    @staticmethod
    def _insert(session, table):
        dialect = session.bind.dialect.name
        if dialect not in {"sqlite", "postgresql"}:
            raise RuntimeError("Unsupported Smart analysis dialect")
        return (pg_insert if dialect == "postgresql" else sqlite_insert)(table)

    @staticmethod
    def _fact_values(job, source_id, stage, at, channel, now, *, reason=None):
        if at is None or channel not in {"none", "telegram", "android", "pwa"}:
            return None
        at = _utc(at)
        if not now - RAW_RETENTION < at <= now:
            return None  # Expired replay cannot resurrect detail or increment totals.
        return {"user_id": job["user_id"], "event_key": _event_key(source_id, stage),
            "job_id": job["id"], "stage": stage, "channel": channel,
            "reason_code": reason or "stored_" + stage,
            "occurred_at": at, "expires_at": at + RAW_RETENTION}

    def _queue_fact(self, facts, job, source_id, stage, at, channel, now, *, reason=None):
        row = self._fact_values(job, source_id, stage, at, channel, now, reason=reason)
        if row is not None:
            facts.append(row)

    async def _write_fact_batch(self, session, facts, *, situation=None):
        """Insert bounded chunks; totals advance only for returned new facts.

        `situation` (ALR-12b) also counts delivered attempts and job study
        outcomes under the job's copy situation, in the same transaction.
        """
        inserted = []
        for offset in range(0, len(facts), 64):
            chunk = facts[offset:offset + 64]
            result = await session.execute(self._insert(session, EVENT).values(chunk)
                .on_conflict_do_nothing(index_elements=["user_id", "event_key"])
                .returning(EVENT.c.stage, EVENT.c.channel, EVENT.c.occurred_at))
            inserted.extend(result.all())
        if not inserted:
            return 0
        buckets = {}
        for row in inserted:
            month = _utc(row.occurred_at).date().replace(day=1)
            key = (month, row.stage, row.channel)
            buckets[key] = buckets.get(key, 0) + 1
        statement = self._insert(session, MONTHLY).values([
            {"month": month, "stage": stage, "channel": channel, "fact_count": count}
            for (month, stage, channel), count in buckets.items()
        ])
        await session.execute(statement.on_conflict_do_update(
            index_elements=["month", "stage", "channel"],
            set_={"fact_count": MONTHLY.c.fact_count + statement.excluded.fact_count}))
        split = {key: count for key, count in buckets.items()
                 if key[1] in SITUATION_STAGES and key[2] != "none"} if situation else {}
        if split:
            statement = self._insert(session, SITUATION_MONTHLY).values([
                {"month": month, "situation": situation, "stage": stage, "channel": channel, "fact_count": count}
                for (month, stage, channel), count in split.items()
            ])
            await session.execute(statement.on_conflict_do_update(
                index_elements=["month", "situation", "stage", "channel"],
                set_={"fact_count": SITUATION_MONTHLY.c.fact_count + statement.excluded.fact_count}))
        return len(inserted)

    async def _fact(self, session, job, source_id, stage, at, channel, now, *, reason=None):
        row = self._fact_values(job, source_id, stage, at, channel, now, reason=reason)
        if row is None:
            return 0
        inserted = await session.scalar(self._insert(session, EVENT).values(row)
            .on_conflict_do_nothing(index_elements=["user_id", "event_key"]).returning(EVENT.c.event_key))
        if inserted is None:
            return 0
        month = row["occurred_at"].date().replace(day=1)
        await session.execute(self._insert(session, MONTHLY).values(month=month, stage=stage,
            channel=channel, fact_count=1).on_conflict_do_update(index_elements=["month", "stage", "channel"],
                set_={"fact_count": MONTHLY.c.fact_count + 1}))
        return 1

    async def _mark_checkpoint(self, session, job_id, now):
        await session.execute(self._insert(session, CHECKPOINT).values(job_id=job_id, checked_at=now)
            .on_conflict_do_update(index_elements=["job_id"], set_={"checked_at": now}))

    async def capture_job(self, user_id, job_id, *, skip_locked=False):
        """Capture committed sources; background scans may defer a busy owner."""
        async with self.sessions() as session, transaction(session):
            with session.no_autoflush:
                facts = []
                if session.bind.dialect.name == "postgresql":
                    set_phase("database_setup")
                    await session.execute(text("SET LOCAL statement_timeout = '1500ms'"))
                    await session.execute(text("SET LOCAL lock_timeout = '750ms'"))
                set_phase("owner_lock")
                owner_row = (await session.execute(select(User.id, User.status).where(
                    User.id == user_id).with_for_update(skip_locked=skip_locked))).one_or_none()
                if owner_row is None:
                    if skip_locked and await session.scalar(select(User.id).where(User.id == user_id)) is not None:
                        # A source writer owns this account. Release this session
                        # and let the cursor revisit it on the next durable pass.
                        raise AnalysisOwnerBusy
                    return 0
                mark_owner_lock_acquired()
                owner = owner_row.id
                pending = await session.scalar(select(AccountDeletionRequest.id).where(
                    AccountDeletionRequest.status == "submitted", or_(AccountDeletionRequest.user_id == owner,
                        AccountDeletionRequest.active_user_id == owner)).limit(1))
                if pending is not None:
                    return 0
                set_phase("source_locks")
                job = (await session.execute(select(SmartReminderJob.__table__).where(
                    SmartReminderJob.id == job_id, SmartReminderJob.user_id == owner).with_for_update())).mappings().one_or_none()
                if job is None:
                    return 0
                # Shadow terminal decisions have their own explicit stages;
                # they never become delivery or negative-learning evidence.
                channel = job["selected_channel"]
                shadow = job["policy_version"] == QUEUE_VERSION
                if not shadow and (channel not in {"android", "telegram", "pwa"} or not (
                        job["policy_version"].startswith("smart-pwa-v1") if channel == "pwa" else
                        job["policy_version"].startswith("smart-" + channel + "-v1:"))):
                    return 0
                attempts = (await session.execute(select(SmartReminderAttempt.__table__).where(
                    SmartReminderAttempt.job_id == job_id).order_by(SmartReminderAttempt.id).with_for_update())).mappings().all()
                if shadow:
                    if not attempts and owner_row.status != "blocked":
                        from app.services.smart_reminder_baseline import enroll_baseline
                        await enroll_baseline(session, owner, self.now(), self._insert)
                    stage = _shadow_stage(job)
                    if attempts or stage is None:
                        await self._mark_checkpoint(session, job_id, self.now())
                        return 0
                    set_phase("fact_writes")
                    self._queue_fact(facts, job, job_id, stage, job["updated_at"], "none", self.now(),
                        reason=job["reason_code"])
                    count = await self._write_fact_batch(session, facts)
                    await self._mark_checkpoint(session, job_id, self.now())
                    return count
                grants = (await session.execute(select(SmartReminderAndroidGrant.__table__).where(
                    SmartReminderAndroidGrant.job_id == job_id, SmartReminderAndroidGrant.user_id == owner))).mappings().all()
                now = self.now()  # Resample after waiting on the canonical owner.
                set_phase("fact_writes")
                self._queue_fact(facts, job, job_id, "reserved", job["created_at"],
                    job["selected_channel"] or "none", now)
                if job["state"] in {"cancelled", "expired"}:
                    reason = job["reason_code"] if job["reason_code"] in TERMINAL_GUARD_REASONS[channel] else None
                    self._queue_fact(facts, job, job_id, job["state"], job["updated_at"],
                        job["selected_channel"] or "none", now, reason=reason)
                for attempt in attempts:
                    self._queue_fact(facts, job, attempt["id"], "in_flight",
                        attempt["started_at"], attempt["channel"], now)
                    stage = {"provider_accepted": "provider_accepted", "unknown": "outcome_unknown",
                        "definite_failure": "definite_failure"}.get(attempt["state"])
                    if attempt["channel"] == "android":
                        grant = next((g for g in grants if g["attempt_id"] == attempt["id"] and
                            g["device_id"] == attempt["device_id"] and g["receipt_id"] is not None), None)
                        if grant is not None:
                            expected = {"client_declined_before_post": "confirmed_not_displayed",
                                "client_posted_unverified": "client_posted_unverified", "client_outcome_unknown": "unknown"}
                            if expected.get(grant["receipt_outcome"]) == attempt["state"]:
                                stage = "outcome_unknown" if attempt["state"] == "unknown" else attempt["state"]
                                self._queue_fact(facts, job, attempt["id"], stage,
                                    grant["received_at"], "android", now)
                                continue
                    if stage is not None:
                        self._queue_fact(facts, job, attempt["id"], stage,
                            attempt["resolved_at"], attempt["channel"], now)
                if owner_row.status != "blocked":
                    set_phase("source_history")
                    from app.services.smart_reminder_policy_context import read_learning_completion
                    _start, _end, _boundaries, contact_error = self._contact_scope(job, attempts, grants, now)
                    completed_parts = None if contact_error is not None else await read_learning_completion(
                        session, job["user_id"], job["course_key"])
                    evidence, studies = await self._learning_evidence(session, job, attempts, grants, now,
                        completed_parts=completed_parts)
                    set_phase("fact_writes")
                    # One positive day per owned job's immutable local-day scope,
                    # not one day per question/attempt/XP. Reports are secondary.
                    for stage, at in (("study_day_after_attempt", evidence.first_active_study_at),
                                      ("study_day_after_report", evidence.first_active_study_after_report_at)):
                        self._queue_fact(facts, job, "study-day:" + job_id, stage,
                            at, channel, now, reason="verified_server_activity")
                    for study in studies:
                        source = "study:" + job_id + ":" + study.reference
                        self._queue_fact(facts, job, source, "verified_study_after_attempt",
                            study.accepted_at, channel, now, reason="original_server_result")
                        if evidence.reported_open_at is not None and study.accepted_at > evidence.reported_open_at:
                            self._queue_fact(facts, job, source, "verified_study_after_report",
                                study.accepted_at, channel, now, reason="original_server_result")
                    returned, units = await self._return_evidence(session, job, attempts, grants, now,
                        completed_parts=completed_parts)
                    self._queue_fact(facts, job, "return-contact-v1:" + job_id, "contact_study_24h",
                        returned.first_study_at, channel, now, reason="verified_server_activity_24h")
                    for study in units:
                        # Owner/global canonical identity excludes job/channel:
                        # overlapping contacts cannot count the same unit twice.
                        source = "return-unit-v1:" + str(job["user_id"]) + ":" + study.activity_type + ":" + study.reference
                        self._queue_fact(facts, job, source, "study_unit_24h",
                            study.accepted_at, channel, now, reason="original_server_result_24h")
                set_phase("fact_writes")
                count = await self._write_fact_batch(session, facts, situation=situation_of(job["content_key"]))
                await self._mark_checkpoint(session, job_id, self.now())
                return count

    async def capture_reservation(self, source):
        """Privileged post-commit reserve observation; never a client event."""
        if (not isinstance(source, ReservationObservation) or type(source.user_id) is not int or source.user_id <= 0 or
                not isinstance(source.event_key, str) or len(source.event_key) != 64 or
                any(c not in "0123456789abcdef" for c in source.event_key) or
                type(source.reason_code) is not str or type(source.stage) is not str or
                not ((source.stage == "shadow_reserved" and source.reason_code == "shadow_reserved") or
                     (source.stage == "shadow_refused" and source.reason_code in RESERVATION_REFUSALS))):
            raise ValueError("Trusted reservation observation required")
        at = _aware_utc(source.observed_at)
        async with self.sessions() as session, transaction(session):
            if session.bind.dialect.name == "postgresql":
                set_phase("database_setup")
                await session.execute(text("SET LOCAL statement_timeout = '1500ms'"))
                await session.execute(text("SET LOCAL lock_timeout = '750ms'"))
            set_phase("owner_lock")
            owner = await session.scalar(select(User.id).where(User.id == source.user_id).with_for_update())
            if owner is not None:
                mark_owner_lock_acquired()
            if owner is None or await session.scalar(select(AccountDeletionRequest.id).where(
                    AccountDeletionRequest.status == "submitted", or_(AccountDeletionRequest.user_id == owner,
                        AccountDeletionRequest.active_user_id == owner)).limit(1)) is not None:
                return 0
            now = self.now()
            if not now - RAW_RETENTION < at <= now:
                return 0
            if source.stage == "shadow_reserved":
                from app.services.smart_reminder_baseline import enroll_baseline
                await enroll_baseline(session, owner, now, self._insert)
            inserted = await session.scalar(self._insert(session, RESERVATION).values(user_id=owner,
                event_key=source.event_key, stage=source.stage, reason_code=source.reason_code,
                occurred_at=at, expires_at=at+RAW_RETENTION).on_conflict_do_nothing(
                    index_elements=["user_id", "event_key"]).returning(RESERVATION.c.event_key))
            if inserted is None:
                return 0
            await session.execute(self._insert(session, MONTHLY).values(month=at.date().replace(day=1),
                stage=source.stage, channel="none", fact_count=1).on_conflict_do_update(
                    index_elements=["month", "stage", "channel"], set_={"fact_count": MONTHLY.c.fact_count+1}))
            return 1

    async def reconciliation_page(self, *, after_job_id=None, limit=128):
        """Read minimal committed-source IDs; close SQL before owner capture.

        Recent child facts qualify even when their parent's reservation expired.
        A completed page/pass is not proof of complete outcome coverage.
        """
        if (type(limit) is not int or not 1 <= limit <= MAX_BATCH or
                (after_job_id is not None and (not isinstance(after_job_id, str) or not 1 <= len(after_job_id) <= 36))):
            raise ValueError("Bounded Smart analysis source page required")
        async with self.sessions() as session, transaction(session):
            if session.bind.dialect.name == "postgresql":
                set_phase("database_setup")
                await session.execute(text("SET TRANSACTION READ ONLY"))
                await session.execute(text("SET LOCAL statement_timeout = '1500ms'"))
                await session.execute(text("SET LOCAL lock_timeout = '750ms'"))
            set_phase("source_page")
            now = self.now()
            def recent(column):
                return and_(column > now - RAW_RETENTION, column <= now)
            job, attempt, grant = SmartReminderJob, SmartReminderAttempt, SmartReminderAndroidGrant
            reviewed = or_(and_(job.selected_channel == "android", job.policy_version.startswith("smart-android-v1:")),
                and_(job.selected_channel == "telegram", job.policy_version.startswith("smart-telegram-v1:")),
                and_(job.selected_channel == "pwa", job.policy_version == "smart-pwa-v1"),
                and_(job.policy_version == QUEUE_VERSION, job.selected_channel.is_(None), job.selected_device_id.is_(None),
                    or_(and_(job.state == "shadow", recent(job.created_at)),
                        and_(job.state.in_(("completed", "cancelled", "expired")), recent(job.updated_at)))))
            fresh_source = or_(recent(job.created_at),
                and_(job.state.in_(("cancelled", "expired")), recent(job.updated_at)),
                and_(job.policy_version == QUEUE_VERSION, job.state == "completed", recent(job.updated_at)),
                select(attempt.id).where(attempt.job_id == job.id,
                    or_(recent(attempt.started_at), recent(attempt.resolved_at))).exists(),
                select(grant.id).where(grant.job_id == job.id, grant.user_id == job.user_id,
                    recent(grant.received_at)).exists())
            deletion_pending = select(AccountDeletionRequest.id).where(
                AccountDeletionRequest.status == "submitted",
                or_(AccountDeletionRequest.user_id == job.user_id,
                    AccountDeletionRequest.active_user_id == job.user_id)).exists()
            query = select(job.user_id, job.id).select_from(job).outerjoin(
                CHECKPOINT, CHECKPOINT.c.job_id == job.id).where(reviewed, fresh_source,
                ~deletion_pending,
                or_(CHECKPOINT.c.job_id.is_(None),
                    CHECKPOINT.c.checked_at <= now - RECONCILIATION_RECHECK))
            if after_job_id is not None:
                query = query.where(job.id > after_job_id)
            rows = (await session.execute(query.order_by(job.id).limit(limit + 1))).all()
            return AnalysisSourcePage(tuple((r.user_id, r.id) for r in rows[:limit]), len(rows) > limit)

    async def retention(self, *, execute=False, limit=128):
        """One explicit bounded page; default returns anonymous counts only."""
        if type(execute) is not bool or type(limit) is not int or not 1 <= limit <= MAX_BATCH:
            raise ValueError("Bounded Smart analysis retention limit required")
        async with self.sessions() as session, transaction(session):
            if session.bind.dialect.name == "postgresql":
                set_phase("database_setup")
                if not execute:
                    await session.execute(text("SET TRANSACTION READ ONLY"))
                await session.execute(text("SET LOCAL statement_timeout = '1500ms'"))
                await session.execute(text("SET LOCAL lock_timeout = '750ms'"))
            now = self.now()
            expired = EVENT.c.expires_at <= now
            expired_reservations = RESERVATION.c.expires_at <= now
            traces = CourseMiniAppEvent.__table__
            expired_traces = and_(traces.c.source == SMART_PRACTICE_SOURCE,
                traces.c.event_name.in_((SMART_PRACTICE_STARTED, SMART_PRACTICE_SCORED)),
                traces.c.created_at <= now - RAW_RETENTION)
            old_month = MONTHLY.c.month < oldest_month(now)
            old_situation_month = SITUATION_MONTHLY.c.month < oldest_month(now)
            expired_checkpoints = CHECKPOINT.c.checked_at <= now - RAW_RETENTION
            counts = {"expired_raw": await session.scalar(select(func.count()).select_from(EVENT).where(expired)),
                "expired_monthly": await session.scalar(select(func.count()).select_from(MONTHLY).where(old_month)),
                "expired_situation_monthly": await session.scalar(
                    select(func.count()).select_from(SITUATION_MONTHLY).where(old_situation_month)),
                "expired_reservations": await session.scalar(select(func.count()).select_from(RESERVATION).where(expired_reservations)),
                "expired_checkpoints": await session.scalar(select(func.count()).select_from(CHECKPOINT).where(expired_checkpoints)),
                "removed_raw": 0, "removed_reservations": 0, "removed_monthly": 0, "removed_situation_monthly": 0,
                "removed_checkpoints": 0, "mode": "purge" if execute else "count_only"}
            counts["expired_practice_traces"] = await session.scalar(select(func.count()).select_from(traces).where(expired_traces))
            counts["removed_practice_traces"] = 0
            if execute:
                # Delete only selected expired Smart-owned keys. No canonical source rows,
                # user lock or lock-order inversion with delivery/purge writers.
                keys = select(EVENT.c.user_id, EVENT.c.event_key).where(expired).order_by(
                    EVENT.c.expires_at, EVENT.c.user_id, EVENT.c.event_key).limit(limit)
                months = select(MONTHLY.c.month, MONTHLY.c.stage, MONTHLY.c.channel).where(old_month).order_by(
                    MONTHLY.c.month, MONTHLY.c.stage, MONTHLY.c.channel).limit(limit)
                reservations = select(RESERVATION.c.user_id, RESERVATION.c.event_key).where(expired_reservations).order_by(
                    RESERVATION.c.expires_at, RESERVATION.c.user_id, RESERVATION.c.event_key).limit(limit)
                checkpoints = select(CHECKPOINT.c.job_id).where(expired_checkpoints).order_by(
                    CHECKPOINT.c.checked_at, CHECKPOINT.c.job_id).limit(limit)
                counts["removed_raw"] = (await session.execute(delete(EVENT).where(
                    tuple_(EVENT.c.user_id, EVENT.c.event_key).in_(keys)))).rowcount
                counts["removed_monthly"] = (await session.execute(delete(MONTHLY).where(
                    tuple_(MONTHLY.c.month, MONTHLY.c.stage, MONTHLY.c.channel).in_(months)))).rowcount
                situation_months = select(SITUATION_MONTHLY.c.month, SITUATION_MONTHLY.c.situation,
                    SITUATION_MONTHLY.c.stage, SITUATION_MONTHLY.c.channel).where(old_situation_month).order_by(
                    SITUATION_MONTHLY.c.month, SITUATION_MONTHLY.c.situation, SITUATION_MONTHLY.c.stage,
                    SITUATION_MONTHLY.c.channel).limit(limit)
                counts["removed_situation_monthly"] = (await session.execute(delete(SITUATION_MONTHLY).where(
                    tuple_(SITUATION_MONTHLY.c.month, SITUATION_MONTHLY.c.situation, SITUATION_MONTHLY.c.stage,
                           SITUATION_MONTHLY.c.channel).in_(situation_months)))).rowcount
                counts["removed_reservations"] = (await session.execute(delete(RESERVATION).where(
                    tuple_(RESERVATION.c.user_id, RESERVATION.c.event_key).in_(reservations)))).rowcount
                counts["removed_checkpoints"] = (await session.execute(delete(CHECKPOINT).where(
                    CHECKPOINT.c.job_id.in_(checkpoints)))).rowcount
                trace_ids = select(traces.c.id).where(expired_traces).order_by(traces.c.created_at, traces.c.id).limit(limit)
                counts["removed_practice_traces"] = (await session.execute(delete(traces).where(traces.c.id.in_(trace_ids)))).rowcount
            from app.services.smart_reminder_baseline import baseline_retention
            counts.update(await baseline_retention(session, now, execute=execute, limit=limit))
            return counts


class SmartReminderAnalysisObserver:
    """Bounded optional observation; no caller transaction or provider IO."""

    def __init__(self, settings, sessions, *, clock=None, timeout=2, interval=60, batch=128):
        if (any(type(v) not in (int, float) or not math.isfinite(v) or v <= 0
                for v in (timeout, interval)) or type(batch) is not int or not 1 <= batch <= MAX_BATCH):
            raise ValueError("Positive bounded analysis worker settings required")
        self.settings = settings
        self.service = SmartReminderAnalysisService(sessions, clock=clock)
        from app.services.smart_reminder_baseline import SmartReminderBaselineService
        self.baseline = SmartReminderBaselineService(sessions, clock=clock)
        self.timeout, self.interval, self.batch = timeout, interval, batch
        self._reconcile_after = None  # Restart safely rescans the durable sources.
        self._baseline_after = None

    @property
    def enabled(self):
        return getattr(self.settings, "SMART_REMINDER_ANALYSIS_ENABLED", False) is True

    async def capture_job(self, user_id, job_id):
        if not self.enabled:
            return None
        with diagnostic_scope("capture") as diagnostic:
            try:
                result = await asyncio.wait_for(self.service.capture_job(user_id, job_id), timeout=self.timeout)
                if fields := slow_timing_fields(diagnostic):
                    logger.info("Smart analysis transaction timing; %s", fields)
                return result
            except Exception as error:
                # Missing capture is not a measured zero. Diagnostics are
                # fixed phase/timing fields, never exception or source content.
                reason = reason_for(diagnostic, "timeout" if isinstance(error, asyncio.TimeoutError) else "failure")
                logger.warning("Smart analysis capture unavailable; %s", timing_fields(diagnostic, reason))
                return None

    async def capture_reservation(self, source):
        if not self.enabled:
            return None
        with diagnostic_scope("reservation_capture") as diagnostic:
            try:
                result = await asyncio.wait_for(self.service.capture_reservation(source), timeout=self.timeout)
                if fields := slow_timing_fields(diagnostic):
                    logger.info("Smart analysis transaction timing; %s", fields)
                return result
            except Exception as error:
                logger.warning("Smart reservation analysis unavailable; %s",
                    timing_fields(diagnostic, reason_for(diagnostic,
                        "timeout" if isinstance(error, asyncio.TimeoutError) else "failure")))
                return None

    async def tick(self):
        if not self.enabled:
            return None
        with diagnostic_scope("retention") as diagnostic:
            try:
                result = await asyncio.wait_for(self.service.retention(execute=True, limit=self.batch), timeout=self.timeout)
                if fields := slow_timing_fields(diagnostic):
                    logger.info("Smart analysis transaction timing; %s", fields)
                return result
            except Exception as error:
                logger.warning("Smart analysis retention unavailable; %s",
                    timing_fields(diagnostic, reason_for(diagnostic,
                        "timeout" if isinstance(error, asyncio.TimeoutError) else "failure")))
                return None

    async def run_retention(self):
        while self.enabled:
            try:
                await self.tick()
            except Exception:
                logger.warning("Smart analysis retention unavailable")
            await asyncio.sleep(self.interval)

    async def reconcile_tick(self):
        if not self.enabled:
            return None
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self.timeout
        with diagnostic_scope("reconciliation_page") as diagnostic:
            try:
                page = await asyncio.wait_for(self.service.reconciliation_page(
                    after_job_id=self._reconcile_after, limit=self.batch), timeout=self.timeout)
                if fields := slow_timing_fields(diagnostic):
                    logger.info("Smart analysis transaction timing; %s", fields)
            except Exception as error:
                reason = reason_for(diagnostic, "timeout" if isinstance(error, asyncio.TimeoutError) else "failure")
                logger.warning("Smart analysis reconciliation page unavailable; %s",
                    timing_fields(diagnostic, reason))
                raise
        examined = inserted = unavailable = deferred = 0
        for user_id, job_id in page.sources:
            remaining = deadline - loop.time()
            if not self.enabled or remaining <= 0:
                break
            with diagnostic_scope("reconciliation_capture") as diagnostic:
                try:
                    # The tick deadline bounds admission, not an already-started
                    # transaction; the per-operation timeout bounds each capture.
                    inserted += await asyncio.wait_for(self.service.capture_job(
                        user_id, job_id, skip_locked=True), timeout=self.timeout)
                    if fields := slow_timing_fields(diagnostic):
                        logger.info("Smart analysis transaction timing; %s", fields)
                except AnalysisOwnerBusy:
                    deferred += 1
                except Exception as error:
                    reason = reason_for(diagnostic,
                        "timeout" if isinstance(error, asyncio.TimeoutError) else "failure")
                    logger.warning("Smart analysis reconciliation capture unavailable; %s",
                        timing_fields(diagnostic, reason))
                    unavailable += 1
            # A locked/failed owner must not starve later jobs. A later pass
            # retries it; capture's source-stage key makes all replay safe.
            self._reconcile_after = job_id
            examined += 1
        finished = examined == len(page.sources) and not page.has_more
        if finished:
            self._reconcile_after = None
        logger.info("Smart analysis reconciliation: examined=%d inserted_facts=%d deferred=%d unavailable=%d",
                    examined, inserted, deferred, unavailable)
        return {"examined": examined, "inserted_facts": inserted,
                "unavailable": unavailable, "deferred": deferred, "pass_finished": finished}

    async def run_reconciliation(self):
        while self.enabled:
            try:
                await self.reconcile_tick()
            except Exception:
                logger.warning("Smart analysis reconciliation unavailable")
            try:
                await self.baseline_tick()
            except Exception:
                logger.warning("Smart baseline aggregation unavailable")
            await asyncio.sleep(self.interval)

    async def baseline_tick(self):
        if not self.enabled:
            return None
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self.timeout
        with diagnostic_scope("baseline_page") as diagnostic:
            try:
                page = await asyncio.wait_for(self.baseline.aggregation_work_page(
                    after_user_id=self._baseline_after, limit=self.batch), timeout=self.timeout)
                if fields := slow_timing_fields(diagnostic):
                    logger.info("Smart analysis transaction timing; %s", fields)
            except Exception as error:
                reason = reason_for(diagnostic, "timeout" if isinstance(error, asyncio.TimeoutError) else "failure")
                logger.warning("Smart baseline page unavailable; %s",
                    timing_fields(diagnostic, reason))
                raise
        examined = updated = unavailable = deferred = 0
        processed = 0
        for user_id, due in page.items:
            if not self.enabled:
                break
            if due:
                if deadline - loop.time() <= 0:
                    break
                with diagnostic_scope("baseline_observation") as diagnostic:
                    try:
                        updated += await asyncio.wait_for(self.baseline.observe_member(
                            user_id, skip_locked=True), timeout=self.timeout)
                        if fields := slow_timing_fields(diagnostic):
                            logger.info("Smart analysis transaction timing; %s", fields)
                    except AnalysisOwnerBusy:
                        deferred += 1
                    except Exception as error:
                        reason = reason_for(diagnostic,
                            "timeout" if isinstance(error, asyncio.TimeoutError) else "failure")
                        logger.warning("Smart baseline observation unavailable; %s",
                            timing_fields(diagnostic, reason))
                        unavailable += 1
                examined += 1
            self._baseline_after = user_id
            processed += 1
        finished = processed == len(page.items) and not page.has_more
        if finished:
            self._baseline_after = None
        logger.info("Smart baseline aggregation: examined=%d updated_observations=%d deferred=%d unavailable=%d",
                    examined, updated, deferred, unavailable)
        return {"examined": examined, "updated_observations": updated,
                "unavailable": unavailable, "deferred": deferred, "pass_finished": finished}
