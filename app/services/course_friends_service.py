"""Course friends: two learners who both agreed to see each other's study.

The one place that decides who is a friend (openspec/changes/course-friends).
A learner is named to clients only by `challenge_ref`, resolved among people
the caller may see. Nothing here changes a referral, a challenge or XP: referral
rows are only read, to show who came by whose invitation.

What the other person must not learn is never an error: a declined request, a
block and a switched-off Friends all look like a request nobody answered yet.
"""
from __future__ import annotations

import hmac
import logging
from functools import lru_cache
from datetime import datetime, timedelta, timezone

import segno
from sqlalchemy import and_, delete, func, or_, select

from app.db.models.course_friendship import CourseFriendship as Pair
from app.db.models.course_miniapp_profile import CourseMiniAppProfile as Profile
from app.db.models.course_xp_event import CourseXpEvent
from app.db.models.referral import Referral
from app.db.models.user import User
from app.repositories.referral_repo import referral_owner_clause, referral_user_join
from app.repositories.user_repo import UserRepository
from app.services.course_gamification_service import CourseGamificationService
from app.services.course_miniapp_profile_service import CourseMiniAppProfileService
from app.services.course_notification_service import (
    KEY_FRIEND_ACCEPTED, KEY_FRIEND_REQUEST, CourseNotificationService, local_day_dedupe,
)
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
        return {
            "ok": True, "enabled": True, "friends_on": on,
            # The invite menu is for new people too, so it stays while Friends is off.
            "invite": {"code": user.referral_code, "link": link, "qr": list(qr_rows(link))},
            "people": await self._people(user) if on else [],
        }

    async def person(self, user, *, person_ref: str | None = None, code: str | None = None) -> dict:
        await self._require_on(user)
        other_id = await self._resolve(user, person_ref=person_ref, code=code)
        return {"ok": True, "person": await self._person(user.id, other_id)}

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
            await self._add(pair, me, other_id, other_on=other_on, source="link" if code else "rating")
        elif pair is not None or action == "block":
            {"remove": self._remove, "block": self._block, "unblock": self._unblock}[action](
                pair, me, other_id, other_on=other_on)
        await self.session.flush()
        return {"ok": True, "person": await self._person(me, other_id)}

    async def set_friends_on(self, user, friends_on: bool) -> dict:
        self._require_open(user)
        # Takes the learner's own row lock, so an action never runs half before
        # and half after the switch.
        profile = await CourseMiniAppProfileService(self.session).get_or_create(user.id)
        profile.friends_enabled = bool(friends_on)
        await self.session.flush()
        return {"ok": True, "friends_on": profile.friends_enabled}

    # --------------------------------------------------------- transitions

    async def _add(self, pair: Pair | None, me: int, other_id: int, *, other_on: bool, source: str) -> None:
        now = self.clock()
        state = state_for(pair, me, other_on=other_on, now=now)
        if state == BLOCKED:
            raise FriendsError("friend_blocked_by_you")
        if state in (FRIEND, ASKED):
            return
        if await self._count_friends(me) >= MAX_FRIENDS:
            raise FriendsError("friend_limit")
        reachable = other_on and not (pair is not None and pair.blocked_by(other_id))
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
        same = (pair is not None and pair.status == ENDED and pair.requested_by_id == me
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

    # --------------------------------------------------------------- reads

    async def _people(self, user) -> list[dict]:
        """Friends, requests, blocks and invitations, each person once, in a fixed number of queries."""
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
        for pair in pairs:
            if not enabled_for(self.settings, pair.other_id(me)):
                continue
            state = state_for(pair, me, other_on=pair.other_id(me) not in switched_off, now=now)
            if state in LIST_ORDER and len(states[state]) < MAX_PEOPLE_PER_STATE:
                states[state].append(pair.other_id(me))
        known = {uid for ids in states.values() for uid in ids}
        states[NONE] = [uid for uid in invites if uid not in known and enabled_for(self.settings, uid)]
        cards = await self._cards(me, {uid: state for state, ids in states.items() for uid in ids}, now)
        people = []
        for state, ids in states.items():
            rows = [{**cards[uid], **({"invite": invites[uid]} if uid in invites else {})}
                    for uid in ids if uid in cards]
            if state == FRIEND:
                rows.sort(key=lambda row: (-row["weekly_xp"], row["name"], row["person_ref"]))
            people += rows
        return people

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

    async def _person(self, me: int, other_id: int) -> dict:
        now = self.clock()
        if other_id == me:
            state = SELF
        else:
            state = state_for(await self._pair(me, other_id), me,
                              other_on=await self._friends_on(other_id), now=now)
        cards = await self._cards(me, {other_id: state}, now)
        if other_id not in cards:
            raise FriendsError("friend_not_found", 404)
        return cards[other_id]

    async def _cards(self, me: int, states: dict[int, str], now: datetime) -> dict[int, dict]:
        """The whole public payload of a person; a friend also gets study facts."""
        if not states:
            return {}
        rows = (await self.session.execute(
            select(User.id, User.telegram_id, User.full_name, Profile)
            .outerjoin(Profile, Profile.user_id == User.id)
            .where(User.id.in_({me, *states}))
        )).all()
        profiles = {user_id: profile for user_id, _, _, profile in rows}
        friends = {uid: profiles.get(uid) for uid, state in states.items() if state == FRIEND}
        weekly, studied = await self._study_facts(friends, profiles.get(me), now) if friends else ({}, set())
        cards = {}
        for user_id, telegram_id, full_name, profile in rows:
            if user_id not in states:
                continue
            # Never the username: the learner may not know others can see it.
            name = str(getattr(profile, "display_name", "") or "").strip() or next(
                iter(str(full_name or "").split()), "")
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
    try:
        async with session_factory() as session, session.begin():
            return await purge_ended_pairs(session, now=now or datetime.now(timezone.utc))
    except Exception:
        logger.warning("Course friends retention unavailable")
        report_server_failure("friends", "server_exception", "friends_retention")
        return None
