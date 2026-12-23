"""A friend in the Panda's place: the week two friends study together
(openspec/changes/course-friends, course-friend-quest).

Only Quests shows it (`CourseQuestsService`), and only to a learner who has both
Friends and Quests. This module decides who can study together, keeps the offer
and its answer, and sends the one reminder a day. The shared progress is a sum of
study XP between the same two moments for both, so nothing is counted twice.

What the other person must not learn is never an error: a declined offer keeps
waiting, and a friend who cannot start one is only not in the list.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import and_, case, func, or_, select, update

from app.db.models.course_friend_quest import CourseFriendQuest as Quest
from app.db.models.course_friendship import CourseFriendship as Pair
from app.db.models.course_miniapp_profile import CourseMiniAppProfile as Profile
from app.db.models.course_xp_event import CourseXpEvent as Xp
from app.db.models.smart_reminder import SmartReminderJob, SmartReminderPreference
from app.db.models.user import User
from app.services import course_friends_service as friends
from app.services.course_gamification_service import CourseGamificationService
from app.services.course_miniapp_profile_service import CourseMiniAppProfileService
from app.services.course_notification_service import CourseNotificationService, local_day_dedupe
from app.services.learning_signals import LEARNING_ACTIVITY_TYPES
from app.services.monitoring.backend import report_server_failure
from app.services.notification_i18n import notification_message
from app.services.smart_reminder_policy import _quiet
from app.services.study_time import local_now

logger = logging.getLogger(__name__)

OFFERED, ACTIVE, DECLINED, ENDED = "offered", "active", "declined", "ended"
WEEK = timedelta(days=7)
# With less time left nobody is asked to start: the goal could not be reached.
MIN_LEFT = timedelta(hours=24)
# The same friend is not asked again so soon after a "no".
ASK_AGAIN = timedelta(days=7)
# The goal: a little above what the two usually study, for the days that are left.
GOAL_FLOOR, GOAL_CAP, GOAL_STRETCH = 150, 800, 1.1
PACE_WEEKS, PACE_LOOKBACK_WEEKS, NEWCOMER_WEEK_XP = 4, 12, 100
# A friend's reminder: ready lines only, never a text of the learner's own.
LINES = ("go", "together", "great", "waiting")
KEY_OFFER, KEY_STARTED, KEY_NUDGE = "friend_quest_offer", "friend_quest_started", "friend_nudge"
NIGHT = (time(22), time(8))
NEAR_STUDY_REMINDER = timedelta(hours=3)


class FriendQuestError(RuntimeError):
    def __init__(self, code: str = "friend_quest_unavailable", status_code: int = 409):
        super().__init__(code)
        self.code = code
        self.status_code = status_code


@dataclass(frozen=True)
class _Learner:
    """What decides whether somebody can start a week with a friend."""

    monday: date
    ends_at: datetime  # when this learner's own week ends
    free: bool


def _aware(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def is_open(settings_obj, user) -> bool:
    from app.services.course_quests_service import is_open as quests_open

    return friends.is_open(settings_obj, user) and quests_open(settings_obj, user.id)


def week_of(quest: Quest, offset_minutes: int | None) -> date:
    """The learner's own Monday of the week the quest belongs to."""
    last = CourseGamificationService._local_day(offset_minutes or 0, _aware(quest.ends_at) - timedelta(seconds=1))
    return CourseGamificationService._week_start(last)


