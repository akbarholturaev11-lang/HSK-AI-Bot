"""ALR-19: the learner's year in review, computed on read from existing tables.

Every number is the learner's own and comes from rows the course already
keeps: XP events (``course_xp_events``), learned words
(``course_word_mastery``) and course progress. Nothing is stored, estimated or
rounded up; a card whose value is zero is left out by the clients.

The review is offered on the course home from 20 December to 31 December
(ALR-30, owner 2026-12-15: it is gone at 00:00 on 1 January), only to a
learner with at least three active days in that year. It opens by itself once
(``year:YYYY``, see ``course_moments``) and stays as the course map's badge
for the rest of the window. December has no monthly recap.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select

from app.db.models.course_progress import CourseProgress
from app.db.models.course_word_mastery import CourseWordMastery
from app.db.models.course_xp_event import CourseXpEvent
from app.services import course_moments

MIN_ACTIVE_DAYS = 3
# The window: 20 December to 31 December of the reviewed year (ALR-30).
WINDOW_START = (12, 20)
STREAK_KEEPER_DAYS = 14

# XP rows that are bonuses, not study: they never count as a day studied.
BONUS_TYPES = frozenset({"streak_goal", "reward_chest", "quest_chest", "tomorrow_reward", "comeback_boost"})
PERSONA_GROUPS = {
    "lessons": frozenset({"lesson", "section", "chapter", "book_lesson"}),
    "practice": frozenset({"training", "test", "mistake_review", "challenge", "challenge_win",
                           "challenge_tie"}),
    "voice": frozenset({"voice"}),
}
# Ties go to the first group in this order.
PERSONA_ORDER = ("lessons", "practice", "voice")

_LEVEL_LABELS = {"hsk4a": "HSK 4 上", "hsk4b": "HSK 4 下"}


def review_year(day: date) -> int | None:
    """The year whose review is offered on ``day``, or ``None`` outside the window."""
    if (day.month, day.day) >= WINDOW_START:
        return day.year
    return None


def level_label(level: str | None) -> str | None:
    value = str(level or "").strip().lower()
    if not value:
        return None
    if value in _LEVEL_LABELS:
        return _LEVEL_LABELS[value]
    match = re.fullmatch(r"nhsk(\d)", value)
    if match:
        return f"HSK 3.0 N{match.group(1)}"
    match = re.fullmatch(r"hsk(\d)", value)
    if match:
        return f"HSK {match.group(1)}"
    return value.upper()


def longest_run(days: list[date]) -> int:
    """The longest run of consecutive days in a sorted list of distinct days."""
    best = run = 0
    previous = None
    for day in days:
        run = run + 1 if previous is not None and (day - previous).days == 1 else 1
        best = max(best, run)
        previous = day
    return best


def persona(counts: dict[str, int], longest_streak: int) -> str | None:
    if longest_streak >= STREAK_KEEPER_DAYS:
        return "streak"
    best = max(PERSONA_ORDER, key=lambda name: (counts.get(name, 0), -PERSONA_ORDER.index(name)))
    return best if counts.get(best, 0) > 0 else None


def _bounds_utc(first: date, last: date, offset_minutes: int) -> tuple[datetime, datetime]:
    """The learner's local start of ``first`` .. end of ``last``, as UTC instants."""
    shift = timedelta(minutes=int(offset_minutes or 0))
    start = datetime(first.year, first.month, first.day, tzinfo=timezone.utc) - shift
    end = datetime(last.year, last.month, last.day, tzinfo=timezone.utc) + timedelta(days=1) - shift
    return start, end


def _year_bounds_utc(year: int, offset_minutes: int) -> tuple[datetime, datetime]:
    """The learner's local 1 January .. next 1 January, as UTC instants."""
    return _bounds_utc(date(year, 1, 1), date(year, 12, 31), offset_minutes)


async def active_days_between(session, user_id: int, first: date, last: date) -> int:
    """Distinct days studied from ``first`` to ``last`` inclusive (bonus rows excluded)."""
    value = await session.scalar(
        select(func.count(func.distinct(CourseXpEvent.activity_date))).where(
            CourseXpEvent.user_id == user_id,
            CourseXpEvent.activity_date >= first,
            CourseXpEvent.activity_date <= last,
            CourseXpEvent.activity_type.notin_(BONUS_TYPES),
        )
    )
    return int(value or 0)


async def active_days(session, user_id: int, year: int) -> int:
    """Distinct days studied in ``year`` (bonus rows excluded)."""
    return await active_days_between(session, user_id, date(year, 1, 1), date(year, 12, 31))


