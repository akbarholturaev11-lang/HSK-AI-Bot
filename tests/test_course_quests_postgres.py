"""Quests on PostgreSQL: the same rules, real locks and the real sign-in of the three surfaces.

Run with ANALYTICS_TEST_DATABASE_URL pointing at a disposable loopback `*_test` database.
"""
import asyncio
import json
import unittest
from contextlib import nullcontext
from datetime import date, timedelta
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

import app.main as main
from app.api.course_quests import create_course_quests_router
from app.db.models.course_xp_event import CourseXpEvent as Xp
from app.services.course_quests_service import CourseQuestsService
from app.services.monitoring import backend
from app.services.monitoring.backend import DiagnosticMiddleware
from tests import test_analytics_platform_chain as platforms
from tests import test_course_quests_service as rules
from tests.monitoring_chain import PG_URL, assert_monitoring_chain, pg_sessions

needs_postgres = unittest.skipUnless(PG_URL.startswith("postgresql+asyncpg://"), "requires disposable PostgreSQL")


@needs_postgres
class QuestsPostgresTests(rules.QuestsRules, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        context = pg_sessions(PG_URL, users=())
        self.sessions = await context.__aenter__()
        self.addAsyncCleanup(context.__aexit__, None, None, None)
        await rules.seed(self.sessions)

    async def test_requests_at_the_same_moment_give_one_reward(self):
        await self.plan(rules.PLAN[:1])
        await self.studied(xp=250, parts=5)
        await self.quests()
        monday = date(2026, 12, 21)
        # The day is held once for all of them: patches that overlap put each other's day back
        # and leave it to the tests that run after.
        self.enterContext(self.at(rules.NOW))
        self.enterContext(patch.object(self, "at", lambda now: nullcontext()))
        for chest, day in (("both", rules.DAY), ("week", monday)):
            with self.subTest(chest=chest):
                # Four taps and two maps: the map writes the same marks the chest clears.
                results = await asyncio.wait_for(asyncio.gather(
                    *(self.open(chest, day=day) for _ in range(4)), *(self.quests() for _ in range(2))), 20)
                opened = results[:4]
                self.assertEqual(sorted(result["duplicate"] for result in opened), [False, True, True, True])
                self.assertEqual(len({json.dumps(result["rewards"]) for result in opened}), 1)
        self.assertEqual(await self.chest_rows(), [("2026-12-22:first", 5), ("2026-12-22:all", 0),
                                                   ("2026-12-21:week", 20)])
        profile = await self.profile()
        self.assertEqual((profile.xp_total, profile.streak_freezes), (475, 2))
        self.assertIsNone(await self.chest())


    async def test_two_first_lessons_at_the_same_moment_are_doubled_once(self):
        await self.studied(day=rules.DAY - timedelta(days=1), xp=20)
        self.enterContext(patch.object(rules.CourseGamificationService, "_local_day", return_value=rules.DAY))
        self.enterContext(patch.object(rules.double_xp, "settings", rules.OPEN))
        results = await asyncio.wait_for(asyncio.gather(*(self.award(f"part:{n}") for n in range(3))), 20)
        self.assertEqual(sorted(result.get("double_xp", {}).get("xp", 0) for result in results), [0, 0, 20])


@needs_postgres
class QuestsSurfacesTests(unittest.IsolatedAsyncioTestCase):
    """The same day on the Mini App, the learner PWA and Android, each through its own sign-in."""

    asyncTearDown = platforms.CoursePlatformChainTests.asyncTearDown
    telegram_headers = platforms.CoursePlatformChainTests.telegram_headers
    pwa_headers = platforms.CoursePlatformChainTests.pwa_headers
    android_headers = platforms.CoursePlatformChainTests.android_headers

    async def asyncSetUp(self):
        await platforms.CoursePlatformChainTests.asyncSetUp(self)
        for name, value in (("COURSE_QUESTS_ENABLED", True), ("COURSE_QUESTS_ALLOWLIST", "")):
            setattr(self.settings, name, value)
            self.stack.enter_context(patch.object(main.settings, name, value))
        self.learner.include_router(create_course_quests_router(session_factory=self.sessions,
                                                                settings_obj=self.settings))
        self.learner.add_api_route("/api/v3/map", main.v3_course_map, methods=["GET"])
        self.learner.add_api_route("/api/v3/pwa/map", main.pwa_course_map, methods=["POST"])
        self.surfaces = {1: ("/api/v3/map", "/api/v3/quests/chest", self.telegram_headers()),
                         2: ("/api/v3/pwa/map", "/api/v3/pwa/quests/chest", await self.pwa_headers()),
                         3: ("/api/v3/android/course/map", "/api/v3/android/quests/chest",
                             await self.android_headers())}

    async def map(self, uid):
        path, _, headers = self.surfaces[uid]
        # The PWA reads its map by POST, with its CSRF header.
        answer = await (self.client.post(path, headers=headers, json={}) if uid == 2
                        else self.client.get(path, headers=headers))
        self.assertEqual(answer.status_code, 200, answer.text)
        return answer.json()

    async def open(self, uid, body, **kwargs):
        _, path, headers = self.surfaces[uid]
        return await self.client.post(path, headers={**headers, **kwargs.pop("headers", {})}, json=body)

    async def test_every_surface_shows_and_opens_the_same_chests(self):
        for uid in self.surfaces:
            with self.subTest(uid=uid):
                first = await self.map(uid)
                day = first["quests"]["local_day"]
                self.assertEqual(set(first["quests"]), {"local_day", "chest", "double", "week", "month"})
                self.assertIsNone(first["quests"]["chest"])
                self.assertEqual(first["quests"]["double"]["state"], "earn")
                refused = await self.open(uid, {"chest": "first", "day": day})
                self.assertEqual((refused.status_code, refused.json()),
                                 (409, {"ok": False, "error": "quest_chest_not_ready"}))
                async with self.sessions() as db, db.begin():
                    progress = await db.scalar(select(platforms.CourseProgress).where(
                        platforms.CourseProgress.user_id == uid))
                    progress.completed_lessons_count = 1
                    local = date.fromisoformat(day)
                    db.add(Xp(user_id=uid, activity_type="lesson", activity_ref="lesson:1", xp=10, activity_date=local,
                              week_start=local - timedelta(days=local.weekday())))
                self.assertEqual((await self.map(uid))["quests"]["chest"],
                                 {"day": day, "chest": "first", "yesterday": False})
                opened = await self.open(uid, {"chest": "first", "day": day})
                self.assertEqual((opened.status_code, opened.json()["rewards"], opened.headers["cache-control"]),
                                 (200, [{"type": "xp", "value": 5}], "no-store"))
                after, told = (await self.map(uid)), opened.json()["quests"]
                for view in (after["quests"], told):
                    for part in ("week", "month", "double"):
                        view[part].pop("seconds_left")
                self.assertEqual(told["double"], {"state": "locked"})
                self.assertEqual((after["quests"], after["today"]["done_xp"]), (told, 15))
                self.assertEqual((told["chest"], told["month"]["opened"], told["week"]["me"]), (None, 1, 15))

    async def test_a_closed_learner_sees_the_old_map(self):
        with patch.object(self.settings, "COURSE_QUESTS_ENABLED", False), \
                patch.object(main.settings, "COURSE_QUESTS_ENABLED", False):
            for uid in self.surfaces:
                with self.subTest(uid=uid):
                    answer = await self.map(uid)
                    self.assertNotIn("quests", answer)
                    self.assertTrue(answer["today"]["tasks"])
                    closed = await self.open(uid, {"chest": "first", "day": answer["today"]["local_day"]})
                    self.assertEqual(closed.status_code, 404)

    async def test_a_request_without_the_right_sign_in_or_body_is_refused(self):
        good = {"chest": "first", "day": "2026-12-22"}
        for uid, (_, path, headers) in self.surfaces.items():
            with self.subTest(uid=uid):
                for body in ({}, {"chest": "first"}, {**good, "chest": "reward_chest"}, {**good, "day": "yesterday"},
                             {**good, "user_id": 3}):
                    self.assertEqual((await self.open(uid, body)).status_code, 422)
                bare = AsyncClient(transport=ASGITransport(app=self.learner), base_url=platforms.pwa.ORIGIN)
                async with bare:
                    self.assertIn((await bare.post(path, json=good)).status_code, (401, 403))

    async def test_a_failed_chest_reaches_the_inbox_without_private_content(self):
        from tests.test_monitoring_server_chain import reporter_for

        async with pg_sessions(PG_URL) as inbox:
            reporter = reporter_for(inbox)
            app = FastAPI()
            app.include_router(create_course_quests_router(session_factory=self.sessions, settings_obj=self.settings))
            app.add_middleware(DiagnosticMiddleware, reporter_obj=reporter)

            async def broken():
                async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                    with patch.object(CourseQuestsService, "open_chest",
                                      AsyncMock(side_effect=RuntimeError("private name"))):
                        response = await client.post("/api/v3/quests/chest", headers=self.telegram_headers(),
                                                     json={"chest": "first", "day": "2026-12-22"})
                self.assertEqual((response.status_code, response.json()),
                                 (503, {"ok": False, "error": "quests_unavailable"}))

            with patch.object(backend, "reporter", reporter):
                await assert_monitoring_chain(
                    self, platform="server", feature="learning_rewards", failure="server_exception",
                    site="v3_quests_chest", sessions=inbox, reporter=reporter, trigger=broken,
                    inbox_route="/api/admin/v1/inbox/list")


if __name__ == "__main__":
    unittest.main()
