"""Reviewed-cohort runtime with the automatic four-stage rollout.

Supplied readers/transport are privileged dependencies, never client evidence.
Each tick refreshes the rollout heartbeat, advances automatic admission for the
open cohorts (see smart_reminder_rollout) and serves reviewed accounts only.
"""
import asyncio
from datetime import datetime, timedelta, timezone
from functools import partial
import logging
from zoneinfo import ZoneInfo

from aiogram.exceptions import TelegramForbiddenError
from sqlalchemy import and_, or_, select

from app.db.models.android_push import AndroidPushToken
from app.db.models.smart_reminder import SmartReminderRouting
from app.db.models.user import User
from app.services.smart_reminder_android import SmartReminderAndroidService, read_android_admission
from app.services.smart_reminder_cadence import OBSERVED_RULES
from app.services.smart_reminder_planner import PlanningResult, SmartReminderPlanner
from app.services.smart_reminder_platform import platform_choice_open
from app.services.smart_reminder_policy import _aware_utc, day_window
from app.services.smart_reminder_policy_context import read_observed_learning
from app.services.smart_reminder_preferences import SmartReminderError, SmartReminderPreferencesService, _utc
from app.services.smart_reminder_rollout import (
    COHORT_COUNT, SmartReminderAdmissionService, SmartReminderRolloutService, rollout_cohort,
)
from app.services.smart_reminder_shadow_queue import JOB
from app.services.smart_reminder_destination import PWA_POLICY_VERSION
from app.services.smart_reminder_pwa import SmartReminderPwaService
from app.services.smart_reminder_reserve import REFUSED, SILENT, SmartReminderReserveService
from app.services.smart_reminder_shadow_worker import SmartReminderShadowWorker
from app.services.smart_reminder_telegram_content import send_telegram_content


logger = logging.getLogger(__name__)
ADMISSION_BATCH = 8
# ALR-14 (b): one data-only FCM hint per due Android job wakes the phone's
# existing claim worker at the planned time instead of its next hourly run.
# A hint carries no authority (the claim decides); a repeat after a process
# restart finds the job claimed or answers nothing.
ANDROID_WAKE_BATCH = 32
ANDROID_WAKE_TTL = timedelta(minutes=30)
ANDROID_WAKE_MEMORY = 4096
# Production 2026-12-14: with ~1,100 reviewed accounts and 16 per one-minute
# tick, a due Telegram/PWA job waited for its account's round-robin turn:
# median 40 minutes and p90 69 minutes after the personal time. Due work is
# now served first each tick, within a share of the tick timeout so that a
# backlog never times the tick out (three timeouts pause the rollout).
DUE_BATCH = 64
WORK_BUDGET = 0.6
# D43: a job Telegram could not take yet (its review is being renewed) waits
# this long, so it never holds back the others; the phone may still ask.
RESERVE_RETRY = timedelta(minutes=5)


async def send_android_wake(settings, sessions, targets, *, ttl_seconds):
    """FCM delivery of the hints; returns one acceptance flag per target."""
    from app.services.android_push_service import AndroidPushService
    async with sessions() as session:
        push = AndroidPushService(session, settings)
        if not push.configured:
            return [False] * len(targets)
        return [result.accepted for result in await push.send_batch(targets, ttl_seconds=ttl_seconds)]


