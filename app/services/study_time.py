"""ALR-31: the learner's own study time, asked for in the app.

The Smart Reminder order is unchanged (``_personal_time``): a fixed time, then
the learned habit, then the saved time, then 21:00. This module only fills it
from the app. The first-day streak screen offers the time of the lesson just
finished, kept softly as the saved time, so the habit still replaces it. A time
the learner picks is fixed until they change it.

Nothing here changes a reminder consent, a channel, quiet hours or a send.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from types import SimpleNamespace
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, StrictStr, field_validator, model_validator
from sqlalchemy import select

from app.db.models.course_progress import CourseProgress
from app.db.models.smart_reminder import SmartReminderPreference
from app.services.course_levels import content_level
from app.services.smart_reminder_policy import (
    APPROVED_HABIT_CALIBRATION, DEFAULT_STUDY_TIME, _personal_time, habit_history_needs_extension,
)

# "Tomorrow at 00:30" would mislead a learner who has not gone to bed yet.
NIGHT_ENDS = time(4, 0)
ROUND_MINUTES = 10
SOURCES = {"manual": "fixed", "habit": "habit", "saved": "saved"}


class StudyTimeChange(BaseModel):
    """``study_time`` on the preferences calls of every client.

    ``show`` only reads. ``keep`` saves the offered time softly, ``fixed`` fixes
    a picked one, ``auto`` lets Panda choose again. A time is a clock on this
    device, so its IANA zone comes with it.
    """

    model_config = ConfigDict(extra="forbid")

    mode: Literal["show", "keep", "fixed", "auto"]
    time: StrictStr | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    timezone: StrictStr | None = Field(default=None, min_length=1, max_length=64)
    # Where the learner chose it: the streak screen or Settings (analytics only).
    place: Literal["streak", "settings"] = "settings"

    @field_validator("timezone")
    @classmethod
    def _known_zone(cls, value):
        if value is not None:
            try:
                ZoneInfo(value)
            except (ZoneInfoNotFoundError, ValueError, OSError):
                raise ValueError("IANA zone required") from None
        return value

    @model_validator(mode="after")
    def _complete(self):
        timed = self.mode in {"keep", "fixed"}
        if timed and (self.time is None or self.timezone is None):
            raise ValueError("a time and its zone are required")
        if not timed and (self.time is not None or self.timezone is not None):
            raise ValueError("this mode takes no time")
        return self

    @property
    def writes(self) -> bool:
        return self.mode != "show"


@dataclass(frozen=True)
class StudyTime:
    """The time in use and why: ``fixed``, ``habit``, ``saved`` or ``default``."""

    source: str
    clock: time

    def payload(self) -> dict:
        known = self.source != "default"
        return {"mode": "fixed" if self.source == "fixed" else "auto", "source": self.source,
                "time": self.clock.strftime("%H:%M") if known else None}


def offered_clock(local: datetime) -> str | None:
    """The lesson's local time rounded down to ten minutes; ``None`` at night."""
    if local.time() < NIGHT_ENDS:
        return None
    return f"{local.hour:02d}:{local.minute - local.minute % ROUND_MINUTES:02d}"


async def current(session, user, *, now: datetime | None = None) -> StudyTime:
    """The same answer the Smart policy gives, read without any write.

    The caller has verified the account. History is read only when no fixed
    time decides, first for the recent window and then for the extended one.
    """
    now = now or datetime.now(timezone.utc)
    preference = SmartReminderPreference
    row = (await session.execute(select(
        preference.time_mode, preference.manual_time_local, preference.legacy_time_local,
        preference.timezone_name,
    ).where(preference.user_id == user.id))).mappings().one_or_none()
    if row is not None and row["time_mode"] == "manual_locked":
        return StudyTime("fixed", row["manual_time_local"])
    progress = (await session.execute(select(
        CourseProgress.reminder_time, CourseProgress.completed_lessons_count,
    ).where(CourseProgress.user_id == user.id))).mappings().one_or_none()
    # Before the first Smart write the bot's reminder time is still the source.
    saved = row["legacy_time_local"] if row is not None else (progress["reminder_time"] if progress else None)
    fallback = StudyTime("saved", saved) if saved is not None else StudyTime("default", DEFAULT_STUDY_TIME)
    if row is None or not row["timezone_name"]:
        return fallback
    from app.services.smart_reminder_policy_context import _personal_history_start, read_policy_studies

    calibration = APPROVED_HABIT_CALIBRATION
    context = SimpleNamespace(observed_at=now, time_mode="auto", manual_time=None, saved_time=saved,
                              default_time=DEFAULT_STUDY_TIME, timezone_name=row["timezone_name"],
                              studies=(), coverage_limits=())
    level = content_level(getattr(user, "level", None), default="")
    completed = int(progress["completed_lessons_count"] or 0) if progress else 0
    try:
        for days in (calibration.recent_calendar_days, calibration.extended_calendar_days):
            since = _personal_history_start(now, row["timezone_name"], days)
            context.studies, context.coverage_limits = await read_policy_studies(
                session, user.id, level=level, completed_parts=completed, since=since, now=now)
            if not habit_history_needs_extension(context, calibration):
                break
        clock, source, _ = _personal_time(
            context, context.studies, ZoneInfo(row["timezone_name"]), calibration)
    except (ValueError, ZoneInfoNotFoundError):
        return fallback
    return StudyTime(SOURCES.get(source, "default"), clock) if clock is not None else fallback


async def offer(session, user, profile, *, clock: str | None, settings=None) -> dict | None:
    """What the first-day streak screen may ask, or ``None`` when it may not.

    ``{"time": "19:40"}``, or ``{"time": None}`` at night: the button stays as it
    is and only the choice is offered.
    """
    if settings is None:
        from app.config import settings
    if getattr(settings, "SMART_REMINDER_ENABLED", False) is not True:
        return None
    if getattr(profile, "notifications_enabled", True) is False:
        return None
    if await session.scalar(select(SmartReminderPreference.master_enabled).where(
            SmartReminderPreference.user_id == user.id)) is False:
        return None
    if (await current(session, user)).source != "default":
        return None
    return {"time": clock}


async def apply(session, user, actor, change: StudyTimeChange) -> dict:
    """Save the learner's choice for the verified ``actor``; returns the time in use."""
    if change.writes:
        from app.services.smart_reminder_preferences import SmartReminderPreferencesService

        changed = await SmartReminderPreferencesService(session).set_study_time(
            actor, mode=change.mode, zone=change.timezone,
            clock=time.fromisoformat(change.time) if change.time else None)
        if changed:
            # Imported here: the analytics service is not needed by the reads
            # that the gamification snapshot makes.
            from app.services.course_miniapp_analytics_service import CourseMiniAppAnalyticsService

            await CourseMiniAppAnalyticsService(session).record_server_event(
                event_name="study_time_saved", user_id=user.id, source="study_time",
                payload={"mode": change.mode, "place": change.place, "time": change.time})
    return (await current(session, user)).payload()


def local_now(offset_minutes, now: datetime | None = None) -> datetime:
    """The learner's local clock from the profile's zone offset."""
    return (now or datetime.now(timezone.utc)) + timedelta(
        minutes=max(-720, min(840, int(offset_minutes or 0))))
