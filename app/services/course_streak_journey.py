"""The learner's way back to a streak and beyond 50 days (ALR-33, ALR-34, ALR-35).

`openspec/changes/course-streak-journey`. One switch opens all of it:

- a broken streak can be won back with a few lessons (the state and the counting
  are in ``course_streak_freeze``, beside the Pro repair);
- the goals go on after 50 days (``course_moments.GOAL_LADDER``);
- after a long pause the first lesson counts twice, and so does every lesson of
  the next ten minutes;
- the streak window shows a whole month.

Nothing new is stored but two facts in the learner's ``moment_state``: the day
the learner came back and the end of the ten minutes. The second half of a doubled
lesson is a ``course_xp_events`` row of its own, once for each lesson.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select

from app.db.models.course_xp_event import CourseXpEvent
from app.services import course_moments as moments
from app.services import course_streak_freeze as freezes

VERSION = 1
BOOST_TYPE = "comeback_boost"
BOOST_FACTOR = 2
BOOST_MINUTES = 10
# What can start the ten minutes and is doubled in them (Starter 0 is a lesson too).
LESSON_TYPES = ("lesson", "foundation")
# Chests can be opened on a day without study.
NOT_STUDY = ("quest_chest", "reward_chest")


def is_open(settings_obj, user_id: int) -> bool:
    """Whether this learner has the journey; False is exactly the streak as it was."""
    if getattr(settings_obj, "COURSE_STREAK_JOURNEY_ENABLED", False) is True:
        return True
    listed = str(getattr(settings_obj, "COURSE_STREAK_JOURNEY_ALLOWLIST", "") or "")
    return str(int(user_id)) in listed.replace(" ", "").split(",")


def _number(settings_obj, name: str, default: int, low: int, high: int) -> int:
    try:
        value = int(getattr(settings_obj, name, default))
    except (TypeError, ValueError):
        value = default
    return max(low, min(high, value))


# ------------------------------------------------------- winning a streak back ---

def broke(settings_obj, profile, day: date, *, lost: int) -> bool:
    """The award that starts over opens the way back. Call it after ``record_break``."""
    if int(lost or 0) < _number(settings_obj, "COURSE_STREAK_EARNBACK_MIN_STREAK", 3, 2, 365):
        return freezes.earnback_view(profile, day) is not None
    freezes.open_earnback(
        profile, day,
        need=_number(settings_obj, "COURSE_STREAK_EARNBACK_LESSONS", 3, 2, 10),
        days=_number(settings_obj, "COURSE_STREAK_EARNBACK_DAYS", 3, 2, 14),
    )
    return True


# ------------------------------------------------------------- a long pause ---

def _pause(last: date | None, day: date) -> bool:
    return last is not None and (day - last).days >= moments.COMEBACK_AFTER_DAYS


def came_back(profile, day: date) -> None:
    """The first award after a long pause marks the day of the return. Call it
    while the profile still has the last activity before the pause."""
    if _pause(getattr(profile, "last_activity_date", None), day):
        state = moments._state(profile)
        state["comeback_day"] = day.isoformat()
        state.pop("boost_until", None)
        moments._store(profile, state)


def is_comeback_day(profile, day: date) -> bool:
    """The learner is back today (or is looking at the app before the first lesson)."""
    return (moments._state(profile).get("comeback_day") == day.isoformat()
            or _pause(getattr(profile, "last_activity_date", None), day))


def _until(profile) -> datetime | None:
    try:
        value = datetime.fromisoformat(str(moments._state(profile).get("boost_until")))
    except (TypeError, ValueError):
        return None
    return value if value.tzinfo else None


def _waiting(profile, day: date) -> bool:
    return is_comeback_day(profile, day) and (
        _until(profile) is None or _pause(getattr(profile, "last_activity_date", None), day))


def boosted(profile, day: date, *, activity_type: str, now: datetime | None = None) -> bool:
    """Whether this lesson counts twice. The first one of the return starts the ten
    minutes; the server's clock decides, never the phone's."""
    if activity_type not in LESSON_TYPES:
        return False
    now = now or datetime.now(timezone.utc)
    if _waiting(profile, day):
        state = moments._state(profile)
        state["boost_until"] = (now + timedelta(minutes=BOOST_MINUTES)).isoformat(timespec="seconds")
        moments._store(profile, state)
        return True
    until = _until(profile)
    return until is not None and now < until


def boost_ref(activity_ref: str) -> str:
    return f"comeback-boost:{activity_ref}"[:120]


def _boost_view(profile, day: date, now: datetime) -> dict | None:
    base = {"factor": BOOST_FACTOR, "minutes": BOOST_MINUTES}
    if _waiting(profile, day):
        return {**base, "seconds_left": None}
    until = _until(profile)
    left = int((until - now).total_seconds()) if until is not None else 0
    # A saved course map keeps the seconds of the day it was read; the moment tells its age.
    return {**base, "seconds_left": left, "until_ms": int(until.timestamp() * 1000)} if left > 0 else None


def goal_allowed(settings_obj, user_id: int, days: int) -> bool:
    """The goals after 50 days belong to the journey."""
    return days in moments.GOAL_CHOICES or days in moments.GOAL_LADDER and is_open(settings_obj, user_id)


# --------------------------------------------------------------- what is shown ---

def view(profile, day: date, *, streak: int, now: datetime | None = None) -> dict:
    """Everything the clients need beside the streak itself."""
    choices = moments.next_goals(streak)
    return {
        "version": VERSION,
        "earnback": freezes.earnback_view(profile, day),
        "goal": {"current": moments._goal(profile), "choices": choices,
                 "xp": {str(n): moments.goal_xp(n) for n in choices}},
        "boost": _boost_view(profile, day, now or datetime.now(timezone.utc)),
    }


def month_of(value: str | None, day: date) -> date:
    """The first day of the asked month (``YYYY-MM``), never after this one."""
    if value is None:
        return day.replace(day=1)
    if len(value) != 7 or value[4] != "-":
        raise ValueError("streak_month_invalid")
    first = date.fromisoformat(value + "-01")
    if first > day:
        raise ValueError("streak_month_invalid")
    return first


async def month(session, profile, day: date, first: date) -> dict:
    """One month of the streak calendar: the days with study and the ones given back."""
    last = (first + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    study = (CourseXpEvent.user_id == profile.user_id, CourseXpEvent.activity_type.not_in(NOT_STUDY))
    studied = (await session.execute(
        select(CourseXpEvent.activity_date).where(*study, CourseXpEvent.activity_date.between(first, last))
        .distinct().order_by(CourseXpEvent.activity_date)
    )).scalars().all()
    begun = (await session.execute(select(func.min(CourseXpEvent.activity_date)).where(*study))).scalar_one()
    return {
        "month": first.strftime("%Y-%m"),
        "today": day.isoformat(),
        # Nothing before the learner's first day to look at.
        "first_month": (begun or day).strftime("%Y-%m"),
        "studied": [value.isoformat() for value in studied],
        "covered": freezes.covered_days(profile, day, first, last),
    }


async def calendar(session, settings_obj, user_id: int, asked: str | None) -> dict | None:
    """The month for the streak window; ``None`` while the journey is closed."""
    from app.services.course_gamification_service import CourseGamificationService
    from app.services.course_miniapp_profile_service import CourseMiniAppProfileService

    if not is_open(settings_obj, user_id):
        return None
    profile = await CourseMiniAppProfileService(session).get_or_create(user_id)
    day = CourseGamificationService._local_day(profile.timezone_offset_minutes)
    return await month(session, profile, day, month_of(asked, day))
