"""Reminder asks and widget offers: the server's rules, reports and transports.

Every number of the owner's rule is checked at its edge: 48 hours, 60 minutes,
1 hour, 2/3/4/5/7/14 days and 2/3/7/8 times. The flows run on SQLite and, when
a disposable loopback database is configured, on PostgreSQL.
"""
import json
import os
import unittest
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from typing import get_args
from unittest.mock import patch

from pydantic import ValidationError
from sqlalchemy import select, update
from starlette.requests import Request

import app.main as main
from app.api.android_course import AndroidStudyPreferencesRequest
from app.api.android_events import AndroidEventRequest
from app.api.miniapp_preferences import CoursePreferencesUpdate
from app.db.models.course_miniapp_event import COURSE_MINIAPP_EVENT_NAMES, CourseMiniAppEvent
from app.db.models.course_miniapp_profile import CourseMiniAppProfile
from app.db.models.smart_reminder import SmartReminderConsent, SmartReminderPreference
from app.db.models.user import User
from app.services import course_optin as optin
from app.services import course_widget_looks as looks
from app.services.android_course_service import AndroidCourseService
from app.services.course_lesson_completion_proof import issue_lesson_completion_proof
from app.services.course_miniapp_analytics_service import PASSIVE_SERVER_EVENT_NAMES
from app.services.course_miniapp_profile_service import CourseMiniAppProfileService
from app.services.course_optin import Facts, OptinReport
from tests import test_android_course_api as android_api
from tests.test_study_time import StudyTimeChecks

PG_URL = os.environ.get("SMART_REMINDER_TEST_DATABASE_URL", "")
OPENED = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)
DAY = timedelta(days=1)


def at(days=0, *, minutes=0, **values):
    """The account ``days`` after it was opened, one lesson a day."""
    now = OPENED + timedelta(days=days, minutes=minutes)
    return Facts(now=now, day=values.pop("day", now.date()), opened_at=OPENED, opened_day=OPENED.date(), **values)


class Phone:
    """One channel's kept counts, reported to as a client does."""

    def __init__(self, channel="android"):
        self.channel, self.profile = channel, SimpleNamespace(moment_state=None)

    @property
    def kept(self):
        return optin._kept(self.profile, self.channel)

    def report(self, key, action, facts, permission=None, device="phone-1"):
        return optin.apply_report(self.profile, self.channel, OptinReport(
            key=key, action=action, permission=permission), facts, device_id=device)


class BannerTests(unittest.TestCase):
    def test_the_account_must_be_older_than_two_days(self):
        self.assertIsNone(optin.banner({}, at(0)))
        self.assertIsNone(optin.banner({}, at(2)))
        self.assertEqual(optin.banner({}, at(2, minutes=1)), {"key": "banner:1"})

    def test_one_viewing_lasts_an_hour_and_counts_once(self):
        phone = Phone()
        first = at(3)
        self.assertEqual(len(phone.report("banner:1", "shown", first)), 1)
        for minutes, key in ((0, "banner:1"), (59, "banner:1"), (60, None), (600, None)):
            with self.subTest(minutes=minutes):
                view = optin.banner(phone.kept, at(3, minutes=minutes))
                self.assertEqual(view and view["key"], key)
        self.assertEqual(phone.report("banner:1", "shown", at(3, minutes=30)), [])
        self.assertEqual(optin.banner(phone.kept, at(4)), {"key": "banner:2"})

    def test_seven_days_daily_then_once_a_week(self):
        phone, seen = Phone(), []
        for days in range(0, 40):
            facts = at(days, minutes=1)
            view = optin.banner(phone.kept, facts)
            if view:
                seen.append(days)
                phone.report(view["key"], "shown", facts)
        self.assertEqual(seen, [2, 3, 4, 5, 6, 7, 8, 15, 22, 29, 36])

    def test_closing_hides_it_for_one_hour_even_inside_the_same_viewing(self):
        phone = Phone()
        phone.report("banner:1", "shown", at(3))
        phone.report("banner:1", "close", at(3, minutes=10))
        self.assertIsNone(optin.banner(phone.kept, at(3, minutes=11)))
        self.assertIsNone(optin.banner(phone.kept, at(3, minutes=69)))
        # Closed just before midnight: the next day waits for the hour too.
        phone.report("banner:2", "shown", at(4, minutes=890))
        phone.report("banner:2", "close", at(4, minutes=895))
        self.assertIsNone(optin.banner(phone.kept, at(4, minutes=954)))
        self.assertEqual(optin.banner(phone.kept, at(4, minutes=955)), {"key": "banner:3"})


