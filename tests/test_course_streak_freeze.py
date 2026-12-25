"""ALR-05 + ALR-10: streak freezes, the Pro repair and the path chest.

Pure rules first, then the real award, snapshot, preferences and chest paths
on SQLite and, when a disposable loopback database is configured, PostgreSQL.
"""
import json
import os
import unittest
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import select, text, update
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.api.miniapp_preferences import (
    CoursePreferencesUpdate, PreferencesError, apply_course_preferences,
)
from app.db.base import Base
from app.db.models.course_miniapp_event import CourseMiniAppEvent
from app.db.models.course_miniapp_profile import CourseMiniAppProfile
from app.db.models.course_xp_event import CourseXpEvent
from app.db.models.user import User
from app.services import course_moments
from app.services import course_streak_freeze as freezes
from app.services.course_gamification_service import CourseGamificationService
from app.services.course_miniapp_profile_service import CourseMiniAppProfileService
from tests.test_android_course_api import _isolate_analytics_sessions, _user

DAY = date(2026, 12, 16)
PG_URL = os.environ.get("SMART_REMINDER_TEST_DATABASE_URL", "")


def _profile(**values):
    base = {"current_streak": 0, "longest_streak": 0, "last_activity_date": None, "streak_freezes": 0,
            "streak_freeze_state": None, "moment_state": None, "streak_target_days": None}
    base.update(values)
    return SimpleNamespace(**base)


