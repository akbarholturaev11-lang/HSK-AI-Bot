"""The running clock of a streak that ends tonight (OpenSpec `streak-countdown`).

Two Android surfaces count down to the learner's midnight: the evening study
reminder (from 20:00) and the home-screen widgets (the last hour). The phone
decides from the facts it already has: a streak of one day or more, no lesson
today, no freeze left once yesterday's gap is covered. This module answers only what the phone cannot know: whether the
feature is open for this learner, and when they asked to be left alone.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timezone

from sqlalchemy import select

from app.db.models.course_miniapp_profile import CourseMiniAppProfile
from app.db.models.smart_reminder import SmartReminderPreference
from app.services.course_daily_window import local_day_key
from app.services.course_streak_freeze import coverable_gap, reserve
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


@dataclass(frozen=True)
class Rest:
    """When the learner asked to be left alone: a pause until a moment, and quiet hours of every day."""

    pause_until: datetime | None = None
    quiet_start: time | None = None
    quiet_end: time | None = None

    def tonight(self, now: datetime) -> bool:
        return self.pause_until is not None and self.pause_until > now or quiet_tonight(self.quiet_start, self.quiet_end)

    def wire(self) -> dict:
        """The day facts a phone keeps, so its widgets stay calm without asking again."""
        def clock(value: time | None) -> str | None:
            return value.strftime("%H:%M") if value else None

        return {"pause_until_ms": int(self.pause_until.timestamp() * 1000) if self.pause_until else None,
                "quiet_start": clock(self.quiet_start), "quiet_end": clock(self.quiet_end)}


async def read_rest(session, user_id: int) -> Rest:
    row = (await session.execute(select(
        SmartReminderPreference.pause_until, SmartReminderPreference.quiet_start,
        SmartReminderPreference.quiet_end,
    ).where(SmartReminderPreference.user_id == user_id))).one_or_none()
    if row is None:
        return Rest()
    paused = row.pause_until
    if paused is not None and paused.tzinfo is None:
        paused = paused.replace(tzinfo=timezone.utc)
    return Rest(paused, row.quiet_start, row.quiet_end)


async def open_tonight(session, settings_obj, user_id: int, *, now: datetime | None = None) -> bool:
    """Open for this learner, and tonight is neither paused nor quiet. No query while closed."""
    return is_open(settings_obj, user_id) and not (await read_rest(session, user_id)).tonight(
        now or datetime.now(timezone.utc))


async def streak_to_save(session, user_id: int, *, now: datetime) -> int:
    """The learner's streak if tonight's midnight breaks it, otherwise 0.

    The same condition as the widgets': the reminder's subject plays no part. A
    freeze that yesterday's gap already takes is not left for today.
    """
    from app.services.course_gamification_service import CourseGamificationService  # imports the reminder modules

    row = (await session.execute(select(
        CourseMiniAppProfile.current_streak, CourseMiniAppProfile.last_activity_date,
        CourseMiniAppProfile.timezone_offset_minutes, CourseMiniAppProfile.streak_freezes,
    ).where(CourseMiniAppProfile.user_id == user_id))).one_or_none()
    if row is None:
        return 0
    today = date.fromisoformat(local_day_key(row.timezone_offset_minutes, now=now))
    if row.last_activity_date is None or row.last_activity_date >= today or reserve(row) > len(coverable_gap(row, today)):
        return 0
    return max(0, CourseGamificationService.visible_streak(row, today))
