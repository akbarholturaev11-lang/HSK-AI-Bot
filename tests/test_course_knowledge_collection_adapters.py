"""Authenticated collection reads and real PostgreSQL verdict/SRS transactions."""
import asyncio
import json
import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import func, select

from app.api.course_exercise_receipts import create_course_exercise_receipts_router
from app.db.models.course_exercise_receipt import CourseExerciseReceipt as Receipt
from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.db.models.course_word_mastery import CourseWordMastery
from app.db.models.user import User
from app.services import course_knowledge_collection_service as collection
from app.services.course_exercise_receipt_service import CourseExerciseReceiptService, LearningLoopModeCache
from app.services.course_learning_loop_service import CAPABILITY_HEADER, EXPERIMENT_ID, CourseLearningLoopService
from tests import test_analytics_platform_chain as transports
from tests import test_course_exercise_receipts_postgres as pg
from tests import test_course_knowledge_collection as word_fixtures

word_snapshot = word_fixtures.word_snapshot


@unittest.skipUnless(os.environ.get("ANALYTICS_TEST_DATABASE_URL"), "requires isolated local analytics PostgreSQL")
class CollectionAdapterTests(unittest.IsolatedAsyncioTestCase):
    asyncTearDown = transports.CoursePlatformChainTests.asyncTearDown
    telegram_headers = transports.CoursePlatformChainTests.telegram_headers
    pwa_headers = transports.CoursePlatformChainTests.pwa_headers
    android_headers = transports.CoursePlatformChainTests.android_headers
    admin_read = transports.CoursePlatformChainTests.admin_read

    async def asyncSetUp(self):
        await transports.CoursePlatformChainTests.asyncSetUp(self)
        cache = LearningLoopModeCache()
        loader = lambda **values: word_snapshot(item_id=values["item_id"],
            purpose=values["purpose"], language=values["language"])
        self.learner.include_router(create_course_exercise_receipts_router(session_factory=self.sessions,
            settings_obj=self.settings, service_factory=lambda db: CourseExerciseReceiptService(db,
                mode_cache=cache, snapshot_loader=loader)))
        self.auth = [self.telegram_headers(), await self.pwa_headers(), await self.android_headers()]
        self.paths = ["/api/v3", "/api/v3/pwa", "/api/v3/android"]
        # Keep real hash allocation. Telegram 1001 resolves to canonical
        # treatment account 6; existing PWA/native owners 2/3 are treatment too.
        now = datetime.now(timezone.utc)
        async with self.sessions() as db:
            (await db.get(User, 1)).telegram_id = None
            await db.flush()
            db.add(User(id=6, telegram_id=1001, level="hsk1", language="uz", status="active",
                payment_status="approved", end_date=now + timedelta(days=365), created_at=now))
            await CourseLearningLoopService(db).save_settings(mode="ab", veto=False, now=now)
            await db.commit()
        for uid, surface in ((6, "telegram"), (2, "iphone_pwa"), (3, "android")):
            async with self.sessions() as db:
                await CourseLearningLoopService(db).resolve_map(await db.get(User, uid), client=surface, capability=EXPERIMENT_ID)
                await db.commit()

    async def call(self, prefix, auth, action, body):
        return await self.client.post(prefix + "/learning-loop/" + action,
            headers={**auth, CAPABILITY_HEADER: EXPERIMENT_ID}, json=body)

    async def test_real_three_surface_word_verdicts_read_owned_collection_without_new_admin_outcomes(self):
        for prefix, auth, uid in zip(self.paths, self.auth, (6, 2, 3)):
            before = await self.call(prefix, auth, "collection", {})
            self.assertEqual(before.status_code, 200, before.text)
            self.assertEqual(before.headers["cache-control"], "no-store")
            self.assertEqual(before.json()["collection"]["exposed_words"], 0)
            response = await self.call(prefix, auth, "receipts/issue", dict(request_id=str(uuid4()),
                level="hsk1", lesson_order=1, language="uz", item_id="word.1", purpose="formative"))
            self.assertTrue(response.json()["enabled"], response.text)
            owned = dict(receipt_id=response.json()["receipt"]["id"], purpose="formative")
            self.assertEqual((await self.call(prefix, auth, "receipts/start", owned)).status_code, 200)
            verdict = await self.call(prefix, auth, "receipts/answer", {**owned, "selected_index": 0})
            self.assertTrue(verdict.json()["verified"], verdict.text)
            projection = await self.call(prefix, auth, "collection", {"limit": 1})
            self.assertEqual(projection.json()["collection"]["items"][0]["zh"], "你")
            self.assertEqual(projection.json()["collection"]["items"][0]["modes"]["recognition_choice"]["status"], "task_success")
            self.assertFalse(projection.json()["collection"]["scope"]["knowledge_outcome"])
            async with self.sessions() as db:
                row = await db.scalar(select(CourseWordMastery).where(CourseWordMastery.user_id == uid))
                self.assertEqual((row.zh, row.skill, row.correct_count), ("你", "recognition", 1))
                fact = await db.scalar(select(Event).where(Event.user_id == uid,
                    Event.event_name == "learning_loop_receipt_answered"))
                self.assertIn("collection", json.loads(fact.payload_json))
                self.assertNotIn("question", fact.payload_json)
        report = await self.admin_read("overall", section="experiments")
        self.assertEqual(report["metrics"]["learning_loop"]["receipts"]["answered"], 3)
        self.assertIsNone(report["metrics"]["learning_loop"]["outcomes"]["analysis"])
        self.assertEqual(report["metrics"]["learning_loop"]["treatment_delivery"]["observations"]["exit"]["facts"], 0)
        for private in ("word_scope", "source_sha", "answer_index", "你", "1001"):
            self.assertNotIn(private, json.dumps(report))

    async def test_collection_transport_guards_and_spoofing_are_retained(self):
        for prefix, auth in zip(self.paths, self.auth):
            self.assertGreaterEqual((await self.call(prefix, {}, "collection", {})).status_code, 400)
            for body in ({"user_id": 6}, {"level": "hsk4"}, {"_confirmed_level": "hsk4"}, {"arm": "treatment"}, {"limit": 51},
                         {"limit": True}, {"after": "x" * 17}):
                self.assertEqual((await self.call(prefix, auth, "collection", body)).status_code, 422)
            absent = await self.client.post(prefix + "/learning-loop/collection", headers=auth, json={})
            self.assertFalse(absent.json()["enabled"])
        bad_csrf = await self.call(self.paths[1], {**self.auth[1], "X-HSK-PWA-CSRF": "wrong"}, "collection", {})
        self.assertEqual(bad_csrf.status_code, 403)
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(CourseWordMastery)), 0)