class FreezeRuleTests(unittest.TestCase):
    def test_recent_days_never_fill_a_break(self):
        broken = _profile(current_streak=6, last_activity_date=DAY - timedelta(days=3), streak_freezes=1)
        rows = freezes.recent_days(broken, DAY, {DAY - timedelta(days=3)})
        self.assertEqual([row["kind"] for row in rows], ["none", "studied", "none", "none", "none"])
        self.assertEqual(rows[-1]["date"], DAY.isoformat())
        repaired = _profile(streak_freeze_state=json.dumps({"days": [{"d": "2026-12-14", "s": "repair"},
                                                                      {"d": "2026-12-15", "s": "odd"}]}))
        self.assertEqual([row["kind"] for row in freezes.recent_days(repaired, DAY, {DAY})],
                         ["none", "none", "repair", "none", "studied"])


    def test_a_gap_is_covered_only_when_the_reserve_covers_all_of_it(self):
        one_missed = _profile(current_streak=5, last_activity_date=DAY - timedelta(days=2), streak_freezes=1)
        self.assertEqual(freezes.coverable_gap(one_missed, DAY), [DAY - timedelta(days=1)])
        two_missed = _profile(current_streak=5, last_activity_date=DAY - timedelta(days=3), streak_freezes=1)
        self.assertEqual(freezes.coverable_gap(two_missed, DAY), [])
        two_missed.streak_freezes = 2
        self.assertEqual(len(freezes.coverable_gap(two_missed, DAY)), 2)
        three_missed = _profile(current_streak=5, last_activity_date=DAY - timedelta(days=4), streak_freezes=2)
        self.assertEqual(freezes.coverable_gap(three_missed, DAY), [])

    def test_no_gap_or_no_streak_uses_nothing(self):
        for last in (DAY, DAY - timedelta(days=1), None):
            self.assertEqual(freezes.coverable_gap(_profile(current_streak=3, last_activity_date=last,
                                                            streak_freezes=2), DAY), [])
        self.assertEqual(freezes.coverable_gap(_profile(current_streak=0, streak_freezes=2,
                                                        last_activity_date=DAY - timedelta(days=2)), DAY), [])

    def test_using_freezes_spends_one_per_missed_day_and_records_the_days(self):
        profile = _profile(current_streak=5, last_activity_date=DAY - timedelta(days=3), streak_freezes=2)
        used = freezes.use_freezes(profile, DAY)
        self.assertEqual(used, [DAY - timedelta(days=2), DAY - timedelta(days=1)])
        self.assertEqual(profile.streak_freezes, 0)
        week = DAY - timedelta(days=DAY.weekday())
        self.assertEqual(freezes.week_days(profile, week, DAY),
                         [(DAY - timedelta(days=2)).isoformat(), (DAY - timedelta(days=1)).isoformat()])

    def test_seven_days_earns_one_freeze_once_and_never_above_two(self):
        profile = _profile(streak_freezes=0)
        self.assertEqual(freezes.earn_for_streak(profile, streak=6, first_activity_today=True), 0)
        self.assertEqual(freezes.earn_for_streak(profile, streak=7, first_activity_today=False), 0)
        self.assertEqual(freezes.earn_for_streak(profile, streak=7, first_activity_today=True), 1)
        self.assertEqual(profile.streak_freezes, 1)
        self.assertEqual(freezes.earn_for_streak(profile, streak=8, first_activity_today=True), 0)
        profile.streak_freezes = 2
        self.assertEqual(freezes.earn_for_streak(profile, streak=7, first_activity_today=True), 0)
        self.assertEqual(profile.streak_freezes, 2)

    def test_the_chest_gives_a_freeze_only_below_two(self):
        profile = _profile(streak_freezes=1)
        self.assertTrue(freezes.chest_gives_freeze(profile))
        self.assertEqual(profile.streak_freezes, 2)
        self.assertFalse(freezes.chest_gives_freeze(profile))
        self.assertEqual(profile.streak_freezes, 2)

    def test_one_chest_per_hundred_xp(self):
        profile = _profile()
        self.assertEqual([freezes.chest_ready(profile, xp) for xp in (0, 79, 80, 99)], [False, False, True, True])
        freezes.mark_chest(profile, 185)
        self.assertEqual([freezes.chest_ready(profile, xp) for xp in (185, 199, 279, 285)],
                         [False, False, False, True])

    def test_the_next_lesson_does_not_take_an_unopened_chest_away(self):
        """Until 2026-12-25 a chest was open only from 80 to 99 of its hundred: the next
        lesson (+20) took it away."""
        profile = _profile()
        for xp in (85, 105, 130, 160):
            self.assertTrue(freezes.chest_ready(profile, xp), xp)
        # A hundred that was jumped over (75 to 100) still has its chest.
        self.assertTrue(freezes.chest_ready(_profile(streak_freeze_state='{"chest": 0}'), 200))
        # Chests that were passed by are one chest, not a pile.
        freezes.mark_chest(profile, 1160)
        self.assertFalse(freezes.chest_ready(profile, 1160))
        self.assertTrue(freezes.chest_ready(profile, 1180))

    def test_every_learner_starts_with_one_freeze_once(self):
        profile = _profile()
        self.assertEqual(freezes.starter(profile, first_activity_today=False), 0)
        self.assertEqual(freezes.starter(profile, first_activity_today=True), 1)
        self.assertEqual(profile.streak_freezes, 1)
        self.assertEqual(freezes.starter(profile, first_activity_today=True), 0)
        full = _profile(streak_freezes=2)
        self.assertEqual(freezes.starter(full, first_activity_today=True), 0)
        self.assertEqual(full.streak_freezes, 2)

    def test_repair_is_pro_only_and_inside_48_hours(self):
        for gap, offered in ((1, False), (2, True), (3, True), (4, False)):
            profile = _profile(current_streak=9, last_activity_date=DAY - timedelta(days=gap))
            self.assertIsNone(freezes.repair_offer(profile, DAY, is_pro=False))
            offer = freezes.repair_offer(profile, DAY, is_pro=True)
            self.assertEqual(offer is not None, offered, gap)
            if offer:
                self.assertEqual(offer["streak"], 9)
                self.assertEqual(offer["until"], (DAY - timedelta(days=gap) + timedelta(days=3)).isoformat())

    def test_no_repair_offer_while_freezes_cover_the_gap(self):
        profile = _profile(current_streak=9, last_activity_date=DAY - timedelta(days=2), streak_freezes=1)
        self.assertIsNone(freezes.repair_offer(profile, DAY, is_pro=True))

    def test_repair_before_any_lesson_keeps_the_streak_and_resumes_tomorrow(self):
        profile = _profile(current_streak=9, longest_streak=9, last_activity_date=DAY - timedelta(days=3))
        self.assertIsNone(freezes.repair(profile, DAY, is_pro=False))
        self.assertEqual(freezes.repair(profile, DAY, is_pro=True), 9)
        self.assertEqual(profile.last_activity_date, DAY - timedelta(days=1))
        week = DAY - timedelta(days=DAY.weekday())
        self.assertIn((DAY - timedelta(days=2)).isoformat(), freezes.week_days(profile, week, DAY))
        self.assertIsNone(freezes.repair_offer(profile, DAY, is_pro=True))

    def test_repair_after_a_restart_joins_both_runs(self):
        profile = _profile(current_streak=1, longest_streak=9, last_activity_date=DAY)
        freezes.record_break(profile, previous_streak=9, previous_activity_date=DAY - timedelta(days=2))
        self.assertEqual(freezes.repair_offer(profile, DAY, is_pro=True)["streak"], 10)
        self.assertEqual(freezes.repair(profile, DAY, is_pro=True), 10)
        self.assertEqual(profile.current_streak, 10)
        self.assertEqual(freezes.streak_start(profile, DAY, 10), DAY - timedelta(days=10))
        self.assertEqual(profile.longest_streak, 10)
        self.assertEqual(profile.last_activity_date, DAY)

    def test_one_repair_a_calendar_month(self):
        profile = _profile(current_streak=9, last_activity_date=DAY - timedelta(days=2))
        self.assertEqual(freezes.repair(profile, DAY, is_pro=True), 9)
        profile.last_activity_date = DAY + timedelta(days=1)
        self.assertIsNone(freezes.repair_offer(profile, DAY + timedelta(days=3), is_pro=True))
        january = date(2027, 1, 5)
        profile.last_activity_date = january - timedelta(days=2)
        self.assertIsNotNone(freezes.repair_offer(profile, january, is_pro=True))

    def test_freeze_used_moment_is_once_only(self):
        profile = _profile()
        pending = course_moments.plan_freeze_used(profile, day=DAY, streak=6, days=1, remaining=1)
        self.assertEqual(pending["key"], "freeze-used:2026-12-16")
        moment = course_moments.pending_moment(profile, DAY)
        self.assertEqual(moment, {"kind": "freeze_used", "key": "freeze-used:2026-12-16", "streak": 6,
                                  "days": 1, "remaining": 1})
        self.assertIsNone(course_moments.pending_moment(profile, DAY + timedelta(days=1)))
        facts = course_moments.acknowledge(profile, "freeze-used:2026-12-16", "shown")
        self.assertEqual(facts[0]["payload"], {"kind": "freeze_used", "streak": 6, "days": 1})
        self.assertEqual(course_moments.acknowledge(profile, "freeze-used:2026-12-16", "goal"), [])
        self.assertIsNone(course_moments.plan_freeze_used(profile, day=DAY, streak=6, days=1, remaining=1))
        self.assertIsNone(course_moments.plan_freeze_used(profile, day=DAY, streak=6, days=0, remaining=1))

    def test_preferences_accept_the_freeze_key_and_the_repair(self):
        CoursePreferencesUpdate.model_validate({"moment": {"key": "freeze-used:2026-12-16", "action": "shown"}})
        CoursePreferencesUpdate.model_validate({"streak_repair": True})
        with self.assertRaises(Exception):
            CoursePreferencesUpdate.model_validate({"streak_repair": False})
        with self.assertRaises(Exception):
            CoursePreferencesUpdate.model_validate({"moment": {"key": "freeze-used:2026-12", "action": "shown"}})