class FriendQuests:
    def __init__(self, session, settings_obj, *, clock=lambda: datetime.now(timezone.utc)):
        self.session = session
        self.settings = settings_obj
        self.clock = clock
        self.friends = friends.CourseFriendsService(session, settings_obj, clock=clock)

    # --------------------------------------------------------------- reads

    async def weeks(self, user, now: datetime) -> list[Quest]:
        """This learner's started quests that run now or ended within the last week, oldest first."""
        if not is_open(self.settings, user):
            return []
        return list((await self.session.execute(select(Quest).where(
            self._mine(user.id), Quest.status == ACTIVE, Quest.ends_at > now - WEEK,
        ).order_by(Quest.ends_at))).scalars())

    async def shares(self, quest: Quest) -> dict[int, int]:
        rows = await self.session.execute(select(Xp.user_id, func.sum(Xp.xp)).where(
            Xp.user_id.in_((quest.user_low_id, quest.user_high_id)), Xp.activity_type.in_(LEARNING_ACTIVITY_TYPES),
            Xp.created_at >= quest.accepted_at, Xp.created_at < quest.ends_at,
        ).group_by(Xp.user_id))
        return {user_id: int(xp or 0) for user_id, xp in rows.all()}

    async def view(self, user, quest: Quest, now: datetime) -> dict:
        """Both shares, the friend, and whether the goal is reached by both of them."""
        other_id, xp = quest.other_id(user.id), await self.shares(quest)
        me, mate = xp.get(user.id, 0), xp.get(other_id, 0)
        full = me + mate >= quest.goal
        complete = full and me > 0 and mate > 0
        card = (await self.friends.friend_cards(user.id, [other_id])).get(other_id) or {}
        return {
            "goal": quest.goal, "me": me, "complete": complete,
            "seconds_left": max(0, int((_aware(quest.ends_at) - now).total_seconds())),
            "ends_at": _aware(quest.ends_at).isoformat(),
            "friend": {
                **{key: card.get(key) for key in ("person_ref", "name", "avatar_key", "studied_today")}, "xp": mate,
                "can_nudge": (not complete and _aware(quest.ends_at) > now and not card.get("studied_today")
                              and await self._can_nudge(quest, other_id, now)),
            },
        }

    async def offers(self, user, now: datetime) -> dict | None:
        """Beside the learner's own week: who asks, whom the learner asked, and whether anybody can be asked."""
        if not is_open(self.settings, user):
            return None
        people, rows, busy = await self._around(user.id, now)
        if len(people) < 2:
            return None
        mine = next((row for row in rows if row.offered_by_id == user.id and row.status in (OFFERED, DECLINED)
                     and self._live(row, now)), None)
        asking = [row.other_id(user.id) for row in rows if row.status == OFFERED and row.offered_by_id != user.id
                  and self._live(row, now) and self._can_start(people, busy, user.id, row.other_id(user.id), now)]
        waiting = mine.other_id(user.id) if mine and people[user.id].free else None
        cards = await self.friends.friend_cards(user.id, [*asking, *([waiting] if waiting else [])])
        goals = await self._goals(people, user.id, asking, now) if asking else {}
        return {
            "can_offer": waiting is None and bool(self._askable(people, rows, busy, user.id, now)),
            "waiting": cards.get(waiting),
            "invites": [{**cards[other_id], "goal": goals[other_id]} for other_id in asking if other_id in cards],
        }

    # ------------------------------------------------------------ commands

    async def partners(self, user) -> list[dict]:
        self._require_open(user)
        now = self.clock()
        people, rows, busy = await self._around(user.id, now)
        found = self._askable(people, rows, busy, user.id, now) if user.id in people else []
        cards = await self.friends.friend_cards(user.id, found)
        return sorted(cards.values(), key=lambda row: (not row["studied_today"], -row["weekly_xp"], row["name"]))

    async def act(self, user, action: str, *, person_ref: str | None = None, line: str | None = None) -> dict:
        """One command. The answer says whom to remind (`nudge`), which the caller sends after the commit."""
        self._require_open(user)
        me = user.id
        if action in ("cancel", "nudge"):
            other_id = await self._other_of(me, action)
        else:
            other_id = await self.friends.friend_by_ref(me, person_ref)
        if other_id is None:
            raise FriendQuestError()
        await self.friends._lock(me, other_id)
        now = self.clock()
        people, rows, busy = await self._around(me, now)
        rows = [row for row in rows if me in (row.user_low_id, row.user_high_id)]
        row = next((row for row in rows if row.other_id(me) == other_id and self._live(row, now, left=timedelta(0))),
                   None)
        result: dict = {}
        if action == "offer":
            if row is not None and row.status == OFFERED and row.offered_by_id == other_id:
                action = "accept"  # they asked first
            else:
                await self._offer(me, other_id, people, rows, busy, row, now)
        if action == "accept":
            await self._accept(me, other_id, people, busy, row, now)
            result["started"] = (await self.friends.friend_cards(me, [other_id])).get(other_id)
        elif action == "decline":
            if row is None or row.status != OFFERED or row.offered_by_id != other_id:
                raise FriendQuestError()
            row.status, row.declined_at = DECLINED, now
        elif action == "cancel":
            row.status = ENDED
        elif action == "nudge":
            if row is None or row.status != ACTIVE or not await self._may_nudge(user, row, other_id, now):
                raise FriendQuestError("friend_nudge_unavailable")
            row.set_nudged(other_id, await self._local_day(other_id, now))
            await self._notice(other_id, f"{KEY_NUDGE}_{line}", now, dedupe=KEY_NUDGE)
            result["nudge"] = other_id
        await self.session.flush()
        return result

    async def _offer(self, me, other_id, people, rows, busy, row, now) -> None:
        if (other_id not in self._askable(people, rows, busy, me, now)
                or any(old.offered_by_id == me and old.status in (OFFERED, DECLINED) and self._live(old, now)
                       for old in rows)):
            raise FriendQuestError()
        if row is None:
            row = Quest(user_low_id=min(me, other_id), user_high_id=max(me, other_id))
            self.session.add(row)
        row.status, row.offered_by_id, row.offered_at = OFFERED, me, now
        row.declined_at = row.accepted_at = row.goal = None
        row.ends_at = min(people[me].ends_at, people[other_id].ends_at)
        await self._notice(other_id, KEY_OFFER, now)

    async def _accept(self, me, other_id, people, busy, row, now) -> None:
        if (row is None or row.status != OFFERED or row.offered_by_id != other_id
                or not self._live(row, now) or not self._can_start(people, busy, me, other_id, now)):
            raise FriendQuestError()
        row.goal = (await self._goals(people, me, [other_id], now))[other_id]
        row.status, row.accepted_at = ACTIVE, now
        # Each of the two has one quest at a time: their other questions to friends are withdrawn.
        await self.session.flush()
        await self.session.execute(update(Quest).where(
            Quest.offered_by_id.in_((me, other_id)), Quest.status.in_((OFFERED, DECLINED)), Quest.ends_at > now,
        ).values(status=ENDED).execution_options(synchronize_session="fetch"))
        await self._notice(other_id, KEY_STARTED, now)

    # --------------------------------------------------------------- rules

    async def _around(self, me: int, now: datetime) -> tuple[dict[int, _Learner], list[Quest], set[int]]:
        """The learner and the friends who take part in friend quests, their quests, and who is in one now."""
        pairs = (await self.session.execute(select(Pair.user_low_id, Pair.user_high_id).where(
            or_(Pair.user_low_id == me, Pair.user_high_id == me), Pair.status == friends.FRIENDS,
        ))).all()
        ids = {me, *(uid for pair in pairs for uid in pair if friends.enabled_for(self.settings, uid))}
        if len(ids) < 2:
            return {}, [], set()
        from app.services.course_quests_service import CHEST_TYPE, chest_ref, is_open as quests_open, panda_week_is_full

        profiles = {profile.user_id: profile for profile in (await self.session.execute(
            select(Profile).join(User, User.id == Profile.user_id).where(
                Profile.user_id.in_(ids), Profile.friends_enabled.is_(True), Profile.friend_quests_enabled.is_(True),
                func.lower(func.coalesce(User.status, "")) != "blocked",
            ))).scalars() if quests_open(self.settings, profile.user_id)}
        if me not in profiles:
            return {}, [], set()
        days = {uid: CourseGamificationService._local_day(profile.timezone_offset_minutes, now)
                for uid, profile in profiles.items()}
        mondays = {uid: CourseGamificationService._week_start(day) for uid, day in days.items()}
        facts: dict[tuple[int, date], tuple] = {}
        for uid, week, *found in (await self.session.execute(
            select(Xp.user_id, Xp.week_start, func.sum(Xp.xp),
                   func.sum(case((Xp.activity_type.in_(LEARNING_ACTIVITY_TYPES), 1), else_=0)),
                   func.sum(case((and_(Xp.activity_type == CHEST_TYPE, Xp.activity_ref.in_(
                       {chest_ref(monday, "week") for monday in mondays.values()})), 1), else_=0)))
            .where(Xp.user_id.in_(profiles), Xp.week_start.in_(set(mondays.values())))
            .group_by(Xp.user_id, Xp.week_start)
        )).all():
            facts[uid, week] = tuple(int(value or 0) for value in found)
        people = {}
        for uid, profile in profiles.items():
            xp, studied, opened = facts.get((uid, mondays[uid]), (0, 0, 0))
            offset = timedelta(minutes=max(-720, min(840, int(profile.timezone_offset_minutes or 0))))
            ends_at = datetime.combine(mondays[uid] + WEEK, datetime.min.time(), tzinfo=timezone.utc) - offset
            # Studied this week, and this week's chest is still to be earned.
            people[uid] = _Learner(mondays[uid], ends_at, bool(
                studied and not opened and not panda_week_is_full(profile, xp, days[uid])))
        rows = list((await self.session.execute(select(Quest).where(
            or_(Quest.user_low_id.in_(people), Quest.user_high_id.in_(people)), Quest.status != ENDED,
            or_(Quest.ends_at > now, Quest.declined_at > now - ASK_AGAIN),
        ).order_by(Quest.id).execution_options(populate_existing=True))).scalars())
        # A "no" stays a "no" after the sender has taken the offer back.
        rows += list((await self.session.execute(select(Quest).where(
            self._mine(me), Quest.status == ENDED, or_(Quest.ends_at > now, Quest.declined_at > now - ASK_AGAIN),
        ).order_by(Quest.id).execution_options(populate_existing=True))).scalars())
        busy = {uid for row in rows if row.status == ACTIVE and _aware(row.ends_at) > now
                for uid in (row.user_low_id, row.user_high_id)}
        return people, rows, busy

    @staticmethod
    def _live(row: Quest, now: datetime, *, left: timedelta = MIN_LEFT) -> bool:
        return _aware(row.ends_at) - now > left

    def _can_start(self, people, busy: set[int], me: int, other_id: int, now: datetime) -> bool:
        a, b = people.get(me), people.get(other_id)
        return bool(a and b and a.free and b.free and not busy & {me, other_id}
                    and min(a.ends_at, b.ends_at) - now >= MIN_LEFT)

    def _askable(self, people, rows, busy: set[int], me: int, now: datetime) -> list[int]:
        """Friends who can be asked now. Who already asks this learner is answered, not asked."""
        out = {row.other_id(me) for row in rows if me in (row.user_low_id, row.user_high_id) and (
            row.offered_by_id == me and row.declined_at is not None and _aware(row.declined_at) > now - ASK_AGAIN
            or row.offered_by_id != me and row.status == OFFERED and self._live(row, now))}
        return [uid for uid in people if uid != me and uid not in out and self._can_start(people, busy, me, uid, now)]

    async def _goals(self, people, me: int, others: list[int], now: datetime) -> dict[int, int]:
        """The usual week of each: the average of the last four weeks with study XP, else a newcomer's."""
        ids = {me, *others}
        rows = (await self.session.execute(
            select(Xp.user_id, Xp.week_start, func.sum(Xp.xp)).where(
                Xp.user_id.in_(ids), Xp.activity_type.in_(LEARNING_ACTIVITY_TYPES),
                Xp.week_start >= min(people[uid].monday for uid in ids) - PACE_LOOKBACK_WEEKS * WEEK,
            ).group_by(Xp.user_id, Xp.week_start).order_by(Xp.week_start.desc()))).all()
        pace = {}
        for uid in ids:
            weeks = [int(xp) for owner, week, xp in rows if owner == uid and week < people[uid].monday][:PACE_WEEKS]
            pace[uid] = sum(weeks) / len(weeks) if weeks else NEWCOMER_WEEK_XP
        goals = {}
        for uid in others:
            left = (min(people[me].ends_at, people[uid].ends_at) - now) / WEEK
            goals[uid] = max(GOAL_FLOOR, min(GOAL_CAP, round(GOAL_STRETCH * (pace[me] + pace[uid]) * left / 10) * 10))
        return goals

    async def _other_of(self, me: int, action: str) -> int | None:
        """Who the learner's own offer or running quest is with."""
        now = self.clock()
        mine = and_(Quest.offered_by_id == me, Quest.status.in_((OFFERED, DECLINED))) if action == "cancel" else (
            Quest.status == ACTIVE)
        row = (await self.session.execute(select(Quest).where(
            self._mine(me), mine, Quest.ends_at > now).order_by(Quest.id.desc()).limit(1))).scalar_one_or_none()
        return row.other_id(me) if row is not None else None

    @staticmethod
    def _mine(me: int):
        return or_(Quest.user_low_id == me, Quest.user_high_id == me)

    def _require_open(self, user) -> None:
        if not is_open(self.settings, user):
            raise FriendQuestError("friends_disabled", 404)

    # ------------------------------------------------------------ reminder

    async def _local_day(self, user_id: int, now: datetime) -> date:
        offset = await self.session.scalar(select(Profile.timezone_offset_minutes).where(Profile.user_id == user_id))
        return CourseGamificationService._local_day(offset or 0, now)

    async def _may_nudge(self, user, quest: Quest, other_id: int, now: datetime) -> bool:
        return bool((await self.view(user, quest, now))["friend"]["can_nudge"])

    async def _can_nudge(self, quest: Quest, other_id: int, now: datetime) -> bool:
        """Once per the friend's own day, only with their switch on and a way to reach them."""
        from app.services.notification_delivery_service import NotificationDeliveryService

        profile = await self.session.scalar(select(Profile).where(Profile.user_id == other_id))
        if profile is None or not profile.friend_reminders_enabled:
            return False
        if quest.nudged_on(other_id) == CourseGamificationService._local_day(profile.timezone_offset_minutes, now):
            return False
        other = await self.session.get(User, other_id)
        return other is not None and await NotificationDeliveryService(self.session, self.settings).reachable(other)

    async def _notice(self, user_id: int, key: str, now: datetime, *, dedupe: str | None = None) -> None:
        """One inbox notice of a kind per local day; it names nobody and sends nothing by itself."""
        user = await self.session.get(User, user_id)
        lang = user.language if user.language in ("uz", "ru", "tj") else "ru"
        await CourseNotificationService(self.session).record(
            user, key=key, lang=lang, source="course_friends", pwa_push_suppressed=True,
            title=notification_message("course.title." + key, lang),
            body=notification_message("course.body." + key, lang),
            dedupe_key=local_day_dedupe(dedupe or key, await self._local_day(user_id, now)))


