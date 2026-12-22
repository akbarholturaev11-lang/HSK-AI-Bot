"""Course friends rules: agreement, silence, limits, narrow payload, deletion.

`FriendsRules` runs here on SQLite and again on PostgreSQL in
tests/test_course_friends_postgres.py.
"""
import shutil
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError
from aiogram.types import Birthdate
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

import app.db.models  # noqa: F401  (register every table)
from app.admin_api.pwa_analytics_cache import AnalyticsRequest, section_projection
from app.admin_api.pwa_analytics_friends import friends_metrics
from app.db.base import Base
from app.db.models.course_challenge import CourseChallenge
from app.db.models.course_friendship import CourseFriendship as Pair
from app.db.models.course_miniapp_profile import CourseMiniAppProfile as Profile
from app.db.models.course_user_notification import CourseUserNotification
from app.db.models.course_xp_event import CourseXpEvent
from app.db.models.referral import Referral
from app.db.models.smart_reminder import SmartReminderPreference
from app.db.models.user import User
from app.repositories.user_repo import UserRepository
from app.services import course_friends_service as friends
from app.services.course_friends_service import CourseFriendsService, FriendsError
from app.services.course_notification_service import CourseNotificationService
from app.services.course_challenge_service import CourseChallengeService
from app.services.course_gamification_service import CourseGamificationService
from app.services.learner_age import ALIASES, GROWN_UP, alias
from app.services.learner_ref import challenge_ref

NOW = datetime(2026, 12, 23, 10, 0, tzinfo=timezone.utc)  # a Wednesday
WEEK = NOW.date() - timedelta(days=2)
SECRET = "friends-test-secret"
ALI, BEK, CORA, DINA, NO_PROFILE = 1, 2, 3, 4, 5
PUBLIC_KEYS = {"person_ref", "name", "avatar_key", "state"}
FRIEND_KEYS = PUBLIC_KEYS | {"weekly_xp", "streak", "studied_today"}


def settings(**kwargs):
    return SimpleNamespace(**{"COURSE_FRIENDS_ENABLED": True, "COURSE_FRIENDS_ALLOWLIST": "",
                              "PUBLIC_SITE_URL": "https://hskai.app",
                              "DESKTOP_AUTH_SIGNING_SECRET": SECRET, **kwargs})


def learner(uid, telegram_id=None, **kwargs):
    """A grown-up whose age is known, unless the test says otherwise."""
    return User(id=uid, telegram_id=telegram_id, status="free", referral_code=f"c0de{uid:04x}",
                created_at=NOW - timedelta(days=90), **{"child_until": GROWN_UP, **kwargs})


async def seed(sessions):
    async with sessions() as db, db.begin():
        db.add_all([
            learner(ALI, 1001, full_name="Ali Valiyev", username="ali_private"),
            learner(BEK, None, full_name="Bek Karimov", username="bek_private"),  # signed in with Google
            learner(CORA, 1003, full_name=None, username="cora_private"),
            learner(DINA, 1004, full_name="Dina"),
            learner(NO_PROFILE, 1005, full_name="Never Opened"),
        ])
        await db.flush()
        db.add_all([Profile(user_id=uid, timezone_offset_minutes=300) for uid in (ALI, CORA, DINA)])
        db.add(Profile(user_id=BEK, timezone_offset_minutes=480, display_name="  Bekzod  ", avatar_key="panda",
                       current_streak=4, last_activity_date=NOW.date()))


