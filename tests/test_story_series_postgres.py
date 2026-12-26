"""Lenta on PostgreSQL: the same rules, requests at one moment, the migration, the three surfaces and Admin.

Run with ANALYTICS_TEST_DATABASE_URL pointing at a disposable loopback `*_test` database.
"""
import asyncio
import importlib.util
import json
import unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError

from app.api.story_series import create_story_series_router
from app.db.models.course_word_mastery import CourseWordMastery
from app.db.models.course_word_review_daily import REVIEW_SOURCES
from app.db.models.story_series import StoryPartProgress, UserWord
from app.db.models.user import User
from app.services import story_content
from app.services.entitlements.limits_config import ENTITLEMENT_LIMITS_KEY
from tests import test_analytics_platform_chain as platforms
from tests import test_story_series as rules
from tests.monitoring_chain import PG_URL, pg_sessions
from tests.test_story_series import ALI, BEK, FIRE, MEDIA, StoryError, film

MIGRATION = Path(__file__).resolve().parents[1] / "alembic/versions/0183_story_series.py"
needs_postgres = unittest.skipUnless(PG_URL.startswith("postgresql+asyncpg://"), "requires disposable PostgreSQL")


@needs_postgres
class StoryPostgresTests(rules.StoryRules, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        context = pg_sessions(PG_URL, users=())
        self.sessions = await context.__aenter__()
        self.addAsyncCleanup(context.__aexit__, None, None, None)
        self.engine = self.sessions.kw["bind"]
        await self.seed()

    async def together(self, *calls):
        """The calls at one moment; a refusal comes back as its code."""
        results = await asyncio.wait_for(asyncio.gather(*calls, return_exceptions=True), 20)
        for result in results:
            if isinstance(result, BaseException) and not isinstance(result, StoryError):
                raise result
        return [result.code if isinstance(result, StoryError) else result for result in results]

    async def test_two_starts_at_one_moment_take_one_part_of_the_limit(self):
        found = await self.together(*(self.call(ALI, "start", surface=surface, series=FIRE, part=1)
                                      for surface in ("telegram", "android", "iphone_pwa")))
        self.assertEqual([one["ok"] for one in found], [True] * 3)
        self.assertEqual(len(await self.rows(StoryPartProgress)), 1)

    async def test_the_last_part_of_the_day_is_given_once(self):
        self.show(film(), film("second"))
        await self.setting(ENTITLEMENT_LIMITS_KEY, {"version": 1, "plans": {"FREE": {
            "story.part": {"limit": 1, "window": "daily"}}}})
        found = await self.together(*(self.call(ALI, "start", series=one, part=1) for one in (FIRE, "second")))
        self.assertEqual(sorted(one["ok"] for one in found), [False, True])

    async def test_two_finishes_at_one_moment_count_one_answer_and_one_lookup(self):
        wrong, right = [await self.answer_index(ALI, 1, right=one) for one in (False, True)]
        await self.together(*(self.call(ALI, "finish", series=FIRE, part=1, answer=one, lookups={"热": 2})
                              for one in (right, wrong, right)))
        word, = await self.rows(CourseWordMastery)
        self.assertEqual(word.wrong_count + word.correct_count, 1)
        self.assertEqual([row.lookups for row in await self.rows(UserWord)], [0 if word.correct_count else 2])

    async def test_two_devices_save_the_same_and_the_last_free_word(self):
        await self.together(*(self.call(ALI, "words", word="热") for _ in range(3)))
        with patch("app.services.story_series_service.MAX_SAVED", 2):
            found = await self.together(*(self.call(ALI, "words", word=word) for word in ("你", "我")))
        self.assertEqual(sum(one == "saved_words_full" for one in found), 1)
        self.assertEqual(len(await self.rows(UserWord)), 2)

    async def test_one_question_sent_twice_at_one_moment_asks_the_ai_once(self):
        ai = self.ai("Javob.", "Ikkinchi javob.")
        await self.call(ALI, "start", series=FIRE, part=1)
        one = str(uuid4())
        await self.together(*(self.ask(id=one) for _ in range(3)))
        self.assertEqual(((await self.ask(id=one))["text"], ai.await_count), ("Javob.", 1))

    async def test_the_migration_adds_and_takes_away_only_its_own(self):
        spec = importlib.util.spec_from_file_location("story_series_0183", MIGRATION)
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)

        def run(connection):
            def shape():
                found = inspect(connection)
                return {table: (
                    {(column["name"], str(column["type"]), column["nullable"]) for column in found.get_columns(table)},
                    found.get_pk_constraint(table)["constrained_columns"],
                    {check["name"] for check in found.get_check_constraints(table)},
                    {index["name"] for index in found.get_indexes(table)},
                    {(key["referred_table"], key["options"].get("ondelete")) for key in found.get_foreign_keys(table)},
                ) for table in ("story_part_progress", "user_words") if found.has_table(table)}

            def review(source):
                with connection.begin_nested():
                    connection.execute(text(
                        "INSERT INTO course_word_review_daily (review_day, user_id, skill, source, box_before, timing, "
                        f"correct_count, wrong_count) VALUES (current_date, {ALI}, 'recognition', '{source}', 0, 'new', 1, 0)"))

            def checks():
                return [one["name"] for one in inspect(connection).get_check_constraints("course_word_review_daily")]

            before, all_checks = shape(), checks()
            for source in REVIEW_SOURCES:
                review(source)
            with Operations.context(MigrationContext.configure(connection)):
                migration.downgrade()
                self.assertEqual(shape(), {})
                self.assertEqual(connection.execute(text("SELECT count(*) FROM course_word_review_daily")).scalar(),
                                 len(REVIEW_SOURCES) - 1)
                with self.assertRaises(IntegrityError):
                    review("story")
                migration.upgrade()
            self.assertEqual((shape(), checks()), (before, all_checks))
            review("story")

        async with self.engine.connect() as connection:
            await connection.run_sync(run)
            await connection.rollback()