class SmartReminderRuntime:
    def __init__(self, settings, sessions, *, enabled=False, calibration=None,
                 history_window=None, coverage_reader=None, android_admission_reader=None,
                 telegram_send=None, clock=None, interval=60, timeout=30, batch=16, admission=False,
                 android_wake=None):
        if (interval <= 0 or timeout <= 0 or type(batch) is not int or not 1 <= batch <= 128 or
                history_window is not None and (not isinstance(history_window, timedelta) or history_window <= timedelta(0))):
            raise ValueError('Positive bounded runtime settings required')
        self.settings, self.sessions, self.enabled = settings, sessions, enabled
        self.calibration, self.history_window = calibration, history_window
        self.coverage_reader, self.android_admission_reader = coverage_reader, android_admission_reader
        self.telegram_send = telegram_send
        self.android_wake = android_wake
        self._woken = {}
        self._unmoved = {}
        # Explicit: only the production rules runtime moves accounts itself.
        self.admission = admission is True
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.interval, self.timeout, self.batch = interval, timeout, batch
        self._cursor, self._ticking = 0, asyncio.Lock()
        self._admission_cursors = {}
        self._host = None
        self._actors = SmartReminderShadowWorker(settings, sessions, clock=self.clock)
        # Follow the runtime clock even when a host replaces it after construction.
        self.rollout = SmartReminderRolloutService(sessions, clock=lambda: self.clock(), interval=interval, timeout=timeout)

    def bind(self, app):
        if self._host is not None and self._host is not app:
            raise ValueError('Runtime already belongs to another host')
        self._host = app

    @property
    def telegram_ready(self):
        return callable(self.telegram_send) and getattr(self.settings, 'SMART_REMINDER_TELEGRAM_ENABLED', False) is True

    @property
    def android_wake_ready(self):
        return (callable(self.android_wake) and callable(self.android_admission_reader) and
                getattr(self.settings, 'SMART_REMINDER_ANDROID_WAKE_ENABLED', False) is True)

    @property
    def pwa_ready(self):
        from app.services.learner_pwa_push import sender_config
        return sender_config(self.settings) is not None

    @property
    def ready(self):
        return (self.enabled is True and self.calibration is not None and self.history_window is not None and
                callable(self.coverage_reader) and (callable(self.android_admission_reader) or self.telegram_ready) and
                (self._host is None or getattr(self._host.state, 'smart_reminder_runtime', None) is self))

    async def _coverage(self, *args):
        if not self.ready: return None
        result = await self.coverage_reader(*args)
        return result if self.ready else None

    async def _admission(self, *args):
        if not self.ready or not callable(self.android_admission_reader): return None
        result = await self.android_admission_reader(*args)
        return result if self.ready else None

    def android(self, session):
        # Original receipts remain available even when new issuance is disabled.
        return SmartReminderAndroidService(session, enabled=self.ready,
            calibration=self.calibration, clock=self.clock, coverage_reader=self._coverage,
            admission_reader=self._admission if callable(self.android_admission_reader) else None,
            rollout_reader=self.rollout.allowed)

    def _planner(self):
        return SmartReminderPlanner(self.settings, self.sessions, enabled=self.ready,
            calibration=self.calibration, coverage_reader=self._coverage, clock=self.clock,
            android_admission_reader=self._admission if callable(self.android_admission_reader) else None,
            rollout_reader=self.rollout.allowed)

    async def _page(self, stage):
        now = _aware_utc(self.clock())
        routing = SmartReminderRouting
        query = select(routing.user_id).where(routing.verified_at <= now, routing.verified_until > now,
            or_(and_(routing.state == 'held', callable(self.android_admission_reader)),
                and_(routing.state == 'telegram', or_(self.telegram_ready, self.pwa_ready)),
                and_(routing.state == 'pwa', self.pwa_ready))).order_by(
                    routing.user_id).limit(self.batch * COHORT_COUNT)
        async with self.sessions() as session:
            rows = (await session.scalars(query.where(routing.user_id > self._cursor))).all()
            if not rows and self._cursor:
                rows = (await session.scalars(query)).all()
        if not rows:
            self._cursor = 0
            return []
        selected = [user_id for user_id in rows if rollout_cohort(user_id) < stage][:self.batch]
        self._cursor = selected[-1] if len(selected) == self.batch else rows[-1]
        return selected

    async def _mark_blocked(self, user_id):
        from app.services.bot_block_status_service import BotBlockStatusService
        async with self.sessions.begin() as session:
            user = await session.get(User, user_id, with_for_update=True)
            if user is not None:
                await BotBlockStatusService(session).mark_user_blocked(user, reason='smart_study_forbidden')

    async def _account(self, user_id):
        if not self.ready: return PlanningResult('runtime_disabled')
        actor = await self._actors.actor_for(user_id)
        planner = self._planner()
        now = _aware_utc(self.clock())
        since = now - self.history_window
        async with self.sessions.begin() as session:
            if not await self.rollout.allowed(session, user_id, now=now):
                return PlanningResult('rollout_cohort_closed')
            pref = await SmartReminderPreferencesService(session).read(actor)
            level = await session.scalar(select(User.level).where(User.id == user_id))
            reviewed_until = await session.scalar(select(SmartReminderRouting.verified_until).where(
                SmartReminderRouting.user_id == user_id))
            versions = (self.android(session).policy_version, planner.telegram.policy_version, PWA_POLICY_VERSION)
            # Existing due work must not depend on another successful reserve:
            # reserve intentionally refuses a newly requested time in the past.
            pending = (await session.execute(select(JOB).where(JOB.c.user_id == user_id,
                JOB.c.category == 'study', JOB.c.state.in_(('pending', 'claimed')),
                JOB.c.policy_version.in_(versions), JOB.c.expires_at > self.clock(),
                JOB.c.selected_channel.in_(('android', 'telegram', 'pwa')))
                .order_by(JOB.c.scheduled_at, JOB.c.id).limit(1))).mappings().first()
        if not self.ready: return PlanningResult('runtime_disabled')
        if pending is not None:
            result = PlanningResult('already_planned', pending['id'], pending['selected_channel'], pending['selected_device_id'])
        else:
            now = _aware_utc(self.clock())
            zone = pref['timezone_name']
            if not zone or reviewed_until is None: return PlanningResult('planner_review_unavailable')
            _, end = day_window(zone, now.astimezone(ZoneInfo(zone)).date().isoformat())
            expiry = min(end, _utc(reviewed_until))
            if expiry <= now: return PlanningResult('planner_review_unavailable')
            result = await planner.prepare(actor, history_since=since, expected_level=level, expires_at=expiry)
        if result.reason not in {'planned', 'already_planned'} or not self.ready:
            return result
        if result.channel == 'pwa':
            return await SmartReminderPwaService(self.settings, self.sessions,
                clock=self.clock).dispatch(planner, actor, result.job_id, result.device_id,
                    history_since=since)
        if result.channel != 'telegram' or not self.telegram_ready:
            return result
        async with self.sessions() as session:
            telegram_actor = await planner._telegram_actor(session, user_id)
        lease = await planner.telegram.claim(telegram_actor, result.job_id, history_since=since,
            lease_for=timedelta(seconds=self.timeout))
        if lease.reason != 'telegram_claimed': return lease

        async def send(envelope):
            if not self.ready or not self.telegram_ready:
                raise RuntimeError('Smart runtime stopped before transport')
            try:
                return await self.telegram_send(envelope)
            except TelegramForbiddenError:
                # A definite learner refusal: later passes skip the account.
                # The attempt itself stays unknown and is never retried.
                try:
                    await self._mark_blocked(envelope.user_id)
                except Exception:
                    logger.warning('Smart runtime block status unavailable')
                raise

        return await planner.telegram.dispatch(telegram_actor, lease, send, history_since=since)

    async def _due(self, stage):
        """Accounts whose planned Telegram/PWA job is due now, oldest first."""
        now = _aware_utc(self.clock())
        async with self.sessions() as session:
            rows = (await session.scalars(select(JOB.c.user_id).where(
                JOB.c.state == 'pending', JOB.c.scheduled_at <= now, JOB.c.expires_at > now,
                JOB.c.category == 'study', JOB.c.selected_channel.in_(('telegram', 'pwa')))
                .order_by(JOB.c.scheduled_at, JOB.c.id).limit(DUE_BATCH))).all()
        return list(dict.fromkeys(uid for uid in rows if rollout_cohort(uid) < stage))

    def _monotonic(self):
        return asyncio.get_running_loop().time()

    async def _serve(self, user_ids, results, deadline):
        """Serve accounts in order until the budget is spent; returns how many started."""
        started = 0
        for user_id in user_ids:
            if not self.ready or self._monotonic() >= deadline: break
            started += 1
            try:
                results.append(await self._account(user_id))
            except SmartReminderError:
                # An ordinary per-account guard (no actor, deletion pending...).
                continue
            except Exception:
                # No account, destination, token, SQL error or reader content.
                logger.warning('Smart runtime account unavailable')
                await self.rollout.account_failed()
        return started

    def _admissions(self):
        return SmartReminderAdmissionService(self.sessions, clock=self.clock,
            telegram_ready=self.telegram_ready,
            android_ready=callable(self.android_admission_reader), pwa_ready=self.pwa_ready,
            batch=ADMISSION_BATCH, cursors=self._admission_cursors)

    async def _attest(self, user_id):
        """D43: renew a due account's review out of turn. The review names the
        installed app build, so an update on the day would refuse both the
        phone and Telegram until the rotation came round, hours later."""
        if not self.admission or not platform_choice_open(user_id):
            return False
        try:
            return await self._admissions().admit(user_id) == 'reviewed'
        except ValueError:  # Also SmartReminderError: the account changed meanwhile.
            return False

    async def _reserve(self, deadline):
        """D43: pass jobs a phone surely did not show to Telegram; the due pass sends them."""
        now = _aware_utc(self.clock())
        self._unmoved = {job_id: at for job_id, at in self._unmoved.items() if at > now - RESERVE_RETRY}
        reserve = SmartReminderReserveService(self.sessions, self._planner().telegram,
            android_version=self.android(None).policy_version, clock=self.clock)
        moved = 0
        for user_id, job_id in await reserve.waiting(skip=self._unmoved):
            if not self.ready or self._monotonic() >= deadline: break
            since = now - self.history_window
            try:
                try:
                    reason = await reserve.hand_over(user_id, job_id, history_since=since)
                except SmartReminderError:
                    if not await self._attest(user_id): raise
                    reason = await reserve.hand_over(user_id, job_id, history_since=since)
            except SmartReminderError:
                reason = None  # Telegram cannot serve this account now; the phone keeps its turn.
            except Exception:
                logger.warning('Smart runtime reserve unavailable')
                reason = None
            if reason in {SILENT, REFUSED}: moved += 1
            else: self._unmoved[job_id] = now
        return moved

    async def _wake_android(self, deadline):
        """Hint each due, unclaimed Android job's selected phone once."""
        now = _aware_utc(self.clock())
        for job_id, sent in list(self._woken.items()):
            if sent <= now - timedelta(days=1):
                del self._woken[job_id]
        async with self.sessions() as session:
            version = self.android(session).policy_version
            rows = (await session.execute(select(JOB.c.id, JOB.c.user_id, JOB.c.local_day, JOB.c.selected_device_id,
                JOB.c.expires_at, AndroidPushToken.token).join(AndroidPushToken,
                AndroidPushToken.device_id == JOB.c.selected_device_id).where(
                JOB.c.state == 'pending', JOB.c.scheduled_at <= now, JOB.c.expires_at > now,
                JOB.c.category == 'study', JOB.c.selected_channel == 'android',
                JOB.c.policy_version == version).order_by(JOB.c.scheduled_at, JOB.c.id)
                .limit(ANDROID_WAKE_BATCH + len(self._woken)))).mappings().all()
        rows = [row for row in rows if row['id'] not in self._woken][:ANDROID_WAKE_BATCH]
        if not rows or not self.ready:
            return 0
        for user_id in {row['user_id'] for row in rows}:
            if self._monotonic() >= deadline: break
            await self._attest(user_id)
        from app.services.android_push_service import AndroidPushTarget
        targets = [AndroidPushTarget(token=row['token'], device_id=row['selected_device_id'], data={
            'kind': 'smart_study_reminder', 'version': '1', 'job_id': row['id'],
            'local_day': row['local_day'].isoformat()}) for row in rows]
        ttl = max(60, min(int(ANDROID_WAKE_TTL.total_seconds()),
                          int(min(_utc(row['expires_at']) for row in rows).timestamp() - now.timestamp())))
        accepted = await self.android_wake(targets, ttl_seconds=ttl)
        for row, ok in zip(rows, accepted):
            if ok is True and len(self._woken) < ANDROID_WAKE_MEMORY:
                self._woken[row['id']] = now
        return sum(1 for ok in accepted if ok is True)

    async def _tick(self):
        deadline = self._monotonic() + self.timeout * WORK_BUDGET
        stage = await self.rollout.heartbeat()
        if stage < 1:
            return ()
        if self.admission:
            try:
                await self._admissions().step(stage)
            except Exception:
                logger.warning('Smart runtime admission unavailable')
                await self.rollout.account_failed()
        results = []
        if self.telegram_ready:
            try:
                await self._reserve(deadline)
            except Exception:
                logger.warning('Smart runtime reserve unavailable')
        if self.android_wake_ready:
            try:
                await self._wake_android(deadline)
            except Exception:
                logger.warning('Smart runtime Android wake unavailable')
        due = await self._due(stage)
        if await self._serve(due, results, deadline) == len(due) and self.ready and self._monotonic() < deadline:
            # The round-robin page plans each reviewed account's next job.
            before, served = self._cursor, set(due)
            page = [user_id for user_id in await self._page(stage) if user_id not in served]
            started = await self._serve(page, results, deadline)
            if started < len(page):
                # Unserved page accounts keep their turn on the next tick.
                self._cursor = page[started - 1] if started else before
        return tuple(results)

    async def tick(self):
        if not self.ready or self._ticking.locked(): return ()
        async with self._ticking:
            try:
                result = await asyncio.wait_for(self._tick(), timeout=self.timeout)
            except asyncio.TimeoutError:
                await self.rollout.tick_finished(timed_out=True)
                raise
            await self.rollout.tick_finished(timed_out=False)
            return result

    async def run(self):
        while self.ready:
            try:
                await self.tick()
            except asyncio.TimeoutError:
                logger.warning('Smart runtime tick timed out')
            except Exception:
                logger.warning('Smart runtime tick unavailable')
            await asyncio.sleep(self.interval)


