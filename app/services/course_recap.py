"""ALR-20 / ALR-30: the month's recap, from the learner's own rows.

The recap reuses the year in review's counting (``course_year_review.period_facts``)
and its story cards.

ALR-30 (owner 2026-12-15) sets one cycle for the course home:

- **Monthly** (``month:<yyyy-mm>``): from the 25th to the last day of every
  month except December, about that month so far. At 00:00 on the 1st it is
  gone.
- **December** has no monthly recap; the year in review takes its place
  (``course_year_review``), from 20 December to 31 December.
- The weekly recap is retired.

A recap is offered only when the learner studied on at least
``MIN_ACTIVE_DAYS`` days of the month. It opens by itself once (the home's
``moment`` until a client reports it shown) and stays as the course map's
badge (``recap_badge``) for the rest of its window. The facts travel with
it, so no extra request is needed; nothing is stored but the key.
"""
from __future__ import annotations

from datetime import date

from app.services import course_moments

MIN_ACTIVE_DAYS = 2
START_DAY = 25


def period(day: date) -> tuple[str, str, date, date] | None:
    """``(kind, key, first, last)`` of the recap offered on ``day``, or ``None``.

    ``last`` is ``day`` itself: the recap is about the month so far.
    """
    if day.month == 12 or day.day < START_DAY:
        return None
    first = day.replace(day=1)
    return "month", course_moments.month_key(first), first, day


async def offer(session, user_id: int, profile, day: date) -> dict | None:
    """The recap the course home offers on ``day``, with its facts, shown or not."""
    found = period(day)
    if found is None:
        return None
    kind, key, first, last = found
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


async def home_moment(session, user_id: int, profile, day: date) -> dict | None:
    """The recap that opens by itself today: offered and not yet reported shown."""
    found = await offer(session, user_id, profile, day)
    if found is None or course_moments.recap_shown(profile, found["key"]):
        return None
    return found