class LessonEndTests(unittest.TestCase):
    def run_days(self, days, **facts):
        phone, seen = Phone(), []
        for day in range(days):
            now = at(day, **facts)
            view = optin.ask(phone.kept, now)
            if view:
                seen.append((day, view["reason"]))
                self.assertEqual(len(phone.report(view["key"], "shown", now)), 1)
                # The same day's next lesson, and a report sent twice, change nothing.
                self.assertEqual(phone.report(view["key"], "shown", now), [])
                self.assertIsNone(optin.ask(phone.kept, now))
        return seen

    def test_the_account_opened_today_and_the_very_first_lesson_ask_nothing(self):
        self.assertIsNone(optin.ask({}, at(0)))
        self.assertIsNone(optin.ask({}, at(3, first_lesson=True)))
        self.assertEqual(optin.ask({}, at(1))["reason"], "streak")

    def test_the_gaps_are_two_seven_and_fourteen_days(self):
        self.assertEqual([optin.ask_gap(n) for n in range(1, 8)], [2, 2, 2, 7, 7, 14, 14])

    def test_three_reasons_turn_and_stop_after_six(self):
        self.assertEqual(self.run_days(120, freezes=1, in_league=True), [
            (1, "freeze"), (3, "streak"), (5, "league"), (7, "freeze"), (14, "streak"), (21, "league")])

    def test_a_friend_brings_it_to_eight(self):
        seen = self.run_days(200, freezes=1, in_league=True, friend_streak=True)
        self.assertEqual([day for day, _ in seen], [1, 3, 5, 7, 14, 21, 35, 49])
        self.assertEqual([reason for _, reason in seen], ["friend", "freeze", "streak", "league"] * 2)

    def test_a_reason_that_does_not_fit_is_passed_over(self):
        self.assertEqual(self.run_days(120), [(1, "streak"), (3, "streak")])
        self.assertEqual(self.run_days(120, in_league=True), [
            (1, "streak"), (3, "league"), (5, "streak"), (7, "league")])

    def test_eight_is_the_most_whatever_the_reasons_say(self):
        end = {"n": 8, "day": "2026-12-01", "by": {}}
        self.assertIsNone(optin.ask({"end": end}, at(60)))
        self.assertIsNotNone(optin.ask({"end": {**end, "n": 7}}, at(60)))

    def test_a_day_that_went_back_with_the_time_zone_asks_nothing_twice(self):
        phone = Phone()
        phone.report("lesson_end:1:streak", "shown", at(5))
        west = at(6, day=(OPENED + 4 * DAY).date())
        self.assertIsNone(optin.ask(phone.kept, west))
        phone.report("banner:1", "shown", at(5))
        self.assertIsNone(optin.banner(phone.kept, west))


class SheetTests(unittest.TestCase):
    def test_more_than_five_days_between_two_sheets(self):
        phone = Phone()
        self.assertEqual(optin.sheet(phone.kept, at(4)), {"key": "sheet:1"})
        phone.report("sheet:1", "shown", at(4))
        self.assertIsNone(optin.sheet(phone.kept, at(9)))
        self.assertEqual(optin.sheet(phone.kept, at(9, minutes=1)), {"key": "sheet:2"})

    def test_three_days_after_the_onboarding_or_a_lesson_end(self):
        for key in ("onboarding:1", "lesson_end:1:streak"):
            with self.subTest(key=key):
                phone = Phone()
                phone.report(key, "shown", at(4))
                self.assertIsNone(optin.sheet(phone.kept, at(6)))
                self.assertEqual(optin.sheet(phone.kept, at(7)), {"key": "sheet:1"})

    def test_three_days_after_the_account_was_opened_even_if_nothing_was_asked_there(self):
        self.assertIsNone(optin.sheet({}, at(0)))
        self.assertIsNone(optin.sheet({}, at(2)))
        self.assertEqual(optin.sheet({}, at(3)), {"key": "sheet:1"})

    def test_not_needed_is_never_again_and_a_tap_outside_is_only_later(self):
        phone = Phone()
        phone.report("sheet:1", "shown", at(4))
        phone.report("sheet:1", "close", at(4))
        self.assertIsNotNone(optin.sheet(phone.kept, at(10)))
        phone.report("sheet:2", "shown", at(10))
        phone.report("sheet:2", "never", at(10))
        self.assertIsNone(optin.sheet(phone.kept, at(400)))


