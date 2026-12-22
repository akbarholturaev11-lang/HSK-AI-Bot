"""Course friends on PostgreSQL: the same rules, real locks, real sign-in, real DDL.

Run with ANALYTICS_TEST_DATABASE_URL pointing at a disposable loopback `*_test` database.
"""
import asyncio
import importlib.util
import json
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import IntegrityError

from app.api.course_friends import create_course_friends_router
from app.db.base import Base
from app.db.models.course_friendship import CourseFriendship as Pair
from app.db.models.course_miniapp_profile import CourseMiniAppProfile as Profile
from app.db.models.referral import Referral
from app.db.models.user import User
from app.repositories.user_repo import UserRepository
from app.services import course_friends_service as friends
from app.services.course_friends_service import FriendsError
from tests import test_analytics_platform_chain as platforms
from tests import test_course_friends_service as rules
from tests.monitoring_chain import PG_URL, pg_sessions
from tests.test_course_friends_service import ALI, BEK, CORA, DINA, NOW

MIGRATION = Path(__file__).resolve().parents[1] / "alembic/versions/0180_course_friendships.py"
needs_postgres = unittest.skipUnless(PG_URL.startswith("postgresql+asyncpg://"), "requires disposable PostgreSQL")


@needs_postgres
class FriendsPostgresTests(rules.FriendsRules, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        context = pg_sessions(PG_URL, users=())
        self.sessions = await context.__aenter__()
        self.addAsyncCleanup(context.__aexit__, None, None, None)
        self.engine = self.sessions.kw["bind"]
        await rules.seed(self.sessions)

    async def together(self, *calls):
        """Run the calls at the same moment; refusals come back as their code."""
        results = await asyncio.wait_for(asyncio.gather(*calls, return_exceptions=True), 20)
        for result in results:
            if isinstance(result, BaseException) and not isinstance(result, FriendsError):
                raise result
        return [result.code if isinstance(result, FriendsError) else result for result in results]

    @staticmethod
    def slow_count(name):
        """Widen the gap between counting and writing, where a missing lock would let two through."""
        original = getattr(friends.CourseFriendsService, name)

        async def counted(service, *args, **kwargs):
            value = await original(service, *args, **kwargs)
            await asyncio.sleep(.1)
            return value

        return patch.object(friends.CourseFriendsService, name, counted)

    async def test_both_asking_at_the_same_moment_become_friends_once(self):
        for me, other in ((ALI, BEK), (CORA, DINA)):
            with self.subTest(pair=(me, other)):
                states = await self.together(self.act(me, "add", other), self.act(other, "add", me))
                self.assertEqual(sorted(states), ["asked", "friend"])
                self.assertEqual((await self.states(me), await self.states(other)),
                                 ({other: "friend"}, {me: "friend"}))
        self.assertEqual(len(await self.rows()), 2)

    async def test_a_challenge_sent_at_the_moment_of_a_block_never_stays_visible(self):
        sent, _ = await self.together(self.challenge(DINA, "create", ALI), self.act(ALI, "block", DINA))
        self.assertTrue(sent["ok"])
        self.assertEqual((await self.challenges(ALI), await self.challenges(DINA)), ([], [("challenger", "pending")]))
        await self.act(ALI, "unblock", DINA)
        self.assertEqual(await self.challenges(ALI), [])

    async def test_two_answers_about_the_age_at_once_keep_one(self):
        await self.forget_age(DINA)
        await self.act(ALI, "add", DINA)
        told = await self.together(*[self.call(DINA, "tell_birth_year", year) for year in (2016, 1990)])
        self.assertEqual(told[0], told[1])
        self.assertEqual(await self.states(DINA), {ALI: "asks_you"} if told[0]["rating_add"] else {})

    async def test_double_taps_make_one_request(self):
        self.assertEqual(await self.together(*[self.act(ALI, "add", BEK) for _ in range(4)]), ["asked"] * 4)
        self.assertEqual(len(await self.rows()), 1)

    async def test_two_accepts_at_forty_nine_friends_end_at_fifty(self):
        await self.act(BEK, "add", ALI)
        await self.act(CORA, "add", ALI)
        await self.add_users(range(100, 100 + friends.MAX_FRIENDS - 1), status="friends", requested_by_id=ALI,
                             accepted_at=NOW, requested_at=NOW)
        with self.slow_count("_count_friends"):
            results = await self.together(self.act(ALI, "add", BEK), self.act(ALI, "add", CORA))
        self.assertEqual(sorted(results), ["friend", "friend_limit"])
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(Pair).where(Pair.status == "friends")),
                             friends.MAX_FRIENDS)

    async def test_the_last_free_request_is_sent_once(self):
        await self.add_users(range(100, 100 + friends.MAX_OPEN_REQUESTS - 1), status="pending",
                             requested_by_id=ALI, requested_at=NOW)
        with self.slow_count("_count_requests"):
            results = await self.together(*[self.act(ALI, "add", other) for other in (BEK, CORA, DINA)])
        self.assertEqual(sorted(results), ["asked", "friend_request_limit", "friend_request_limit"])

    async def test_an_answer_never_revives_a_deleted_account(self):
        await self.act(ALI, "add", BEK)
        async with self.sessions() as deleting:
            self.assertTrue(await UserRepository(deleting).delete_by_user_id(ALI))
            answer = asyncio.create_task(self.together(self.act(BEK, "add", ALI)))
            await asyncio.sleep(.2)
            self.assertFalse(answer.done())  # waits for the deletion
            await deleting.commit()
        self.assertEqual(await answer, ["friend_not_found"])
        self.assertEqual(await self.rows(), [])

    async def test_an_action_does_not_block_unrelated_writes_of_the_other_learner(self):
        async with self.sessions() as holding:
            await friends.CourseFriendsService(holding, rules.settings())._lock(ALI, BEK)
            async with self.sessions() as db, db.begin():
                await db.execute(text("SET LOCAL lock_timeout = '1s'"))
                db.add(Referral(referrer_user_id=BEK, invited_user_id=CORA))  # a foreign key to the locked row
                await db.flush()

    async def test_cleanup_skips_a_row_that_is_being_answered(self):
        await self.act(ALI, "add", BEK)
        async with self.sessions() as db, db.begin():
            await db.execute(text("UPDATE course_friendships SET updated_at = '2026-01-01'"))
        async with self.sessions() as answering:
            await friends.CourseFriendsService(answering, rules.settings())._pair(ALI, BEK, lock=True)
            self.assertEqual(await friends.cleanup_friends_retention(self.sessions, now=NOW), 0)
        self.assertEqual(await friends.cleanup_friends_retention(self.sessions, now=NOW), 1)

    async def test_the_database_itself_refuses_impossible_rows(self):
        valid = dict(user_low_id=ALI, user_high_id=BEK, status="pending", requested_by_id=ALI, requested_at=NOW)
        for change in (dict(user_low_id=BEK, user_high_id=ALI), dict(user_high_id=ALI), dict(status="blocked"),
                       dict(requested_by_id=CORA), dict(requested_at=None), dict(status="friends")):
            with self.subTest(change=change), self.assertRaises(IntegrityError):
                async with self.sessions() as db, db.begin():
                    db.add(Pair(**{**valid, **change}))
        async with self.sessions() as db, db.begin():
            db.add(Pair(**valid))
        with self.assertRaises(IntegrityError):
            async with self.sessions() as db, db.begin():
                db.add(Pair(**valid))


