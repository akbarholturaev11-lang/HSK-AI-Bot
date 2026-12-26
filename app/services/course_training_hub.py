"""Trenirovka: one tab for the voice call and every practice tool.

``training`` in the course map is both the switch of the new tabs (Lenta and
Trenirovka, openspec/changes/story-series-training-hub) and the numbers on the
cards. Without it every client keeps today's tabs.
"""
from __future__ import annotations

import logging
from datetime import date

from sqlalchemy import func, select

from app.db.models.course_word_mastery import WORD_MASTERY_SKILLS, CourseWordMastery
from app.services.course_mistake_service import CourseMistakeService
from app.services.course_mistake_target_store import CourseMistakeTargetStore
from app.services.monitoring.backend import report_server_failure
from app.services.user_access_state_service import UserAccessState, UserAccessStateService

logger = logging.getLogger(__name__)


def is_open(settings_obj, user) -> bool:
    """Opened for everybody, or this learner is on the list; never for a blocked account."""
    listed = str(getattr(settings_obj, "COURSE_STORIES_ALLOWLIST", "") or "").replace(" ", "").split(",")
    return ((getattr(settings_obj, "COURSE_STORIES_ENABLED", False) is True or str(user.id) in listed)
            and UserAccessStateService.classify(user) != UserAccessState.BLOCKED)


async def waiting(session, user, *, today: date) -> dict[str, int]:
    """What waits today: words due per skill and open mistakes of the learner's track."""
    due = dict((await session.execute(
        select(CourseWordMastery.skill, func.count()).where(
            CourseWordMastery.user_id == user.id,
            CourseWordMastery.skill.in_(WORD_MASTERY_SKILLS),
            CourseWordMastery.due_on <= today,
        ).group_by(CourseWordMastery.skill))).all())
    track = CourseMistakeService._track_for_level(getattr(user, "level", None))
    mistakes = await CourseMistakeTargetStore(session).counts(user.id, track=track)
    return {**{skill: int(due.get(skill, 0)) for skill in WORD_MASTERY_SKILLS},
            "mistakes": sum(mistakes.values())}


async def payload(session, user, *, local_date: str, site: str) -> dict[str, int]:
    """The field ``training`` of the course map. The numbers are extra: a failure
    leaves the cards without them and never costs the map or the new tabs."""
    try:
        async with session.begin_nested():
            return await waiting(session, user, today=date.fromisoformat(local_date))
    except Exception:  # no learner data or exception text in telemetry
        logger.exception("Trenirovka numbers failed")
        report_server_failure("practice", "server_exception", site)
        return {}