@needs_postgres
class StorySurfacesTests(unittest.IsolatedAsyncioTestCase):
    """The Mini App, the learner PWA and Android, each through its own sign-in, up to the Admin."""

    asyncTearDown = platforms.CoursePlatformChainTests.asyncTearDown
    telegram_headers = platforms.CoursePlatformChainTests.telegram_headers
    pwa_headers = platforms.CoursePlatformChainTests.pwa_headers
    android_headers = platforms.CoursePlatformChainTests.android_headers
    admin_read = platforms.CoursePlatformChainTests.admin_read

    async def asyncSetUp(self):
        await platforms.CoursePlatformChainTests.asyncSetUp(self)
        for name, value in (("COURSE_STORIES_ENABLED", True), ("COURSE_STORIES_ALLOWLIST", ""),
                            ("COURSE_STORIES_MEDIA_URL", MEDIA)):
            setattr(self.settings, name, value)
        self.stack.enter_context(patch.object(story_content, "published", return_value=(film(levels=("hsk1",)),)))
        self.learner.include_router(create_story_series_router(session_factory=self.sessions, settings_obj=self.settings))
        self.surfaces = {1: ("/api/v3/stories/", self.telegram_headers()),
                         2: ("/api/v3/pwa/stories/", await self.pwa_headers()),
                         3: ("/api/v3/android/stories/", await self.android_headers())}

    async def send(self, uid, command, headers=None, **body):
        path, own = self.surfaces[uid]
        return await self.client.post(path + command, headers=own if headers is None else headers, json=body)

    async def test_a_part_from_the_feed_to_the_admin_on_every_surface(self):
        for uid, platform in ((1, "telegram"), (2, "iphone_pwa"), (3, "android")):
            with self.subTest(platform=platform):
                feed = await self.send(uid, "feed", language="tj")
                self.assertEqual((feed.status_code, feed.headers["cache-control"]), (200, "no-store"), feed.text)
                self.assertEqual(feed.json()["series"][0]["title"], "Кӯҳи оташин")
                started = await self.send(uid, "start", series=FIRE, part=1, language="uz")
                self.assertEqual(started.status_code, 200, started.text)
                done = await self.send(uid, "finish", series=FIRE, part=1, lookups={"热": 1},
                                       answer=started.json()["check"]["options"].index("issiq"))
                self.assertEqual(done.json(), {"ok": True, "correct": True, "right": done.json()["right"], "next": 2})
                saved = await self.send(uid, "words", word="热")
                self.assertEqual(saved.json()["saved"], ["热"])
                seen = (await self.admin_read(platform))["metrics"]["stories"]
                self.assertEqual((seen["started"], seen["finished"], seen["right_percent"]), (1, 1, 100.0))
        whole = (await self.admin_read("overall"))["metrics"]["stories"]
        self.assertEqual((whole["learners"], [row["key"] for row in whole["by_platform"]]),
                         (3, ["telegram", "iphone_pwa", "android"]))
        self.assertNotIn("热", json.dumps(whole, ensure_ascii=False))
        async with self.sessions() as db:
            self.assertEqual({row.user_id: row.platform for row in await db.scalars(select(StoryPartProgress))},
                             {1: "telegram", 2: "iphone_pwa", 3: "android"})

    async def test_without_a_sign_in_or_with_a_wrong_body_nothing_happens(self):
        bodies = {"feed": {}, "start": {"series": FIRE, "part": 1}, "finish": {"series": FIRE, "part": 1}, "words": {},
                  "ask": {"series": FIRE, "part": 1, "line": 0, "id": str(uuid4()), "text": "?"}}
        for uid in self.surfaces:
            for command, body in bodies.items():
                self.assertIn((await self.send(uid, command, headers={"Origin": "https://evil.test"}, **body)).status_code,
                              (401, 403), (uid, command))
            for command, wrong in (("feed", {"part": 1}), ("feed", {"user_id": 1}), ("start", {"series": "../x", "part": 1}),
                                   ("start", {"series": FIRE, "part": 0}), ("finish", {**bodies["finish"], "answer": -1}),
                                   ("finish", {**bodies["finish"], "lookups": {"热": 0}}), ("words", {"word": ""}),
                                   ("ask", {**bodies["ask"], "text": "  "}), ("ask", {**bodies["ask"], "id": "1"})):
                self.assertEqual((await self.send(uid, command, **wrong)).status_code, 422, (uid, command, wrong))
            big = await self.send(uid, "ask", **{**bodies["ask"], "text": "x" * 5000})
            self.assertEqual((big.status_code, big.json()["error"]), (413, "story_request_too_large"))
        async with self.sessions() as db:
            self.assertEqual(list(await db.scalars(select(StoryPartProgress))), [])

    async def test_the_limit_answers_with_403_and_a_closed_switch_with_404(self):
        async with self.sessions() as db, db.begin():
            for user in await db.scalars(select(User).where(User.id.in_(self.surfaces))):
                user.status, user.payment_status, user.end_date = "free", "none", None
                db.add_all([StoryPartProgress(user_id=user.id, series=f"earlier-{number}", part=1, platform="telegram",
                                              day=rules.local_today(0), check_word="热") for number in range(3)])
        for uid in self.surfaces:
            refused = await self.send(uid, "start", series=FIRE, part=1)
            self.assertEqual((refused.status_code, refused.json()["error"], refused.json()["limit"]),
                             (403, "free_feature_limit_reached", 3))
        self.settings.COURSE_STORIES_ENABLED = False
        for uid in self.surfaces:
            closed = await self.send(uid, "feed")
            self.assertEqual((closed.status_code, closed.json()), (404, {"ok": False, "error": "stories_closed"}))


if __name__ == "__main__":
    unittest.main()
