"""Quests (`openspec/changes/course-quests-hub`): two chests for the plan of the day,
a week shared with the Panda and a month badge.

A friend can take the Panda's place for a week (`course_friend_quest_service`); there
is one chest a week either way, and without a friend nothing is missing.

Quests has no tasks of its own. The day's list is the plan the Course card already
shows (`CourseTodayService`). Its chests are ``first`` (the first finished task) and
``all`` (every task the learner can open is finished). The page adds only the week and
the month.

An opened chest is a `course_xp_events` row of type ``quest_chest``. Its reference
holds the day it was earned and the chest, so the table's own unique key gives a chest
once. An earned chest that is not opened yet is one mark in ``moment_state``: a rebuilt
plan or midnight does not take it away. Every reward is known beforehand; there is no
chance in it.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

from sqlalchemy import func, select

from app.db.models.course_xp_event import CourseXpEvent
from app.services import course_double_xp as double_xp
from app.services import course_streak_freeze as freezes
from app.services.course_friend_quest_service import FriendQuests, week_of
from app.services.course_gamification_service import CourseGamificationService
from app.services.course_miniapp_profile_service import CourseMiniAppProfileService
from app.services.course_moments import _state, _store
from app.services.course_today_service import CourseTodayService
from app.services.daily_plan_service import ACCESS_OPEN, DailyPlanService
from app.services.learning_signals import LearningSignalsService

CHEST_TYPE = "quest_chest"
FIRST, ALL, BOTH, WEEK = "first", "all", "both", "week"
CHESTS = {FIRST: (FIRST,), ALL: (ALL,), BOTH: (FIRST, ALL), WEEK: (WEEK,)}
# ``all`` gives a freeze while the reserve has room, otherwise this XP.
XP = {FIRST: 5, ALL: 10, WEEK: 20}
MONTH_CHESTS = 20
# The Panda studies this much every day, and the learner sees it.
PANDA_PACE = 20
# The learner's own part of the week: this many days of their daily XP goal.
WEEK_DAYS = 5
KEPT_DAYS = 7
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
    """``day``: when it was earned; for the week, its Monday."""
    return f"quest-chest:{day.isoformat()}:{chest}"


def panda_week_goal(profile) -> int:
    return 7 * PANDA_PACE + WEEK_DAYS * CourseMiniAppProfileService.resolve_daily_goal_xp(profile)


def panda_week_is_full(profile, xp: int, day: date) -> bool:
    """Whether the learner's own week, with ``xp`` so far, has already earned its chest by ``day``."""
    return xp + PANDA_PACE * (day.weekday() + 1) >= panda_week_goal(profile)


def _monday(day: date) -> date:
    return day - timedelta(days=day.weekday())


def _next_month(day: date) -> date:
    return (day.replace(day=1) + timedelta(days=32)).replace(day=1)


# ---- earned and not opened yet ------------------------------------------------------

def _marks(profile) -> dict[str, list[str]]:
    value = _state(profile).get("quests")
    if not isinstance(value, dict):
        return {}
    return {day: [chest for chest in (FIRST, ALL) if chest in chests]
            for day, chests in value.items() if isinstance(chests, list)}


def _keep(profile, marks: dict[str, list[str]]) -> None:
    marks = {day: marks[day] for day in sorted(marks)[-KEPT_DAYS:] if marks[day]}
    if marks == _marks(profile):
        return
    state = _state(profile)
    state["quests"] = marks
    if not marks:
        del state["quests"]
    _store(profile, state)


def _earned(done: list[bool], openable: list[bool]) -> list[str]:
    """A task that is locked or asks for an ad does not hold ``all`` back."""
    if not any(done):
        return []
    left = any(can and not finished for finished, can in zip(done, openable, strict=True))
    return [FIRST] if left else [FIRST, ALL]