async def period_facts(session, user_id: int, first: date, last: date, *,
                       timezone_offset_minutes: int = 0) -> dict:
    """Days, lessons, XP, words and the longest run from ``first`` to ``last``.

    ALR-19 counts a year with it and ALR-20 a week or a month; every value is
    counted from stored rows. ``groups`` and ``months`` are the year's extras.
    """
    rows = (await session.execute(
        select(CourseXpEvent.activity_date, CourseXpEvent.activity_type, CourseXpEvent.xp).where(
            CourseXpEvent.user_id == user_id,
            CourseXpEvent.activity_date >= first,
            CourseXpEvent.activity_date <= last,
        )
    )).all()
    studied: set[date] = set()
    lessons = 0
    xp = 0
    groups = {name: 0 for name in PERSONA_ORDER}
    for activity_date, activity_type, amount in rows:
        kind = str(activity_type or "")
        xp += max(0, int(amount or 0))
        if kind in BONUS_TYPES:
            continue
        studied.add(activity_date)
        if kind == "lesson":
            lessons += 1
        for name, kinds in PERSONA_GROUPS.items():
            if kind in kinds:
                groups[name] += 1
    days = sorted(studied)
    months: dict[int, int] = {}
    for day in days:
        months[day.month] = months.get(day.month, 0) + 1
    start, end = _bounds_utc(first, last, timezone_offset_minutes)
    words = await session.scalar(
        select(func.count(func.distinct(CourseWordMastery.zh))).where(
            CourseWordMastery.user_id == user_id,
            CourseWordMastery.created_at >= start,
            CourseWordMastery.created_at < end,
        )
    )
    return {
        "days": len(days),
        "lessons": lessons,
        "xp": xp,
        "words": int(words or 0),
        "longest_streak": longest_run(days),
        "groups": groups,
        "months": months,
    }


async def build(session, user_id: int, year: int, *, timezone_offset_minutes: int = 0) -> dict:
    """The review's facts for ``year``; every value is counted from stored rows."""
    facts = await period_facts(session, user_id, date(year, 1, 1), date(year, 12, 31),
                               timezone_offset_minutes=timezone_offset_minutes)
    months = facts["months"]
    # The month with the most days studied; the earlier month wins a tie.
    top_month = min(months, key=lambda m: (-months[m], m)) if months else None
    level = await session.scalar(
        select(CourseProgress.level).where(CourseProgress.user_id == user_id).limit(1)
    )
    streak = facts["longest_streak"]
    return {
        "year": year,
        "key": course_moments.year_key(year),
        "days": facts["days"],
        "lessons": facts["lessons"],
        "xp": facts["xp"],
        "words": facts["words"],
        "longest_streak": streak,
        "level": level_label(level),
        "top_month": top_month,
        "persona": persona(facts["groups"], streak),
    }


async def year_offer(session, user_id: int, day: date) -> dict | None:
    """The year in review the course home offers on ``day``, shown or not."""
    year = review_year(day)
    if year is None or await active_days(session, user_id, year) < MIN_ACTIVE_DAYS:
        return None
    return {"kind": "year", "key": course_moments.year_key(year), "year": year}


def _shown(profile, offer: dict) -> bool:
    if offer["kind"] == "year":
        return course_moments.year_shown(profile, int(offer["year"]))
    return course_moments.recap_shown(profile, offer["key"])


async def home_state(session, user_id: int, profile, day: date, current: dict | None) -> dict:
    """ALR-30: the course home's ``moment`` and ``recap_badge``.

    The badge is the year in review in its window, otherwise the month's
    recap in its window, whether or not it was shown; it stays on the course
    map until the window ends. The moment is today's pending moment first,
    then the badge once (until a client reports it shown), so the review or
    the recap opens by itself the first time only.
    """
    badge = await year_offer(session, user_id, day)
    if badge is None:
        from app.services import course_recap

        badge = await course_recap.offer(session, user_id, profile, day)
    # ALR-35: a learner who is back after a long pause today is greeted, not reviewed.
    quiet = course_moments.back_today(profile, day)
    moment = current or (badge if badge is not None and not quiet and not _shown(profile, badge) else None)
    return {"moment": moment, "recap_badge": badge}


async def home_moment(session, user_id: int, profile, day: date, current: dict | None) -> dict | None:
    """The course home's moment (see ``home_state``)."""
    return (await home_state(session, user_id, profile, day, current))["moment"]


async def review_for(session, user_id: int) -> dict | None:
    """The review offered today for this learner, or ``None`` outside the window.

    Read-only: it creates no profile, stores nothing and reports nothing; the
    clients report the moment through the preferences calls.
    """
    from app.db.models.course_miniapp_profile import CourseMiniAppProfile
    from app.services.course_gamification_service import CourseGamificationService

    profile = await session.scalar(
        select(CourseMiniAppProfile).where(CourseMiniAppProfile.user_id == user_id).limit(1)
    )
    offset = int(getattr(profile, "timezone_offset_minutes", 0) or 0)
    year = review_year(CourseGamificationService._local_day(offset))
    if year is None:
        return None
    return await build(session, user_id, year, timezone_offset_minutes=offset)
