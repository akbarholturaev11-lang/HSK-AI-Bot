"""The running clock of a streak that ends tonight (OpenSpec `streak-countdown`).

Two Android surfaces count down to the learner's midnight: the evening study
reminder (from 20:00) and the home-screen widgets (the last hour). The phone
decides from the facts it already has: a streak, no lesson today, no freeze in
reserve. This module answers only what the phone cannot know: whether the
feature is open for this learner, and whether tonight is a time they asked to
be left alone.
"""
from __future__ import annotations

from datetime import datetime, time, timezone

from sqlalchemy import select

from app.db.models.smart_reminder import SmartReminderPreference
from app.services.smart_reminder_policy import _quiet

# The widgets' last hour. Quiet hours that touch it close the whole evening:
# a clock that must vanish half way through would only look broken.
LAST_HOUR = time(23, 0)


def is_open(settings_obj, user_id: int) -> bool:
    """The global flag and the learner's internal id in the allowlist (`*` is everyone)."""
    if getattr(settings_obj, "ANDROID_STREAK_COUNTDOWN_ENABLED", False) is not True:
        return False
    listed = str(getattr(settings_obj, "ANDROID_STREAK_COUNTDOWN_ALLOWED_USERS", "") or "")
    allowed = {value.strip() for value in listed.split(",")}
    return "*" in allowed or str(int(user_id)) in allowed


def quiet_tonight(start: time | None, end: time | None) -> bool:
    """Whether the learner's quiet hours cover any minute of the last hour before midnight."""
    if start is None or end is None:
        return False
    return start >= LAST_HOUR or _quiet(LAST_HOUR, start, end)


async def open_tonight(session, settings_obj, user_id: int, *, now: datetime | None = None) -> bool:
    """Open for this learner, and tonight is neither paused nor quiet. No query while closed."""
    if not is_open(settings_obj, user_id):
        return False
    row = (await session.execute(select(
        SmartReminderPreference.pause_until, SmartReminderPreference.quiet_start,
        SmartReminderPreference.quiet_end,
    ).where(SmartReminderPreference.user_id == user_id))).one_or_none()
    if row is None:
        return True
    now = now or datetime.now(timezone.utc)
    paused = row.pause_until
    if paused is not None:
        if paused.tzinfo is None:
            paused = paused.replace(tzinfo=timezone.utc)
        if paused > now:
            return False
    return not quiet_tonight(row.quiet_start, row.quiet_end)
