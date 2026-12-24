"""ALR-33, ALR-34 and ALR-35: winning a broken streak back, the goals after 50 days,
the day of a return and the month of the streak window.

Pure rules, then the real award on SQLite and, when a disposable loopback database
is configured, PostgreSQL. With the switch off nothing here may change the streak.
"""
import json
import unittest
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.api.miniapp_preferences import (
    CoursePreferencesUpdate, PreferencesError, apply_course_preferences, create_miniapp_preferences_router,
)
from app.config import settings
from app.db.models.course_miniapp_event import CourseMiniAppEvent
from app.db.models.course_miniapp_profile import CourseMiniAppProfile
from app.db.models.course_xp_event import CourseXpEvent
from app.db.models.user import User
from app.services import course_moments as moments
from app.services import course_streak_freeze as freezes
from app.services import course_streak_journey as journey
from app.services.course_gamification_service import CourseGamificationService
from app.services.course_miniapp_profile_service import CourseMiniAppProfileService
from app.services.course_year_review import home_state
from tests.test_course_streak_freeze import PG_URL, FreezeFlowChecks, _profile

START = date(2026, 12, 7)  # a Monday


class JourneyRules(unittest.TestCase):
    def test_the_switch_opens_for_everyone_or_for_the_listed(self):
        for enabled, listed, user, expected in (
            (False, "", 3, False), (False, "3", 3, True), (False, " 7, 3 ", 3, True), (False, "33", 3, False),
            (True, "", 3, True), (None, None, 3, False), ("true", "", 3, False),
        ):
            conf = SimpleNamespace(COURSE_STREAK_JOURNEY_ENABLED=enabled, COURSE_STREAK_JOURNEY_ALLOWLIST=listed)
            self.assertIs(journey.is_open(conf, user), expected, (enabled, listed))
        self.assertFalse(journey.is_open(SimpleNamespace(), 3))

    def test_the_ladder_goes_on_after_fifty_days(self):
        self.assertEqual(moments.next_goals(50), [75, 100, 150])
        self.assertEqual(moments.next_goals(0), [7, 14, 30])
        self.assertEqual(moments.next_goals(299), [300, 365])
        self.assertEqual(moments.next_goals(365), [])
        self.assertEqual([moments.goal_xp(n) for n in (7, 14, 30, 50, 75, 100, 365)], [35, 140, 210, 350, 525, 700, 2555])
        closed = SimpleNamespace()
        self.assertTrue(journey.goal_allowed(closed, 1, 50))
        self.assertFalse(journey.goal_allowed(closed, 1, 75))
        self.assertFalse(journey.goal_allowed(SimpleNamespace(COURSE_STREAK_JOURNEY_ENABLED=True), 1, 60))

    def test_the_database_the_api_and_the_ladder_hold_the_same_goals(self):
        from typing import get_args

        from app.api.android_course import AndroidStudyPreferencesRequest

        for model in (CoursePreferencesUpdate, AndroidStudyPreferencesRequest):
            literal = next(arg for arg in get_args(model.model_fields["streak_target_days"].annotation) if get_args(arg))
            self.assertEqual(get_args(literal), moments.GOAL_LADDER)
        check = next(str(c.sqltext) for c in CourseMiniAppProfile.__table__.constraints
                     if "streak_target_days" in str(getattr(c, "sqltext", "")))
        self.assertIn("(" + ", ".join(map(str, moments.GOAL_LADDER)) + ")", check)

    def test_the_window_for_the_lessons_closes_by_itself(self):
        profile = _profile()
        freezes.record_break(profile, previous_streak=12, previous_activity_date=START)
        opened = START + timedelta(days=3)
        freezes.open_earnback(profile, opened, need=3, days=3)
        views = [freezes.earnback_view(profile, opened + timedelta(days=n)) for n in range(-1, 4)]
        self.assertEqual([v and v["days_left"] for v in views], [None, 3, 2, 1, None])
        self.assertEqual(views[1], {"lost": 12, "done": 0, "need": 3, "until": "2026-12-13", "days_left": 3})
        self.assertIsNone(freezes.count_earnback(profile, opened + timedelta(days=3), lesson=True))
        self.assertNotIn("earnback", json.loads(profile.streak_freeze_state))

    def test_damaged_state_opens_nothing(self):
        for state in (None, "{", "[]", '{"earnback":3}', '{"earnback":{"until":"x"}}',
                      '{"earnback":{"until":"2027-01-01","day":"2026-12-01"}}'):
            profile = _profile(streak_freeze_state=state, moment_state='{"boost_until":"soon","comeback_day":7}')
            self.assertIsNone(freezes.earnback_view(profile, START), state)
            self.assertIsNone(freezes.count_earnback(profile, START, lesson=True), state)
            self.assertIsNone(journey.view(profile, START, streak=0)["boost"])

    def test_ten_minutes_after_the_first_lesson_of_a_return(self):
        day, now = START + timedelta(days=20), datetime(2026, 12, 27, 9, 0, tzinfo=timezone.utc)
        profile = _profile(last_activity_date=START)
        self.assertTrue(journey.is_comeback_day(profile, day))
        self.assertEqual(journey.view(profile, day, streak=0, now=now)["boost"],
                         {"factor": 2, "minutes": 10, "seconds_left": None})
        journey.came_back(profile, day)
        # Practice does not start it, a lesson does.
        self.assertFalse(journey.boosted(profile, day, activity_type="voice", now=now))
        profile.last_activity_date = day
        self.assertEqual(journey.view(profile, day, streak=1, now=now)["boost"]["seconds_left"], None)
        self.assertTrue(journey.boosted(profile, day, activity_type="lesson", now=now))
        self.assertTrue(journey.boosted(profile, day, activity_type="lesson", now=now + timedelta(minutes=9, seconds=59)))
        self.assertFalse(journey.boosted(profile, day, activity_type="lesson", now=now + timedelta(minutes=10)))
        self.assertEqual(journey.view(profile, day, streak=1, now=now + timedelta(seconds=96))["boost"]["seconds_left"], 504)
        self.assertEqual(journey.view(profile, day, streak=1, now=now)["boost"]["until_ms"], int(now.timestamp() + 600) * 1000)
        self.assertIsNone(journey.view(profile, day, streak=1, now=now + timedelta(hours=1))["boost"])

    def test_a_week_away_is_not_a_long_pause(self):
        self.assertFalse(journey.is_comeback_day(_profile(last_activity_date=START), START + timedelta(days=7)))
        self.assertTrue(journey.is_comeback_day(_profile(last_activity_date=START), START + timedelta(days=8)))
        self.assertFalse(journey.is_comeback_day(_profile(), START))

    def test_the_asked_month(self):
        self.assertEqual(journey.month_of(None, START), date(2026, 12, 1))
        self.assertEqual(journey.month_of("2026-02", START), date(2026, 2, 1))
        for wrong in ("2027-01", "2026-13", "2026-1", "26-12", "", "2026-12-01"):
            with self.assertRaises(ValueError):
                journey.month_of(wrong, START)