class WidgetTests(unittest.TestCase):
    def offer(self, phone, facts, **values):
        return optin.widget(phone.kept, facts, asks_now=values.pop("asks_now", False), **values)

    def test_days_one_two_and_three_have_their_own_screen_once_a_day(self):
        phone = Phone()
        self.assertIsNone(self.offer(phone, at(0, streak=1, first_lesson=True)))
        for day, streak, screen in ((0, 1, "E3"), (1, 2, "E4"), (2, 3, "E5")):
            with self.subTest(streak=streak):
                facts = at(day, streak=streak)
                offer = self.offer(phone, facts)
                self.assertEqual(offer, {"key": f"widget_day:{streak}", "screen": screen, "reward": False,
                                         "without_reminders": False})
                self.assertEqual(phone.report(offer["key"], "shown", facts)[0]["payload"]["screen"], screen)
                self.assertIsNone(self.offer(phone, facts))
        # A streak that starts again offers its first day again.
        self.assertEqual(self.offer(phone, at(9, streak=1))["key"], "widget_day:1")

    def test_the_reward_is_closed_until_the_boost_exists(self):
        self.assertFalse(optin.REWARD_READY)
        self.assertEqual(self.offer(Phone(), at(20, streak=8))["screen"], "E6")

    def test_the_reward_rule_three_times_a_week_apart_from_day_eight(self):
        phone, seen = Phone(), []
        self.assertEqual(self.offer(phone, at(7, streak=7), reward=True)["screen"], "E6")
        for day in range(8, 80):
            facts = at(day, streak=day)
            offer = self.offer(phone, facts, reward=True, asks_now=True)
            if offer:
                self.assertEqual((offer["screen"], offer["reward"]), ("E4", True))
                seen.append(day)
                phone.report(offer["key"], "shown", facts)
        self.assertEqual(seen, [8, 15, 22])
        got = Phone()
        optin._keep(got.profile, "android", {"w": {"reward": {"got": True}}})
        self.assertIsNone(self.offer(got, at(20, streak=20), reward=True, asks_now=True))
        self.assertTrue(self.offer(Phone(), at(1, streak=2), reward=True)["reward"])

    def test_the_quiet_offer_twice_four_days_apart_and_three_after_any_other(self):
        phone, seen = Phone(), []
        phone.report("widget_day:3", "shown", at(2, streak=3))
        for day in range(3, 60):
            facts = at(day, streak=day + 1)
            offer = self.offer(phone, facts)
            if offer:
                self.assertEqual((offer["screen"], offer["without_reminders"]), ("E6", True))
                seen.append(day)
                phone.report(offer["key"], "shown", facts)
        self.assertEqual(seen, [5, 9])

    def test_a_new_scene_is_an_offer_between_the_reward_and_the_quiet_one(self):
        phone, facts = Phone(), at(10, streak=9, looks=9, new_look=True)
        self.assertEqual(self.offer(phone, facts, asks_now=True),
                         {"key": "widget_look:9", "screen": "E14", "reward": False, "without_reminders": False})
        self.assertEqual(self.offer(phone, facts, reward=True)["key"], "widget_reward:1")
        self.assertEqual(self.offer(phone, at(1, streak=2, looks=2, new_look=True))["key"], "widget_day:2")
        self.assertEqual(self.offer(phone, at(10, streak=9, looks=9))["key"], "widget_quiet:1")
        # It counts as any other offer: the quiet one and the reward rest three days after it.
        row = phone.report("widget_look:9", "shown", facts)[0]
        self.assertEqual((row["event"], row["payload"]["screen"], row["payload"]["times"]), ("widget_offer_shown", "E14", 9))
        self.assertEqual(phone.report("widget_look:9", "shown", facts), [])
        self.assertIsNone(self.offer(phone, at(12, streak=11, looks=9), reward=True))
        self.assertIsNotNone(self.offer(phone, at(13, streak=12, looks=9)))
        # Each new scene has its own screen, the day after too.
        self.assertEqual(self.offer(phone, at(11, streak=10, looks=10, new_look=True))["key"], "widget_look:10")

    def test_the_days_offer_takes_the_place_of_the_new_scenes_screen(self):
        for key, covered in (("widget_day:2", True), ("widget_quiet:1", False), ("lesson_end:1:streak", False)):
            with self.subTest(key=key):
                phone = Phone()
                phone.profile.longest_streak = 1
                facts = at(1, streak=2, looks=2)
                looks.unlock_on_award(phone.profile, day=facts.day, streak=2, previous_longest=1,
                                      previous_activity_date=facts.day - DAY, first_activity_today=True)
                self.assertIsNotNone(looks.screen_key(phone.profile, facts.day))
                phone.report(key, "shown", facts)
                self.assertEqual(looks.screen_key(phone.profile, facts.day) is None, covered)
                self.assertEqual(list(looks.opened(phone.profile)), [4, 5])

    def test_the_quiet_offer_waits_on_a_day_of_an_ask(self):
        facts = at(10, streak=9)
        self.assertIsNone(self.offer(Phone(), facts, asks_now=True))
        for key, action, permission in (("lesson_end:1:streak", "shown", None), ("sheet:1", "shown", None),
                                        ("onboarding:1", "shown", None), ("banner:1", "result", "blocked")):
            with self.subTest(key=key):
                phone = Phone()
                phone.report(key, action, facts, permission)
                self.assertIsNone(self.offer(phone, facts))
                self.assertIsNotNone(self.offer(phone, at(11, streak=10)))


