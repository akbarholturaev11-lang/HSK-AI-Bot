"""The week with a friend: the rules, on SQLite here and on PostgreSQL in test_course_friend_quests_postgres.py."""
import json
import unittest
from datetime import date, datetime, time, timedelta, timezone
from unittest.mock import AsyncMock, patch

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

import app.db.models  # noqa: F401  (register every table)
from app.api.course_quests import FriendRequest
from app.db.base import Base
from app.db.models.course_friend_quest import CourseFriendQuest as Quest
from app.db.models.course_miniapp_profile import CourseMiniAppProfile as Profile
from app.db.models.course_user_notification import CourseUserNotification as Notice
from app.db.models.course_xp_event import CourseXpEvent as Xp
from app.db.models.smart_reminder import SmartReminderJob, SmartReminderPreference
from app.db.models.user import User
from app.repositories.user_repo import UserRepository
from app.services import course_friend_quest_service as fq
from app.services.course_friend_quest_service import FriendQuestError, FriendQuests
from app.services.course_friends_service import CourseFriendsService, cleanup_friends_retention
from app.services.course_quests_service import CourseQuestsService, QuestsError
from app.services.notification_delivery_service import NotificationDeliveryService
from tests import test_course_friends_service as friends
from tests.test_course_friends_service import ALI, BEK, CORA, DINA

NOW = friends.NOW  # Wednesday 10:00 UTC; Ali is at 15:00, Bek at 18:00
MONDAY = date(2026, 12, 21)
# Bek's week ends three hours before Ali's, and with it the quest of the two.
ENDS = datetime(2026, 12, 27, 16, 0, tzinfo=timezone.utc)


def settings(**kwargs):
    return friends.settings(**{"COURSE_QUESTS_ENABLED": True, "COURSE_QUESTS_ALLOWLIST": "", **kwargs})


