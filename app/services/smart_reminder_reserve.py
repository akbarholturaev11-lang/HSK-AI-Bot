"""D43 reserve: a reminder the phone surely did not show goes to Telegram.

D07 allows a second place only when the first one certainly did not show the
reminder. The server knows that in two cases, because a phone shows a reminder
only with a grant from the server:

* the phone never asked for the grant in time, or was refused one;
* the phone took the grant and reported that it could not show the reminder.

A grant without an answer is never one of them: the reminder may be on the
screen. The job keeps its row, its day and its place in the queue. One
transaction under the account and job locks moves it, so a late phone finds
no job and two server processes move it once. Telegram's own claim and send
follow unchanged and check the day again.
"""
from datetime import datetime, timedelta, timezone
import hashlib
from uuid import uuid4

from sqlalchemy import insert, select, update

from app.db.models.smart_reminder import SmartReminderAndroidGrant, SmartReminderRouting
from app.db.models.user import User
from app.services.smart_reminder_platform import SILENCE_BEFORE_MIDNIGHT, silence_ends
from app.services.smart_reminder_policy import _aware_utc
from app.services.smart_reminder_preferences import SmartReminderActor, _utc
from app.services.smart_reminder_shadow_queue import ATTEMPT, JOB

GRANT = SmartReminderAndroidGrant.__table__
RESERVE_BATCH = 64
PHONE_DECLINED = "client_declined_before_post"
SILENT, REFUSED = "android_silent_reserve", "android_refused_reserve"


class SmartReminderReserveService:
    """`telegram` and `android_version` come from the same runtime as the planner's."""

    def __init__(self, sessions, telegram, *, android_version, clock=None):
        self.sessions, self.telegram, self.android_version = sessions, telegram, android_version
        self.clock = clock or (lambda: datetime.now(timezone.utc))

    def _now(self):
        return _aware_utc(self.clock())

    async def waiting(self, *, skip=(), limit=RESERVE_BATCH):
        """(user, job) pairs a phone will not show, oldest first; `skip` holds job ids.

        Only an account whose reviewed owner is Telegram has a reserve. A
        learner who locked Android, or who has no working Telegram, has none.
        """
        now, routing = self._now(), SmartReminderRouting
        base = (select(JOB.c.user_id, JOB.c.id, JOB.c.scheduled_at, JOB.c.day_end_utc)
            .join(routing, routing.user_id == JOB.c.user_id).join(User, User.id == JOB.c.user_id).where(
                routing.state == "telegram", routing.verified_until > now,
                User.telegram_id > 0, User.bot_blocked_at.is_(None),
                JOB.c.category == "study", JOB.c.selected_channel == "android",
                JOB.c.policy_version == self.android_version, JOB.c.expires_at > now)
            .order_by(JOB.c.scheduled_at, JOB.c.id).limit(limit + len(skip)))
        silent = base.where(JOB.c.state == "pending", JOB.c.scheduled_at <= now - SILENCE_BEFORE_MIDNIGHT)
        refused = base.where(JOB.c.state == "cancelled", JOB.c.reason_code == PHONE_DECLINED,
                             JOB.c.scheduled_at > now - timedelta(days=1), JOB.c.scheduled_at <= now)
        async with self.sessions() as session:
            quiet = [row for row in (await session.execute(silent)).all()
                     if now >= silence_ends(_utc(row.scheduled_at), _utc(row.day_end_utc))]
            said_no = (await session.execute(refused)).all()
        return [(row.user_id, row.id) for row in [*said_no, *quiet] if row.id not in skip][:limit]

    async def hand_over(self, user_id, job_id, *, history_since):
        """Move one job to Telegram; returns why it moved or did not."""
        if refused := self.telegram._gate():
            return refused.reason
        async with self.sessions.begin() as session:
            telegram_id = await session.scalar(select(User.telegram_id).where(User.id == user_id))
            actor = SmartReminderActor(user_id, "telegram_bot", telegram_id=telegram_id)
            cohort = await self.telegram._cohort(session, actor)  # User lock first, as in every claim.
            row = await self.telegram._job(session, actor, job_id)
            now = self._now()
            if (row is None or row["selected_channel"] != "android" or
                    row["policy_version"] != self.android_version or row["lease_token"] is not None or
                    now >= _utc(row["expires_at"])):
                return "reserve_not_needed"
            attempts = (await session.execute(select(ATTEMPT).where(ATTEMPT.c.job_id == job_id)
                .with_for_update())).mappings().all()
            grants = (await session.execute(select(GRANT).where(GRANT.c.job_id == job_id))).mappings().all()
            reason = self._unshown(row, attempts, grants, now)
            if reason is None:
                return "reserve_not_needed"
            # A lesson done meanwhile, an OFF, quiet hours and every other
            # guard decide here exactly as before a planned Telegram send.
            if refused := await self.telegram._fresh(session, actor, row, cohort, history_since):
                return refused.reason
            now = self._now()
            changed = await session.execute(update(JOB).where(JOB.c.id == job_id, JOB.c.user_id == user_id,
                JOB.c.state == row["state"], JOB.c.selected_channel == "android",
                JOB.c.lease_token.is_(None)).values(state="pending", selected_channel="telegram",
                    selected_device_id=None, policy_version=self.telegram.policy_version,
                    reason_code=reason, updated_at=now))
            if changed.rowcount != 1:
                return "reserve_not_needed"
            if reason == SILENT:
                # The phone's one attempt key is spent: no grant can follow, and
                # the row counts how often the reserve worked.
                await session.execute(insert(ATTEMPT).values(id=str(uuid4()), job_id=job_id,
                    attempt_key=hashlib.sha256((job_id + ":android:first").encode()).hexdigest(),
                    channel="android", device_id=row["selected_device_id"], grant_epoch=row["grant_epoch"],
                    state="cancelled", prepared_at=now, resolved_at=now, expires_at=row["expires_at"],
                    reason_code=SILENT))
            return reason

    @staticmethod
    def _unshown(row, attempts, grants, now):
        """The proof that the phone showed nothing, or None."""
        if row["state"] == "pending" and not attempts and not grants:
            return SILENT if now >= silence_ends(_utc(row["scheduled_at"]), _utc(row["day_end_utc"])) else None
        if (row["state"] == "cancelled" and row["reason_code"] == PHONE_DECLINED and
                len(attempts) == len(grants) == 1 and attempts[0]["channel"] == "android" and
                attempts[0]["state"] == "confirmed_not_displayed" and
                grants[0]["attempt_id"] == attempts[0]["id"] and grants[0]["receipt_outcome"] == PHONE_DECLINED):
            return REFUSED
        return None
