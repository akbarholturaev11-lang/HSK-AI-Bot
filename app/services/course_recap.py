"""ALR-20: the week's and the month's recap, from the learner's own rows.

The recap reuses the year in review's counting (``course_year_review.period_facts``)
and its story cards. It is a once-only moment on the course home:

- **Weekly** (``week:<monday>``, the Monday that starts the week it recaps):
  on a Monday, about the week that ended the day before.
- **Monthly** (``month:<yyyy-mm>``, the month it recaps): on the 1st, about
  the month that ended the day before. On a Monday that is also the 1st, the
  month's recap is the one offered.

Either is offered only when the learner studied on at least
``MIN_ACTIVE_DAYS`` days of that period, never on a day the year in review
was shown, and only until a client reports it shown. The facts travel with
the moment, so no extra request is needed; nothing is stored but the key.
"""
from __future__ import annotations

from datetime import date, timedelta

from app.services import course_moments

MIN_ACTIVE_DAYS = 2


def period(day: date) -> tuple[str, str, date, date] | None:
    """``(kind, key, first, last)`` of the recap offered on ``day``, or ``None``."""
    if day.day == 1:
        last = day - timedelta(days=1)
        first = last.replace(day=1)
        return "month", course_moments.month_key(first), first, last
    if day.weekday() == 0:
        first = day - timedelta(days=7)
        return "week", course_moments.week_key(first), first, day - timedelta(days=1)
    return None


async def home_moment(session, user_id: int, profile, day: date) -> dict | None:
    """The recap the course home offers today, with its facts, or ``None``."""
    found = period(day)
    if found is None:
        return None
    kind, key, first, last = found
    if course_moments.recap_shown(profile, key) or course_moments.year_shown_on(profile, day):
        return None
    from app.services import course_year_review

    if await course_year_review.active_days_between(session, user_id, first, last) < MIN_ACTIVE_DAYS:
        return None
    facts = await course_year_review.period_facts(
        session, user_id, first, last,
        timezone_offset_minutes=int(getattr(profile, "timezone_offset_minutes", 0) or 0),
    )
    return {
        "kind": "recap",
        "key": key,
        "period": kind,
        "start": first.isoformat(),
        "end": last.isoformat(),
        "days": facts["days"],
        "lessons": facts["lessons"],
        "xp": facts["xp"],
        "words": facts["words"],
        "longest_streak": facts["longest_streak"],
    }