class FriendQuestRules:
    now = NOW
    ref = friends.FriendsRules.ref
    serial = 0

    async def call(self, me, method, *args, settings_obj=None, **kwargs):
        """The friends commands, for the friendship under the quest."""
        async with self.sessions() as db:
            service = CourseFriendsService(db, settings_obj or settings(), clock=lambda: self.now)
            result = await getattr(service, method)(await db.get(User, me), *args, **kwargs)
            await db.commit()
            return result

    async def befriend(self, one, other):
        for me, them in ((one, other), (other, one)):
            await self.call(me, "action", action="add", person_ref=self.ref(them))

    async def study(self, user_id, xp, *, at=None, kind="lesson", ref=None):
        at = at or self.now
        async with self.sessions() as db, db.begin():
            offset = await db.scalar(select(Profile.timezone_offset_minutes).where(Profile.user_id == user_id))
            day = (at + timedelta(minutes=offset)).date()
            FriendQuestRules.serial += 1
            db.add(Xp(user_id=user_id, activity_type=kind, activity_ref=ref or f"{kind}:{self.serial}", xp=xp,
                      activity_date=day, week_start=day - timedelta(days=day.weekday()), created_at=at))

    async def quest(self, me, action, other=None, line=None, settings_obj=None):
        async with self.sessions() as db:
            service = FriendQuests(db, settings_obj or settings(), clock=lambda: self.now)
            result = await service.act(await db.get(User, me), action, line=line,
                                       person_ref=self.ref(other) if other else None)
            await db.commit()
            return result

    async def refused(self, me, action, other=None, code="friend_quest_unavailable", **kwargs):
        with self.assertRaises(FriendQuestError) as caught:
            await self.quest(me, action, other, **kwargs)
        self.assertEqual(caught.exception.code, code)

    async def partners(self, me):
        async with self.sessions() as db:
            rows = await FriendQuests(db, settings(), clock=lambda: self.now).partners(await db.get(User, me))
        return [row["name"] for row in rows]

    async def view(self, me, settings_obj=None):
        async with self.sessions() as db:
            user, profile = await db.get(User, me), await db.scalar(select(Profile).where(Profile.user_id == me))
            return await CourseQuestsService(db, settings_obj or settings())._view(user, profile, self.now)

    async def offers(self, me):
        """(can ask, whom the learner waits for, who asks) as names."""
        found = (await self.view(me)).get("friends")
        return found and (found["can_offer"], (found["waiting"] or {}).get("name"),
                          [(row["name"], row["goal"]) for row in found["invites"]])

    async def week(self, me):
        week = (await self.view(me))["week"]
        friend = week.get("friend")
        return week["me"], friend and (friend["name"], friend["xp"]), week["goal"], week["chest"]

    async def open_week(self, me, start=MONDAY):
        async with self.sessions() as db:
            result = await CourseQuestsService(db, settings()).open_chest(
                await db.get(User, me), "week", start, now=self.now)
            await db.commit()
            return result

    async def change(self, user_id, **fields):
        async with self.sessions() as db, db.begin():
            profile = await db.scalar(select(Profile).where(Profile.user_id == user_id))
            for name, value in fields.items():
                setattr(profile, name, value)

    async def notices(self, user_id):
        async with self.sessions() as db:
            return [row.key for row in (await db.scalars(
                select(Notice).where(Notice.user_id == user_id, Notice.key != "friend_request",
                                     Notice.key != "friend_accepted").order_by(Notice.id))).all()]

    async def ready_pair(self, one=ALI, other=BEK):
        await self.befriend(one, other)
        for uid in (one, other):
            await self.study(uid, 20, at=self.now - timedelta(hours=1))

    async def started(self):
        await self.ready_pair()
        await self.quest(ALI, "offer", BEK)
        return await self.quest(BEK, "accept", ALI)

    # ------------------------------------------------------- offer and answer

    async def test_both_agree_and_both_shares_reach_one_chest_each(self):
        await self.ready_pair()
        self.assertEqual(await self.offers(ALI), (True, None, []))
        self.assertEqual(await self.partners(ALI), ["Bekzod"])
        self.assertEqual(await self.quest(ALI, "offer", BEK), {})
        self.assertEqual(await self.offers(ALI), (False, "Bekzod", []))
        # Two newcomers: the floor.
        self.assertEqual(await self.offers(BEK), (False, None, [("Ali", 150)]))
        self.assertEqual((await self.quest(BEK, "accept", ALI))["started"]["name"], "Ali")
        # What was studied before the start is not in it.
        self.assertEqual(await self.week(ALI), (0, ("Bekzod", 0), 150, "locked"))
        self.now += timedelta(hours=1)
        await self.study(ALI, 100)
        await self.study(BEK, 40, kind="voice")
        for kind in ("quest_chest", "challenge_win", "tomorrow_reward", "streak_goal"):
            await self.study(BEK, 200, kind=kind)
        self.assertEqual(await self.week(ALI), (100, ("Bekzod", 40), 150, "locked"))
        self.assertEqual(await self.week(BEK), (40, ("Ali", 100), 150, "locked"))
        with self.assertRaises(QuestsError):
            await self.open_week(ALI)
        await self.study(BEK, 10)
        for uid in (ALI, BEK):
            self.assertEqual((await self.week(uid))[3], "ready")
            opened = await self.open_week(uid)
            self.assertEqual((opened["rewards"], opened["quests"]["week"]["chest"]),
                             ([{"type": "xp", "value": 20}], "opened"))
            self.assertTrue((await self.open_week(uid))["duplicate"])
        self.assertEqual((await self.notices(ALI), await self.notices(BEK)),
                         (["friend_quest_started"], ["friend_quest_offer"]))

    async def test_one_partner_alone_does_not_finish_it(self):
        await self.started()
        self.now += timedelta(hours=1)
        await self.study(ALI, 400)
        self.assertEqual(await self.week(ALI), (400, ("Bekzod", 0), 150, "locked"))
        await self.study(BEK, 10)
        self.assertEqual((await self.week(ALI))[3], "ready")

    async def test_a_no_looks_like_no_answer_and_is_not_asked_again_for_a_week(self):
        await self.ready_pair()
        await self.quest(ALI, "offer", BEK)
        await self.quest(BEK, "decline", ALI)
        self.assertEqual(await self.offers(ALI), (False, "Bekzod", []))
        # The one who said no may still ask.
        self.assertEqual(await self.offers(BEK), (True, None, []))
        await self.quest(ALI, "cancel")
        self.assertEqual(await self.offers(ALI), (False, None, []))
        self.assertEqual(await self.partners(ALI), [])
        await self.refused(ALI, "offer", BEK)
        await self.refused(BEK, "accept", ALI)
        self.now += timedelta(days=5)  # a new week, still less than seven days
        for uid in (ALI, BEK):
            await self.study(uid, 20)
        self.assertEqual((await self.partners(ALI), await self.partners(BEK)), ([], ["Ali"]))
        self.now += timedelta(days=2)
        self.assertEqual(await self.partners(ALI), ["Bekzod"])
        await self.quest(BEK, "offer", ALI)
        self.assertEqual((await self.offers(ALI))[2], [("Bekzod", 150)])

    async def test_an_offer_taken_back_can_be_made_again_and_repeats_no_notice(self):
        await self.ready_pair()
        for _ in range(2):
            await self.quest(ALI, "offer", BEK)
            await self.quest(ALI, "cancel")
        await self.refused(ALI, "cancel")
        await self.quest(ALI, "offer", BEK)
        await self.refused(ALI, "offer", BEK)
        self.assertEqual(await self.notices(BEK), ["friend_quest_offer"])
        self.assertEqual(await self.count(), 1)

    async def test_two_who_ask_each_other_have_started(self):
        await self.ready_pair()
        await self.quest(ALI, "offer", BEK)
        self.assertEqual((await self.quest(BEK, "offer", ALI))["started"]["name"], "Ali")
        self.assertEqual((await self.week(ALI))[1], ("Bekzod", 0))

    async def test_one_quest_at_a_time(self):
        await self.ready_pair()
        await self.ready_pair(CORA, ALI)
        await self.ready_pair(DINA, BEK)
        await self.quest(CORA, "offer", ALI)
        await self.quest(ALI, "offer", BEK)
        await self.quest(BEK, "accept", ALI)
        # Cora still waits, and Ali is not asked any more; Dina does not learn why Bek is not there.
        self.assertEqual((await self.offers(CORA))[1], "Ali")
        self.assertNotIn("friends", await self.view(ALI))
        await self.refused(ALI, "accept", CORA)
        self.assertEqual((await self.offers(DINA), await self.partners(DINA)), ((False, None, []), []))
        await self.refused(DINA, "offer", BEK)

    async def test_who_can_be_asked(self):
        await self.befriend(ALI, BEK)
        await self.study(ALI, 20)
        self.assertEqual(await self.offers(ALI), (False, None, []))  # Bek has not studied this week
        await self.study(BEK, 20, at=NOW - timedelta(days=4))  # last week
        self.assertEqual(await self.partners(ALI), [])
        await self.study(BEK, 5, kind="reward_chest")
        self.assertEqual(await self.partners(ALI), [])
        await self.study(BEK, 20)
        self.assertEqual(await self.partners(ALI), ["Bekzod"])
        for off in ({"friend_quests_enabled": False}, {"friends_enabled": False}):
            await self.change(BEK, **off)
            self.assertEqual(await self.partners(ALI), [], off)
            await self.change(BEK, **dict.fromkeys(off, True))
        # A week whose chest is already earned or opened has no place for a friend.
        await self.study(BEK, 250)
        self.assertEqual(((await self.week(BEK))[3], await self.partners(ALI)), ("ready", []))
        await self.open_week(BEK)
        self.assertEqual(await self.partners(ALI), [])
        await self.refused(ALI, "offer", BEK)
        await self.refused(ALI, "offer", CORA)  # not a friend

    async def test_on_the_last_day_nobody_is_asked(self):
        await self.ready_pair()
        await self.quest(ALI, "offer", BEK)
        self.now = ENDS - timedelta(hours=24, seconds=1)
        self.assertEqual((await self.offers(BEK))[2], [("Ali", 150)])
        self.now = ENDS - timedelta(hours=23)
        self.assertEqual((await self.offers(ALI), await self.offers(BEK)), ((False, None, []),) * 2)
        await self.refused(BEK, "accept", ALI)

    # --------------------------------------------------------------- the week

    async def test_the_week_ends_for_both_at_one_moment(self):
        await self.started()
        views = [(await self.view(uid))["week"] for uid in (ALI, BEK)]
        self.assertEqual({view["seconds_left"] for view in views}, {int((ENDS - self.now).total_seconds())})
        self.assertEqual({view["start"] for view in views}, {"2026-12-21"})
        await self.study(ALI, 100, at=ENDS - timedelta(seconds=1))
        await self.study(BEK, 100, at=ENDS)  # one second late, on both screens
        self.now = ENDS - timedelta(seconds=1)
        self.assertEqual(await self.week(ALI), (100, ("Bekzod", 0), 150, "locked"))
        self.now = ENDS
        self.assertIsNone((await self.week(ALI))[1])

    async def test_a_finished_week_keeps_its_chest_for_both(self):
        await self.started()
        self.now += timedelta(hours=1)
        await self.study(ALI, 100)
        await self.study(BEK, 60)
        self.now = ENDS + timedelta(days=1)
        for uid in (ALI, BEK):
            view = (await self.view(uid))["week"]
            self.assertEqual((view["chest"], view["seconds_left"], view["start"]), ("ready", 0, "2026-12-21"))
            self.assertFalse(view["friend"]["can_nudge"])
            await self.open_week(uid)
            self.assertEqual((await self.view(uid))["week"]["start"], "2026-12-28")
        async with self.sessions() as db:
            weeks = (await db.scalars(select(Xp.week_start).where(Xp.activity_type == "quest_chest"))).all()
        self.assertEqual(weeks, [MONDAY, MONDAY])

    async def test_a_partner_who_stops_costs_nothing(self):
        """The learner's own week with the Panda is what remains, with the chest it had earned."""
        await self.started()
        await self.study(ALI, 5, kind="quest_chest", ref="quest-chest:2026-12-22:first")
        await self.study(ALI, 200)
        self.assertEqual((await self.week(ALI))[1:], (("Bekzod", 0), 150, "locked"))
        self.now = ENDS + timedelta(days=1)
        me, friend, _, chest = await self.week(ALI)
        self.assertEqual((me, friend, chest), (225, None, "ready"))

    async def test_it_ends_for_both_when_one_of_them_leaves(self):
        async def leave(name):
            if name in ("remove", "block"):
                await self.call(BEK, "action", action=name, person_ref=self.ref(ALI))
            elif name == "friends off":
                await self.call(BEK, "set_friends_on", False)
            elif name == "quests off":
                await self.call(BEK, "set_quest_switch", quests_on=False)
            else:
                async with self.sessions() as db:
                    await UserRepository(db).delete_by_user_id(BEK)
                    await db.commit()

        await self.ready_pair()
        for name in ("friends off", "quests off", "remove", "block", "account"):
            with self.subTest(name):
                await self.quest(ALI, "offer", BEK)
                await self.quest(BEK, "accept", ALI)
                self.assertEqual((await self.week(ALI))[1][0], "Bekzod")
                await leave(name)
                self.assertIsNone((await self.week(ALI))[1])
                self.assertEqual(await self.notices(ALI), ["friend_quest_started"])
                await self.call(BEK, "set_friends_on", True) if name == "friends off" else None
                await self.call(BEK, "set_quest_switch", quests_on=True) if name == "quests off" else None
                self.assertIsNone((await self.week(ALI))[1])  # it does not come back
                if name == "remove":
                    await self.befriend(ALI, BEK)
                if name == "block":
                    await self.call(BEK, "action", action="unblock", person_ref=self.ref(ALI))
                    await self.befriend(ALI, BEK)
        self.assertEqual(await self.count(), 0)

    async def test_the_goal_follows_the_usual_weeks_of_the_two(self):
        await self.befriend(ALI, BEK)
        for weeks_ago, xp in ((1, 300), (2, 100), (3, 200), (5, 400), (6, 5000)):  # the last four with study
            await self.study(ALI, xp, at=NOW - timedelta(weeks=weeks_ago))
        await self.study(ALI, 900, at=NOW - timedelta(weeks=1), kind="challenge_win")
        for uid in (ALI, BEK):
            await self.study(uid, 20)
        await self.quest(ALI, "offer", BEK)
        left = (ENDS - self.now) / timedelta(days=7)
        self.assertEqual((await self.offers(BEK))[2], [("Ali", round(1.1 * (250 + 100) * left / 10) * 10)])
        await self.study(ALI, 9000, at=NOW - timedelta(weeks=1))
        self.assertEqual((await self.offers(BEK))[2], [("Ali", 800)])
        await self.quest(BEK, "accept", ALI)
        await self.study(ALI, 9000, at=NOW - timedelta(weeks=1))
        self.assertEqual((await self.week(ALI))[2], 800)

    # --------------------------------------------------------------- reminder

    def reachable(self, value=True):
        return patch.object(NotificationDeliveryService, "reachable", AsyncMock(return_value=value))

    async def can_nudge(self, me):
        return (await self.view(me))["week"]["friend"]["can_nudge"]

    async def test_one_reminder_a_day_to_a_friend_who_has_not_studied(self):
        await self.started()
        with self.reachable():
            self.assertFalse(await self.can_nudge(ALI))  # Bek studied today
            await self.refused(ALI, "nudge", line="go", code="friend_nudge_unavailable")
            self.now = NOW + timedelta(days=1)
            self.assertTrue(await self.can_nudge(ALI))
            self.assertEqual(await self.quest(ALI, "nudge", line="waiting"), {"nudge": BEK})
            self.assertFalse(await self.can_nudge(ALI))
            await self.refused(ALI, "nudge", line="go", code="friend_nudge_unavailable")
            # Bek can still remind Ali; Bek's next day begins at 16:00 UTC.
            self.assertTrue(await self.can_nudge(BEK))
            self.now = datetime(2026, 12, 24, 16, 1, tzinfo=timezone.utc)
            self.assertTrue(await self.can_nudge(ALI))
            await self.quest(ALI, "nudge", line="go")
            await self.change(BEK, friend_reminders_enabled=False)
            self.now += timedelta(days=1)
            self.assertFalse(await self.can_nudge(ALI))
            await self.change(BEK, friend_reminders_enabled=True)
        with self.reachable(False):
            self.assertFalse(await self.can_nudge(ALI))
        self.assertEqual(await self.notices(BEK), ["friend_quest_offer", "friend_nudge_waiting", "friend_nudge_go"])
        async with self.sessions() as db:
            texts = json.dumps([[row.title, row.body, row.params] for row in (await db.scalars(select(Notice))).all()])
        for name in ("Ali", "Valiyev", "Bek"):
            self.assertNotIn(name, texts)

    async def test_the_phone_rings_only_when_the_learner_allows_it(self):
        await self.started()

        async def ring(at):
            with patch.object(NotificationDeliveryService, "deliver", AsyncMock(return_value="telegram")) as deliver:
                outcome = await fq.ring(self.sessions, settings(), object(), BEK, "go", now=at)
            self.assertEqual(deliver.await_count, 1 if outcome else 0)
            return deliver.await_args and deliver.await_args.kwargs

        async def prefer(**fields):
            async with self.sessions() as db, db.begin():
                row = await db.get(SmartReminderPreference, BEK)
                if row is None:
                    db.add(row := SmartReminderPreference(user_id=BEK))
                for name, value in fields.items():
                    setattr(row, name, value)

        noon = datetime(2026, 12, 24, 4, 0, tzinfo=timezone.utc)  # 12:00 for Bek
        sent = await ring(noon)
        self.assertEqual((sent["key"], sent["action"], sent["title"]), ("friend_nudge", "course", "加油！"))
        self.assertTrue(sent["telegram"].text.startswith("加油！\n"))
        self.assertIn("quests=1", sent["telegram"].reply_markup.inline_keyboard[0][0].web_app.url)
        for hour, rings in ((13, True), (14, False), (15, False), (23, False), (24, True)):  # 21, 22, 23, 7 and 8 o'clock
            self.assertIs(bool(await ring(datetime(2026, 12, 24, tzinfo=timezone.utc) + timedelta(hours=hour))), rings)
        await prefer(quiet_start=time(11), quiet_end=time(13))
        self.assertIsNone(await ring(noon))
        self.assertTrue(await ring(noon + timedelta(hours=11)))  # their own quiet hours, not ours
        await prefer(quiet_start=None, quiet_end=None, manual_time_local=time(14, 30))
        self.assertIsNone(await ring(noon))
        self.assertTrue(await ring(noon + timedelta(hours=6)))
        for off in ({"master_enabled": False}, {"pause_until": noon + timedelta(days=1)}):
            await prefer(manual_time_local=None, **off)
            self.assertIsNone(await ring(noon))
            await prefer(**dict.fromkeys(off))
        self.assertTrue(await ring(noon))
        for field in ("notifications_enabled", "friend_reminders_enabled"):
            await self.change(BEK, **{field: False})
            self.assertIsNone(await ring(noon))
            await self.change(BEK, **{field: True})
        async with self.sessions() as db, db.begin():
            db.add(SmartReminderJob(
                user_id=BEK, local_day=date(2026, 12, 24), timezone_name="Asia/Shanghai", policy_version="test",
                day_start_utc=noon - timedelta(hours=12), day_end_utc=noon + timedelta(hours=12),
                scheduled_at=noon - timedelta(hours=1), expires_at=noon + timedelta(hours=1), state="provider_accepted"))
        self.assertIsNone(await ring(noon))
        self.assertTrue(await ring(noon + timedelta(hours=3)))

    async def test_a_failed_send_is_reported_without_the_learner(self):
        with patch.object(fq, "outside_quiet_time", AsyncMock(side_effect=RuntimeError("Bek"))), \
                patch.object(fq, "report_server_failure") as report:
            self.assertIsNone(await fq.ring(self.sessions, settings(), object(), BEK, "go"))
        report.assert_called_once_with("friends", "server_exception", "friends_nudge")

    # --------------------------------------------------------------- closed, settings, cleanup

    async def test_it_needs_both_features_and_a_friend(self):
        await self.study(ALI, 20)
        self.assertNotIn("friends", await self.view(ALI))
        await self.ready_pair()
        for closed in ({"COURSE_FRIENDS_ENABLED": False},
                       {"COURSE_FRIENDS_ENABLED": False, "COURSE_FRIENDS_ALLOWLIST": str(ALI)}):
            self.assertNotIn("friends", await self.view(ALI, settings(**closed)))
        for closed in ({"COURSE_QUESTS_ENABLED": False}, {"COURSE_FRIENDS_ENABLED": False}):
            await self.refused(ALI, "offer", BEK, code="friends_disabled", settings_obj=settings(**closed))
        # A tester's friend outside the list is not offered.
        only_ali = settings(COURSE_QUESTS_ENABLED=False, COURSE_QUESTS_ALLOWLIST=str(ALI))
        self.assertNotIn("friends", await self.view(ALI, only_ali))
        await self.refused(ALI, "offer", BEK, settings_obj=only_ali)

    async def test_the_two_switches(self):
        overview = await self.call(ALI, "overview")
        self.assertEqual((overview["quests_on"], overview["reminders_on"]), (True, True))
        self.assertEqual(await self.call(ALI, "set_quest_switch", reminders_on=False),
                         {"ok": True, "quests_on": True, "reminders_on": False})
        self.assertEqual((await self.call(ALI, "set_quest_switch", quests_on=False))["quests_on"], False)
        overview = await self.call(ALI, "overview")
        self.assertEqual((overview["quests_on"], overview["reminders_on"], overview["friends_on"]), (False, False, True))
        without = await self.call(ALI, "overview", settings_obj=friends.settings())
        self.assertNotIn("quests_on", without)

    async def test_old_weeks_are_forgotten(self):
        await self.started()
        for later, left in ((timedelta(days=29), 1), (timedelta(days=31), 0)):
            await cleanup_friends_retention(self.sessions, now=ENDS + later)
            self.assertEqual(await self.count(), left)

    async def count(self):
        async with self.sessions() as db:
            return await db.scalar(select(func.count()).select_from(Quest))


class FriendQuestTests(FriendQuestRules, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        engine = create_async_engine("sqlite+aiosqlite:///:memory:", poolclass=StaticPool,
                                     connect_args={"check_same_thread": False})
        self.addAsyncCleanup(engine.dispose)
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(engine, expire_on_commit=False)
        await friends.seed(self.sessions)


class FriendRequestTests(unittest.TestCase):
    def test_a_command_carries_exactly_what_it_needs(self):
        ref = "a" * 32
        for good in ({"action": "partners"}, {"action": "cancel"}, {"action": "offer", "person_ref": ref},
                     {"action": "accept", "person_ref": ref}, {"action": "nudge", "line": "go"}):
            FriendRequest(**good)
        for bad in ({"action": "offer"}, {"action": "partners", "person_ref": ref}, {"action": "nudge"},
                    {"action": "nudge", "line": "Salom!"}, {"action": "accept", "person_ref": "1"},
                    {"action": "cancel", "line": "go"}, {"action": "leave"}, {"action": "cancel", "user_id": 2}):
            with self.subTest(bad), self.assertRaises(ValidationError):
                FriendRequest(**bad)


if __name__ == "__main__":
    unittest.main()