@needs_postgres
class FriendsTransportTests(unittest.IsolatedAsyncioTestCase):
    """Signed Telegram, PWA cookie + CSRF and Android bearer reach the same rules."""

    asyncTearDown = platforms.CoursePlatformChainTests.asyncTearDown
    telegram_headers = platforms.CoursePlatformChainTests.telegram_headers
    pwa_headers = platforms.CoursePlatformChainTests.pwa_headers
    android_headers = platforms.CoursePlatformChainTests.android_headers

    async def asyncSetUp(self):
        await platforms.CoursePlatformChainTests.asyncSetUp(self)
        self.settings.COURSE_FRIENDS_ENABLED = True
        self.settings.COURSE_FRIENDS_ALLOWLIST = ""
        self.learner.include_router(create_course_friends_router(session_factory=self.sessions,
                                                                 settings_obj=self.settings))
        self.surfaces = {1: ("/api/v3", self.telegram_headers()), 2: ("/api/v3/pwa", await self.pwa_headers()),
                         3: ("/api/v3/android", await self.android_headers())}
        async with self.sessions() as db, db.begin():
            for uid in (1, 2, 3):
                (await db.get(User, uid)).referral_code = f"c0de{uid:04x}"
                if await db.scalar(select(Profile.id).where(Profile.user_id == uid)) is None:
                    db.add(Profile(user_id=uid))

    async def post(self, uid, command, body=None, headers=None):
        prefix, auth = self.surfaces[uid]
        return await self.client.post(f"{prefix}/friends/{command}", headers=auth if headers is None else headers,
                                      json={} if body is None else body)

    async def ok(self, uid, command, body=None):
        response = await self.post(uid, command, body)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        answer = response.json()
        # The caller's own code, link and QR are theirs to show; nobody else's code is there.
        invite = answer.get("invite")
        if invite:
            self.assertEqual((set(invite), invite["code"]), ({"code", "link", "qr"}, f"c0de{uid:04x}"))
        said = json.dumps({key: value for key, value in answer.items() if key != "invite"}, ensure_ascii=False)
        for private in ("telegram", "username", "email", "user_id", "is_paid", "level", "Existing learner", "1001",
                        "1003", "c0de"):
            self.assertNotIn(private, said)
        return answer

    async def test_every_surface_can_ask_accept_see_and_switch_off(self):
        # Telegram asks PWA, PWA asks Android, Android asks Telegram; each other side accepts.
        for asker, answerer in ((1, 2), (2, 3), (3, 1)):
            asked = await self.ok(asker, "action", {"action": "add", "code": f"c0de{answerer:04x}"})
            self.assertEqual(asked["person"]["state"], "asked")
            waiting = next(row for row in (await self.ok(answerer, "overview"))["people"]
                           if row["state"] == "asks_you")
            self.assertEqual(waiting["name"], "Existing")
            accepted = await self.ok(answerer, "action", {"action": "add", "person_ref": waiting["person_ref"]})
            self.assertEqual(set(accepted["person"]), rules.FRIEND_KEYS)
        for uid in (1, 2, 3):
            overview = await self.ok(uid, "overview")
            self.assertEqual(set(overview), {"ok", "enabled", "friends_on", "rating_add", "age_needed", "waiting",
                                             "invite", "people"})
            self.assertEqual([row["state"] for row in overview["people"]], ["friend", "friend"])
            self.assertTrue(overview["age_needed"])
            self.assertEqual(await self.ok(uid, "settings", {"birth_year": 1995}),
                             {"ok": True, "age_needed": False, "rating_add": True})
            self.assertFalse((await self.ok(uid, "overview"))["age_needed"])
        for uid in (1, 2, 3):
            self.assertEqual(await self.ok(uid, "settings", {"friends_on": False}), {"ok": True, "friends_on": False})
            self.assertEqual((await self.post(uid, "person", {"code": "c0de0001"})).status_code, 409)
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(Referral)), 0)

    async def test_identity_comes_only_from_the_verified_session(self):
        body = {"action": "add", "code": "c0de0002"}
        for uid in (1, 2, 3):
            self.assertIn((await self.post(uid, "action", body, headers={})).status_code, (401, 403))
            for extra in ({"user_id": 2}, {"telegram_id": 1001}, {"person_ref": "0" * 32}):
                refused = await self.post(uid, "action", {**body, **extra})
                self.assertEqual((refused.status_code, refused.json()["error"]), (422, "friends_request_invalid"))
            for wrong in ({}, {"code": "c0de0002"}, {"action": "follow", "code": "c0de0002"},
                          {"action": "add", "person_ref": "2"}, {"action": "add", "code": "a b"}):
                self.assertEqual((await self.post(uid, "action", wrong)).status_code, 422)
            self.assertEqual((await self.post(uid, "overview", {"user_id": 2})).status_code, 422)
            for wrong in ({}, {"friends_on": "yes"}, {"birth_year": "1995"}, {"birth_year": 95},
                          {"friends_on": True, "birth_year": 1995}):
                self.assertEqual((await self.post(uid, "settings", wrong)).status_code, 422)
        prefix, auth = self.surfaces[2]
        self.assertEqual((await self.post(2, "action", body, headers={**auth, "X-HSK-PWA-CSRF": "wrong"})).status_code,
                         403)
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(Pair)), 0)

    async def test_closed_feature_answers_and_stores_nothing_on_every_surface(self):
        self.settings.COURSE_FRIENDS_ENABLED = False
        for uid in (1, 2, 3):
            self.assertEqual(await self.ok(uid, "overview"), {"ok": True, "enabled": False})
            for command, body in (("person", {"code": "c0de0002"}), ("action", {"action": "add", "code": "c0de0002"}),
                                  ("settings", {"friends_on": False}), ("settings", {"birth_year": 1995})):
                response = await self.post(uid, command, body)
                self.assertEqual((response.status_code, response.json()),
                                 (404, {"ok": False, "error": "friends_disabled"}))
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(Pair)), 0)
            self.assertEqual(await db.scalar(select(func.count()).select_from(Profile).where(
                Profile.friends_enabled.is_(False))), 0)

    async def test_a_failed_commit_answers_unavailable_and_keeps_nothing(self):
        from sqlalchemy.ext.asyncio import AsyncSession
        with patch.object(AsyncSession, "commit", side_effect=RuntimeError("private detail")):
            response = await self.post(1, "action", {"action": "add", "code": "c0de0002"})
        self.assertEqual((response.status_code, response.json()),
                         (503, {"ok": False, "error": "friends_unavailable"}))
        self.assertEqual((await self.ok(1, "overview"))["people"], [])


