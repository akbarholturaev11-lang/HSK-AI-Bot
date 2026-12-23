"""Course friends: two learners who both agreed to see each other's study.

The one place that decides who is a friend (openspec/changes/course-friends).
A learner is named to clients only by `challenge_ref`, resolved among people
the caller may see. Nothing here changes a referral or XP: referral rows are only
read, to show who came by whose invitation. A block also ends the challenges that
wait between the two.

What the other person must not learn is never an error: a declined request, a
block and a switched-off Friends all look like a request nobody answered yet.
So does a request from the rating to a child (`learner_age`): only an exact code
or an invitation reaches one. While an age is unknown, a request from the rating
waits: the learner sees that there is one, and who asked after telling the age.
"""
from __future__ import annotations

import asyncio
import hmac
import logging
from functools import lru_cache
from datetime import date, datetime, timedelta, timezone

import segno
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramForbiddenError
from sqlalchemy import and_, delete, func, or_, select, union_all, update

from app.db.models.course_challenge import HIDDEN, CourseChallenge
from app.db.models.course_friend_quest import CourseFriendQuest as Quest
from app.db.models.course_friendship import CourseFriendship as Pair
from app.db.models.course_miniapp_profile import CourseMiniAppProfile as Profile
from app.db.models.course_xp_event import CourseXpEvent
from app.db.models.referral import Referral
from app.db.models.smart_reminder import SmartReminderPreference
from app.db.models.user import User
from app.repositories.referral_repo import referral_owner_clause, referral_user_join
from app.repositories.user_repo import UserRepository
from app.services.course_gamification_service import CourseGamificationService
from app.services.course_miniapp_profile_service import CourseMiniAppProfileService
from app.services.course_notification_service import (
    KEY_FRIEND_ACCEPTED, KEY_FRIEND_REQUEST, CourseNotificationService, local_day_dedupe,
)
from app.services.learner_age import alias, is_child, protected_until
from app.services.learner_ref import challenge_ref
from app.services.learning_signals import LEARNING_ACTIVITY_TYPES
from app.services.monitoring.backend import report_server_failure
from app.services.notification_i18n import notification_message
from app.services.referral_service import public_friend_url
from app.services.user_access_state_service import UserAccessState, UserAccessStateService

logger = logging.getLogger(__name__)

MAX_FRIENDS = 50
MAX_OPEN_REQUESTS = 20
MAX_REQUESTS_PER_DAY = 20
REQUEST_LIFETIME = timedelta(days=14)
REQUEST_WINDOW = timedelta(hours=24)
# A row that is neither a friendship nor a block is kept this long, which is
# also how far back the owner's numbers about requests can reach.
ENDED_RETENTION = timedelta(days=30)
# People of one state in one answer: incoming requests have no limit of their own.
MAX_PEOPLE_PER_STATE = 50
# How long after an empty answer a Telegram profile is looked at again.
AGE_RECHECK = timedelta(days=30)
# Ages a learner can tell; anything else is a slip of the finger.
YOUNGEST, OLDEST = 3, 110
# Newest invited people, as in the invite list of the clients.
MAX_INVITED = 30

PENDING, FRIENDS, ENDED = "pending", "friends", "ended"
# What the caller sees of another learner, in the order of the list.
NONE, ASKED, ASKS_YOU, FRIEND, BLOCKED, SELF = "none", "asked", "asks_you", "friend", "blocked", "self"
LIST_ORDER = (ASKS_YOU, FRIEND, ASKED, BLOCKED)
# How a person is connected to the caller by an invitation; next to the state.
INVITER = "inviter"


class FriendsError(RuntimeError):
    def __init__(self, code: str, status_code: int = 409):
        super().__init__(code)
        self.code = code
        self.status_code = status_code


def _aware(value: datetime | None) -> datetime | None:
    return value.replace(tzinfo=timezone.utc) if value is not None and value.tzinfo is None else value


def _allowlist(settings_obj) -> frozenset[int]:
    raw = str(getattr(settings_obj, "COURSE_FRIENDS_ALLOWLIST", "") or "")
    return frozenset(int(part) for part in raw.replace(" ", "").split(",") if part.isdecimal())


def open_to_everyone(settings_obj) -> bool:
    return getattr(settings_obj, "COURSE_FRIENDS_ENABLED", False) is True


