"""Quests (`openspec/changes/course-quests-hub`): chests for the plan of the day.

Quests has no tasks of its own. Today's part is the plan the Course map already
shows (`CourseTodayService`): the same tasks, order, done marks and XP goal. The
only thing added here is a chest for each finished task and one for the XP goal.

A chest is a `course_xp_events` row of type ``quest_chest``. Its reference holds
the local day and the chest, so the table's own unique key gives a chest once,
even when the plan of the day is rebuilt or a lost answer is asked again. Every
reward is known beforehand; there is no chance in it.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select

from app.db.models.course_xp_event import CourseXpEvent
from app.repositories.course_progress_repo import CourseProgressRepository
from app.services import course_streak_freeze as freezes
from app.services.course_gamification_service import CourseGamificationService
from app.services.course_miniapp_profile_service import CourseMiniAppProfileService
from app.services.course_today_service import CourseTodayService
from app.services.daily_plan_service import DailyPlanService, plan_key
from app.services.learning_signals import LearningSignalsService

CHEST_TYPE = "quest_chest"
# The chest of the day's XP goal; every other chest is named by its task type.
GOAL = "goal"
TASK_XP = 5
# The goal's chest gives a freeze while the reserve has room, otherwise this.
GOAL_XP = 10
LOCKED, READY, OPENED = "locked", "ready", "opened"


class QuestsError(RuntimeError):
    def __init__(self, code: str, status_code: int = 409):
        super().__init__(code)
        self.code = code
        self.status_code = status_code


def is_open(settings_obj, user_id: int) -> bool:
    """Whether this learner has Quests at all; False looks like today's app."""
    if getattr(settings_obj, "COURSE_QUESTS_ENABLED", False) is True:
        return True
    listed = str(getattr(settings_obj, "COURSE_QUESTS_ALLOWLIST", "") or "")
    return str(int(user_id)) in listed.replace(" ", "").split(",")


def chest_ref(day: date, chest: str) -> str:
    return f"quest-chest:{day.isoformat()}:{chest}"


def _seconds_left(offset_minutes: int, now: datetime) -> int:
    """Time to the learner's next local midnight, when the plan starts anew."""
    local = now + timedelta(minutes=max(-720, min(840, int(offset_minutes or 0))))
    midnight = datetime.combine(local.date() + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc)
    return int((midnight - local).total_seconds())


def _reward(xp: int) -> dict:
    return {"type": "xp", "value": xp} if xp > 0 else {"type": "freeze", "value": 1}


class CourseQuestsService:
    def __init__(self, session, settings_obj):
        self.session = session
        self.settings = settings_obj
        self.gamification = CourseGamificationService(session)

    async def _opened(self, user_id: int, day: date) -> dict[str, int]:
        rows = await self.session.execute(
            select(CourseXpEvent.activity_ref, CourseXpEvent.xp).where(
                CourseXpEvent.user_id == user_id,
                CourseXpEvent.activity_type == CHEST_TYPE,
                CourseXpEvent.activity_date == day,
            )
        )
        prefix = chest_ref(day, "")
        return {ref.removeprefix(prefix): int(xp or 0) for ref, xp in rows.all() if ref.startswith(prefix)}

    @staticmethod
    def _view(today: dict, opened, *, offset_minutes: int, now: datetime) -> dict:
        finished = {GOAL: 0 < int(today["goal_xp"]) <= int(today["done_xp"])}
        finished.update({task["type"]: bool(task["done"]) for task in today["tasks"]})
        chests = {
            chest: OPENED if chest in opened else READY if done else LOCKED
            for chest, done in finished.items()
        }
        return {
            "local_day": today["local_day"],
            "seconds_left": _seconds_left(offset_minutes, now),
            "chests": chests,
            "ready": sum(state == READY for state in chests.values()),
        }

    async def payload(self, user, *, profile, today: dict | None, now: datetime | None = None) -> dict | None:
        """The `quests` block beside `today`; None when the learner sees no plan."""
        if not is_open(self.settings, user.id) or not today or not today.get("tasks"):
            return None
        opened = await self._opened(user.id, date.fromisoformat(today["local_day"]))
        return self._view(today, opened, offset_minutes=profile.timezone_offset_minutes,
                          now=now or datetime.now(timezone.utc))

    async def _plan_of(self, user, profile, day: date) -> dict:
        """Today's plan as it was already shown; opening a chest never builds one."""
        progress = await CourseProgressRepository(self.session).get_by_user_id(user.id)
        level = str(getattr(progress, "level", "") or "").strip().lower()
        tasks = CourseTodayService._stored_tasks(profile, plan_key(level=level, local_day=day.isoformat()))
        if not tasks:
            raise QuestsError("quest_day_over")
        signals = await LearningSignalsService(self.session).load(
            user, profile=profile, progress=progress, level=level)
        return {**DailyPlanService.hydrate(tasks, signals), "local_day": day.isoformat()}

    async def open_chest(self, user, chest: str, *, now: datetime | None = None) -> dict:
        """Give one ready chest once. A repeated request gets the first answer again."""
        if not is_open(self.settings, user.id):
            raise QuestsError("quests_closed", 404)
        now = now or datetime.now(timezone.utc)
        # Holds the learner's row lock, like every award.
        profile = await CourseMiniAppProfileService(self.session).get_or_create(user.id)
        day = self.gamification._local_day(profile.timezone_offset_minutes, now)
        opened = await self._opened(user.id, day)
        today = await self._plan_of(user, profile, day)
        given = opened.get(chest)
        if given is None:
            view = self._view(today, opened, offset_minutes=profile.timezone_offset_minutes, now=now)
            if view["chests"].get(chest) != READY:
                raise QuestsError("quest_chest_not_ready")
            if chest == GOAL:
                xp = 0 if freezes.chest_gives_freeze(profile) else GOAL_XP
            else:
                xp = TASK_XP
            await self.gamification.grant_bonus(
                user, profile, activity_type=CHEST_TYPE, activity_ref=chest_ref(day, chest), xp=xp, day=day)
            opened[chest] = xp
            today["done_xp"] += xp
        snapshot = await self.gamification.snapshot(
            user, profile=profile, awarded_xp=0 if given is not None else opened[chest],
            duplicate=given is not None)
        return {
            **snapshot,
            "ok": True,
            "chest": chest,
            "reward": _reward(opened[chest]),
            "quests": self._view(today, opened, offset_minutes=profile.timezone_offset_minutes, now=now),
        }