async def outside_quiet_time(session, user_id: int, now: datetime) -> bool:
    """Whether a friend's reminder may ring: the learner's switches, quiet hours, no study reminder close by."""
    profile = await session.scalar(select(Profile).where(Profile.user_id == user_id))
    wants = await session.get(SmartReminderPreference, user_id)
    if profile is None or not profile.notifications_enabled or not profile.friend_reminders_enabled:
        return False
    if wants is not None and (wants.master_enabled is False or wants.pause_until and _aware(wants.pause_until) > now):
        return False
    local = local_now(profile.timezone_offset_minutes, now)
    own = wants is not None and wants.quiet_start is not None and wants.quiet_end is not None
    if _quiet(local.time(), *((wants.quiet_start, wants.quiet_end) if own else NIGHT)):
        return False
    if wants is not None and wants.manual_time_local is not None:
        due = local.replace(hour=wants.manual_time_local.hour, minute=wants.manual_time_local.minute, second=0)
        if any(abs(due + timedelta(days=shift) - local) < NEAR_STUDY_REMINDER for shift in (-1, 0, 1)):
            return False
    return await session.scalar(select(SmartReminderJob.id).where(
        SmartReminderJob.user_id == user_id, SmartReminderJob.state.not_in(("shadow", "cancelled", "expired")),
        SmartReminderJob.scheduled_at > now - NEAR_STUDY_REMINDER,
        SmartReminderJob.scheduled_at < now + NEAR_STUDY_REMINDER).limit(1)) is None