class FreezeFlowChecks:
    postgres = False

    async def asyncSetUp(self):
        self.admin = None
        if self.postgres:
            url = make_url(PG_URL)
            if (url.drivername != "postgresql+asyncpg" or url.host not in {"127.0.0.1", "localhost", "::1"}
                    or not (url.database or "").startswith("smart_reminder_qa") or url.query):
                raise RuntimeError("Use a loopback disposable smart_reminder_qa database")
            self.schema = "streak_freeze_" + uuid4().hex
            self.admin = create_async_engine(url)
            async with self.admin.begin() as connection:
                await connection.execute(text(f'CREATE SCHEMA "{self.schema}"'))
            self.engine = create_async_engine(url, connect_args={"server_settings": {"search_path": self.schema}})
        else:
            self.engine = create_async_engine("sqlite+aiosqlite:///:memory:", poolclass=StaticPool)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        _isolate_analytics_sessions(self, self.sessions)
        async with self.sessions() as session:
            session.add(_user(1, 1001, "Freeze"))
            pro = _user(2, 1002, "Pro")
            pro.status = "active"
            pro.payment_status = "approved"
            pro.end_date = datetime.now(timezone.utc) + timedelta(days=30)
            session.add(pro)
            await session.commit()

    async def asyncTearDown(self):
        await self.engine.dispose()
        if self.admin is not None:
            async with self.admin.begin() as connection:
                await connection.execute(text(f'DROP SCHEMA "{self.schema}" CASCADE'))
            await self.admin.dispose()

    async def award(self, day, ref, user_id=1):
        async with self.sessions() as session:
            user = await session.get(User, user_id)
            with patch.object(CourseGamificationService, "_local_day", return_value=day):
                snapshot = await CourseGamificationService(session).award(
                    user, activity_type="lesson", activity_ref=ref, base_xp=20)
            await session.commit()
            return snapshot

    async def snapshot(self, day, user_id=1):
        async with self.sessions() as session:
            user = await session.get(User, user_id)
            with patch.object(CourseGamificationService, "_local_day", return_value=day):
                return await CourseGamificationService(session).snapshot(user)

    async def set_profile(self, user_id=1, **values):
        async with self.sessions() as session:
            profile = await CourseMiniAppProfileService(session).get_or_create(user_id)
            for name, value in values.items():
                setattr(profile, name, value)
            await session.commit()

    async def profile(self, user_id=1):
        async with self.sessions() as session:
            return (await session.execute(select(CourseMiniAppProfile).where(
                CourseMiniAppProfile.user_id == user_id))).scalar_one()

    async def run_days(self, start, days, user_id=1):
        snapshot = None
        for n in range(days):
            snapshot = await self.award(start + timedelta(days=n), f"lesson-{user_id}-{start}-{n}", user_id)
        return snapshot

    async def test_a_freeze_keeps_the_streak_and_plans_its_moment(self):
        start = date(2026, 12, 14)  # a Monday, so the missed day is in the same week
        await self.run_days(start, 5)
        await self.set_profile(streak_freezes=1)
        missed_one = start + timedelta(days=6)
        before = await self.snapshot(missed_one)
        self.assertEqual(before["streak"], 5)
        self.assertEqual(before["streak_freezes"]["count"], 0)
        self.assertIn((start + timedelta(days=5)).isoformat(), before["streak_freezes"]["days"])
        after = await self.award(missed_one, "after-gap")
        self.assertEqual(after["streak"], 6)
        self.assertFalse(after["streak_reset"])
        self.assertEqual(after["freeze_used"], 1)
        self.assertEqual(after["moment"]["kind"], "freeze_used")
        self.assertEqual(after["moment"]["days"], 1)
        self.assertEqual(after["streak_freezes"]["count"], 0)
        self.assertEqual(after["streak_freezes"]["days"], [(start + timedelta(days=5)).isoformat()])
        self.assertNotIn("energy", after)

    async def test_recent_days_cross_the_week_start_and_keep_freezes_apart(self):
        """Home presence: the widget calendar shows studied, frozen and open days as they are."""
        start = date(2026, 12, 18)  # Fri..Sat studied, Sun missed, Monday is today
        await self.run_days(start, 2)
        await self.set_profile(streak_freezes=1)
        today = date(2026, 12, 21)
        before = await self.snapshot(today)
        self.assertEqual(before["recent_days"], [
            {"date": "2026-12-17", "kind": "none"}, {"date": "2026-12-18", "kind": "studied"},
            {"date": "2026-12-19", "kind": "studied"}, {"date": "2026-12-20", "kind": "freeze"},
            {"date": "2026-12-21", "kind": "none"}])
        # The Monday week list alone could not draw last Friday or Sunday.
        self.assertEqual(before["week_activity_dates"], [])
        after = await self.award(today, "monday-lesson")
        self.assertEqual([row["kind"] for row in after["recent_days"]],
                         ["none", "studied", "studied", "freeze", "studied"])
        again = await self.award(today, "monday-second-lesson")
        self.assertEqual(again["recent_days"], after["recent_days"])

    async def test_a_frozen_gap_preserves_the_record_and_goal_run(self):
        start = date(2026, 12, 1)
        await self.set_profile(streak_target_days=14)
        day7 = await self.run_days(start, 7)
        self.assertEqual(day7["moment"]["kind"], "record")
        resumed = await self.award(start + timedelta(days=8), "resume-record")
        self.assertEqual((resumed["streak"], resumed["moment"]["kind"]), (8, "freeze_used"))
        for offset in range(9, 15):
            result = await self.award(start + timedelta(days=offset), f"post-freeze-{offset}")
        self.assertEqual(result["moment"]["key"], "goal-reached:2026-12-01:14")
        self.assertEqual(result["goal_xp"], 140)
        self.assertEqual(course_moments.goal_bonus(await self.profile(), day=start + timedelta(days=14),
                         streak=14, first_activity_today=True), ("streak-goal:2026-12-01:14", 140))
        restart = start + timedelta(days=20)
        await self.award(restart, "actual-break")
        self.assertEqual(freezes.streak_start(await self.profile(), restart, 1), restart)

    async def test_a_gap_longer_than_the_reserve_breaks_the_streak_and_keeps_the_freeze(self):
        start = date(2026, 12, 1)
        await self.run_days(start, 5)
        await self.set_profile(streak_freezes=1)
        day = start + timedelta(days=7)
        self.assertEqual((await self.snapshot(day))["streak"], 0)
        after = await self.award(day, "after-long-gap")
        self.assertEqual(after["streak"], 1)
        self.assertTrue(after["streak_reset"])
        self.assertEqual(after["freeze_used"], 0)
        self.assertEqual(after["moment"]["kind"], "ignite")
        self.assertEqual((await self.profile()).streak_freezes, 1)

    async def test_the_first_and_the_seventh_day_earn_one_freeze_each(self):
        first = await self.run_days(date(2026, 12, 1), 1)
        self.assertEqual((first["freeze_earned"], first["streak_freezes"]["count"]), (1, 1))
        for n in range(1, 7):
            snapshot = await self.award(date(2026, 12, 1) + timedelta(days=n), f"day-{n + 1}")
            self.assertEqual(snapshot["freeze_earned"], int(n == 6), n)
        self.assertEqual(snapshot["streak_freezes"]["count"], 2)
        eighth = await self.award(date(2026, 12, 8), "day-8")
        self.assertEqual(eighth["freeze_earned"], 0)
        self.assertEqual((await self.profile()).streak_freezes, 2)

    async def test_a_new_learner_who_misses_the_second_day_keeps_the_streak(self):
        await self.award(date(2026, 12, 1), "first-day")
        back = await self.award(date(2026, 12, 3), "third-day")
        self.assertEqual((back["streak"], back["streak_reset"], back["freeze_used"]), (2, False, 1))
        self.assertEqual((back["streak_freezes"]["count"], back["freeze_earned"]), (0, 0))

    async def test_the_path_chest_gives_a_freeze_then_xp(self):
        await self.set_profile(xp_total=185)
        async with self.sessions() as session:
            user = await session.get(User, 1)
            with patch.object(CourseGamificationService, "_local_day", return_value=DAY):
                result = await CourseGamificationService(session).open_reward_chest(user)
            await session.commit()
        self.assertEqual((result["reward_type"], result["reward_value"]), ("freeze", 1))
        self.assertEqual(result["xp"], 185)
        self.assertEqual(result["streak_freezes"]["count"], 1)
        self.assertFalse(result["reward_chest"]["ready"])
        async with self.sessions() as session:
            user = await session.get(User, 1)
            with patch.object(CourseGamificationService, "_local_day", return_value=DAY):
                again = await CourseGamificationService(session).open_reward_chest(user)
        self.assertEqual(again["error"], "reward_chest_not_ready")
        await self.set_profile(xp_total=285, streak_freezes=2)
        async with self.sessions() as session:
            user = await session.get(User, 1)
            with patch.object(CourseGamificationService, "_local_day", return_value=DAY):
                xp = await CourseGamificationService(session).open_reward_chest(user)
            await session.commit()
        self.assertEqual(xp["reward_type"], "xp")
        self.assertEqual((xp["xp"], xp["awarded_xp"]), (285 + xp["reward_value"], xp["reward_value"]))
        profile = await self.profile()
        self.assertEqual(profile.streak_freezes, 2)
        # A chest can be opened on a day without study: it is not study itself.
        self.assertEqual((profile.current_streak, profile.last_activity_date), (0, None))
        self.assertEqual((xp["streak"], xp["week_activity_dates"]), (0, []))

    async def repeat(self, day, order, user_id=1):
        async with self.sessions() as session:
            user = await session.get(User, user_id)
            with patch.object(CourseGamificationService, "_local_day", return_value=day):
                snapshot = await CourseGamificationService(session).award_repeat(
                    user, level="hsk1", lesson_order=order)
            await session.commit()
            return snapshot

    async def finished(self, day, *orders, ago=timedelta(days=1)):
        """Lessons finished on ``day``; the rows are as old as the days between."""
        for order in orders:
            await self.award(day, f"v3-part:hsk1:{order}:complete")
        async with self.sessions() as session:
            await session.execute(update(CourseXpEvent).values(created_at=datetime.now(timezone.utc) - ago))
            await session.commit()

    async def test_a_finished_lesson_studied_again_keeps_the_streak(self):
        await self.finished(DAY, 1)
        again = await self.repeat(DAY + timedelta(days=1), 1)
        self.assertEqual((again["streak"], again["streak_updated"], again["duplicate"]), (2, True, False))
        self.assertEqual(again["awarded_xp"], 5 + 5)  # the repeat and the day's streak bonus
        # The same lesson once more on that day gives nothing.
        twice = await self.repeat(DAY + timedelta(days=1), 1)
        self.assertEqual((twice["awarded_xp"], twice["duplicate"], twice["streak"]), (0, True, 2))

    async def test_a_completion_sent_twice_is_not_a_repeat(self):
        await self.finished(DAY, 1)
        self.assertEqual((await self.repeat(DAY, 1))["awarded_xp"], 0)
        # Finished at 23:59, its lost answer asked for again after midnight.
        await self.finished(DAY, 2, ago=timedelta(minutes=2))
        late = await self.repeat(DAY + timedelta(days=1), 2)
        self.assertEqual((late["awarded_xp"], late["duplicate"], late["streak_updated"]), (0, True, False))

    async def test_a_day_of_repeats_gives_no_more_than_a_new_lesson(self):
        await self.finished(DAY, *range(1, 7))
        day = DAY + timedelta(days=1)
        answers = [await self.repeat(day, order) for order in range(1, 7)]
        self.assertEqual([answer["awarded_xp"] for answer in answers], [10, 5, 5, 5, 0, 0])
        self.assertEqual([answer["duplicate"] for answer in answers], [False] * 4 + [True] * 2)
        async with self.sessions() as session:
            kinds = (await session.execute(select(CourseXpEvent.activity_type).where(
                CourseXpEvent.activity_date == day))).scalars().all()
        # Not a lesson of its own: lesson counts and tomorrow's 2x XP stay with new lessons.
        self.assertEqual(set(kinds), {"lesson_repeat"})

    async def test_pro_repair_through_the_preferences_call(self):
        start = date(2026, 12, 1)
        await self.run_days(start, 9, user_id=2)
        # One freeze cannot cover two missed days.
        await self.set_profile(user_id=2, streak_freezes=1)
        broken = start + timedelta(days=11)
        snap = await self.snapshot(broken, user_id=2)
        self.assertEqual(snap["streak"], 0)
        self.assertEqual(snap["streak_freezes"]["count"], 1)
        self.assertEqual(snap["streak_repair"], {"streak": 9, "until": broken.isoformat()})
        self.assertIsNone((await self.snapshot(broken))["streak_repair"])
        async with self.sessions() as session:
            user = await session.get(User, 2)
            with patch.object(CourseGamificationService, "_local_day", return_value=broken):
                profile = await apply_course_preferences(
                    CourseMiniAppProfileService(session), 2,
                    CoursePreferencesUpdate.model_validate({"streak_repair": True}), user=user)
            await session.commit()
            self.assertEqual(profile.streak_freezes, 1)
        repaired = await self.snapshot(broken, user_id=2)
        self.assertEqual(repaired["streak"], 9)
        self.assertIsNone(repaired["streak_repair"])
        resumed = await self.award(broken, "after-repair", 2)
        self.assertEqual(resumed["streak"], 10)
        self.assertIsNone(resumed["moment"])  # Not another record in the repaired run.

    async def test_free_learner_cannot_repair(self):
        start = date(2026, 12, 1)
        await self.run_days(start, 4)
        async with self.sessions() as session:
            user = await session.get(User, 1)
            with patch.object(CourseGamificationService, "_local_day", return_value=start + timedelta(days=5)):
                with self.assertRaises(PreferencesError) as caught:
                    await apply_course_preferences(
                        CourseMiniAppProfileService(session), 1,
                        CoursePreferencesUpdate.model_validate({"streak_repair": True}), user=user)
        self.assertEqual(caught.exception.status_code, 409)

    async def test_freeze_moment_reports_once(self):
        start = date(2026, 12, 1)
        await self.run_days(start, 3)
        await self.set_profile(streak_freezes=1)
        after = await self.award(start + timedelta(days=4), "resume")
        key = after["moment"]["key"]
        async with self.sessions() as session:
            await apply_course_preferences(CourseMiniAppProfileService(session), 1,
                                           CoursePreferencesUpdate.model_validate(
                                               {"moment": {"key": key, "action": "shown"}}))
            await session.commit()
        self.assertIsNone((await self.snapshot(start + timedelta(days=4)))["moment"])
        async with self.sessions() as session:
            rows = (await session.execute(select(CourseMiniAppEvent).where(
                CourseMiniAppEvent.event_name == "moment_shown"))).scalars().all()
        payloads = [json.loads(row.payload_json or "{}") for row in rows]
        self.assertIn({"kind": "freeze_used", "streak": 4, "days": 1}, payloads)


class SQLiteFreezeFlowTests(FreezeFlowChecks, unittest.IsolatedAsyncioTestCase):
    postgres = False


@unittest.skipUnless(PG_URL, "Set disposable loopback SMART_REMINDER_TEST_DATABASE_URL")
class PostgreSQLFreezeFlowTests(FreezeFlowChecks, unittest.IsolatedAsyncioTestCase):
    postgres = True


if __name__ == "__main__":
    unittest.main()