def registered_runtime(app, settings, sessions):
    runtime = getattr(getattr(app, 'state', None), 'smart_reminder_runtime', None)
    if (isinstance(runtime, SmartReminderRuntime) and runtime.settings is settings and
            runtime.sessions is sessions and (runtime._host is None or runtime._host is app)):
        return runtime


def build_rules_runtime(settings, sessions, bot):
    """D25 profile and actual readers with automatic staged admission.

    A single shared startup switch selects the runtime. Admission writes no
    consent; it holds, drains and reviews accounts of the open rollout cohorts
    whose preference (ON by default, D34) and Android inventory allow it. The
    separate Telegram and Web Push transport switches remain required.
    """
    if getattr(settings, 'SMART_REMINDER_ENABLED', False) is not True:
        return None
    window = timedelta(days=30)
    return SmartReminderRuntime(settings, sessions, enabled=True, calibration=OBSERVED_RULES,
        history_window=window, coverage_reader=read_observed_learning,
        android_admission_reader=partial(read_android_admission, history_window=window),
        telegram_send=partial(send_telegram_content, bot), admission=True,
        android_wake=partial(send_android_wake, settings, sessions))


def android_delivery(app, session, settings, sessions):
    runtime = registered_runtime(app, settings, sessions)
    return runtime.android(session) if runtime is not None else SmartReminderAndroidService(session)
