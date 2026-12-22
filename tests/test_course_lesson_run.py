"""The run of correct answers: kept by the server, bounded, worth nothing.

It continues through the day's lessons, ends with the day and remembers the
learner's longest one. A client only reports what its lesson could have.
"""
from __future__ import annotations

import unittest
from datetime import date, timedelta
from types import SimpleNamespace

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.models.course_miniapp_profile import CourseMiniAppProfile
from app.db.models.user import User
from app.services.course_gamification_service import CourseGamificationService
from app.services.course_moments import _state, _store, record_run, run_view

DAY = date(2026, 12, 22)
NEXT = DAY + timedelta(days=1)


def _profile(**state):
    profile = SimpleNamespace(moment_state=None)
    if state:
        _store(profile, state)
    return profile


def _run(graded, longest, end):
    return {"graded": graded, "max": longest, "end": end}


class LessonRunRulesTests(unittest.TestCase):
    def test_a_run_continues_through_the_day_and_ends_with_it(self):
        profile = _profile()
        self.assertEqual({"n": 8, "best": 8, "record": 0}, record_run(profile, DAY, _run(12, 8, 8)))
        self.assertEqual({"n": 8, "best": 8}, run_view(profile, DAY.isoformat()))
        # The next lesson is all right: 8 carried and its own 10.
        self.assertEqual(18, record_run(profile, DAY, _run(10, 18, 18))["n"])
        self.assertEqual({"n": 0, "best": 18}, run_view(profile, NEXT.isoformat()))
        # A wrong last answer leaves nothing to continue.
        self.assertEqual({"n": 0, "best": 18}, {k: record_run(profile, DAY, _run(10, 5, 0))[k] for k in ("n", "best")})

    def test_a_lesson_over_midnight_keeps_its_run(self):
        profile = _profile(run={"n": 6, "day": DAY.isoformat()}, best_run=6)
        self.assertEqual(16, record_run(profile, NEXT, _run(10, 16, 16))["n"])
        stale = _profile(run={"n": 6, "day": (DAY - timedelta(days=2)).isoformat()}, best_run=6)
        self.assertIsNone(record_run(stale, DAY, _run(10, 16, 16)))

    def test_a_record_needs_a_long_best_to_beat(self):
        self.assertEqual(0, record_run(_profile(), DAY, _run(20, 15, 15))["record"])
        self.assertEqual(0, record_run(_profile(best_run=9), DAY, _run(20, 15, 15))["record"])
        self.assertEqual(0, record_run(_profile(best_run=15), DAY, _run(20, 15, 15))["record"])
        self.assertEqual(15, record_run(_profile(best_run=12), DAY, _run(20, 15, 3))["record"])

    def test_what_a_lesson_cannot_have_changes_nothing(self):
        for reported in (_run(20, 40, 40), _run(20, 5, 6), _run(-1, 0, 0), _run(301, 5, 5), _run(20, 21, 0),
                         _run(20, "5", 5), _run(20, True, 0), _run(20, 5.0, 5), _run(20, 5, -1),
                         {"graded": 20, "max": 5}, {}, [], "15", None, 15):
            with self.subTest(reported=reported):
                profile = _profile(best_run=12, run={"n": 0, "day": DAY.isoformat()})
                before = profile.moment_state
                self.assertIsNone(record_run(profile, DAY, reported))
                self.assertEqual(before, profile.moment_state)

    def test_a_damaged_state_reads_as_no_run(self):
        for state in ({"run": 5}, {"run": {"n": "7", "day": DAY.isoformat()}}, {"best_run": "x"}, {"run": {"n": -3, "day": DAY.isoformat()}}):
            self.assertEqual({"n": 0, "best": 0}, run_view(_profile(**state), DAY.isoformat()))
        self.assertEqual({"n": 0, "best": 0}, run_view(SimpleNamespace(moment_state="{"), DAY.isoformat()))
        self.assertEqual({"n": 0, "best": 0}, run_view(_profile(run={"n": 3}), None))

    def test_the_other_once_only_moments_stay(self):
        profile = _profile(pending={"key": "ignite:2026-12-22"}, shown="record:x", daily_goal_day="2026-12-22")
        record_run(profile, DAY, _run(12, 8, 8))
        state = _state(profile)
        self.assertEqual({"key": "ignite:2026-12-22"}, state["pending"])
        self.assertEqual(("record:x", "2026-12-22"), (state["shown"], state["daily_goal_day"]))


class LessonRunAwardTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:", poolclass=StaticPool)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.sessions() as session:
            session.add(User(telegram_id=77, full_name="Run", language="uz", level="hsk1", status="active"))
            await session.commit()

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def test_the_run_is_kept_beside_the_award_and_pays_nothing(self):
        async with self.sessions() as session:
            user = (await session.execute(select(User))).scalar_one()
            service = CourseGamificationService(session)
            first = await service.award(user, activity_type="lesson", activity_ref="v3-part:hsk1:1:complete", base_xp=20, level="hsk1")
            xp = first["xp"]
            await service.record_run(user, first, _run(12, 9, 9))
            await session.commit()
            self.assertEqual({"n": 9, "best": 9, "record": 0}, first["run"])
            profile = (await session.execute(select(CourseMiniAppProfile))).scalar_one()
            self.assertEqual({"n": 9, "best": 9}, run_view(profile, first["local_date"]))
            self.assertEqual(xp, profile.xp_total)
            # A lost answer is asked again: the repeat neither counts nor resets.
            again = await service.award(user, activity_type="lesson", activity_ref="v3-part:hsk1:1:complete", base_xp=20, level="hsk1")
            await service.record_run(user, again, _run(12, 12, 12))
            self.assertNotIn("run", again)
            self.assertEqual({"n": 9, "best": 9}, run_view(profile, first["local_date"]))


if __name__ == "__main__":
    unittest.main()
