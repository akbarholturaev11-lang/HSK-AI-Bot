"""The week with a friend on PostgreSQL: the same rules, taps at one moment, the migration and the three surfaces.

Run with ANALYTICS_TEST_DATABASE_URL pointing at a disposable loopback `*_test` database.
"""
import asyncio
import importlib.util
import unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import AsyncMock, patch

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import inspect, select, text

import app.main as main
from app.api.course_friends import create_course_friends_router
from app.api.course_quests import create_course_quests_router
from app.db.models.course_friend_quest import CourseFriendQuest as Quest
from app.db.models.course_friendship import CourseFriendship as Pair
from app.db.models.course_xp_event import CourseXpEvent as Xp
from app.db.models.user import User
from app.services import course_friend_quest_service as fq
from app.services.course_friend_quest_service import FriendQuestError
from app.services.learner_ref import challenge_ref
from tests import test_analytics_platform_chain as platforms
from tests import test_course_friend_quests as rules
from tests import test_course_quests_postgres as quests
from tests.monitoring_chain import PG_URL, pg_sessions
from tests.test_course_friends_service import ALI, BEK, CORA, NOW

MIGRATION = Path(__file__).resolve().parents[1] / "alembic/versions/0181_course_friend_quests.py"
needs_postgres = unittest.skipUnless(PG_URL.startswith("postgresql+asyncpg://"), "requires disposable PostgreSQL")


@needs_postgres
class FriendQuestsPostgresTests(rules.FriendQuestRules, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        context = pg_sessions(PG_URL, users=())
        self.sessions = await context.__aenter__()
        self.addAsyncCleanup(context.__aexit__, None, None, None)
        self.engine = self.sessions.kw["bind"]
        await rules.friends.seed(self.sessions)

    async def together(self, *calls):
        """The calls at one moment; a refusal comes back as its code."""
        results = await asyncio.wait_for(asyncio.gather(*calls, return_exceptions=True), 20)
        for result in results:
            if isinstance(result, BaseException) and not isinstance(result, FriendQuestError):
                raise result
        return ["refused" if isinstance(result, FriendQuestError) else "started" if "started" in result else "done"
                for result in results]

    async def active(self):
        async with self.sessions() as db:
            return [(row.user_low_id, row.user_high_id) for row in (
                await db.scalars(select(Quest).where(Quest.status == "active"))).all()]

    async def test_both_asking_at_one_moment_start_once(self):
        await self.ready_pair()
        self.assertEqual(sorted(await self.together(self.quest(ALI, "offer", BEK), self.quest(BEK, "offer", ALI))),
                         ["done", "started"])
        self.assertEqual((await self.active(), await self.count()), ([(ALI, BEK)], 1))

    async def test_two_answers_at_one_moment_start_one_quest(self):
        for one in (BEK, CORA):
            await self.ready_pair(one, ALI)
            await self.quest(one, "offer", ALI)
        found = await self.together(self.quest(ALI, "accept", BEK), self.quest(ALI, "accept", CORA))
        self.assertEqual(sorted(found), ["refused", "started"])
        self.assertEqual(len(await self.active()), 1)

    async def test_a_yes_at_the_moment_the_offer_is_taken_back(self):
        await self.ready_pair()
        await self.quest(ALI, "offer", BEK)
        found = await self.together(self.quest(ALI, "cancel"), self.quest(BEK, "accept", ALI))
        self.assertIn(found, (["done", "refused"], ["refused", "started"], ["done", "started"]))
        self.assertEqual(len(await self.active()), 1 if found[0] == "refused" else 0)

    async def test_two_taps_on_the_reminder_send_one(self):
        await self.started()
        self.now = NOW + timedelta(days=1)
        with self.reachable():
            self.assertEqual(sorted(await self.together(*(self.quest(ALI, "nudge", line="go") for _ in range(3)))),
                             ["done", "refused", "refused"])

    async def test_the_migration_adds_and_takes_away_only_its_own(self):
        spec = importlib.util.spec_from_file_location("course_friend_quests_0181", MIGRATION)
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)

        def run(connection):
            def shape():
                found = inspect(connection)
                profiles = {column["name"] for column in found.get_columns("course_miniapp_profiles")}
                if not found.has_table("course_friend_quests"):
                    return profiles & set(migration.SWITCHES), None
                return profiles & set(migration.SWITCHES), (
                    {(column["name"], column["nullable"]) for column in found.get_columns("course_friend_quests")},
                    {check["name"] for check in found.get_check_constraints("course_friend_quests")},
                    {index["name"] for index in found.get_indexes("course_friend_quests")})

            before = shape()
            with Operations.context(MigrationContext.configure(connection)):
                migration.downgrade()
                self.assertEqual(shape(), (set(), None))
                migration.upgrade()
            self.assertEqual(shape(), before)
            self.assertEqual(connection.execute(text(
                "SELECT count(*) FROM course_miniapp_profiles WHERE friend_quests_enabled AND friend_reminders_enabled"
            )).scalar(), 4)

        async with self.engine.connect() as connection:
            await connection.run_sync(run)
            await connection.rollback()