class ReportTests(unittest.TestCase):
    def test_only_the_next_number_counts(self):
        phone = Phone()
        for key in ("lesson_end:2:streak", "sheet:3", "banner:2", "widget_quiet:2", "widget_reward:9", "widget_day:4",
                    "widget_look:1"):
            with self.subTest(key=key):
                self.assertEqual(phone.report(key, "shown", at(5)), [])
        self.assertEqual(phone.kept, {})
        # Two phones saw the same first ask; it is one ask.
        self.assertEqual(len(phone.report("lesson_end:1:streak", "shown", at(5), device="phone-1")), 1)
        self.assertEqual(phone.report("lesson_end:1:streak", "shown", at(5), device="phone-2"), [])
        self.assertEqual(phone.kept["end"], {"n": 1, "day": "2026-12-06", "next": "league", "by": {"streak": 1}})

    def test_events_say_screen_reason_number_and_channel(self):
        phone = Phone("pwa")
        shown = phone.report("lesson_end:1:freeze", "shown", at(5))[0]
        self.assertEqual((shown["event"], shown["dedupe"]), ("optin_shown", "optin:pwa:lesson_end:1:freeze"))
        self.assertEqual(shown["payload"], {"screen": "E9", "reason": "freeze", "times": 1, "channel": "pwa"})
        answer = phone.report("lesson_end:1:freeze", "accept", at(5))
        self.assertEqual([row["event"] for row in answer], ["optin_answered"])
        self.assertEqual(answer[0]["payload"]["action"], "accept")
        result = phone.report("lesson_end:1:freeze", "result", at(5), "granted")
        self.assertEqual([(row["event"], row["payload"]["state"]) for row in result],
                         [("optin_system_result", "granted")])

    def test_a_permission_change_is_one_event_per_phone(self):
        phone = Phone()
        self.assertEqual(phone.report("state", "changed", at(1), "askable"), [], "the first state is no change")
        self.assertEqual(phone.report("state", "changed", at(2), "askable"), [])
        change = phone.report("state", "changed", at(3), "granted")
        self.assertEqual(change[0]["payload"], {"channel": "android", "previous": "askable", "state": "granted"})
        self.assertEqual(phone.report("state", "changed", at(3), "blocked", device="phone-2"), [])
        self.assertEqual(phone.report("state", "changed", at(3), "granted"), [])
        for n in range(20):
            phone.report("state", "changed", at(4), "blocked", device=f"many-{n:03d}")
        self.assertEqual(len(phone.kept["phones"]), optin.DEVICES_KEPT)

    def test_the_web_has_no_widget_and_settings_is_not_an_offer(self):
        self.assertEqual(Phone("pwa").report("widget_day:1", "shown", at(1, streak=1)), [])
        phone = Phone()
        rows = phone.report("widget_settings:1", "accept", at(1))
        self.assertEqual([(row["event"], row["payload"]["screen"]) for row in rows], [("widget_offer_answered", "E13")])
        self.assertEqual(phone.kept, {})

    def test_a_request_says_exactly_one_known_thing(self):
        for body in ({"key": "banner:0", "action": "shown"}, {"key": "lesson_end:1", "action": "shown"},
                     {"key": "lesson_end:1:sale", "action": "shown"}, {"key": "banner:1:streak", "action": "shown"},
                     {"key": "banner:1", "action": "changed", "permission": "granted"},
                     {"key": "state", "action": "shown"}, {"key": "state", "action": "changed"},
                     {"key": "banner:1", "action": "result"}, {"key": "banner:1", "action": "shown", "user_id": 2},
                     {"key": "banner:1\n", "action": "shown"}):
            for model in (CoursePreferencesUpdate, AndroidStudyPreferencesRequest):
                with self.subTest(body=body, model=model.__name__), self.assertRaises(ValidationError):
                    model.model_validate({"optin": body})
        for model in (CoursePreferencesUpdate, AndroidStudyPreferencesRequest):
            self.assertEqual(model.model_validate({"optin": {"key": "banner:1", "action": "shown"}}).optin.key, "banner:1")

    def test_every_key_the_server_sends_is_accepted_back(self):
        facts = at(9, streak=9, freezes=1, in_league=True)
        keys = [optin.banner({}, facts)["key"], optin.sheet({}, facts)["key"], optin.ask({}, facts)["key"],
                optin.widget({}, facts, asks_now=False)["key"],
                optin.widget({}, at(9, streak=2), asks_now=False)["key"],
                optin.widget({}, at(9, streak=9, looks=9, new_look=True), asks_now=False)["key"]]
        facts = at(9, streak=9, looks=9)
        for key in keys:
            self.assertEqual(len(Phone().report(key, "shown", facts)), 1, key)

    def test_events_are_known_and_never_count_as_study(self):
        names = {"optin_shown", "optin_answered", "optin_system_result", "reminder_state_changed",
                 "widget_offer_shown", "widget_offer_answered", "android_widget_removed"}
        self.assertLessEqual(names, set(COURSE_MINIAPP_EVENT_NAMES))
        self.assertLessEqual(names, set(PASSIVE_SERVER_EVENT_NAMES))
        self.assertIn("android_widget_removed", get_args(AndroidEventRequest.model_fields["event_name"].annotation))

    def test_a_damaged_state_is_an_empty_one(self):
        for raw in ("[]", "{", json.dumps({"optin": 3}), json.dumps({"optin": {"android": {
                "bar": {"n": "7", "at": "soon"}, "end": {"n": -2, "by": []}, "sheet": 4, "w": {"day": 5}}}})):
            kept = optin._kept(SimpleNamespace(moment_state=raw), "android")
            facts = at(9, streak=9)
            with self.subTest(raw=raw):
                self.assertEqual(optin.banner(kept, facts), {"key": "banner:1"})
                self.assertEqual(optin.ask(kept, facts)["reason"], "streak")
                self.assertIsNotNone(optin.sheet(kept, facts))
                self.assertIsNotNone(optin.widget(kept, facts, asks_now=False))


