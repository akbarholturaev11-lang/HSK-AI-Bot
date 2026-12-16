"""D39 (ALR-12 phase 2) shadow: when a second same-day contact would be due.

Owner numbers (2026-12-14): only learners whose day's reminder used the
`slipping` copy; three hours after the first delivered contact if they have
not studied since; never at or after 22:00 local; at most two contacts a
day; stop after three ignored days in a row. This module only observes:
no job, attempt, grant or provider call. Each job gets at most one immutable
analysis fact, `followup_shadow_candidate` or `followup_shadow_suppressed`
with the reason, so the volume and the result of the real follow-up can be
judged before any message is sent.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
import logging
from zoneinfo import ZoneInfo

from sqlalchemy import and_, func, select, text

from app.db.models.account_deletion import AccountDeletionRequest
from app.db.models.smart_reminder import SmartReminderAttempt, SmartReminderJob
from app.db.models.smart_reminder_analysis import FOLLOWUP_STAGES, SmartReminderAnalysisEvent
from app.db.models.user import User
from app.services.smart_reminder_messages import situation_of
from app.services.smart_reminder_policy import _aware_utc
from app.services.smart_reminder_preferences import _utc

logger = logging.getLogger(__name__)
FOLLOWUP_GAP = timedelta(hours=3)
LATEST_LOCAL = time(22, 0)
IGNORED_DAYS_STOP = 3
DELIVERED = ("provider_accepted", "client_posted_unverified")
BATCH = 64
INTERVAL = 120
JOB, ATTEMPT, EVENT = SmartReminderJob.__table__, SmartReminderAttempt.__table__, SmartReminderAnalysisEvent.__table__


@dataclass(frozen=True)
class FollowupFacts:
    contact_at: datetime
    zone: str
    day_end: datetime
    studied_since_contact: bool
    ignored_days: int
    master_off: bool = False
    paused_until: datetime | None = None
    quiet_start: time | None = None
    quiet_end: time | None = None


def _in_quiet(clock: time, start: time | None, end: time | None) -> bool:
    if start is None or end is None or start == end:
        return False
    return start <= clock < end if start < end else (clock >= start or clock < end)


def decide(facts: FollowupFacts) -> str:
    """`candidate` or the first suppression reason, judged at the due time."""
    due = _aware_utc(facts.contact_at) + FOLLOWUP_GAP
    local = due.astimezone(ZoneInfo(facts.zone))
    if facts.studied_since_contact:
        return "studied_since_contact"
    if facts.ignored_days >= IGNORED_DAYS_STOP:
        return "ignored_three_days"
    if facts.master_off:
        return "contact_off"
    if facts.paused_until is not None and _aware_utc(facts.paused_until) > due:
        return "paused"
    if due >= _aware_utc(facts.day_end) or local.time() >= LATEST_LOCAL:
        return "too_late_local"
    if _in_quiet(local.time().replace(tzinfo=None), facts.quiet_start, facts.quiet_end):
        return "quiet_hours"
    return "candidate"


def _clock(value):
    if value is None or isinstance(value, time):
        return value
    return time.fromisoformat(str(value))


class SmartReminderFollowupShadow:
    def __init__(self, settings, sessions, *, clock=None, interval=INTERVAL, batch=BATCH):
        self.settings, self.sessions = settings, sessions
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.interval, self.batch = interval, batch

    @property
    def enabled(self):
        return (getattr(self.settings, "SMART_REMINDER_ANALYSIS_ENABLED", False) is True and
                getattr(self.settings, "SMART_REMINDER_FOLLOWUP_SHADOW_ENABLED", False) is True)

    def _now(self):
        return _aware_utc(self.clock())

    async def _due_jobs(self, now):
        """Slipping jobs with a delivered first contact at least three hours ago
        and no follow-up fact yet; bounded to the last day of contacts."""
        first = (select(ATTEMPT.c.job_id, func.min(ATTEMPT.c.started_at).label("contact_at"))
                 .where(ATTEMPT.c.state.in_(DELIVERED), ATTEMPT.c.started_at.is_not(None))
                 .group_by(ATTEMPT.c.job_id).subquery())
        decided = select(EVENT.c.event_key).where(EVENT.c.job_id == JOB.c.id,
                                                  EVENT.c.stage.in_(FOLLOWUP_STAGES)).exists()
        async with self.sessions() as session:
            rows = (await session.execute(select(JOB.c.id, JOB.c.user_id, first.c.contact_at)
                .join(first, first.c.job_id == JOB.c.id).where(
                    JOB.c.category == "study", JOB.c.content_key.like("slipping.%"),
                    first.c.contact_at <= now - FOLLOWUP_GAP,
                    first.c.contact_at > now - FOLLOWUP_GAP - timedelta(days=1), ~decided)
                .order_by(first.c.contact_at, JOB.c.id).limit(self.batch))).all()
        return [(job_id, user_id, _utc(at)) for job_id, user_id, at in rows]

    async def _ignored_days(self, session, user_id, local_day: date):
        """Consecutive earlier local days with a delivered contact and no study within 24 h."""
        count = 0
        for back in range(1, IGNORED_DAYS_STOP + 1):
            day = local_day - timedelta(days=back)
            job_id = await session.scalar(select(JOB.c.id).where(JOB.c.user_id == user_id,
                JOB.c.category == "study", JOB.c.local_day == day, select(ATTEMPT.c.id).where(
                    ATTEMPT.c.job_id == JOB.c.id, ATTEMPT.c.state.in_(DELIVERED)).exists()).limit(1))
            if job_id is None:
                break
            studied = await session.scalar(select(EVENT.c.event_key).where(
                EVENT.c.job_id == job_id, EVENT.c.stage == "contact_study_24h").limit(1))
            if studied is not None:
                break
            count += 1
        return count

    async def observe(self, user_id, job_id, contact_at):
        """Record one decision for a job; returns the stage written or None."""
        from app.services.smart_reminder_analysis import SmartReminderAnalysisService
        from app.services.smart_reminder_policy_context import read_observed_learning
        from app.services.smart_reminder_preferences import SmartReminderPreferencesService
        from app.services.smart_reminder_shadow_worker import SmartReminderShadowWorker
        analysis = SmartReminderAnalysisService(self.sessions, clock=self.clock)
        actor = await SmartReminderShadowWorker(self.settings, self.sessions, clock=self.clock).actor_for(user_id)
        async with self.sessions() as session, session.begin():
            if session.bind.dialect.name == "postgresql":
                await session.execute(text("SET LOCAL statement_timeout = '1500ms'"))
                await session.execute(text("SET LOCAL lock_timeout = '750ms'"))
            owner = await session.scalar(select(User.id).where(User.id == user_id).with_for_update(skip_locked=True))
            if owner is None:
                return None
            if await session.scalar(select(AccountDeletionRequest.id).where(
                    AccountDeletionRequest.status == "submitted", AccountDeletionRequest.user_id == owner).limit(1)):
                return None
            job = (await session.execute(select(JOB).where(JOB.c.id == job_id, JOB.c.user_id == owner))
                   ).mappings().one_or_none()
            if job is None or situation_of(job["content_key"]) != "slipping" or await session.scalar(
                    select(EVENT.c.event_key).where(EVENT.c.job_id == job_id,
                                                    EVENT.c.stage.in_(FOLLOWUP_STAGES)).limit(1)):
                return None
            due = contact_at + FOLLOWUP_GAP
            learning = await read_observed_learning(session, actor, contact_at, due)
            pref = await SmartReminderPreferencesService(session).read(actor)
            reason = decide(FollowupFacts(
                contact_at=contact_at, zone=job["timezone_name"], day_end=_utc(job["day_end_utc"]),
                studied_since_contact=learning.latest_activity_at is not None and
                    _aware_utc(learning.latest_activity_at) >= contact_at,
                ignored_days=await self._ignored_days(session, owner, job["local_day"]),
                master_off=pref["master_enabled"] is False,
                paused_until=datetime.fromisoformat(pref["pause_until"]) if pref["pause_until"] else None,
                quiet_start=_clock(pref["quiet_start"]), quiet_end=_clock(pref["quiet_end"])))
            stage = "followup_shadow_candidate" if reason == "candidate" else "followup_shadow_suppressed"
            channel = job["selected_channel"] or "none"
            facts = []
            analysis._queue_fact(facts, job, "followup-v1:" + job_id, stage, due, channel, self._now(),
                                 reason="followup_" + reason)
            if not facts or not await analysis._write_fact_batch(session, facts):
                return None
            return stage

    async def tick(self):
        if not self.enabled:
            return ()
        written = []
        for job_id, user_id, contact_at in await self._due_jobs(self._now()):
            try:
                stage = await self.observe(user_id, job_id, contact_at)
            except Exception:
                logger.warning("Smart follow-up shadow unavailable")
                continue
            if stage:
                written.append(stage)
        return tuple(written)

    async def run(self):
        while self.enabled:
            try:
                await asyncio.wait_for(self.tick(), timeout=60)
            except Exception:
                logger.warning("Smart follow-up shadow tick unavailable")
            await asyncio.sleep(self.interval)