@needs_postgres
class FriendQuestSurfacesTests(quests.QuestsSurfacesTests):
    """Two learners on two surfaces, each through its own sign-in."""

    async def asyncSetUp(self):
        await super().asyncSetUp()
        for name, value in (("COURSE_FRIENDS_ENABLED", True), ("COURSE_FRIENDS_ALLOWLIST", "")):
            setattr(self.settings, name, value)
            self.stack.enter_context(patch.object(main.settings, name, value))
        self.learner.include_router(create_course_friends_router(
            session_factory=self.sessions, settings_obj=self.settings))
        # The router of the parent class has no bot; the reminder is asked for here instead.
        self.ring = AsyncMock()
        self.stack.enter_context(patch("app.api.course_quests.ring", self.ring))
        self.learner.router.routes[:] = [route for route in self.learner.router.routes
                                         if "/quests/" not in getattr(route, "path", "")]
        self.learner.include_router(create_course_quests_router(
            session_factory=self.sessions, settings_obj=self.settings, bot="bot"))
        async with self.sessions() as db, db.begin():
            db.add_all([Pair(user_low_id=low, user_high_id=high, status="friends", requested_by_id=low,
                             requested_at=NOW, accepted_at=NOW) for low, high in ((1, 2), (1, 3), (2, 3))])

    async def ref(self, uid):
        async with self.sessions() as db:
            user = await db.get(User, uid)
            return challenge_ref(user.telegram_id, str(getattr(
                self.settings, "DESKTOP_AUTH_SIGNING_SECRET", "") or ""), user_id=uid)

    async def friend(self, uid, **body):
        _, path, headers = self.surfaces[uid]
        return await self.client.post(path.replace("/chest", "/friend"), headers=headers, json=body)

    async def test_two_surfaces_share_one_week(self):
        day = {}
        for uid in self.surfaces:
            day[uid] = rules.date.fromisoformat((await self.map(uid))["quests"]["local_day"])
        async with self.sessions() as db, db.begin():
            for uid, local in day.items():
                db.add(Xp(user_id=uid, activity_type="lesson", activity_ref="lesson:1", xp=10, activity_date=local,
                          week_start=local - timedelta(days=local.weekday())))
        for one, other in ((1, 2), (2, 3), (3, 1)):
            with self.subTest(one=one, other=other), patch.object(fq, "MIN_LEFT", timedelta(0)):
                people = (await self.friend(one, action="partners")).json()["people"]
                self.assertIn(await self.ref(other), [row["person_ref"] for row in people])
                asked = await self.friend(one, action="offer", person_ref=await self.ref(other))
                self.assertEqual((asked.status_code, asked.json()["quests"]["friends"]["waiting"]["person_ref"]),
                                 (200, await self.ref(other)))
                said = await self.friend(other, action="accept", person_ref=await self.ref(one))
                self.assertEqual((said.status_code, said.json()["started"]["person_ref"], said.headers["cache-control"]),
                                 (200, await self.ref(one), "no-store"))
                week = (await self.map(one))["quests"]["week"]
                self.assertEqual((week["friend"]["person_ref"], week["chest"], week["panda"]),
                                 (await self.ref(other), "locked", 0))
                refused = await self.friend(one, action="nudge", line="go")  # studied today
                self.assertEqual((refused.status_code, refused.json()["error"]), (409, "friend_nudge_unavailable"))
                # The reminder leaves after the answer, with the bot.
                with patch.object(fq.FriendQuests, "_may_nudge", AsyncMock(return_value=True)):
                    self.assertEqual((await self.friend(one, action="nudge", line="together")).status_code, 200)
                self.ring.assert_awaited_with(self.sessions, self.settings, "bot", other, "together")
                path = self.surfaces[one][1].replace("quests/chest", "friends/settings")
                off = await self.client.post(path, headers=self.surfaces[one][2], json={"quests_on": False})
                self.assertEqual(off.json(), {"ok": True, "quests_on": False, "reminders_on": True})
                self.assertNotIn("friend", (await self.map(other))["quests"]["week"])
                await self.client.post(path, headers=self.surfaces[one][2], json={"quests_on": True})

    async def test_wrong_bodies_are_refused(self):
        for uid in self.surfaces:
            for body in ({}, {"action": "offer"}, {"action": "nudge", "line": "hi"}, {"action": "partners", "x": 1}):
                self.assertEqual((await self.friend(uid, **body)).status_code, 422, body)

    async def test_somebody_else_cannot_be_named(self):
        self.assertEqual((await self.friend(1, action="offer", person_ref="0" * 32)).status_code, 409)


for name in [name for name in dir(quests.QuestsSurfacesTests) if name.startswith("test_")]:
    setattr(FriendQuestSurfacesTests, name, None)  # they run in their own file


if __name__ == "__main__":
    unittest.main()