class OptinFlowChecks:
    postgres = False
    # The study-time suite's three real transports, without its tests.
    asyncTearDown = StudyTimeChecks.asyncTearDown
    telegram, send = StudyTimeChecks.telegram, StudyTimeChecks.send

    async def asyncSetUp(self):
        await StudyTimeChecks.asyncSetUp(self)
        self.settings.COURSE_REMINDER_OPTIN_ENABLED = True
        opened = datetime.now(timezone.utc) - 3 * DAY
        async with self.sessions() as session:
            await session.execute(update(User).values(created_at=opened))
            await session.commit()

    async def report(self, host, key, action, permission=None, **kwargs):
        body = {"key": key, "action": action, **({"permission": permission} if permission else {})}
        return (await self.send(host, {"optin": body}, **kwargs)).get("optin")

    async def view(self, name, channel="android", uid=1, **values):
        async with self.sessions() as session:
            user = await session.get(User, uid)
            profile = await CourseMiniAppProfileService(session).get_or_create(uid)
            result = await getattr(optin, name)(session, user, profile, self.settings, channel=channel, **values)
            await session.rollback()
            return result

    async def events(self):
        async with self.sessions() as session:
            rows = (await session.execute(select(CourseMiniAppEvent.event_name, CourseMiniAppEvent.payload_json).where(
                CourseMiniAppEvent.source == "course_optin").order_by(CourseMiniAppEvent.id))).all()
        return [(name, json.loads(raw)) for name, raw in rows]

    async def test_off_changes_nothing_and_a_listed_learner_has_it(self):
        self.settings.COURSE_REMINDER_OPTIN_ENABLED = False
        self.assertIsNone(await self.view("home"))
        self.assertIsNone(await self.view("lesson_end", gamification={"streak": 1}))
        for host in ("android", "pwa"):
            self.assertIsNone(await self.report(host, "banner:1", "shown"))
        self.assertEqual(await self.events(), [])
        self.settings.COURSE_REMINDER_OPTIN_ALLOWLIST = "7, 1"
        self.assertIsNotNone(await self.view("home"))
        self.assertIsNone(await self.view("home", uid=2))

    async def test_each_channel_reports_and_counts_for_itself(self):
        for host in ("android", "pwa"):
            with self.subTest(host=host):
                self.assertEqual(await self.view("home", host), {"banner": {"key": "banner:1"}, "sheet": {"key": "sheet:1"},
                                                                 **({"look": None} if host == "android" else {})})
                fresh = await self.report(host, "banner:1", "shown")
                self.assertEqual(fresh["banner"], {"key": "banner:1"}, "the same viewing goes on")
                self.assertIsNone((await self.report(host, "banner:1", "close"))["banner"])
                await self.report(host, "banner:1", "shown")
                self.assertIsNone((await self.report(host, "sheet:1", "shown"))["sheet"])
        events = await self.events()
        self.assertEqual([name for name, _ in events], ["optin_shown", "optin_answered", "optin_shown"] * 2)
        self.assertEqual([payload["channel"] for _, payload in events], ["android"] * 3 + ["pwa"] * 3)
        self.assertTrue({"screen": "E7", "times": 1}.items() <= events[0][1].items())

    async def test_the_onboarding_screens_open_for_everyone_or_for_the_listed_account(self):
        async def guest(channel="android"):
            async with self.sessions() as session:
                return await optin.onboarding(session, None, None, self.settings, channel=channel)

        self.assertTrue(await guest())
        self.assertTrue(await self.view("onboarding"))
        # A web push that is not set up could remind of nothing, so the web does not ask.
        self.assertFalse(await guest("pwa"))
        self.assertFalse(await self.view("onboarding", "pwa"))
        with patch("app.services.learner_pwa_push.subscription_config", return_value=("key", None)):
            self.assertTrue(await guest("pwa"))
            self.assertTrue(await self.view("onboarding", "pwa"))
        # The list names accounts, and a guest is none yet.
        self.settings.COURSE_REMINDER_OPTIN_ENABLED = False
        self.settings.COURSE_REMINDER_OPTIN_ALLOWLIST = "1"
        self.assertFalse(await guest())
        self.assertTrue(await self.view("onboarding"))
        self.assertFalse(await self.view("onboarding", uid=2))
        async with self.sessions() as session:
            session.add(SmartReminderPreference(user_id=1, master_enabled=False))
            await session.commit()
        self.assertFalse(await self.view("onboarding"), "their own OFF is never asked about")

    async def test_the_onboardings_answers_come_after_sign_in_and_count_once(self):
        steps = [("onboarding:1", "shown", None), ("onboarding:1", "accept", None), ("onboarding:1", "result", "blocked"),
                 ("widget_onboarding:1", "shown", None), ("widget_onboarding:1", "accept", None)]
        for _ in range(2):
            for key, action, permission in steps:
                fresh = await self.report("android", key, action, permission)
        # Asked today: the sheet rests, and the widget is not offered again at a lesson's end.
        self.assertEqual(fresh, {"banner": {"key": "banner:1"}, "sheet": None, "look": None})
        end = await self.view("lesson_end", gamification={"streak": 5})
        self.assertIsNone(end["widget"])
        self.assertEqual([(name, payload["screen"]) for name, payload in await self.events()], [
            ("optin_shown", "E1"), ("optin_answered", "E1"), ("optin_system_result", "E1"),
            ("widget_offer_shown", "E2"), ("widget_offer_answered", "E2")])

    async def test_telegram_has_nothing_to_ask(self):
        self.assertIsNone(await self.view("home", "telegram"))
        await self.send("telegram", {"optin": {"key": "banner:1", "action": "shown"}}, status=422)
        self.assertEqual(await self.events(), [])

    async def test_a_report_does_not_touch_activity_or_the_other_choices(self):
        async with self.sessions() as session:
            before = (await session.get(User, 1)).last_active_at
        await self.report("pwa", "banner:1", "shown")
        async with self.sessions() as session:
            self.assertEqual((await session.get(User, 1)).last_active_at, before)
            profile = await session.scalar(select(CourseMiniAppProfile).where(CourseMiniAppProfile.user_id == 1))
        self.assertIsNone(profile.streak_target_days)
        self.assertTrue(profile.notifications_enabled)

    async def test_a_learner_who_turned_reminders_off_is_asked_nothing(self):
        nothing, end = {"banner": None, "sheet": None}, {"ask": None, "widget": None}
        game = {"streak": 1, "weekly_xp": 20}

        async def both(device_id="android-1"):
            return (await self.view("home", device_id=device_id),
                    await self.view("lesson_end", device_id=device_id, gamification=game))

        self.assertNotEqual(await both(), (nothing, end))
        async with self.sessions() as session:
            session.add(SmartReminderConsent(user_id=1, channel="android", source_key="intent:android:android-1",
                                             device_id="android-1", state="off", source="user_intent"))
            await session.commit()
        self.assertEqual(await both(), (nothing, end))
        # The other phone and the web did not say so.
        self.assertNotEqual(await both("android-2"), (nothing, end))
        self.assertNotEqual(await self.view("home", "pwa", device_id="pwa-1"), nothing)
        async with self.sessions() as session:
            session.add(SmartReminderPreference(user_id=1, master_enabled=False))
            await session.commit()
        self.assertEqual(await both("android-2"), (nothing, end))
        self.assertEqual(await self.view("home", "pwa", device_id="pwa-1"), nothing)
        async with self.sessions() as session:
            profile = await CourseMiniAppProfileService(session).get_or_create(2)
            profile.notifications_enabled = False
            await session.commit()
        self.assertEqual(await self.view("home", uid=2), nothing)

    async def test_a_lesson_end_brings_one_ask_and_one_offer(self):
        async with self.sessions() as session:
            profile = await CourseMiniAppProfileService(session).get_or_create(1)
            profile.streak_freezes = 1
            await session.commit()
        game = {"streak": 2, "weekly_xp": 40}
        view = await self.view("lesson_end", gamification=game)
        self.assertEqual(view["ask"], {"key": "lesson_end:1:freeze", "reason": "freeze"})
        self.assertEqual((view["widget"]["key"], view["widget"]["reward"]), ("widget_day:2", False))
        self.assertIsNone((await self.view("lesson_end", "pwa", gamification=game))["widget"])
        await self.report("android", "lesson_end:1:freeze", "shown")
        await self.report("android", "widget_day:2", "shown")
        self.assertEqual(await self.view("lesson_end", gamification=game), {"ask": None, "widget": None})
        # The web did not ask yet, and a stored answer of another day asks nothing.
        self.assertIsNotNone((await self.view("lesson_end", "pwa", gamification=game))["ask"])
        old = {**game, "local_date": (date.today() - 2 * DAY).isoformat()}
        self.assertEqual(await self.view("lesson_end", "pwa", gamification=old), {"ask": None, "widget": None})

    async def test_a_permission_change_is_recorded_once(self):
        for permission in ("askable", "granted", "granted", "blocked"):
            await self.report("pwa", "state", "changed", permission)
        self.assertEqual([(name, payload["previous"], payload["state"]) for name, payload in await self.events()], [
            ("reminder_state_changed", "askable", "granted"), ("reminder_state_changed", "granted", "blocked")])

    async def test_a_failing_decision_costs_neither_the_map_nor_the_lesson(self):
        async with self.sessions() as session:
            user = await session.get(User, 1)
            profile = await CourseMiniAppProfileService(session).get_or_create(1)
            profile.xp_total = 77
            with patch.object(optin, "banner", side_effect=RuntimeError("broken")), \
                    patch.object(optin, "report_server_failure") as report:
                self.assertIsNone(await optin.safely(session, optin.home(
                    session, user, profile, self.settings, channel="pwa"), "v3_pwa_map"))
            report.assert_called_once_with("notifications", "server_exception", "v3_pwa_map")
            await session.commit()
        async with self.sessions() as session:
            self.assertEqual(await session.scalar(select(CourseMiniAppProfile.xp_total)), 77)

    async def web_lesson(self, client):
        """One real lesson completion, as the web routes run it."""
        async with self.sessions() as session:
            user = await main.UserRepository(session).get_by_telegram_id_for_update(1001)
            response = await main._v3_complete_lesson_for_canonical_actor(
                session, user, {"lesson_id": 1, "level": "hsk1", "mistakes": [],
                                "completion_proof": issue_lesson_completion_proof(
                                    user_id=1, level="hsk1", lesson_order=1, secret=main.settings.BOT_TOKEN)},
                lesson_order=1, lesson_session_id=None, lesson_mistakes=[], telegram_id=1001, analytics_client=client)
        self.assertEqual(response.status_code, 200, response.body)
        return json.loads(response.body)

    async def test_the_real_web_map_and_lesson_carry_it_only_for_the_installed_app(self):
        async def course_map(source):
            async with self.sessions() as session:
                user = await session.get(User, 1)
                request = Request({"type": "http", "method": "GET", "path": "/", "query_string": b"", "headers": []})
                response = await main._course_v3_map_for_user(
                    request, session, user, telegram_id=1001, default_source=source)
                await session.rollback()
                return json.loads(response.body)

        with patch.object(main, "settings", main.settings.model_copy(update={"COURSE_REMINDER_OPTIN_ENABLED": True})):
            self.assertEqual((await course_map("pwa_course_v3"))["optin"]["banner"], {"key": "banner:1"})
            self.assertNotIn("optin", await course_map("course_v3"))
            first = await self.web_lesson("iphone_pwa")
            # The very first lesson ends with the day-1 streak alone.
            self.assertEqual(first["optin"], {"ask": None, "widget": None})
            again = await self.web_lesson("iphone_pwa")
            self.assertTrue(again["duplicate"])
            self.assertIn("optin", again)
            self.assertNotIn("optin", await self.web_lesson("telegram"))
        self.assertNotIn("optin", await course_map("pwa_course_v3"))
        self.assertNotIn("optin", await self.web_lesson("iphone_pwa"))