async def ring(session_factory, settings_obj, bot, user_id: int, line: str, *, now: datetime | None = None) -> str | None:
    """After the commit: the phone or Telegram copy of a friend's reminder, now or never."""
    from app.bot.keyboards.course_miniapp import quests_miniapp_keyboard
    from app.services.notification_delivery_service import NotificationDeliveryService, TelegramNotice

    try:
        async with session_factory() as session:
            if not await outside_quiet_time(session, user_id, now or datetime.now(timezone.utc)):
                return None
            user = await session.get(User, user_id)
            lang = user.language if user.language in ("uz", "ru", "tj") else "ru"
            title, body = (notification_message(f"course.{part}.{KEY_NUDGE}_{line}", lang) for part in ("title", "body"))
            outcome = await NotificationDeliveryService(session, settings_obj).deliver(
                bot, user, key=KEY_NUDGE, lang=lang, reason=KEY_NUDGE, title=title, body=body, action="course",
                telegram=TelegramNotice(text=f"{title}\n{body}", reply_markup=quests_miniapp_keyboard(lang)))
            await session.commit()
            return outcome
    except Exception:  # The notice in the app is already there.
        logger.warning("A friend's reminder could not be sent")
        report_server_failure("friends", "server_exception", "friends_nudge")
        return None