def enabled_for(settings_obj, user_id: int) -> bool:
    return open_to_everyone(settings_obj) or int(user_id) in _allowlist(settings_obj)


def is_open(settings_obj, user) -> bool:
    """Whether this learner has Friends at all; False looks like today's app."""
    return (enabled_for(settings_obj, user.id)
            and UserAccessStateService.classify(user) != UserAccessState.BLOCKED)


def link_open(settings_obj) -> bool:
    """Whether anybody can use a friend link: opened, or being tested."""
    return open_to_everyone(settings_obj) or bool(_allowlist(settings_obj))


def add_rating_refs(result: dict, user, settings_obj) -> dict:
    """Name the people of a web rating for the friends commands.

    Without the feature the payload stays exactly as it was. Android rows have
    carried the same reference since challenges.
    """
    if is_open(settings_obj, user):
        secret = str(getattr(settings_obj, "DESKTOP_AUTH_SIGNING_SECRET", "") or "")
        for row in result.get("leaderboard") or []:
            # A row that is already named, and may have lost its ids, stays as it is.
            row.setdefault("challenge_ref", challenge_ref(row.get("telegram_id"), secret, user_id=row.get("user_id")))
    return result


@lru_cache(maxsize=512)
def qr_rows(text: str) -> tuple[str, ...]:
    """A QR code as rows of 0 and 1, without the quiet zone; each client draws it."""
    code = segno.make(text, error="m", micro=False, boost_error=False)
    return tuple("".join(str(int(bool(cell))) for cell in row) for row in code.matrix)


def _request_open(pair: Pair, now: datetime) -> bool:
    asked_at = _aware(pair.requested_at)
    return asked_at is not None and asked_at > now - REQUEST_LIFETIME


def state_for(pair: Pair | None, me: int, *, other_on: bool, now: datetime) -> str:
    """What `me` sees. `other_on` is the other learner's Friends switch."""
    if pair is None:
        return NONE
    if pair.blocked_by(me):
        return BLOCKED
    mine = pair.requested_by_id == me
    if pair.status == FRIENDS:
        if other_on:
            return FRIEND
        # The other one switched Friends off: it looks like a removal, and a
        # new request looks sent. The friendship itself is kept.
        asked_again = mine and _aware(pair.requested_at) > _aware(pair.accepted_at)
        return ASKED if asked_again and _request_open(pair, now) else NONE
    if pair.status == PENDING and _request_open(pair, now):
        if mine:
            return ASKED
        if other_on and pair.declined_at is None:
            return ASKS_YOU
    return NONE


def _waits_for_age(pair: Pair, user) -> bool:
    """A stranger asked from the rating and nobody knows yet whether `user` is a child."""
    return user.child_until is None and pair.source == "rating" and pair.requested_by_id != user.id


async def blocked_ids(session, settings_obj, user_id: int) -> set[int]:
    """Whom this learner blocked. Nobody while Friends is closed: then nothing could be unblocked."""
    if not enabled_for(settings_obj, user_id):
        return set()
    return set((await session.execute(union_all(
        select(Pair.user_high_id).where(Pair.user_low_id == user_id, Pair.low_blocked_at.is_not(None)),
        select(Pair.user_low_id).where(Pair.user_high_id == user_id, Pair.high_blocked_at.is_not(None)),
    ))).scalars())


async def has_blocked(session, settings_obj, user_id: int, other_id: int) -> bool:
    if not enabled_for(settings_obj, user_id):
        return False
    pair = await session.scalar(select(Pair).where(
        Pair.user_low_id == min(user_id, other_id), Pair.user_high_id == max(user_id, other_id)))
    return pair is not None and pair.blocked_by(user_id)


async def _save_ages(session, ages: dict[int, date], now: datetime) -> None:
    """Keep ages that were unknown; requests from the rating to a child stop, and the senders cannot tell.

    The caller holds the rows of these learners.
    """
    for user_id, until in ages.items():
        await session.execute(update(User).where(User.id == user_id, User.child_until.is_(None))
                              .values(child_until=until))
        if is_child(until, now):
            await session.execute(update(Pair).where(
                CourseFriendsService._mine(user_id), Pair.status == PENDING, Pair.requested_by_id != user_id,
                Pair.source == "rating", Pair.declined_at.is_(None)).values(declined_at=now, updated_at=now))