@unittest.skipUnless(pg.pg.URL, "requires isolated local analytics PostgreSQL")
class CollectionPostgresTests(unittest.IsolatedAsyncioTestCase):
    asyncTearDown = pg.ReceiptPostgresTests.asyncTearDown
    service = word_fixtures.CollectionTests.service
    mastery = word_fixtures.CollectionTests.mastery
    answer_word = word_fixtures.CollectionTests.answer_word
    project = word_fixtures.CollectionTests.project

    async def asyncSetUp(self):
        await pg.ReceiptPostgresTests.asyncSetUp(self)
        self.task = word_snapshot()

    async def prepare(self, task):
        self.task = task
        async with self.sessions() as db:
            user = await db.get(User, 2)
            service = self.service(db)
            issued = await service.issue(user, request_id=str(uuid4()), level="hsk1", lesson_order=1,
                language="uz", item_id=task.item_id, purpose="formative", client="android", capability=EXPERIMENT_ID)
            rid = issued["receipt"]["id"]
            await service.start(user, receipt_id=rid, purpose="formative", client="android")
            await db.commit()
            return rid

    async def answer(self, rid):
        async with self.sessions() as db:
            value = await self.service(db).answer(await db.get(User, 2), receipt_id=rid,
                purpose="formative", client="android", answer=0)
            await db.commit()
            return value

    async def test_word_schedule_and_provenance_are_not_visible_before_answer_commit(self):
        rid = await self.prepare(word_snapshot())
        async with self.sessions() as first:
            result = await self.service(first).answer(await first.get(User, 2), receipt_id=rid,
                purpose="formative", client="android", answer=0)
            self.assertTrue(result["verified"])
            self.assertEqual((await self.project())["collection"]["exposed_words"], 0)
            self.assertEqual(await self.mastery(), [])
            await first.commit()
        self.assertEqual((await self.project())["collection"]["items"][0]["modes"]["recognition_choice"]["status"], "task_success")

    async def test_user_first_lock_serializes_two_receipts_and_same_form_loser_is_aided(self):
        for index, reverse in ((0, False), (1, True)):
            first_id = await self.prepare(word_snapshot(item_id=f"a{index}", index=index))
            second_id = await self.prepare(word_snapshot(item_id=f"b{index}", index=index, reverse=reverse))
            async with self.sessions() as first:
                a = await self.service(first).answer(await first.get(User, 2), receipt_id=first_id,
                    purpose="formative", client="android", answer=0)
                other = asyncio.create_task(self.answer(second_id))
                try:
                    await asyncio.sleep(.1)
                    self.assertFalse(other.done())
                    await first.commit()
                    b = await asyncio.wait_for(other, 5)
                finally:
                    if not other.done():
                        await first.rollback()
                        await other
            self.assertTrue(a["verified"])
            self.assertEqual(b["unaided"], reverse)
        self.assertEqual(sorted((row.zh, row.correct_count, row.box) for row in await self.mastery()),
            sorted([("你", 1, 1), ("好", 2, 1)]))

    async def test_real_failed_srs_check_rolls_back_only_savepoint_and_keeps_accepted_verdict(self):
        def invalid_schedule(_service, row, **_):
            row.box = 99
        with patch.object(collection.CourseWordMasteryService, "_schedule", invalid_schedule), \
                patch.object(collection, "report_server_failure") as report:
            issued, verdict = await self.answer_word()
        self.assertTrue(verdict["verified"])
        report.assert_called_once()
        self.assertEqual(await self.mastery(), [])
        async with self.sessions() as db:
            self.assertIsNotNone((await db.get(Receipt, issued["receipt"]["id"])).first_response_at)
            self.assertEqual(await db.scalar(select(func.count()).select_from(Event).where(
                Event.event_name == "learning_loop_receipt_answered")), 1)
        self.assertEqual((await self.project())["collection"]["items"][0]["modes"]["recognition_choice"]["status"], "task_success")