class SQLiteOptinFlowTests(OptinFlowChecks, unittest.IsolatedAsyncioTestCase):
    pass


@unittest.skipUnless(PG_URL, "Set disposable loopback SMART_REMINDER_TEST_DATABASE_URL")
class PostgreSQLOptinFlowTests(OptinFlowChecks, unittest.IsolatedAsyncioTestCase):
    postgres = True


class AndroidOptinTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp, asyncTearDown = (
        android_api.AndroidCourseServiceTests.asyncSetUp, android_api.AndroidCourseServiceTests.asyncTearDown)
    _token = android_api.AndroidCourseServiceTests._token

    async def test_the_real_map_and_lesson_carry_it(self):
        settings = android_api._settings()
        event_id = "android:0d1f2e3a4b5c6d7e8f90a1b2c3d4e5f6"
        async with self.sessions() as session:
            token = await self._token(session)
            await session.execute(update(User).values(created_at=datetime.now(timezone.utc) - 3 * DAY))
            await session.commit()
            service = AndroidCourseService(session, settings)
            self.assertNotIn("optin", await service.course_map(token))
            settings.COURSE_REMINDER_OPTIN_ENABLED = True
            self.assertEqual((await service.course_map(token))["optin"],
                             {"banner": {"key": "banner:1"}, "sheet": {"key": "sheet:1"}, "look": None})
            first = await service.complete(token, lesson_order=1, event_id=event_id)
            self.assertEqual(first["optin"], {"ask": None, "widget": None})
            # A stored answer never keeps an old ask: the retry gets today's decision.
            stored = await session.scalar(select(CourseMiniAppEvent.payload_json).where(
                CourseMiniAppEvent.event_name == "lesson_completed"))
            self.assertNotIn("optin", stored)
            second = await service.complete(token, lesson_order=2, event_id=event_id[:-1] + "7")
            # A learner starts with a freeze, so its reason is the first that holds.
            self.assertEqual((second["optin"]["ask"]["reason"], second["optin"]["widget"]["screen"]), ("freeze", "E3"))
            look = {"key": "widget_look:1"}
            self.assertEqual((await service.course_map(token))["optin"]["look"], look)
            shown = await service.set_study_preferences(token, optin=OptinReport(key="widget_day:1", action="shown"))
            # That screen carried today's scene, so the scene's own one does not follow on the map.
            self.assertIsNone(shown["optin"]["look"])
            self.assertIsNone((await service.course_map(token))["progress"]["widget_looks"]["moment_key"])
            await service.set_study_preferences(token, optin=OptinReport(
                key=second["optin"]["ask"]["key"], action="shown"))
            retry = await service.complete(token, lesson_order=2, event_id=event_id[:-1] + "7")
            self.assertTrue(retry["duplicate"])
            self.assertEqual(retry["optin"], {"ask": None, "widget": None})

    async def test_the_onboarding_status_opens_its_two_screens_until_it_is_done(self):
        settings = android_api._settings()
        async with self.sessions() as session:
            token = await self._token(session)
            service = AndroidCourseService(session, settings)
            profile = await CourseMiniAppProfileService(session).get_or_create(1)
            profile.onboarding_completed_at = None
            await session.commit()
            self.assertNotIn("optin", await service.onboarding_status(token))
            settings.COURSE_REMINDER_OPTIN_ENABLED = True
            self.assertIs((await service.onboarding_status(token))["optin"], True)
            with patch("app.services.course_optin.turned_off", side_effect=RuntimeError("synthetic")), \
                    patch("app.services.course_optin.report_server_failure") as told, \
                    self.assertLogs("app.services.course_optin", "ERROR"):
                status = await service.onboarding_status(token)
            self.assertTrue(status["ok"], "a failed decision never costs the onboarding")
            self.assertNotIn("optin", status)
            told.assert_called_once_with("notifications", "server_exception", "v3_android_course_onboarding")
            profile = await CourseMiniAppProfileService(session).get_or_create(1)
            profile.onboarding_completed_at = datetime.now(timezone.utc)
            await session.commit()
            self.assertNotIn("optin", await service.onboarding_status(token))


if __name__ == "__main__":
    unittest.main()