async def end_quests(session, user_id: int, other_id: int | None = None) -> None:
    """Offers and quests of this learner stop for both, without a reason: all, or those with one person."""
    mine = or_(Quest.user_low_id == user_id, Quest.user_high_id == user_id) if other_id is None else and_(
        Quest.user_low_id == min(user_id, other_id), Quest.user_high_id == max(user_id, other_id))
    await session.execute(update(Quest).where(mine, Quest.status != ENDED)
                          .values(status=ENDED).execution_options(synchronize_session="fetch"))


async def purge_old_quests(session, *, now: datetime) -> None:
    await session.execute(delete(Quest).where(Quest.ends_at < now - ENDED_RETENTION))


class CourseFriendsService:
    def __init__(self, session, settings_obj, *, clock=lambda: datetime.now(timezone.utc)):
        self.session = session
        self.settings = settings_obj
        self.secret = str(getattr(settings_obj, "DESKTOP_AUTH_SIGNING_SECRET", "") or "")
        self.clock = clock

    # ------------------------------------------------------------- commands

    async def overview(self, user) -> dict:
        if not is_open(self.settings, user):
            return {"ok": True, "enabled": False}
        await UserRepository(self.session).ensure_referral_code(user)
        link = public_friend_url(self.settings, user.referral_code)
        on = await self._friends_on(user.id)
        people, waiting = await self._people(user) if on else ([], 0)
        return {
            "ok": True, "enabled": True, "friends_on": on,
            "rating_add": not self._child(user),
            # The client asks for the birth year only before adding somebody from
            # the rating, or when requests from there wait for it.
            "age_needed": user.child_until is None, "waiting": waiting,
            # The invite menu is for new people too, so it stays while Friends is off.
            "invite": {"code": user.referral_code, "link": link, "qr": list(qr_rows(link))},
            "people": people,
            **await self._quest_switches(user),
        }

    async def _quest_switches(self, user) -> dict:
        """Only a learner who has Quests has the two switches of friend quests."""
        from app.services.course_quests_service import is_open as quests_open

        if not quests_open(self.settings, user.id):
            return {}
        row = (await self.session.execute(select(
            Profile.friend_quests_enabled, Profile.friend_reminders_enabled).where(Profile.user_id == user.id))).first()
        return {"quests_on": row is None or row[0], "reminders_on": row is None or row[1]}

    async def person(self, user, *, person_ref: str | None = None, code: str | None = None) -> dict:
        await self._require_on(user)
        other_id = await self._resolve(user, person_ref=person_ref, code=code)
        return {"ok": True, "person": await self._person(user, other_id, by_code=bool(code))}

    async def action(self, user, *, action: str, person_ref: str | None = None, code: str | None = None) -> dict:
        self._require_open(user)
        me = user.id
        other_id = await self._resolve(user, person_ref=person_ref, code=code)
        if other_id == me:
            raise FriendsError("friend_self")
        await self._lock(me, other_id)
        if not await self._friends_on(me):
            raise FriendsError("friends_off")
        pair = await self._pair(me, other_id, lock=True)
        other_on = await self._friends_on(other_id)
        if action == "add":
            await self._add(pair, user, other_id, other_on=other_on,
                            source="link" if code or other_id in await self._invites(user) else "rating")
        elif pair is not None or action == "block":
            {"remove": self._remove, "block": self._block, "unblock": self._unblock}[action](
                pair, me, other_id, other_on=other_on)
            if action == "block":
                await self._end_challenges(me, other_id)
            if action in ("remove", "block"):
                await end_quests(self.session, me, other_id)
        await self.session.flush()
        return {"ok": True, "person": await self._person(user, other_id, by_code=bool(code))}

    async def set_friends_on(self, user, friends_on: bool) -> dict:
        self._require_open(user)
        # Takes the learner's own row lock, so an action never runs half before
        # and half after the switch.
        profile = await CourseMiniAppProfileService(self.session).get_or_create(user.id)
        profile.friends_enabled = bool(friends_on)
        if not friends_on:
            await end_quests(self.session, user.id)
        await self.session.flush()
        return {"ok": True, "friends_on": profile.friends_enabled}

    async def set_quest_switch(self, user, *, quests_on: bool | None = None, reminders_on: bool | None = None) -> dict:
        """Friend quests, or the reminders friends send; neither changes a study reminder."""
        self._require_open(user)
        profile = await CourseMiniAppProfileService(self.session).get_or_create(user.id)
        if quests_on is not None:
            profile.friend_quests_enabled = quests_on
            if not quests_on:
                await end_quests(self.session, user.id)
        if reminders_on is not None:
            profile.friend_reminders_enabled = reminders_on
        await self.session.flush()
        return {"ok": True, "quests_on": profile.friend_quests_enabled,
                "reminders_on": profile.friend_reminders_enabled}

    async def tell_birth_year(self, user, birth_year: int) -> dict:
        """The learner's own answer. It counts once, so a second try lifts nothing; the year is not kept."""
        self._require_open(user)
        now = self.clock()
        if not YOUNGEST <= now.year - birth_year <= OLDEST:
            raise FriendsError("friend_age_invalid", 422)
        await self.session.refresh(user, ["child_until"], with_for_update={"key_share": True})
        if user.child_until is None:
            zone = await self.session.scalar(select(SmartReminderPreference.timezone_name).where(
                SmartReminderPreference.user_id == user.id))
            await _save_ages(self.session, {user.id: protected_until(birth_year, zone, now.date())}, now)
            await self.session.refresh(user, ["child_until"])
        return {"ok": True, "age_needed": False, "rating_add": not self._child(user)}

    # --------------------------------------------------------- transitions

    async def _add(self, pair: Pair | None, user, other_id: int, *, other_on: bool, source: str) -> None:
        now, me = self.clock(), user.id
        state = state_for(pair, me, other_on=other_on, now=now)
        if state == BLOCKED:
            raise FriendsError("friend_blocked_by_you")
        # A child is reached only by a code or an invitation, or by answering one.
        linked = source == "link" or (pair is not None and pair.requested_by_id == other_id
                                      and pair.source == "link" and _request_open(pair, now))
        to_child = await self._is_child(other_id)
        # An earlier request from the rating never reached the child; this one does.
        first_link = (linked and to_child and pair is not None and pair.status != FRIENDS
                      and pair.requested_by_id == me and pair.source == "rating")
        if state == FRIEND or state == ASKED and not first_link:
            return
        if not linked and user.child_until is None:
            raise FriendsError("friend_age_needed")
        if not linked and self._child(user):
            raise FriendsError("friend_link_only")
        if await self._count_friends(me) >= MAX_FRIENDS:
            raise FriendsError("friend_limit")
        reachable = other_on and not (pair is not None and pair.blocked_by(other_id)) and (linked or not to_child)
        if (pair is not None and reachable and pair.status == PENDING
                and pair.requested_by_id == other_id and _request_open(pair, now)):
            # They asked first, also when this learner had declined it.
            if await self._count_friends(other_id) >= MAX_FRIENDS:
                raise FriendsError("friend_limit")
            pair.status, pair.accepted_at, pair.declined_at = FRIENDS, now, None
            await self._notify(other_id, KEY_FRIEND_ACCEPTED, now)
            return
        # Asking again after a cancel is the same request: it neither wakes a
        # declined one nor counts as a new one.
        same = (not first_link and pair is not None and pair.status == ENDED and pair.requested_by_id == me
                and pair.accepted_at is None and _request_open(pair, now))
        if await self._count_requests(me, status=PENDING, since=now - REQUEST_LIFETIME) >= MAX_OPEN_REQUESTS or (
                not same and await self._count_requests(me, since=now - REQUEST_WINDOW) >= MAX_REQUESTS_PER_DAY):
            raise FriendsError("friend_request_limit")
        if pair is None:
            pair = Pair(user_low_id=min(me, other_id), user_high_id=max(me, other_id), status=PENDING)
            self.session.add(pair)
        if not same:
            pair.requested_by_id, pair.requested_at, pair.source = me, now, source
            pair.declined_at = None
        if pair.status == FRIENDS:
            return  # The other one is switched off; see `state_for`.
        pair.status, pair.accepted_at = PENDING, None
        if not reachable:
            pair.declined_at = pair.declined_at or now
        elif not same:
            await self._notify(other_id, KEY_FRIEND_REQUEST, now)

    async def _notify(self, user_id: int, key: str, now: datetime) -> None:
        """One inbox notice of a kind per local day: no push, and nothing about the other learner."""
        user, offset = (await self.session.execute(
            select(User, Profile.timezone_offset_minutes)
            .outerjoin(Profile, Profile.user_id == User.id).where(User.id == user_id))).one()
        lang = user.language if user.language in ("uz", "ru", "tj") else "ru"
        await CourseNotificationService(self.session).record(
            user, key=key, lang=lang, source="course_friends", pwa_push_suppressed=True,
            title=notification_message("course.title." + key, lang),
            body=notification_message("course.body." + key, lang),
            dedupe_key=local_day_dedupe(key, CourseGamificationService._local_day(offset or 0, now)))

    def _remove(self, pair: Pair, me: int, _other_id: int, *, other_on: bool) -> None:
        """Cancel, decline or remove: whichever the caller currently sees."""
        now = self.clock()
        state = state_for(pair, me, other_on=other_on, now=now)
        if state in (FRIEND, ASKED):
            pair.status = ENDED
        elif state == ASKS_YOU:
            pair.declined_at = now

    def _block(self, pair: Pair | None, me: int, other_id: int, *, other_on: bool) -> None:
        now = self.clock()
        if pair is None:
            pair = Pair(user_low_id=min(me, other_id), user_high_id=max(me, other_id), status=ENDED)
            self.session.add(pair)
        if pair.blocked_by(me):
            return
        pair.set_blocked(me, now)
        if pair.requested_by_id == other_id:
            # Their open request keeps looking sent and never comes back here.
            pair.declined_at = pair.declined_at or now
        if pair.status == FRIENDS or pair.requested_by_id == me:
            pair.status = ENDED

    def _unblock(self, pair: Pair, me: int, _other_id: int, *, other_on: bool) -> None:
        pair.set_blocked(me, None)

    async def _end_challenges(self, me: int, other_id: int) -> None:
        """Challenges that wait for an answer: theirs keeps looking sent, the blocker's own is withdrawn.

        A round both had agreed to keeps its results; only the blocker stops seeing it.
        """
        for challenger, opponent, status in ((other_id, me, HIDDEN), (me, other_id, "rejected")):
            await self.session.execute(update(CourseChallenge).where(
                CourseChallenge.challenger_user_id == challenger, CourseChallenge.opponent_user_id == opponent,
                CourseChallenge.status == "pending",
            ).values(status=status, updated_at=CourseChallenge.updated_at))

    # --------------------------------------------------------------- reads

    async def _people(self, user) -> tuple[list[dict], int]:
        """Friends, requests, blocks and invitations, each person once, in a fixed number of queries.

        The number is how many requests wait for the learner's age (`_waits_for_age`).
        """
        me, now = user.id, self.clock()
        invites = await self._invites(user)
        pairs = (await self.session.execute(
            select(Pair).where(self._mine(me), or_(
                Pair.status != ENDED,
                and_(Pair.user_low_id == me, Pair.low_blocked_at.is_not(None)),
                and_(Pair.user_high_id == me, Pair.high_blocked_at.is_not(None)),
            )).order_by(Pair.requested_at.desc(), Pair.id.desc())
        )).scalars().all()
        switched_off = set((await self.session.execute(
            select(Profile.user_id).where(
                Profile.user_id.in_([pair.other_id(me) for pair in pairs]), Profile.friends_enabled.is_(False))
        )).scalars()) if pairs else set()
        states: dict[str, list[int]] = {state: [] for state in (*LIST_ORDER, NONE)}
        waiting = 0
        for pair in pairs:
            if not enabled_for(self.settings, pair.other_id(me)):
                continue
            state = state_for(pair, me, other_on=pair.other_id(me) not in switched_off, now=now)
            if state == ASKS_YOU and _waits_for_age(pair, user):
                waiting += 1
                continue
            if state in LIST_ORDER and len(states[state]) < MAX_PEOPLE_PER_STATE:
                states[state].append(pair.other_id(me))
        known = {uid for ids in states.values() for uid in ids}
        states[NONE] = [uid for uid in invites if uid not in known and enabled_for(self.settings, uid)]
        linked = {pair.other_id(me) for pair in pairs if pair.source == "link"} | set(invites)
        cards = await self._cards(me, {uid: state for state, ids in states.items() for uid in ids}, now, linked)
        people = []
        for state, ids in states.items():
            rows = [{**cards[uid], **({"invite": invites[uid]} if uid in invites else {})}
                    for uid in ids if uid in cards]
            if state == FRIEND:
                rows.sort(key=lambda row: (-row["weekly_xp"], row["name"], row["person_ref"]))
            people += rows
        return people, waiting

    async def _invites(self, user) -> dict[int, str]:
        """Who invited the caller, and whom the caller invited: `active` or `pending`."""
        inviter = await self.session.scalar(
            select(User.id).join(Referral, referral_user_join("referrer"))
            .where(referral_owner_clause("invited", user)).limit(1))
        invited = (await self.session.execute(
            select(User.id, Referral.status).join(Referral, referral_user_join("invited"))
            .where(referral_owner_clause("referrer", user))
            .order_by(Referral.created_at.desc(), User.id).limit(MAX_INVITED)
        )).all()
        found = {uid: "active" if status == "active" else "pending" for uid, status in invited}
        if inviter is not None:
            found.setdefault(inviter, INVITER)
        found.pop(user.id, None)
        return found

    async def _person(self, user, other_id: int, *, by_code: bool) -> dict:
        now, me, linked = self.clock(), user.id, by_code
        if other_id == me:
            state = SELF
        else:
            pair = await self._pair(me, other_id)
            state = state_for(pair, me, other_on=await self._friends_on(other_id), now=now)
            if state == ASKS_YOU and _waits_for_age(pair, user) and not by_code:
                state = NONE
            linked = (linked or pair is not None and pair.source == "link"
                      or other_id in await self._invites(user))
        cards = await self._cards(me, {other_id: state}, now, {other_id} if linked else set())
        if other_id not in cards:
            raise FriendsError("friend_not_found", 404)
        return cards[other_id]

    async def _cards(self, me: int, states: dict[int, str], now: datetime, linked: set[int]) -> dict[int, dict]:
        """The whole public payload of a person; a friend also gets study facts.

        `linked` people met the caller by a code or an invitation. Everybody else
        sees a child under the name the rating shows.
        """
        if not states:
            return {}
        rows = (await self.session.execute(
            select(User.id, User.telegram_id, User.full_name, User.child_until, Profile)
            .outerjoin(Profile, Profile.user_id == User.id)
            .where(User.id.in_({me, *states}))
        )).all()
        profiles = {row[0]: row[-1] for row in rows}
        friends = {uid: profiles.get(uid) for uid, state in states.items() if state == FRIEND}
        weekly, studied = await self._study_facts(friends, profiles.get(me), now) if friends else ({}, set())
        cards = {}
        for user_id, telegram_id, full_name, child_until, profile in rows:
            if user_id not in states:
                continue
            # Never the username: the learner may not know others can see it.
            name = str(getattr(profile, "display_name", "") or "").strip() or next(
                iter(str(full_name or "").split()), "")
            if is_child(child_until, now) and user_id not in linked and states[user_id] not in (FRIEND, SELF):
                name = alias(user_id)
            card = {
                "person_ref": challenge_ref(telegram_id, self.secret, user_id=user_id),
                "name": name[:40],
                "avatar_key": str(getattr(profile, "avatar_key", "") or "").strip()[:32],
                "state": states[user_id],
            }
            if user_id in friends:
                card.update(weekly_xp=weekly.get(user_id, 0),
                            streak=CourseGamificationService.visible_streak_now(profile, now),
                            studied_today=user_id in studied)
            cards[user_id] = card
        return cards

    async def friend_cards(self, me: int, ids: list[int]) -> dict[int, dict]:
        """The same card of a friend for the other parts that show one (friend quests)."""
        return await self._cards(me, dict.fromkeys(ids, FRIEND), self.clock(), set())

    async def friend_by_ref(self, me: int, person_ref: str | None) -> int | None:
        """Only a friend, never somebody the rating shows."""
        rows = (await self.session.execute(select(User.id, User.telegram_id).join(
            Pair, or_(and_(Pair.user_low_id == me, Pair.user_high_id == User.id),
                      and_(Pair.user_high_id == me, Pair.user_low_id == User.id)),
        ).where(Pair.status == FRIENDS))).all()
        return next((int(user_id) for user_id, telegram_id in rows if hmac.compare_digest(
            challenge_ref(telegram_id, self.secret, user_id=user_id), str(person_ref))), None)

    async def _study_facts(self, friends: dict, my_profile, now: datetime) -> tuple[dict[int, int], set[int]]:
        def local_day(profile):
            return CourseGamificationService._local_day(getattr(profile, "timezone_offset_minutes", 0) or 0, now)

        # The same sum and the same week as this learner's own rating screen.
        week = CourseGamificationService._week_start(local_day(my_profile))
        weekly = dict((await self.session.execute(
            select(CourseXpEvent.user_id, func.sum(CourseXpEvent.xp))
            .where(CourseXpEvent.user_id.in_(friends), CourseXpEvent.week_start == week)
            .group_by(CourseXpEvent.user_id)
        )).all())
        # "Today" is the friend's own day; a chest or a bonus is not studying.
        today = {user_id: local_day(profile) for user_id, profile in friends.items()}
        active = (await self.session.execute(
            select(CourseXpEvent.user_id, CourseXpEvent.activity_date).distinct()
            .where(CourseXpEvent.user_id.in_(friends),
                   CourseXpEvent.activity_type.in_(LEARNING_ACTIVITY_TYPES),
                   CourseXpEvent.activity_date.in_(set(today.values())))
        )).all()
        return ({user_id: int(xp or 0) for user_id, xp in weekly.items()},
                {user_id for user_id, day in active if today[user_id] == day})

    # -------------------------------------------------------------- lookup

    async def _resolve(self, user, *, person_ref: str | None, code: str | None) -> int:
        found = await self._by_code(code) if code else await self._by_ref(user.id, person_ref)
        # A learner outside the test list is not known to exist.
        if found is None or not enabled_for(self.settings, found):
            raise FriendsError("friend_not_found", 404)
        return found

    async def _by_code(self, code: str) -> int | None:
        users = UserRepository(self.session)
        owner = await users.get_by_referral_code(code)
        if owner is None and code != code.lower():
            owner = await users.get_by_referral_code(code.lower())  # typed by hand on a phone
        return owner.id if owner is not None else None

    async def _by_ref(self, me: int, person_ref: str | None) -> int | None:
        """Own relations first; otherwise only learners the rating shows."""
        known = select(User.id, User.telegram_id).join(
            Pair, or_(and_(Pair.user_low_id == me, Pair.user_high_id == User.id),
                      and_(Pair.user_high_id == me, Pair.user_low_id == User.id)))
        rating = select(User.id, User.telegram_id).join(Profile, Profile.user_id == User.id)
        if not open_to_everyone(self.settings):
            rating = rating.where(User.id.in_(_allowlist(self.settings)))
        for query in (known, rating):
            for user_id, telegram_id in (await self.session.execute(query)).all():
                if hmac.compare_digest(challenge_ref(telegram_id, self.secret, user_id=user_id), str(person_ref)):
                    return int(user_id)
        return None

    @staticmethod
    def _mine(me: int):
        return or_(Pair.user_low_id == me, Pair.user_high_id == me)

    async def _pair(self, me: int, other_id: int, *, lock: bool = False) -> Pair | None:
        query = select(Pair).where(Pair.user_low_id == min(me, other_id), Pair.user_high_id == max(me, other_id))
        if lock:
            query = query.with_for_update().execution_options(populate_existing=True)
        return (await self.session.execute(query)).scalar_one_or_none()

    async def _friends_on(self, user_id: int) -> bool:
        value = await self.session.scalar(select(Profile.friends_enabled).where(Profile.user_id == user_id))
        return value is not False

    def _child(self, user) -> bool:
        return is_child(user.child_until, self.clock())

    async def _is_child(self, user_id: int) -> bool:
        return is_child(await self.session.scalar(select(User.child_until).where(User.id == user_id)), self.clock())

    async def _count_friends(self, user_id: int) -> int:
        return int(await self.session.scalar(
            select(func.count()).select_from(Pair).where(self._mine(user_id), Pair.status == FRIENDS)) or 0)

    async def _count_requests(self, me: int, *, since: datetime, status: str | None = None) -> int:
        query = select(func.count()).select_from(Pair).where(
            self._mine(me), Pair.requested_by_id == me, Pair.requested_at > since)
        if status is not None:
            query = query.where(Pair.status == status)
        return int(await self.session.scalar(query) or 0)

    async def _lock(self, me: int, other_id: int) -> None:
        """Both accounts, lower id first: the order every friends change uses.

        NO KEY UPDATE conflicts with the same lock and with account deletion,
        but not with foreign-key checks of unrelated writes.
        """
        locked = (await self.session.execute(
            select(User.id).where(User.id.in_((me, other_id))).order_by(User.id).with_for_update(key_share=True)
        )).scalars().all()
        if len(locked) != 2:
            raise FriendsError("friend_not_found", 404)

    def _require_open(self, user) -> None:
        if not is_open(self.settings, user):
            raise FriendsError("friends_disabled", 404)

    async def _require_on(self, user) -> None:
        self._require_open(user)
        if not await self._friends_on(user.id):
            raise FriendsError("friends_off")