class TelegramMonthTests(unittest.IsolatedAsyncioTestCase):
    async def ask(self, value, *, signed=True, body=None):
        @asynccontextmanager
        async def session():
            yield SimpleNamespace()

        app = FastAPI()
        app.include_router(create_miniapp_preferences_router(
            session_factory=session, settings_obj=SimpleNamespace(BOT_TOKEN="123:test"),
            profile_service_factory=lambda s: SimpleNamespace()))
        repo = SimpleNamespace(get_by_telegram_id=AsyncMock(return_value=SimpleNamespace(id=9)))
        with patch("app.api.miniapp_preferences.extract_verified_webapp_user_id", return_value=55 if signed else None), \
                patch("app.api.miniapp_preferences.UserRepository", return_value=repo), \
                patch.object(journey, "calendar", AsyncMock(return_value=value)) as calendar:
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                response = await client.post("/api/v3/streak/month", headers={"X-Telegram-Init-Data": "signed"},
                                             json=body or {})
        return response, calendar

    async def test_only_the_signed_learner_reads_their_month(self):
        response, calendar = await self.ask({"month": "2026-11"}, body={"month": "2026-11"})
        self.assertEqual((response.status_code, response.json()), (200, {"ok": True, "month": {"month": "2026-11"}}))
        self.assertEqual(calendar.await_args.args[2:], (9, "2026-11"))
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual((await self.ask(None))[0].status_code, 404)
        self.assertEqual((await self.ask({}, signed=False))[0].status_code, 401)
        self.assertEqual((await self.ask({}, body={"month": "2026-13"}))[0].status_code, 422)