class FriendsRules:
    """Needs `self.sessions` and `self.engine`; the clock is `self.now`, one second per call."""

    now = NOW

    def ref(self, uid):
        return challenge_ref({ALI: 1001, CORA: 1003, DINA: 1004, NO_PROFILE: 1005}.get(uid), SECRET, user_id=uid)

    async def call(self, me, method, *args, settings_obj=None, **kwargs):
        self.now += timedelta(seconds=1)
        async with self.sessions() as db:
            service = CourseFriendsService(db, settings_obj or settings(), clock=lambda: self.now)
            result = await getattr(service, method)(await db.get(User, me), *args, **kwargs)
            await db.commit()
            return result

    async def act(self, me, action, other, **kwargs):
        result = await self.call(me, "action", action=action, person_ref=self.ref(other), **kwargs)
        return result["person"]["state"]

    async def state(self, me, other):
        return (await self.call(me, "person", person_ref=self.ref(other)))["person"]["state"]

    async def states(self, me):
        """The learner's list as {seeded user id: state}."""
        people = (await self.call(me, "overview"))["people"]
        by_ref = {self.ref(uid): uid for uid in (ALI, BEK, CORA, DINA, NO_PROFILE)}
        return {by_ref[row["person_ref"]]: row["state"] for row in people if row["person_ref"] in by_ref}

    async def refused(self, error, me, *args, status=409, **kwargs):
        with self.assertRaises(FriendsError) as caught:
            await self.call(me, *args, **kwargs)
        self.assertEqual((caught.exception.code, caught.exception.status_code), (error, status))

    async def refused_action(self, error, me, action, other, **kwargs):
        await self.refused(error, me, "action", action=action, person_ref=self.ref(other), **kwargs)

    async def befriend(self, one, other):
        self.assertEqual(await self.act(one, "add", other), "asked")
        self.assertEqual(await self.act(other, "add", one), "friend")

    async def rows(self):
        async with self.sessions() as db:
            return (await db.execute(select(Pair).order_by(Pair.id))).scalars().all()

    async def add_users(self, ids, **pair):
        """Extra learners, each with one row to ALI."""
        async with self.sessions() as db, db.begin():
            db.add_all([learner(uid, 100000 + uid) for uid in ids])
            await db.flush()
            db.add_all([Profile(user_id=uid) for uid in ids])
            if pair:
                db.add_all([Pair(user_low_id=ALI, user_high_id=uid, **pair) for uid in ids])

    # ------------------------------------------------------------ agreement

    async def test_a_request_and_an_agreement_make_one_mutual_friendship(self):
        self.assertEqual(await self.act(ALI, "add", BEK), "asked")
        self.assertEqual(await self.states(ALI), {BEK: "asked"})
        self.assertEqual(await self.states(BEK), {ALI: "asks_you"})
        self.assertEqual(await self.act(BEK, "add", ALI), "friend")
        self.assertEqual(await self.act(BEK, "add", ALI), "friend")  # accepted twice
        self.assertEqual(await self.act(ALI, "add", BEK), "friend")
        self.assertEqual((await self.states(ALI), await self.states(BEK)), ({BEK: "friend"}, {ALI: "friend"}))
        self.assertEqual(len(await self.rows()), 1)

    async def test_asking_never_makes_a_friend_alone_and_repeats_change_nothing(self):
        for _ in range(3):
            self.assertEqual(await self.act(ALI, "add", BEK), "asked")
        (row,) = await self.rows()
        self.assertEqual((row.status, row.requested_by_id, row.source), ("pending", ALI, "rating"))

    async def test_an_invite_code_only_sends_a_request(self):
        for code in ("c0de0002", "C0DE0002"):
            person = (await self.call(ALI, "person", code=code))["person"]
            self.assertEqual((person["name"], person["state"]), ("Bekzod", "none"))
        self.assertEqual(await self.rows(), [])
        self.assertEqual((await self.call(ALI, "action", action="add", code="c0de0002"))["person"]["state"], "asked")
        self.assertEqual((await self.rows())[0].source, "link")
        # An inviter who never opened the course still has a working link.
        self.assertEqual((await self.call(ALI, "action", action="add", code="c0de0005"))["person"]["state"], "asked")

    async def test_unknown_people_and_the_learner_themself(self):
        await self.refused("friend_not_found", ALI, "person", status=404, person_ref="0" * 32)
        await self.refused("friend_not_found", ALI, "person", status=404, code="ffffffff")
        # Not in the rating and no relation: a reference alone reaches nobody.
        await self.refused("friend_not_found", ALI, "person", status=404, person_ref=self.ref(NO_PROFILE))
        await self.refused("friend_self", ALI, "action", action="add", code="c0de0001")
        await self.refused_action("friend_self", ALI, "add", ALI)
        self.assertEqual(await self.state(ALI, ALI), "self")
        self.assertEqual(await self.rows(), [])

    # -------------------------------------------------------------- silence

    async def test_a_decline_is_silent_and_cannot_be_asked_around(self):
        await self.act(ALI, "add", BEK)
        self.assertEqual(await self.act(BEK, "remove", ALI), "none")
        self.assertEqual((await self.states(ALI), await self.states(BEK)), ({BEK: "asked"}, {}))
        self.now += timedelta(days=5)
        self.assertEqual(await self.act(ALI, "remove", BEK), "none")
        self.assertEqual(await self.act(ALI, "add", BEK), "asked")
        self.assertEqual(await self.states(BEK), {})
        self.now += timedelta(days=9)  # 14 days after the first request
        self.assertEqual(await self.state(ALI, BEK), "none")
        self.assertEqual(await self.act(ALI, "add", BEK), "asked")
        self.assertEqual(await self.states(BEK), {ALI: "asks_you"})

    async def test_the_one_who_declined_can_still_add(self):
        await self.act(ALI, "add", BEK)
        await self.act(BEK, "remove", ALI)
        self.assertEqual(await self.act(BEK, "add", ALI), "friend")
        self.assertEqual(await self.states(ALI), {BEK: "friend"})

    async def test_a_cancelled_request_disappears_and_can_be_sent_again(self):
        await self.act(ALI, "add", BEK)
        self.assertEqual(await self.act(ALI, "remove", BEK), "none")
        self.assertEqual((await self.states(ALI), await self.states(BEK)), ({}, {}))
        # A cancelled request is no agreement: the other side starts a new one.
        self.assertEqual(await self.act(BEK, "add", ALI), "asked")
        self.assertEqual(await self.states(ALI), {BEK: "asks_you"})

    async def test_an_expired_request_is_no_agreement(self):
        await self.act(ALI, "add", BEK)
        self.now += friends.REQUEST_LIFETIME
        self.assertEqual((await self.states(ALI), await self.states(BEK)), ({}, {}))
        self.assertEqual(await self.act(BEK, "add", ALI), "asked")

    async def test_removing_a_friend_is_silent_and_needs_a_new_agreement(self):
        await self.befriend(ALI, BEK)
        self.assertEqual(await self.act(BEK, "remove", ALI), "none")
        self.assertEqual((await self.states(ALI), await self.states(BEK)), ({}, {}))
        self.assertEqual(await self.act(BEK, "remove", ALI), "none")
        self.assertEqual(await self.act(ALI, "add", BEK), "asked")
        self.assertEqual(await self.states(BEK), {ALI: "asks_you"})

    async def test_a_block_ends_the_friendship_and_the_blocked_one_cannot_tell(self):
        await self.befriend(ALI, BEK)
        self.assertEqual(await self.act(BEK, "block", ALI), "blocked")
        self.assertEqual((await self.states(ALI), await self.states(BEK)), ({}, {ALI: "blocked"}))
        self.assertEqual(await self.act(ALI, "add", BEK), "asked")
        self.assertEqual((await self.states(ALI), await self.states(BEK)), ({BEK: "asked"}, {ALI: "blocked"}))
        await self.refused_action("friend_blocked_by_you", BEK, "add", ALI)
        self.assertEqual(await self.act(BEK, "unblock", ALI), "none")
        # Neither the friendship nor the request sent meanwhile comes back.
        self.assertEqual((await self.states(ALI), await self.states(BEK)), ({BEK: "asked"}, {}))
        self.now += friends.REQUEST_LIFETIME
        self.assertEqual(await self.act(ALI, "add", BEK), "asked")
        self.assertEqual(await self.states(BEK), {ALI: "asks_you"})

    async def test_blocking_the_sender_of_a_request_hides_it_for_good(self):
        await self.act(ALI, "add", BEK)
        self.assertEqual(await self.act(BEK, "block", ALI), "blocked")
        self.assertEqual(await self.states(ALI), {BEK: "asked"})
        await self.act(ALI, "remove", BEK)
        await self.act(BEK, "unblock", ALI)
        self.assertEqual(await self.act(ALI, "add", BEK), "asked")
        self.assertEqual(await self.states(BEK), {})

    async def test_blocking_someone_the_learner_had_asked_withdraws_the_request(self):
        await self.act(ALI, "add", BEK)
        await self.act(ALI, "block", BEK)
        self.assertEqual((await self.states(ALI), await self.states(BEK)), ({BEK: "blocked"}, {}))

    async def test_blocks_work_without_a_relation_and_in_both_directions(self):
        self.assertEqual(await self.act(ALI, "unblock", BEK), "none")
        self.assertEqual(await self.act(ALI, "block", BEK), "blocked")
        self.assertEqual(await self.act(BEK, "block", ALI), "blocked")
        self.assertEqual(await self.act(ALI, "unblock", BEK), "none")
        self.assertEqual(await self.act(ALI, "add", BEK), "asked")
        self.assertEqual(await self.states(BEK), {ALI: "blocked"})
        self.assertEqual(len(await self.rows()), 1)

    # --------------------------------------------------------------- switch

    async def test_switched_off_hides_the_learner_and_keeps_the_friendship(self):
        await self.befriend(ALI, BEK)
        self.assertEqual(await self.call(BEK, "set_friends_on", False), {"ok": True, "friends_on": False})
        off = await self.call(BEK, "overview")
        self.assertEqual((off["enabled"], off["friends_on"], off["people"]), (True, False, []))
        self.assertEqual(off["invite"]["code"], "c0de0002")  # new people can still be invited
        await self.refused("friends_off", BEK, "person", person_ref=self.ref(ALI))
        await self.refused_action("friends_off", BEK, "add", CORA)
        # To the friend it looks like a removal, and a new request looks sent.
        self.assertEqual((await self.states(ALI), await self.state(ALI, BEK)), ({}, "none"))
        self.assertEqual(await self.act(ALI, "add", BEK), "asked")
        self.assertEqual(await self.states(ALI), {BEK: "asked"})
        await self.call(BEK, "set_friends_on", True)
        self.assertEqual((await self.states(ALI), await self.states(BEK)), ({BEK: "friend"}, {ALI: "friend"}))

    async def test_a_friend_removed_while_switched_off_stays_removed(self):
        await self.befriend(ALI, BEK)
        await self.call(BEK, "set_friends_on", False)
        await self.act(ALI, "add", BEK)
        self.assertEqual(await self.act(ALI, "remove", BEK), "none")
        await self.call(BEK, "set_friends_on", True)
        self.assertEqual((await self.states(ALI), await self.states(BEK)), ({}, {}))

    async def test_a_request_to_a_switched_off_learner_never_reaches_them(self):
        await self.act(CORA, "add", BEK)
        await self.call(BEK, "set_friends_on", False)
        self.assertEqual(await self.act(ALI, "add", BEK), "asked")
        await self.call(BEK, "set_friends_on", True)
        # CORA asked while Friends was on, ALI while it was off.
        self.assertEqual(await self.states(BEK), {CORA: "asks_you"})
        self.assertEqual(await self.states(ALI), {BEK: "asked"})

    async def test_a_request_from_a_switched_off_learner_cannot_be_answered(self):
        await self.act(BEK, "add", ALI)
        await self.call(BEK, "set_friends_on", False)
        self.assertEqual(await self.states(ALI), {})
        self.assertEqual(await self.act(ALI, "add", BEK), "asked")

    # --------------------------------------------------------------- limits

    async def test_fifty_friends_for_either_side_without_saying_whose_list(self):
        await self.act(BEK, "add", ALI)
        ids = range(100, 100 + friends.MAX_FRIENDS)
        await self.add_users(ids, status="friends", requested_by_id=ALI, accepted_at=NOW,
                             requested_at=NOW - timedelta(days=20))
        await self.refused_action("friend_limit", ALI, "add", BEK)  # accepting
        await self.refused_action("friend_limit", ALI, "add", CORA)  # asking
        self.assertEqual((await self.states(ALI))[BEK], "asks_you")  # the request stays open
        self.assertEqual(await self.act(CORA, "add", ALI), "asked")  # says nothing about ALI's list
        async with self.sessions() as db, db.begin():
            row = await db.scalar(select(Pair).where(Pair.user_low_id == ALI, Pair.user_high_id == BEK))
            row.requested_by_id = ALI
        await self.refused_action("friend_limit", BEK, "add", ALI)

    async def test_twenty_open_requests_and_twenty_new_ones_a_day(self):
        ids = range(100, 100 + friends.MAX_OPEN_REQUESTS)
        # The hidden (declined) ones count too: the limit must not tell them apart.
        await self.add_users(ids, status="pending", requested_by_id=ALI, requested_at=NOW - timedelta(days=2),
                             declined_at=NOW)
        await self.refused_action("friend_request_limit", ALI, "add", BEK)
        self.now += timedelta(days=12)  # they expire
        self.assertEqual(await self.act(ALI, "add", BEK), "asked")
        async with self.sessions() as db, db.begin():
            for row in (await db.execute(select(Pair).where(Pair.user_high_id >= 100).limit(19))).scalars():
                row.status, row.requested_at = "ended", self.now - timedelta(hours=1)  # cancelled today
        await self.refused_action("friend_request_limit", ALI, "add", CORA)
        await self.act(ALI, "remove", BEK)
        self.assertEqual(await self.act(ALI, "add", BEK), "asked")  # the same request again is not a new one
        self.assertEqual(await self.act(CORA, "add", BEK), "asked")  # nobody else is limited
        self.now += timedelta(hours=24)
        self.assertEqual(await self.act(ALI, "add", CORA), "asked")

    # -------------------------------------------------------------- payload

    async def test_a_friend_shows_exactly_the_agreed_facts(self):
        await self.befriend(ALI, BEK)
        async with self.sessions() as db, db.begin():
            today = NOW.date()
            db.add_all([CourseXpEvent(user_id=uid, activity_type=kind, activity_ref=f"{kind}:{day}", xp=xp,
                                      activity_date=day, week_start=week)
                        for uid, kind, xp, day, week in (
                            (BEK, "lesson", 30, today, WEEK), (BEK, "reward_chest", 10, today, WEEK),
                            (BEK, "test", 99, today - timedelta(days=7), WEEK - timedelta(days=7)),
                            (CORA, "lesson", 500, today, WEEK))])
        (card,) = (await self.call(ALI, "overview"))["people"]
        self.assertEqual(card, {"person_ref": self.ref(BEK), "name": "Bekzod", "avatar_key": "panda",
                                "state": "friend", "weekly_xp": 40, "streak": 4, "studied_today": True})
        # The very same number as in the learner's own rating.
        with patch.object(CourseGamificationService, "_weekly_reset", return_value=("", 0)), \
                patch.object(CourseGamificationService, "_local_day", return_value=today):
            async with self.sessions() as db:
                board = await CourseGamificationService(db).leaderboard(await db.get(User, ALI))
        self.assertEqual([row["xp"] for row in board["leaderboard"] if row["user_id"] == BEK], [40])
        (other,) = (await self.call(BEK, "overview"))["people"]
        self.assertEqual((set(other), other["name"], other["weekly_xp"], other["studied_today"]),
                         (FRIEND_KEYS, "Ali", 0, False))

    async def test_a_chest_or_another_local_day_is_not_studied_today(self):
        await self.befriend(ALI, BEK)
        self.now = datetime(2026, 12, 23, 17, 0, tzinfo=timezone.utc)  # already the 24th for BEK (UTC+8)
        async with self.sessions() as db, db.begin():
            db.add_all([
                CourseXpEvent(user_id=BEK, activity_type="reward_chest", activity_ref="chest", xp=5,
                              activity_date=NOW.date() + timedelta(days=1), week_start=WEEK),
                CourseXpEvent(user_id=BEK, activity_type="lesson", activity_ref="lesson", xp=20,
                              activity_date=NOW.date(), week_start=WEEK)])
        (card,) = (await self.call(ALI, "overview"))["people"]
        self.assertEqual((card["weekly_xp"], card["studied_today"]), (25, False))

    async def test_people_who_are_not_friends_show_only_name_and_avatar(self):
        await self.act(CORA, "add", ALI)
        await self.act(ALI, "add", BEK)
        people = (await self.call(ALI, "overview"))["people"]
        self.assertEqual([(set(row), row["state"]) for row in people],
                         [(PUBLIC_KEYS, "asks_you"), (PUBLIC_KEYS, "asked")])
        self.assertEqual(people[0]["name"], "")  # never the username
        self.assertNotIn("private", repr(people))

    async def test_the_list_uses_a_fixed_number_of_queries(self):
        async def queries():
            seen = []
            engine = self.engine.sync_engine
            listener = lambda conn, cursor, statement, *rest: seen.append(statement)  # noqa: E731
            event.listen(engine, "before_cursor_execute", listener)
            try:
                await self.call(ALI, "overview")
            finally:
                event.remove(engine, "before_cursor_execute", listener)
            return len(seen)

        await self.befriend(ALI, BEK)
        one = await queries()
        await self.add_users(range(100, 130), status="friends", requested_by_id=ALI, accepted_at=NOW,
                             requested_at=NOW)
        self.assertEqual(await queries(), one)

    # -------------------------------------------------------- closed feature

    async def test_closed_by_default_and_testers_only_find_each_other(self):
        closed = settings(COURSE_FRIENDS_ENABLED=False)
        self.assertEqual(await self.call(ALI, "overview", settings_obj=closed), {"ok": True, "enabled": False})
        for method, kwargs in (("person", {"code": "c0de0002"}), ("action", {"action": "add", "code": "c0de0002"})):
            await self.refused("friends_disabled", ALI, method, status=404, settings_obj=closed, **kwargs)
        await self.refused("friends_disabled", ALI, "set_friends_on", False, status=404, settings_obj=closed)
        testers = settings(COURSE_FRIENDS_ENABLED=False, COURSE_FRIENDS_ALLOWLIST=" 1, 2,x,")
        self.assertEqual(await self.act(ALI, "add", BEK, settings_obj=testers), "asked")
        for who in ({"code": "c0de0003"}, {"person_ref": self.ref(CORA)}):
            await self.refused("friend_not_found", ALI, "person", status=404, settings_obj=testers, **who)
        self.assertEqual(await self.call(CORA, "overview", settings_obj=testers), {"ok": True, "enabled": False})
        # Truthy text is not "on": only the real boolean opens it to everyone.
        self.assertFalse(friends.enabled_for(settings(COURSE_FRIENDS_ENABLED="false"), ALI))
        self.assertEqual(len(await self.rows()), 1)

    async def test_an_account_blocked_by_the_admin_cannot_use_friends(self):
        async with self.sessions() as db, db.begin():
            (await db.get(User, ALI)).status = "blocked"
        self.assertEqual(await self.call(ALI, "overview"), {"ok": True, "enabled": False})
        await self.refused_action("friends_disabled", ALI, "add", BEK, status=404)

    # --------------------------------------------------------------- age rule

    async def set_age(self, until, *ids):
        async with self.sessions() as db, db.begin():
            for uid in ids:
                (await db.get(User, uid)).child_until = until

    async def make_child(self, *ids):
        await self.set_age(NOW.date() + timedelta(days=700), *ids)

    async def forget_age(self, *ids):
        await self.set_age(None, *(ids or (ALI, BEK, CORA, DINA, NO_PROFILE)))

    async def look_up(self, profiles, *, settings_obj=None, now=NOW, **kwargs):
        """The hourly pass; `profiles` is {Telegram id: birth date, None or an error}. Returns who was read."""
        async def get_chat(telegram_id):
            answer = profiles.get(telegram_id)
            if isinstance(answer, Exception):
                raise answer
            return SimpleNamespace(birthdate=answer)

        bot = SimpleNamespace(get_chat=AsyncMock(side_effect=get_chat))
        count = await friends.protect_children(self.sessions, bot, settings_obj or settings(), now=now, pause=0, **kwargs)
        return count, sorted(call.args[0] for call in bot.get_chat.await_args_list)

    async def until(self, uid):
        async with self.sessions() as db:
            return (await db.get(User, uid)).child_until

    async def test_the_age_comes_from_telegram_and_the_country_from_the_device(self):
        await self.forget_age()
        async with self.sessions() as db, db.begin():
            db.add_all([SmartReminderPreference(user_id=uid, timezone_name=zone) for uid, zone in
                        ((ALI, "Asia/Tashkent"), (CORA, "Europe/Berlin"), (DINA, "Asia/Shanghai"))])
        birthday = Birthdate(day=30, month=12, year=2013)  # 13 in a week
        self.assertEqual(await self.look_up({1001: birthday, 1003: birthday, 1004: birthday}),
                         (3, [1001, 1003, 1004]))  # BEK has no Telegram, NO_PROFILE is not in the rating
        # The month after the birthday: the birth date itself is nowhere.
        self.assertEqual([await self.until(uid) for uid in (ALI, CORA, DINA, BEK)],
                         [date(2027, 1, 1), date(2030, 1, 1), date(2028, 1, 1), None])

    async def test_an_unknown_age_is_read_again_later_and_a_grown_up_leaves_no_date(self):
        await self.forget_age()
        profiles = {1001: Birthdate(day=1, month=2), 1003: Birthdate(day=1, month=2, year=1990),
                    1004: TelegramBadRequest(method=None, message="chat not found")}
        self.assertEqual(await self.look_up(profiles), (0, [1001, 1003, 1004]))
        self.assertEqual([await self.until(uid) for uid in (ALI, CORA, DINA)], [None, GROWN_UP, None])
        self.assertEqual(await self.look_up(profiles, now=NOW + timedelta(days=29)), (0, []))
        self.assertEqual((await self.look_up(profiles, now=NOW + timedelta(days=31)))[1], [1001, 1004])

    async def test_a_protected_learner_cannot_lift_the_rule_by_editing_the_profile(self):
        await self.forget_age()
        await self.look_up({1004: Birthdate(day=1, month=2, year=2018)})
        self.assertEqual(await self.until(DINA), date(2031, 3, 1))
        _, read = await self.look_up({1004: Birthdate(day=1, month=2, year=1990)}, now=NOW + timedelta(days=60))
        self.assertNotIn(1004, read)
        self.assertEqual(await self.until(DINA), date(2031, 3, 1))

    async def test_nothing_is_read_while_closed_and_only_testers_while_testing(self):
        await self.forget_age()
        closed = settings(COURSE_FRIENDS_ENABLED=False)
        self.assertEqual(await self.look_up({}, settings_obj=closed), (0, []))
        testers = settings(COURSE_FRIENDS_ENABLED=False, COURSE_FRIENDS_ALLOWLIST="1,2")
        self.assertEqual(await self.look_up({}, settings_obj=testers), (0, [1001]))

    async def test_a_busy_telegram_stops_the_pass_and_the_next_one_goes_on(self):
        await self.forget_age()
        away = TelegramNetworkError(method=None, message="away")
        self.assertEqual((await self.look_up({1001: away, 1003: away, 1004: away}))[0], 0)
        self.assertEqual(len((await self.look_up({}, limit=2))[1]), 2)
        self.assertEqual(len((await self.look_up({}))[1]), 1)

    async def test_a_failed_pass_is_reported_without_details(self):
        await self.forget_age()
        with patch.object(friends, "report_server_failure") as report, \
                self.assertLogs(friends.logger, "WARNING") as logs:
            self.assertIsNone((await self.look_up({1001: RuntimeError("private detail")}))[0])
        report.assert_called_once_with("friends", "server_exception", "friends_age")
        self.assertNotIn("private", "".join(logs.output))

    async def test_the_rule_ends_by_itself(self):
        async with self.sessions() as db, db.begin():
            (await db.get(User, ALI)).child_until = NOW.date()
        self.assertTrue((await self.call(ALI, "overview"))["rating_add"])
        await self.befriend(BEK, ALI)

    async def test_a_child_is_never_reached_from_the_rating_and_the_other_one_cannot_tell(self):
        await self.make_child(DINA)
        self.assertEqual(await self.act(ALI, "add", DINA), "asked")
        self.assertEqual(await self.states(ALI), {DINA: "asked"})
        self.assertEqual(await self.states(DINA), {})
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(CourseUserNotification)), 0)
        # The rating row is only a name that is not theirs, here too.
        person = (await self.call(ALI, "person", person_ref=self.ref(DINA)))["person"]
        self.assertEqual((person["name"], set(person)), (alias(DINA), PUBLIC_KEYS))
        self.assertIn(alias(DINA), ALIASES)

    async def test_a_code_reaches_a_child_also_after_a_try_from_the_rating(self):
        await self.make_child(DINA)
        await self.act(ALI, "add", DINA)
        self.assertEqual((await self.call(ALI, "person", code="c0de0004"))["person"]["name"], "Dina")
        self.assertEqual((await self.call(ALI, "action", action="add", code="c0de0004"))["person"]["name"], "Dina")
        self.assertEqual(await self.states(DINA), {ALI: "asks_you"})
        self.assertEqual(await self.act(DINA, "add", ALI), "friend")
        self.assertEqual([row["name"] for row in (await self.call(ALI, "overview"))["people"]], ["Dina"])

    async def test_a_declined_code_request_stays_declined_for_a_child(self):
        await self.make_child(DINA)
        await self.call(ALI, "action", action="add", code="c0de0004")
        await self.act(DINA, "remove", ALI)
        await self.call(ALI, "action", action="add", code="c0de0004")
        self.assertEqual(await self.states(DINA), {})

    async def test_a_child_adds_only_by_a_code_or_an_invitation(self):
        await self.make_child(DINA, CORA)
        self.assertFalse((await self.call(DINA, "overview"))["rating_add"])
        for other in (ALI, CORA):
            await self.refused_action("friend_link_only", DINA, "add", other)
        self.assertEqual(await self.rows(), [])
        self.assertEqual((await self.call(DINA, "action", action="add", code="c0de0001"))["person"]["state"], "asked")
        async with self.sessions() as db, db.begin():
            db.add(Referral(referrer_user_id=DINA, invited_user_id=BEK, status="active", created_at=NOW))
        self.assertEqual(await self.act(DINA, "add", BEK), "asked")
        self.assertEqual(await self.states(BEK), {DINA: "asks_you"})

    async def test_requests_from_the_rating_vanish_when_a_child_is_found(self):
        await self.forget_age(DINA)
        await self.act(ALI, "add", DINA)
        await self.call(BEK, "action", action="add", code="c0de0004")
        self.assertEqual(await self.waiting(DINA), (True, True, 1))
        await self.look_up({1004: Birthdate(day=1, month=2, year=2018)})
        self.assertEqual(await self.waiting(DINA), (False, False, 0))
        self.assertEqual(await self.states(DINA), {BEK: "asks_you"})
        self.assertEqual(await self.states(ALI), {DINA: "asked"})

    # ------------------------------------------------------------ unknown age

    async def waiting(self, uid):
        answer = await self.call(uid, "overview")
        return answer["age_needed"], answer["rating_add"], answer["waiting"]

    async def test_an_unknown_age_shows_that_somebody_asked_but_not_who(self):
        await self.forget_age(DINA)
        self.assertEqual(await self.act(ALI, "add", DINA), "asked")
        self.assertEqual(await self.waiting(DINA), (True, True, 1))
        self.assertEqual((await self.call(DINA, "overview"))["people"], [])
        self.assertEqual(await self.state(DINA, ALI), "none")  # also not on their rating profile
        async with self.sessions() as db:  # the usual notice, which names nobody
            self.assertEqual(await db.scalar(select(func.count()).select_from(CourseUserNotification)), 1)
        self.assertEqual(await self.call(DINA, "tell_birth_year", 2000),
                         {"ok": True, "age_needed": False, "rating_add": True})
        self.assertEqual((await self.waiting(DINA), await self.states(DINA)), ((False, True, 0), {ALI: "asks_you"}))
        self.assertEqual(await self.act(DINA, "add", ALI), "friend")

    async def test_a_child_who_tells_the_year_is_protected_and_the_asker_cannot_tell(self):
        await self.forget_age(DINA)
        await self.act(ALI, "add", DINA)
        self.assertEqual(await self.call(DINA, "tell_birth_year", 2016),
                         {"ok": True, "age_needed": False, "rating_add": False})
        self.assertEqual((await self.waiting(DINA), await self.states(DINA)), ((False, False, 0), {}))
        self.assertEqual(await self.states(ALI), {DINA: "asked"})

    async def test_adding_from_the_rating_needs_an_age_and_a_code_does_not(self):
        await self.forget_age(ALI)
        await self.refused_action("friend_age_needed", ALI, "add", BEK)
        self.assertEqual(await self.rows(), [])
        self.assertEqual((await self.call(ALI, "action", action="add", code="c0de0002"))["person"]["state"], "asked")
        # A request by a code or an invitation is seen and answered at once.
        await self.forget_age(BEK)
        self.assertEqual(await self.states(BEK), {ALI: "asks_you"})
        self.assertEqual(await self.act(BEK, "add", ALI), "friend")
        self.assertIsNone(await self.until(ALI))

    async def test_only_the_first_answer_counts_and_the_year_is_not_kept(self):
        async with self.sessions() as db, db.begin():
            db.add(SmartReminderPreference(user_id=CORA, timezone_name="Europe/Berlin"))
        await self.forget_age(ALI, CORA, DINA)
        for uid, year, until in ((ALI, 1998, GROWN_UP), (DINA, 2013, date(2027, 1, 1)),
                                 (CORA, 2013, date(2030, 1, 1))):
            for told in (year, 1980):  # the second try changes nothing
                await self.call(uid, "tell_birth_year", told)
            self.assertEqual(await self.until(uid), until)
        # Neither does the hourly pass, whatever the Telegram profile says.
        self.assertEqual(await self.look_up({1001: Birthdate(day=1, month=1, year=2018)}), (0, []))

    async def test_an_impossible_year_is_refused_and_can_be_corrected(self):
        await self.forget_age(ALI)
        for year in (1900, 2025, 2040):
            await self.refused("friend_age_invalid", ALI, "tell_birth_year", year, status=422)
        self.assertIsNone(await self.until(ALI))
        await self.refused("friends_disabled", ALI, "tell_birth_year", 1990, status=404,
                           settings_obj=settings(COURSE_FRIENDS_ENABLED=False))

    # ------------------------------------------------------- block and challenges

    async def challenge(self, me, method, *args, settings_obj=None, bot=None, **kwargs):
        """The challenge service with ten ready questions; one hour later than the last call."""
        async def questions(_self, _user):
            return [{"id": f"q{n}", "options": ["a", "b"], "answer_index": 0} for n in range(10)]

        async with self.sessions() as db:
            for row in (await db.execute(select(CourseChallenge))).scalars():
                row.created_at -= timedelta(hours=1)
            service = CourseChallengeService(db, settings_obj or settings())
            with patch.object(CourseChallengeService, "_generate_questions_for", questions):
                if method == "create":
                    kwargs = {"opponent_telegram_id": await db.get(User, args[0]), "level": "", "lang": ""}
                    args = ()
                extra = {} if method in ("start", "list_for_user") else {"bot": bot}
                result = await getattr(service, method)(await db.get(User, me), *args, **extra, **kwargs)
            await db.commit()
            return result

    async def challenges(self, me, **kwargs):
        result = await self.challenge(me, "list_for_user", **kwargs)
        return [(row["viewer_role"], row["status"]) for row in result["items"]]

    async def test_a_challenge_from_a_blocked_learner_looks_sent_and_reaches_nobody(self):
        await self.act(ALI, "block", DINA)
        bot = SimpleNamespace(send_message=AsyncMock())
        answer = await self.challenge(DINA, "create", ALI, bot=bot)
        self.assertEqual((answer["ok"], answer["notification_sent"], answer["challenge"]["status"]),
                         (True, True, "pending"))
        bot.send_message.assert_not_awaited()
        sent = answer["challenge"]["id"]
        self.assertEqual((await self.challenges(DINA), await self.challenges(ALI)), ([("challenger", "pending")], []))
        self.assertEqual((await self.challenge(DINA, "start", sent))["error"], "challenge_pending")
        self.assertEqual((await self.challenge(DINA, "submit", sent, []))["error"], "challenge_pending")
        self.assertEqual((await self.challenge(ALI, "respond", sent, "accept"))["error"], "challenge_already_resolved")
        # The blocker cannot challenge either, and an unblock brings nothing back.
        self.assertEqual((await self.challenge(ALI, "create", DINA))["error"], "challenge_blocked_by_you")
        await self.act(ALI, "unblock", DINA)
        self.assertEqual((await self.challenges(DINA), await self.challenges(ALI)), ([("challenger", "pending")], []))
        self.assertTrue((await self.challenge(DINA, "create", ALI))["ok"])
        self.assertEqual(await self.challenges(ALI), [("opponent", "pending")])

    async def test_a_block_ends_waiting_challenges_of_both_sides_silently(self):
        await self.challenge(DINA, "create", ALI)
        await self.challenge(ALI, "create", DINA)
        await self.challenge(CORA, "create", ALI)  # somebody else's stays
        await self.act(ALI, "block", DINA)
        self.assertEqual(await self.challenges(ALI), [("opponent", "pending")])
        self.assertEqual(await self.challenges(DINA), [("challenger", "pending")])

    async def test_an_agreed_round_can_be_finished_but_tells_the_blocker_nothing(self):
        sent = (await self.challenge(DINA, "create", ALI))["challenge"]["id"]
        await self.challenge(ALI, "respond", sent, "accept")
        await self.act(ALI, "block", DINA)
        self.assertEqual((await self.challenges(ALI), await self.challenges(DINA)), ([], [("challenger", "accepted")]))
        bot = SimpleNamespace(send_message=AsyncMock())
        answers = [{"question_id": f"q{n}", "selected_index": 0} for n in range(10)]
        with patch("app.services.course_mistake_service.CourseMistakeService.record_items", AsyncMock()), \
                patch.object(CourseGamificationService, "award", AsyncMock(return_value={})):
            self.assertEqual((await self.challenge(DINA, "submit", sent, answers, bot=bot))["score"], 10)
        bot.send_message.assert_not_awaited()

    async def test_a_block_changes_no_challenge_while_friends_is_closed(self):
        await self.act(ALI, "block", DINA)
        closed = settings(COURSE_FRIENDS_ENABLED=False)
        self.assertTrue((await self.challenge(DINA, "create", ALI, settings_obj=closed))["ok"])
        self.assertEqual(await self.challenges(ALI, settings_obj=closed), [("opponent", "pending")])

    async def test_the_rating_and_challenges_show_a_child_under_another_name(self):
        async with self.sessions() as db, db.begin():
            dina = await db.get(User, DINA)
            dina.username, dina.child_until = "dina_private", datetime.now(timezone.utc).date() + timedelta(days=9)
            (await db.get(Profile, await db.scalar(select(Profile.id).where(
                Profile.user_id == DINA)))).display_name = "Dinochka"
        for viewer, shown in ((ALI, (alias(DINA), "")), (DINA, ("Dinochka", "dina_private"))):
            with self.subTest(viewer=viewer):
                async with self.sessions() as db:
                    me, dina = await db.get(User, viewer), await db.get(User, DINA)
                    service = CourseGamificationService(db)
                    board = (await service.leaderboard(me))["leaderboard"]
                    near = (await service.rank_window(me, neighbours=True))[1]
                    challenge = CourseChallengeService._user_payload(dina, me)
                rows = [row for row in board + near if row["user_id"] == DINA]
                self.assertTrue(rows)
                self.assertEqual({(row["name"], row["username"]) for row in rows}, {shown})
                self.assertEqual((challenge["name"], challenge["username"]),
                                 shown if viewer == ALI else ("Dina", "dina_private"))
        async with self.sessions() as db:
            self.assertEqual(CourseChallengeService._public_name(await db.get(User, DINA), "User"), alias(DINA))
            self.assertEqual(CourseChallengeService._public_name(await db.get(User, ALI), "User"), "Ali Valiyev")

    # ------------------------------------------------------------ invitations

    async def test_the_invite_is_one_short_link_with_its_qr(self):
        async with self.sessions() as db, db.begin():
            (await db.get(User, CORA)).referral_code = None
        invite = (await self.call(CORA, "overview"))["invite"]
        self.assertRegex(invite["code"], r"^[0-9a-f]{8}$")
        self.assertEqual((await self.call(CORA, "overview"))["invite"], invite)
        self.assertEqual(invite["link"], f"https://hskai.app/i/{invite['code']}")
        rows = invite["qr"]
        self.assertTrue(21 <= len(rows) <= 33 and all(len(row) == len(rows) and set(row) <= {"0", "1"} for row in rows))
        finder = ["1111111", "1000001", "1011101", "1011101", "1011101", "1000001", "1111111"]
        self.assertEqual([row[:7] for row in rows[:7]], finder)
        self.assertEqual([row[-7:] for row in rows[:7]], finder)
        self.assertEqual([row[:7] for row in rows[-7:]], finder)

    async def test_people_of_an_invitation_are_listed_once_and_only_read(self):
        async with self.sessions() as db, db.begin():
            db.add_all([
                Referral(referrer_user_id=ALI, invited_user_id=BEK, status="active", created_at=NOW),
                Referral(referrer_telegram_id=1001, invited_user_telegram_id=1003, status="pending",
                         created_at=NOW - timedelta(days=1)),  # a row from before canonical ids
                Referral(referrer_user_id=DINA, invited_user_id=ALI, status="active", created_at=NOW),
            ])

        async def invited(me):
            by_ref = {self.ref(uid): uid for uid in (ALI, BEK, CORA, DINA)}
            return {by_ref[row["person_ref"]]: (row["state"], row["invite"])
                    for row in (await self.call(me, "overview"))["people"]}

        everyone = {BEK: ("none", "active"), CORA: ("none", "pending"), DINA: ("none", "inviter")}
        self.assertEqual(await invited(ALI), everyone)
        self.assertEqual(await invited(BEK), {ALI: ("none", "inviter")})
        await self.befriend(ALI, BEK)  # an invitation is not a friendship; adding still asks
        self.assertEqual(await invited(ALI), {**everyone, BEK: ("friend", "active")})
        testers = settings(COURSE_FRIENDS_ENABLED=False, COURSE_FRIENDS_ALLOWLIST="1,2")
        people = (await self.call(ALI, "overview", settings_obj=testers))["people"]
        self.assertEqual([row["person_ref"] for row in people], [self.ref(BEK)])
        async with self.sessions() as db:
            rows = (await db.execute(select(Referral.status, Referral.activated_at, Referral.bonus_granted))).all()
        self.assertEqual(sorted(rows), [("active", None, False), ("active", None, False), ("pending", None, False)])

    # ---------------------------------------------------- referrals, cleanup

    # ------------------------------------------------------------- notices

    async def notices(self, uid):
        async with self.sessions() as db:
            return await CourseNotificationService(db).list_for_user(await db.get(User, uid))

    async def test_requests_give_one_nameless_notice_a_local_day_and_no_push(self):
        with patch("app.services.learner_pwa_push.enqueue_event", new=AsyncMock()) as push:
            await self.act(ALI, "add", BEK)
            await self.act(CORA, "add", BEK)
            await self.act(DINA, "add", ALI)
            (notice,) = await self.notices(BEK)
            self.assertEqual((notice["key"], notice["action"]), ("friend_request", "rating"))
            self.assertEqual(len(await self.notices(ALI)), 1)
            # 18:00 in Tashkent; Bek is in China, where the next day has begun.
            self.now = NOW + timedelta(hours=7)
            await self.act(DINA, "add", BEK)
            self.assertEqual(len(await self.notices(BEK)), 2)
            push.assert_not_awaited()
        async with self.sessions() as db:
            rows = (await db.execute(select(CourseUserNotification))).scalars().all()
        for row in rows:
            stored = " ".join(str(getattr(row, column.name)) for column in row.__table__.columns)
            for private in ("Ali", "Cora", "cora", "Dina", self.ref(ALI), self.ref(CORA), self.ref(DINA)):
                self.assertNotIn(private, stored)

    async def test_the_asker_learns_of_an_agreement_but_never_of_a_refusal(self):
        await self.act(ALI, "add", BEK)
        await self.act(BEK, "remove", ALI)
        await self.act(ALI, "add", CORA)
        self.assertEqual(await self.notices(ALI), [])
        await self.act(CORA, "add", ALI)
        (notice,) = await self.notices(ALI)
        self.assertEqual((notice["key"], notice["title"]), ("friend_accepted", "Дархости шумо қабул шуд"))

    async def test_a_request_nobody_will_see_gives_no_notice(self):
        await self.act(BEK, "block", ALI)
        await self.act(ALI, "add", BEK)
        await self.call(CORA, "set_friends_on", False)
        await self.act(ALI, "add", CORA)
        await self.act(ALI, "add", DINA)
        await self.act(ALI, "remove", DINA)
        self.now += timedelta(days=1)
        await self.act(ALI, "add", DINA)  # the same request again, not a new one
        self.assertEqual([len(await self.notices(uid)) for uid in (BEK, CORA, DINA)], [0, 0, 1])

    async def test_a_notice_follows_the_language_the_reader_uses_now(self):
        await self.act(ALI, "add", BEK)
        shown = []
        for language in ("ru", "uz", "tj"):
            async with self.sessions() as db, db.begin():
                (await db.get(User, BEK)).language = language
            shown.append([(row["title"], row["body"]) for row in await self.notices(BEK)])
        self.assertEqual(shown, [
            [("Новая заявка в друзья", "Ответьте в разделе «Друзья».")],
            [("Yangi do'stlik so'rovi", "Do'stlar bo'limida javob bering.")],
            [("Дархости нави дӯстӣ", "Дар бахши «Дӯстон» ҷавоб диҳед.")]])

    # --------------------------------------------------------------- admin

    async def admin(self, days=30):
        async with self.sessions() as db:
            return await friends_metrics(db, since=days and self.now - timedelta(days=days), now=self.now)

    async def test_admin_counts_requests_and_friendships_without_naming_anybody(self):
        self.assertIsNone(await self.admin())  # nobody has used it: no data, not a zero
        await self.befriend(ALI, BEK)
        await self.call(CORA, "action", action="add", code="c0de0001")  # Ali's link
        await self.act(ALI, "remove", CORA)  # declined, Cora still sees "sent"
        await self.act(DINA, "block", CORA)  # a block alone is not a request
        async with self.sessions() as db, db.begin():
            for user in (await db.execute(select(User))).scalars():
                user.last_active_at = self.now - timedelta(days=2 if user.id in (ALI, DINA) else 40)
        value = await self.admin()
        self.assertEqual(value.pop("since"), (self.now - timedelta(days=30)).isoformat())
        self.assertEqual(value, {
            "requests": {"sent": 2, "accepted": 1, "percent": 50.0, "by_source": [
                {"key": "rating", "sent": 1, "accepted": 1, "percent": 100.0},
                {"key": "link", "sent": 1, "accepted": 0, "percent": 0.0}]},
            "friendships": 1, "learners": 2,
            "active": {"accounts": 2, "with_friend": 1, "percent": 50.0},
            "studied_together": 0})

        # A later period has no request of its own; the friendship is a present fact.
        self.now += timedelta(days=8)
        week = await self.admin(days=7)
        self.assertEqual((week["requests"]["sent"], week["requests"]["percent"], week["friendships"]), (0, None, 1))
        self.assertEqual((await self.admin(days=None))["requests"]["sent"], 2)
        await self.act(BEK, "remove", ALI)
        self.assertEqual(((await self.admin())["friendships"], (await self.admin())["learners"]), (0, 0))

    async def test_admin_counts_a_pair_that_studied_on_the_same_day_as_friends(self):
        await self.befriend(ALI, BEK)
        week = self.now.date() - timedelta(days=self.now.weekday())

        async def studied(uid, kind, at):
            async with self.sessions() as db, db.begin():
                db.add(CourseXpEvent(user_id=uid, activity_type=kind, activity_ref=f"{kind}:{at}", xp=10,
                                     activity_date=at.date(), week_start=week, created_at=at))

        before = self.now - timedelta(hours=1)
        await studied(ALI, "lesson", self.now)
        await studied(BEK, "lesson", before)  # the same day, but not friends yet
        await studied(BEK, "reward_chest", self.now)  # a chest is not studying
        await studied(CORA, "lesson", self.now)
        self.assertEqual((await self.admin())["studied_together"], 0)
        await studied(BEK, "test", self.now)
        self.assertEqual((await self.admin())["studied_together"], 1)

    async def test_the_admin_course_view_shows_friends_for_all_platforms_together_only(self):
        await self.befriend(ALI, BEK)
        async with self.sessions() as db, db.begin():
            # The view reads the real clock; the seeded one is a fixed day.
            for row in (await db.execute(select(Pair))).scalars():
                row.requested_at = row.accepted_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        for platform in ("overall", "android", "telegram", "iphone_pwa"):
            async with self.sessions() as db:
                view = await section_projection(
                    db, AnalyticsRequest(section="course", period="monthly", platform=platform), section="course")
            if platform == "overall":
                self.assertEqual(view["metrics"]["friends"]["friendships"], 1)
                self.assertEqual(view["metric_states"]["friends"], {"state": "available", "reason": None})
            else:
                self.assertNotIn("friends", view["metrics"])
                self.assertEqual(view["metric_states"]["friends"],
                                 {"state": "unavailable", "reason": "not_instrumented"})

    async def test_no_action_touches_referrals_or_xp(self):
        async def snapshot():
            async with self.sessions() as db:
                users = (await db.execute(select(
                    User.id, User.discount_referral_count, User.discount_eligible, User.bonus_questions,
                    User.end_date, User.status).order_by(User.id))).all()
                return (users, await db.scalar(select(func.count()).select_from(Referral)),
                        await db.scalar(select(func.count()).select_from(CourseXpEvent)))

        before = await snapshot()
        await self.call(ALI, "action", action="add", code="c0de0002")  # ALI has no inviter
        for me, action, other in ((BEK, "add", ALI), (ALI, "remove", BEK), (ALI, "add", BEK), (BEK, "remove", ALI),
                                  (BEK, "block", ALI), (BEK, "unblock", ALI)):
            await self.act(me, action, other)
        self.assertEqual(await snapshot(), before)

    async def test_account_deletion_removes_every_row_of_that_learner_only(self):
        await self.befriend(ALI, BEK)
        await self.act(CORA, "add", BEK)
        await self.act(BEK, "block", DINA)
        await self.befriend(ALI, CORA)
        async with self.sessions() as db:
            self.assertTrue(await UserRepository(db).delete_by_user_id(BEK))
            await db.commit()
        (row,) = await self.rows()
        self.assertEqual({row.user_low_id, row.user_high_id}, {ALI, CORA})
        self.assertEqual(await self.states(ALI), {CORA: "friend"})
        await self.refused("friend_not_found", ALI, "person", status=404, code="c0de0002")

    async def test_cleanup_forgets_old_requests_but_no_friendship_and_no_block(self):
        await self.act(ALI, "add", BEK)  # will be old
        await self.befriend(ALI, CORA)
        await self.act(BEK, "block", CORA)
        await self.act(ALI, "add", DINA)
        async with self.sessions() as db, db.begin():
            old = NOW - friends.ENDED_RETENTION - timedelta(seconds=1)
            for row in (await db.execute(select(Pair))).scalars():
                row.updated_at = NOW if row.user_high_id == DINA else old
        self.assertEqual(await friends.cleanup_friends_retention(self.sessions, now=NOW), 1)
        self.assertEqual([(row.user_low_id, row.user_high_id) for row in await self.rows()],
                         [(ALI, CORA), (BEK, CORA), (ALI, DINA)])

    async def test_a_failed_cleanup_is_reported_without_details_and_raises_nothing(self):
        with patch.object(friends, "purge_ended_pairs", AsyncMock(side_effect=RuntimeError("private"))), \
                patch.object(friends, "report_server_failure") as report, \
                self.assertLogs(friends.logger, level="WARNING") as logs:
            self.assertIsNone(await friends.cleanup_friends_retention(self.sessions, now=NOW))
        report.assert_called_once_with("friends", "server_exception", "friends_retention")
        self.assertNotIn("private", " ".join(logs.output))


class FriendsSqliteTests(FriendsRules, unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        # The full schema is slow to create: build it once and copy it per test.
        cls.folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.folder.cleanup)
        cls.template = Path(cls.folder.name) / "template.db"
        engine = create_engine(f"sqlite:///{cls.template}")
        Base.metadata.create_all(engine)
        engine.dispose()

    async def asyncSetUp(self):
        path = Path(self.folder.name) / f"{self._testMethodName}.db"
        shutil.copyfile(self.template, path)
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{path}", poolclass=StaticPool,
                                          connect_args={"check_same_thread": False})
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        await seed(self.sessions)

    async def asyncTearDown(self):
        await self.engine.dispose()


if __name__ == "__main__":
    unittest.main()