async def purge_ended_pairs(session, *, now: datetime, limit: int = 1000) -> int:
    """Forget old requests and ended friendships; never a friendship or a block."""
    old = (select(Pair.id).where(
        Pair.status != FRIENDS, Pair.low_blocked_at.is_(None), Pair.high_blocked_at.is_(None),
        Pair.updated_at < now - ENDED_RETENTION,
    ).order_by(Pair.id).limit(limit).with_for_update(skip_locked=True))
    ids = (await session.execute(old)).scalars().all()
    if ids:
        await session.execute(delete(Pair).where(Pair.id.in_(ids)))
    return len(ids)


async def cleanup_friends_retention(session_factory, *, now: datetime | None = None) -> int | None:
    """One bounded pass from the existing hourly retention loop, also while OFF.

    Its own failure is reported and never skips the other cleanups.
    """
    now = now or datetime.now(timezone.utc)
    try:
        async with session_factory() as session, session.begin():
            await purge_old_quests(session, now=now)
            return await purge_ended_pairs(session, now=now)
    except Exception:
        logger.warning("Course friends retention unavailable")
        report_server_failure("friends", "server_exception", "friends_retention")
        return None


async def protect_children(session_factory, bot, settings_obj, *, now: datetime | None = None,
                           limit: int = 200, pause: float = .05) -> int | None:
    """Look for the ages Telegram knows, without asking anybody.

    One bounded pass from the hourly loop, only while Friends is open or being
    tested. Telegram gives the bot the birth date a person lets it see; the
    country is the time zone their device already reported. A learner whose age is
    known is not read again, so editing the profile does not lift the rule. Returns
    how many learners became protected.
    """
    if not link_open(settings_obj):
        return 0
    now = now or datetime.now(timezone.utc)
    query = (
        select(User.id, User.telegram_id, SmartReminderPreference.timezone_name)
        .join(Profile, Profile.user_id == User.id)
        .outerjoin(SmartReminderPreference, SmartReminderPreference.user_id == User.id)
        .where(User.telegram_id > 0, User.child_until.is_(None),
               or_(User.age_checked_at.is_(None), User.age_checked_at < now - AGE_RECHECK))
        .order_by(User.age_checked_at.is_not(None), User.last_active_at.desc(), User.id).limit(limit))
    if not open_to_everyone(settings_obj):
        query = query.where(User.id.in_(_allowlist(settings_obj)))
    found: dict[int, date | None] = {}
    try:
        async with session_factory() as session:
            people = (await session.execute(query)).all()
        for user_id, telegram_id, zone in people:
            try:
                birthday = (await bot.get_chat(telegram_id)).birthdate
            except (TelegramBadRequest, TelegramForbiddenError):
                birthday = None
            except TelegramAPIError:
                break  # Telegram is busy or away: the next hour goes on from here.
            found[user_id] = (protected_until(birthday.year, zone, now.date(), month=birthday.month)
                              if birthday is not None and birthday.year else None)
            await asyncio.sleep(pause)
        ages = {user_id: until for user_id, until in found.items() if until}
        async with session_factory() as session, session.begin():
            # The lock order of every friends change.
            await session.execute(select(User.id).where(User.id.in_(found)).order_by(User.id)
                                  .with_for_update(key_share=True))
            await session.execute(update(User).where(User.id.in_(found)).values(age_checked_at=now))
            await _save_ages(session, ages, now)
        return sum(is_child(until, now) for until in ages.values())
    except Exception:
        logger.warning("Course friends age check unavailable")
        report_server_failure("friends", "server_exception", "friends_age")
        return None
