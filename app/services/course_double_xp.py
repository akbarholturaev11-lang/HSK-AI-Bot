"""Tomorrow's 2× XP, a part of Quests (`openspec/changes/course-quests-hub`).

A lesson finished today makes the first lesson of tomorrow count twice. Nothing
is stored for it: the learner's own lessons of yesterday and today say whether it
waits, is ready or is still to be earned, so a missed day ends it by itself. The
second half is a `course_xp_events` row of its own. Its reference holds the day,
so the table's unique key gives it once.
"""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import select

from app.config import settings
from app.db.models.course_xp_event import CourseXpEvent

ACTIVITY_TYPE = "tomorrow_reward"
# Starter 0 is the very first lesson; it is finished once.
LESSON_TYPES = ("lesson", "foundation")
# To be earned today, earned for tomorrow, or waiting for today's first lesson.
EARN, LOCKED, READY = "earn", "locked", "ready"


def reward_ref(day: date) -> str:
    return f"tomorrow-reward:{day.isoformat()}"


async def state(session, user_id: int, day: date) -> str:
    """`day`: the learner's local day."""
    yesterday = day - timedelta(days=1)
    days = set((await session.execute(select(CourseXpEvent.activity_date).distinct().where(
        CourseXpEvent.user_id == user_id, CourseXpEvent.activity_type.in_(LESSON_TYPES),
        CourseXpEvent.activity_date.in_((yesterday, day)),
    ))).scalars())
    return LOCKED if day in days else READY if yesterday in days else EARN


async def before_award(session, user_id: int, activity_type: str, day: date) -> str | None:
    """What the first lesson of ``day`` meets; None for anything else and outside Quests.

    The caller holds the learner's row lock and has not added the lesson yet.
    """
    from app.services.course_quests_service import is_open

    if activity_type not in LESSON_TYPES or not is_open(settings, user_id):
        return None
    found = await state(session, user_id, day)
    return None if found == LOCKED else found