class JourneyFlowChecks(FreezeFlowChecks):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.enterContext(patch.object(settings, "COURSE_STREAK_JOURNEY_ENABLED", True))

    async def broken(self, days=12, missed=2, **profile):
        """A streak of ``days`` and the first lesson after ``missed`` days; returns (day, snapshot)."""
        await self.run_days(START, days)
        await self.set_profile(streak_freezes=0, **profile)
        day = START + timedelta(days=days + missed)
        return day, await self.award(day, "back")

    async def practice(self, day, ref):
        async with self.sessions() as session:
            user = await session.get(User, 1)
            with patch.object(CourseGamificationService, "_local_day", return_value=day):
                snapshot = await CourseGamificationService(session).award(
                    user, activity_type="voice", activity_ref=ref, base_xp=10)
            await session.commit()
        return snapshot

    async def prefer(self, day, **values):
        async with self.sessions() as session:
            user = await session.get(User, 1)
            with patch.object(CourseGamificationService, "_local_day", return_value=day):
                profile = await apply_course_preferences(
                    CourseMiniAppProfileService(session), 1, CoursePreferencesUpdate.model_validate(values), user=user)
            await session.commit()
            return profile

    async def test_three_lessons_in_two_days_win_the_streak_back(self):
        day, first = await self.broken()
        self.assertEqual((first["streak"], first["streak_reset"]), (1, True))
        self.assertEqual(first["moment"]["kind"], "ignite")
        self.assertFalse(first["moment"]["ask_goal"], "the way back takes the goal's place")
        self.assertEqual(first["streak_journey"]["earnback"],
                         {"lost": 12, "done": 1, "need": 3, "until": (day + timedelta(days=3)).isoformat(), "days_left": 3})
        self.assertTrue(first["streak_journey"]["counted"])
        second = await self.award(day, "second")
        self.assertEqual((second["streak"], second["streak_journey"]["earnback"]["done"]), (1, 2))
        third = await self.award(day + timedelta(days=1), "third")
        self.assertEqual((third["streak"], third["longest_streak"]), (14, 14))
        self.assertIsNone(third["streak_journey"]["earnback"])
        self.assertEqual((third["moment"]["kind"], third["moment"]["streak"], third["moment"]["lost"]),
                         ("earnback_done", 14, 12))
        self.assertEqual(third["moment"]["returned"], ["2026-12-19", "2026-12-20"])
        # The missed days belong to the run again, and tomorrow goes on from it.
        self.assertEqual(freezes.streak_start(await self.profile(), day, 14), START)
        self.assertEqual((await self.award(day + timedelta(days=2), "fourth"))["streak"], 15)

    async def test_all_three_on_one_day_and_the_moment_is_reported_once(self):
        day, _ = await self.broken()
        await self.award(day, "second")
        done = await self.award(day, "third")
        self.assertEqual((done["streak"], done["streak_updated"], done["moment"]["kind"]), (13, False, "earnback_done"))
        await self.prefer(day, moment={"key": done["moment"]["key"], "action": "shown"})
        self.assertIsNone((await self.snapshot(day))["moment"])
        async with self.sessions() as session:
            rows = (await session.execute(select(CourseMiniAppEvent).where(
                CourseMiniAppEvent.event_name == "moment_shown"))).scalars().all()
        self.assertIn({"kind": "earnback_done", "streak": 13}, [json.loads(row.payload_json or "{}") for row in rows])

    async def test_a_missed_day_in_between_does_not_end_it(self):
        day, _ = await self.broken()
        after_gap = await self.award(day + timedelta(days=2), "second")
        self.assertEqual((after_gap["streak"], after_gap["streak_journey"]["earnback"]["done"],
                          after_gap["streak_journey"]["earnback"]["days_left"]), (1, 2, 1))
        done = await self.award(day + timedelta(days=2), "third")
        self.assertEqual(done["streak"], 14, "12 and two days with study")

    async def test_practice_keeps_the_day_but_is_not_a_lesson(self):
        day, _ = await self.broken()
        self.assertEqual((await self.practice(day, "voice-1"))["streak_journey"]["earnback"]["done"], 1)
        next_day = await self.practice(day + timedelta(days=1), "voice-2")
        self.assertEqual((next_day["streak"], next_day["streak_journey"]["earnback"]["done"],
                          next_day["streak_journey"]["counted"]), (2, 1, False))
        await self.award(day + timedelta(days=2), "second")
        self.assertEqual((await self.award(day + timedelta(days=2), "third"))["streak"], 15)

    async def test_after_the_last_day_the_new_streak_simply_goes_on(self):
        day, _ = await self.broken()
        await self.award(day + timedelta(days=1), "second")
        self.assertIsNotNone((await self.snapshot(day + timedelta(days=2)))["streak_journey"]["earnback"])
        await self.practice(day + timedelta(days=2), "voice")
        late = await self.award(day + timedelta(days=3), "third")
        self.assertEqual((late["streak"], late["streak_journey"]["earnback"]), (4, None))
        self.assertNotEqual((late["moment"] or {}).get("kind"), "earnback_done")

    async def test_a_short_streak_and_a_covered_gap_open_nothing(self):
        await self.run_days(START, 2)
        self.assertIsNone((await self.award(START + timedelta(days=4), "back"))["streak_journey"]["earnback"])
        await self.run_days(START + timedelta(days=5), 6)
        await self.set_profile(streak_freezes=1)
        kept = await self.award(START + timedelta(days=12), "kept")
        self.assertEqual((kept["streak"], kept["streak_journey"]["earnback"]), (8, None))

    async def test_a_second_long_break_replaces_the_first(self):
        day, _ = await self.broken(days=5)
        again = await self.run_days(day + timedelta(days=1), 3)
        self.assertEqual(again["streak"], 9, "won back with the third lesson, then one more day")
        replaced = await self.award(day + timedelta(days=7), "later")
        self.assertEqual(replaced["streak_journey"]["earnback"]["lost"], 9)

    async def test_the_pro_repair_closes_it_and_nothing_is_restored_twice(self):
        start = START
        await self.run_days(start, 9, user_id=2)
        await self.set_profile(user_id=2, streak_freezes=0)
        day = start + timedelta(days=10)
        opened = await self.award(day, "pro-back", 2)
        self.assertEqual((opened["streak_journey"]["earnback"]["lost"], opened["streak_repair"]["streak"]), (9, 10))
        async with self.sessions() as session:
            user = await session.get(User, 2)
            with patch.object(CourseGamificationService, "_local_day", return_value=day):
                await apply_course_preferences(CourseMiniAppProfileService(session), 2,
                                               CoursePreferencesUpdate.model_validate({"streak_repair": True}), user=user)
            await session.commit()
        self.assertEqual([(await self.snapshot(day, 2))[key] for key in ("streak", "streak_repair")], [10, None])
        for n in range(3):
            last = await self.award(day, f"pro-more-{n}", 2)
        self.assertEqual((last["streak"], last["streak_journey"]["earnback"]), (10, None))

    async def test_a_goal_on_the_way_back_is_paid_once(self):
        day, _ = await self.broken(days=12, streak_target_days=14)
        await self.award(day, "second")
        await self.practice(day + timedelta(days=1), "voice")
        # 12 and three days: 14 lies between them.
        done = await self.award(day + timedelta(days=2), "third")
        self.assertEqual((done["streak"], done["goal_xp"]), (15, 140))
        self.assertEqual((done["moment"]["kind"], done["moment"]["streak"], done["moment"]["next_choices"]),
                         ("goal_reached", 15, [30, 50, 75]))
        self.assertEqual((await self.award(day + timedelta(days=3), "fourth"))["goal_xp"], 0)

    async def test_the_goal_after_fifty_days(self):
        await self.set_profile(current_streak=49, longest_streak=60, last_activity_date=START, streak_target_days=50)
        day = START + timedelta(days=1)
        reached = await self.award(day, "fifty")
        self.assertEqual((reached["goal_xp"], reached["moment"]["next_choices"], reached["moment"]["goal"]["xp"]),
                         (350, [75, 100, 150], {"75": 525, "100": 700, "150": 1050}))
        self.assertEqual((await self.prefer(day, streak_target_days=75)).streak_target_days, 75)
        await self.set_profile(current_streak=74)
        self.assertEqual((await self.award(day + timedelta(days=1), "seventy-five"))["goal_xp"], 525)

    async def test_the_first_goal_of_a_streak_is_up_to_thirty_days(self):
        self.assertEqual((await self.award(START, "first"))["moment"]["goal"]["choices"], [7, 14, 30])

    async def test_a_return_after_a_long_pause(self):
        await self.run_days(START, 2)
        day = START + timedelta(days=16)
        home = await self.snapshot(day)
        self.assertEqual((home["moment"], home["streak_journey"]["boost"]["seconds_left"]),
                         ({"kind": "comeback", "key": f"comeback:{day}"}, None))
        with patch.object(moments, "_local_today", return_value=day):
            await self.prefer(day, moment={"key": home["moment"]["key"], "action": "shown"})
        self.assertIsNone((await self.snapshot(day))["moment"])
        before = home["xp"]
        first = await self.award(day, "back")
        study = first["double_xp"]["xp"]
        self.assertEqual((first["double_xp"]["tomorrow"], first["xp"] - before), (False, 2 * study + 5))
        self.assertEqual((first["moment"]["kind"], first["moment"]["trigger"]), ("ignite", "comeback"))
        self.assertGreater(first["streak_journey"]["boost"]["seconds_left"], 590)
        again = await self.award(day, "in-the-ten-minutes")
        self.assertEqual(again["awarded_xp"], 2 * study)
        self.assertEqual((await self.practice(day, "voice")).get("double_xp"), None)
        async with self.sessions() as session:
            rows = (await session.execute(select(CourseXpEvent.activity_ref).where(
                CourseXpEvent.activity_type == journey.BOOST_TYPE).order_by(CourseXpEvent.activity_ref))).scalars().all()
        self.assertEqual(rows, ["comeback-boost:back", "comeback-boost:in-the-ten-minutes"])
        # The same lesson sent twice gives nothing twice.
        self.assertTrue((await self.award(day, "back"))["duplicate"])
        with patch("app.services.course_streak_journey.datetime", wraps=datetime) as clock:
            clock.now.return_value = datetime.now(timezone.utc) + timedelta(minutes=11)
            self.assertIsNone((await self.award(day, "after-it")).get("double_xp"))

    async def test_no_recap_opens_by_itself_on_the_day_of_the_return(self):
        badge = {"kind": "recap", "key": "month:2026-12"}
        await self.run_days(START, 2)
        day = START + timedelta(days=18)
        await self.award(day, "back")
        async with self.sessions() as session:
            profile = await session.get(CourseMiniAppProfile, (await self.profile()).id)
            with patch("app.services.course_year_review.year_offer", return_value=badge), \
                    patch("app.services.course_year_review._shown", return_value=False):
                quiet = await home_state(session, 1, profile, day, None)
                later = await home_state(session, 1, profile, day + timedelta(days=1), None)
        self.assertEqual((quiet, later), ({"moment": None, "recap_badge": badge}, {"moment": badge, "recap_badge": badge}))

    async def test_the_month_shows_study_and_the_days_given_back(self):
        day, _ = await self.broken(days=5)
        await self.award(day, "second")
        await self.award(day, "third")
        async with self.sessions() as session:
            with patch.object(CourseGamificationService, "_local_day", return_value=day):
                month = await journey.calendar(session, settings, 1, None)
                november = await journey.calendar(session, settings, 1, "2026-11")
        self.assertEqual(month["studied"], [(START + timedelta(days=n)).isoformat() for n in (0, 1, 2, 3, 4, 7)])
        self.assertEqual(month["covered"], [{"date": "2026-12-12", "kind": "earnback"}, {"date": "2026-12-13", "kind": "earnback"}])
        self.assertEqual((month["month"], month["first_month"], month["today"]), ("2026-12", "2026-12", day.isoformat()))
        self.assertEqual((november["studied"], november["covered"]), ([], []))

    async def test_closed_everything_is_as_it_was(self):
        with patch.object(settings, "COURSE_STREAK_JOURNEY_ENABLED", False):
            day, first = await self.broken()
            self.assertIsNone(first["streak_journey"])
            self.assertTrue(first["moment"]["ask_goal"])
            self.assertEqual(first["moment"]["goal"]["choices"], [7, 14, 30, 50])
            for n in range(3):
                last = await self.award(day, f"more-{n}")
            self.assertEqual((last["streak"], "double_xp" in last), (1, False))
            self.assertNotIn("earnback", json.loads((await self.profile()).streak_freeze_state))
            with self.assertRaises(PreferencesError) as caught:
                await self.prefer(day, streak_target_days=75)
            self.assertEqual(caught.exception.status_code, 422)
            async with self.sessions() as session:
                self.assertIsNone(await journey.calendar(session, settings, 1, None))
            back = await self.snapshot(day + timedelta(days=20))
            self.assertIsNone(back["moment"])

    async def test_one_that_was_open_is_ignored_once_it_is_closed(self):
        day, _ = await self.broken()
        await self.award(day, "second")
        with patch.object(settings, "COURSE_STREAK_JOURNEY_ENABLED", False):
            self.assertEqual((await self.award(day, "third"))["streak"], 1)


class SQLiteJourneyFlowTests(JourneyFlowChecks, unittest.IsolatedAsyncioTestCase):
    postgres = False


@unittest.skipUnless(PG_URL, "Set disposable loopback SMART_REMINDER_TEST_DATABASE_URL")
class PostgreSQLJourneyFlowTests(JourneyFlowChecks, unittest.IsolatedAsyncioTestCase):
    postgres = True


if __name__ == "__main__":
    unittest.main()