class CourseQuestsService:
    def __init__(self, session, settings_obj):
        self.session = session
        self.settings = settings_obj
        self.gamification = CourseGamificationService(session)

    async def _opened(self, user_id: int, since: date) -> dict[str, int]:
        rows = await self.session.execute(
            select(CourseXpEvent.activity_ref, CourseXpEvent.xp).where(
                CourseXpEvent.user_id == user_id,
                CourseXpEvent.activity_type == CHEST_TYPE,
                CourseXpEvent.activity_date >= since,
            ).order_by(CourseXpEvent.id)
        )
        return {ref: int(xp or 0) for ref, xp in rows.all()}

    async def _opened_around(self, user_id: int, profile, day: date) -> dict[str, int]:
        """Every opened chest that this month, two weeks or a kept mark can ask about."""
        kept = [date.fromisoformat(key) for key in _marks(profile)]
        return await self._opened(user_id, min(day.replace(day=1), _monday(day) - timedelta(days=7), *kept))

    async def keep_last_plan(self, user, *, profile, progress, now: datetime | None = None) -> None:
        """Call before the map writes a new day's plan over the last one: what was
        finished there and never opened stays with the learner."""
        parts = str(profile.daily_plan_key or "").split(":")
        if not is_open(self.settings, user.id) or len(parts) != 3:
            return
        try:
            day = date.fromisoformat(parts[2])
        except ValueError:
            return
        if day >= self.gamification._local_day(profile.timezone_offset_minutes, now):
            return
        tasks = CourseTodayService._stored_tasks(profile, profile.daily_plan_key) or []
        _, _, types = await LearningSignalsService(self.session)._today(user.id, day)
        if not tasks or not types - {CHEST_TYPE}:
            return
        signals = SimpleNamespace(
            completed_parts=int(getattr(progress, "completed_lessons_count", 0) or 0), done_types_today=types)
        done = [DailyPlanService._is_done(task, signals) for task in tasks]
        # What was locked that day is not known any more; the map has already kept
        # an ``all`` that was earned with locked tasks.
        await self._earn(user, profile, day, _earned(done, [True] * len(done)))

    async def _earn(self, user, profile, day: date, earned: list[str]) -> None:
        marks, key = _marks(profile), day.isoformat()
        fresh = [chest for chest in earned if chest not in marks.get(key, [])]
        if fresh:
            opened = await self._opened(user.id, day)
            fresh = [chest for chest in fresh if chest_ref(day, chest) not in opened]
        if fresh:
            _keep(profile, {**marks, key: marks.get(key, []) + fresh})

    async def payload(self, user, *, profile, today: dict | None, now: datetime | None = None) -> dict | None:
        """The `quests` block beside `today`; None when the learner sees no plan."""
        if not is_open(self.settings, user.id) or not today or not today.get("tasks"):
            return None
        await self._earn(user, profile, date.fromisoformat(today["local_day"]), _earned(
            [bool(task["done"]) for task in today["tasks"]],
            [task["access"] == ACCESS_OPEN for task in today["tasks"]]))
        return await self._view(user, profile, now or datetime.now(timezone.utc))

    async def view(self, user) -> dict:
        """The block again, after the learner changed something in it."""
        profile = await CourseMiniAppProfileService(self.session).get_or_create(user.id)
        return await self._view(user, profile, datetime.now(timezone.utc))

    async def _view(self, user, profile, now: datetime) -> dict:
        day = self.gamification._local_day(profile.timezone_offset_minutes, now)
        opened = await self._opened_around(user.id, profile, day)
        local = now + timedelta(minutes=max(-720, min(840, int(profile.timezone_offset_minutes or 0))))

        def seconds_to(end: date) -> int:
            return int((datetime.combine(end, datetime.min.time(), tzinfo=timezone.utc) - local).total_seconds())

        month = day.isoformat()[:7]
        week = await self._week(user, profile, day, opened, seconds_to, now)
        offers = None
        if week["chest"] == LOCKED and "friend" not in week:
            offers = await FriendQuests(self.session, self.settings, clock=lambda: now).offers(user, now)
        return {
            "local_day": day.isoformat(),
            "chest": self._waiting(profile, day),
            "double": {"state": await double_xp.state(self.session, user.id, day),
                       "seconds_left": seconds_to(day + timedelta(days=1))},
            "week": week,
            # Only for a learner who has friends to study with.
            **({"friends": offers} if offers else {}),
            "month": {"month": month, "opened": self._month_count(opened, month), "goal": MONTH_CHESTS,
                      "seconds_left": seconds_to(_next_month(day))},
        }

    @staticmethod
    def _waiting(profile, day: date) -> dict | None:
        """The one chest the card shows: the oldest first, both of a day together."""
        for key, chests in sorted(_marks(profile).items()):
            if chests:
                return {"day": key, "chest": BOTH if len(chests) == 2 else chests[0],
                        "yesterday": key == (day - timedelta(days=1)).isoformat()}
        return None

    @staticmethod
    def _month_count(opened, month: str) -> int:
        return len(CourseQuestsService._of_month(opened, month))

    @staticmethod
    def _of_month(opened, month: str) -> list[str]:
        """The month's daily chests in the order they were opened; the week's chest is not one."""
        return [ref for ref in opened if ref.startswith(f"quest-chest:{month}-") and not ref.endswith(f":{WEEK}")]

    async def _friend_week(self, user, profile, opened, now: datetime) -> tuple[dict | None, dict | None]:
        """A week with a friend that waits for its chest, and the one that runs now."""
        quests, running = FriendQuests(self.session, self.settings, clock=lambda: now), None
        for quest in await quests.weeks(user, now):
            monday = week_of(quest, profile.timezone_offset_minutes)
            taken = chest_ref(monday, WEEK) in opened
            view = await quests.view(user, quest, now)
            complete = view.pop("complete")
            view = {"start": monday.isoformat(), "panda": 0, "pace": 0, **view,
                    "chest": OPENED if taken else READY if complete else LOCKED}
            if view["seconds_left"]:
                running = view
            elif complete and not taken:
                return view, None
        return None, running

    async def _week(self, user, profile, day: date, opened, seconds_to, now: datetime) -> dict:
        finished, running = await self._friend_week(user, profile, opened, now)
        if finished:
            return finished
        start = _monday(day)
        last = start - timedelta(days=7)
        rows = await self.session.execute(
            select(CourseXpEvent.week_start, func.coalesce(func.sum(CourseXpEvent.xp), 0)).where(
                CourseXpEvent.user_id == user.id, CourseXpEvent.week_start.in_((start, last)),
            ).group_by(CourseXpEvent.week_start))
        mine = {week: int(xp or 0) for week, xp in rows.all()}
        goal = panda_week_goal(profile)

        def view(monday: date, days: int) -> dict:
            me, panda = mine.get(monday, 0), PANDA_PACE * days
            state = (OPENED if chest_ref(monday, WEEK) in opened else READY if me + panda >= goal else LOCKED)
            return {"start": monday.isoformat(), "goal": goal, "me": me, "panda": panda, "pace": PANDA_PACE,
                    "chest": state, "seconds_left": max(0, seconds_to(monday + timedelta(days=7)))}

        # A finished week waits for its chest too, once the learner had Quests in it.
        if any(last.isoformat() <= ref.split(":")[1] < start.isoformat() for ref in opened):
            finished = view(last, 7)
            if finished["chest"] == READY:
                return finished
        return running or view(start, day.weekday() + 1)

    async def open_chest(self, user, chest: str, day: date, *, now: datetime | None = None) -> dict:
        """Give earned chests once. A repeated request gets the first answer again."""
        if not is_open(self.settings, user.id):
            raise QuestsError("quests_closed", 404)
        now = now or datetime.now(timezone.utc)
        # Holds the learner's row lock, like every award.
        profile = await CourseMiniAppProfileService(self.session).get_or_create(user.id)
        today = self.gamification._local_day(profile.timezone_offset_minutes, now)
        opened = await self._opened(user.id, min(day.replace(day=1), today))
        marks = _marks(profile)
        given = {name: opened[chest_ref(day, name)] for name in CHESTS[chest] if chest_ref(day, name) in opened}
        fresh = [name for name in CHESTS[chest] if name not in given]
        if chest == WEEK:
            ready = not fresh or await self._week_is_ready(user, profile, day, now)
        else:
            ready = all(name in marks.get(day.isoformat(), []) for name in fresh)
        if not ready:
            raise QuestsError("quest_chest_not_ready")
        for name in fresh:
            xp = 0 if name == ALL and freezes.chest_gives_freeze(profile) else XP[name]
            # The day it was earned; for a week, a day inside that same week.
            event_day = min(today, day + timedelta(days=6)) if name == WEEK else day
            await self.gamification.grant_bonus(
                user, profile, activity_type=CHEST_TYPE, activity_ref=chest_ref(day, name), xp=xp, day=event_day)
            given[name] = opened[chest_ref(day, name)] = xp
        if fresh and chest != WEEK:
            _keep(profile, {**marks, day.isoformat(): [
                name for name in marks[day.isoformat()] if name not in fresh]})
        rewards = [{"type": "xp", "value": given[name]} if given[name] else {"type": "freeze", "value": 1}
                   for name in CHESTS[chest]]
        snapshot = await self.gamification.snapshot(
            user, profile=profile, awarded_xp=sum(given[name] for name in fresh), duplicate=not fresh,
            activity_date=today)
        month = day.isoformat()[:7]
        badge = {*self._of_month(opened, month)[MONTH_CHESTS - 1:MONTH_CHESTS]} & {
            chest_ref(day, name) for name in CHESTS[chest]}
        return {
            **snapshot,
            "ok": True,
            "chest": chest,
            "day": day.isoformat(),
            "rewards": rewards,
            # The month badge, told with the chest that brought it.
            "badge": month if badge else None,
            "quests": await self._view(user, profile, now),
        }

    async def _week_is_ready(self, user, profile, monday: date, now: datetime) -> bool:
        day = self.gamification._local_day(profile.timezone_offset_minutes, now)
        opened = await self._opened_around(user.id, profile, day)
        week = await self._week(user, profile, day, opened, lambda end: 0, now)
        return week["start"] == monday.isoformat() and week["chest"] == READY