@needs_postgres
class FriendsMigrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_up_down_and_up_again_keep_existing_rows_and_refuse_to_lose_friends(self):
        spec = importlib.util.spec_from_file_location("course_friendships_0180", MIGRATION)
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)
        self.assertEqual(migration.down_revision, "0179_portfolio_category_and_owner_time")

        def shape(connection):
            seen = inspect(connection)
            return {
                "columns": [(c["name"], str(c["type"]), c["nullable"]) for c in seen.get_columns(migration.TABLE)],
                "checks": sorted(c["name"] for c in seen.get_check_constraints(migration.TABLE)),
                "unique": [(c["name"], c["column_names"]) for c in seen.get_unique_constraints(migration.TABLE)],
                "indexes": sorted((i["name"], tuple(i["column_names"])) for i in seen.get_indexes(migration.TABLE)),
                "keys": sorted((k["name"], tuple(k["constrained_columns"]), k["referred_table"],
                                k["options"].get("ondelete")) for k in seen.get_foreign_keys(migration.TABLE)),
                "switch": [(c["name"], str(c["type"]), c["nullable"], c["default"])
                           for c in seen.get_columns(migration.PROFILES) if c["name"] == "friends_enabled"],
                "age": sorted((c["name"], str(c["type"]), c["nullable"]) for c in seen.get_columns("users")
                              if c["name"] in dict(migration.AGE)),
            }

        def exercise(connection):
            operations = Operations(MigrationContext.configure(connection, opts={"target_metadata": Base.metadata}))
            profiles = "SELECT user_id, display_name, xp_total FROM course_miniapp_profiles ORDER BY user_id"
            with patch.object(migration, "op", operations):
                from_model = shape(connection)
                migration.downgrade()  # the empty ORM schema becomes its predecessor
                self.assertFalse(inspect(connection).has_table(migration.TABLE))
                self.assertFalse(dict(migration.AGE).keys()
                                 & {c["name"] for c in inspect(connection).get_columns("users")})
                before = connection.execute(text(profiles)).all()
                self.assertEqual(len(before), 2)
                migration.upgrade()
                self.assertEqual(shape(connection), from_model)
                self.assertEqual(connection.execute(text(profiles)).all(), before)
                self.assertEqual(connection.execute(text(
                    "SELECT DISTINCT friends_enabled FROM course_miniapp_profiles")).scalars().all(), [True])
                self.assertEqual(connection.scalar(text("SHOW lock_timeout")), "0")
                with connection.begin_nested() as friendship:
                    connection.execute(text("""INSERT INTO course_friendships
                        (user_low_id, user_high_id, status, created_at, updated_at)
                        VALUES (1, 2, 'ended', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"""))
                    with self.assertRaisesRegex(RuntimeError, "Refusing populated"):
                        migration.downgrade()
                    friendship.rollback()
                # That a grown-up's age is known may be forgotten.
                connection.execute(text("UPDATE users SET child_until = '1970-01-01' WHERE id = 2"))
                with connection.begin_nested() as child:
                    connection.execute(text("UPDATE users SET child_until = '2030-01-01' WHERE id = 1"))
                    with self.assertRaisesRegex(RuntimeError, "age rule"):
                        migration.downgrade()
                    child.rollback()
                migration.downgrade()
                self.assertEqual(connection.execute(text(profiles)).all(), before)
                migration.upgrade()
                self.assertEqual(shape(connection), from_model)

        async with pg_sessions(PG_URL) as sessions:
            async with sessions() as db, db.begin():
                db.add_all([Profile(user_id=1, display_name="Bir", xp_total=7), Profile(user_id=2)])
                await db.flush()
                await (await db.connection()).run_sync(exercise)

    async def test_deleting_a_user_row_directly_cascades(self):
        async with pg_sessions(PG_URL) as sessions:
            async with sessions() as db, db.begin():
                db.add(Pair(user_low_id=1, user_high_id=2, status="friends", requested_by_id=1,
                            requested_at=datetime.now(timezone.utc), accepted_at=datetime.now(timezone.utc)))
                await db.flush()
                await db.execute(text("DELETE FROM users WHERE id = 2"))
                self.assertEqual(await db.scalar(select(func.count()).select_from(Pair)), 0)


if __name__ == "__main__":
    unittest.main()
