"""Real three-transport completion -> result evidence -> existing Admin reader."""
import asyncio
import json
import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import func, select, text

from app.api.course_exercise_receipts import create_course_exercise_receipts_router
from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.db.models.course_progress import CourseProgress
from app.db.models.course_xp_event import CourseXpEvent
from app.db.models.user import User
from app.services.course_exercise_receipt_service import load_receipt_snapshot
from app.services.course_learning_loop_service import CAPABILITY_HEADER, EXPERIMENT_ID, CourseLearningLoopService
from app.services import course_learning_loop_result_service as results
from tests import test_analytics_platform_chain as transport


@unittest.skipUnless(os.environ.get("ANALYTICS_TEST_DATABASE_URL"), "requires owned isolated PostgreSQL")
class LearningLoopResultAdapterTests(unittest.IsolatedAsyncioTestCase):
    asyncTearDown = transport.CoursePlatformChainTests.asyncTearDown
    telegram_headers = transport.CoursePlatformChainTests.telegram_headers
    pwa_headers = transport.CoursePlatformChainTests.pwa_headers
    android_headers = transport.CoursePlatformChainTests.android_headers
    admin_read = transport.CoursePlatformChainTests.admin_read

    async def asyncSetUp(self):
        await transport.CoursePlatformChainTests.asyncSetUp(self)
        self.learner.include_router(create_course_exercise_receipts_router(
            session_factory=self.sessions, settings_obj=self.settings))
        now = datetime.now(timezone.utc)
        async with self.sessions() as db:
            (await db.get(User, 1)).telegram_id = None
            await db.flush()
            db.add(User(id=6, telegram_id=1001, level="hsk1", language="uz", status="active",
                payment_status="approved", end_date=now + timedelta(days=365), created_at=now))
            await db.flush()
            db.add(CourseProgress(user_id=6, level="hsk1", completed_lessons_count=1))
            await CourseLearningLoopService(db).save_settings(mode="ab", veto=False, now=now)
            await db.commit()
        self.auth = [self.telegram_headers(), await self.pwa_headers(), await self.android_headers()]
        self.paths = ["/api/v3", "/api/v3/pwa", "/api/v3/android"]
        self.languages = ("uz", "ru", "tj")
        for uid, client, language in zip((6, 2, 3), ("telegram", "iphone_pwa", "android"), self.languages):
            async with self.sessions() as db:
                user = await db.get(User, uid)
                user.language = language
                progress = await db.scalar(select(CourseProgress).where(CourseProgress.user_id == uid))
                progress.level, progress.completed_lessons_count = "hsk1", 1
                await CourseLearningLoopService(db).resolve_map(user, client=client, capability=EXPERIMENT_ID)
                await db.commit()

    async def prepare(self, index, *, practise=True, capability=True):
        prefix, auth, language = self.paths[index], self.auth[index], self.languages[index]
        headers = {**auth, **({CAPABILITY_HEADER: EXPERIMENT_ID} if capability else {})}
        sid = str(uuid4())
        if index == 2:
            body = {"lesson_order": 2, "event_id": sid, "expected_level": "hsk1"}
            complete = prefix + "/course/complete"
        else:
            opened = await self.client.post(prefix + "/lesson/start", headers=headers,
                json={"lesson_id": 2, "level": "hsk1"})
            self.assertEqual(opened.status_code, 200, opened.text)
            body = {"lesson_id": 2, "level": "hsk1", "session_id": sid,
                    "completion_proof": opened.json()["completion_proof"]}
            complete = prefix + "/lesson/complete"
        if practise:
            base = prefix + "/learning-loop/receipts/"
            response = await self.client.post(base + "issue", headers=headers, json={
                "request_id": str(uuid4()), "level": "hsk1", "lesson_order": 2, "language": language,
                "item_id": "hsk1.respond_apology.v1.mission", "purpose": "mission"})
            self.assertEqual(response.status_code, 200, response.text)
            self.assertTrue(response.json()["enabled"], response.text)
            self.assertNotIn('"model"', response.text)
            owned = {"receipt_id": response.json()["receipt"]["id"], "purpose": "mission"}
            self.assertEqual((await self.client.post(base + "start", headers=headers, json=owned)).status_code, 200)
            self.assertEqual((await self.client.post(base + "shown", headers=headers,
                json={**owned, "session_id": sid})).status_code, 200)
            task = load_receipt_snapshot(level="hsk1", lesson_order=2, language=language,
                item_id="hsk1.respond_apology.v1.mission", purpose="mission")
            answer = await self.client.post(base + "answer", headers=headers,
                json={**owned, "selected_index": task.question.answer_index})
            self.assertEqual(answer.status_code, 200, answer.text)
            self.assertTrue(answer.json()["verified"], answer.text)
        return complete, headers, body

    async def test_real_transport_results_are_localized_owned_deduped_and_reach_admin(self):
        for index, uid in enumerate((6, 2, 3)):
            complete, headers, body = await self.prepare(index)
            async with self.sessions() as db:
                self.assertEqual(await db.scalar(select(func.count()).select_from(CourseXpEvent)
                    .where(CourseXpEvent.user_id == uid)), 0)
            response = await self.client.post(complete, headers=headers, json=body)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertIn("no-store", response.headers["cache-control"])
            self.assertLess(len(response.content), 32768)
            frame = response.json()["learning_loop_result"]
            self.assertEqual(frame["mission"]["status"], "demonstrated_in_task_mode")
            self.assertEqual(frame["mission"]["example"]["zh"], "没关系！")
            self.assertGreater(frame["collection"]["change"]["exposed_words"], 0)
            self.assertIsNone(frame["continue"]["question"])
            retry = await self.client.post(complete, headers=headers, json=body)
            self.assertTrue(retry.json()["duplicate"], retry.text)
            self.assertNotIn("learning_loop_result", retry.json())
            async with self.sessions() as db:
                progress = await db.scalar(select(CourseProgress).where(CourseProgress.user_id == uid))
                self.assertEqual(progress.completed_lessons_count, 2)
                self.assertEqual(await db.scalar(select(func.count()).select_from(CourseXpEvent)
                    .where(CourseXpEvent.user_id == uid)), 1)
                completed = await db.scalar(select(Event.payload_json).where(Event.user_id == uid,
                    Event.event_name == "lesson_completed"))
                self.assertNotIn("learning_loop_result", completed)
        report = await self.admin_read("overall", section="experiments")
        evidence = report["metrics"]["learning_loop"]["result_evidence"]
        self.assertEqual(evidence, dict(demonstration_facts=3, demonstrated_accounts=3, baseline_facts=3))
        self.assertIsNone(report["metrics"]["learning_loop"]["outcomes"]["analysis"])
        for private in ("没关系", "answer_index", "session_id", "material_version"):
            self.assertNotIn(private, json.dumps(report))

    async def test_no_capability_and_skipped_task_preserve_base_and_topic_fallback(self):
        complete, headers, body = await self.prepare(1, practise=False, capability=False)
        response = await self.client.post(complete, headers=headers, json=body)
        self.assertNotIn("learning_loop_result", response.json())
        complete, headers, body = await self.prepare(2, practise=False)
        response = await self.client.post(complete, headers=headers, json=body)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIsNone(response.json()["learning_loop_result"]["mission"])
        self.assertIsNone(response.json()["learning_loop_result"]["collection"]["change"])

    async def test_real_failed_evidence_sql_preserves_the_grade_and_official_completion(self):
        async with self.engine.begin() as conn:
            await conn.execute(text("ALTER TABLE course_miniapp_events ADD CONSTRAINT result_evidence_fault "
                                    "CHECK (event_name <> 'learning_loop_mission_demonstrated')"))
        with patch.object(results, "report_server_failure") as report:
            complete, headers, body = await self.prepare(1)
        report.assert_called_once_with("lessons", "server_exception", "v3_loop_result_evidence")
        response = await self.client.post(complete, headers=headers, json=body)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["learning_loop_result"]["mission"]["status"], "practised")
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(Event)
                .where(Event.event_name == results.DEMONSTRATED_EVENT)), 0)
            self.assertEqual(await db.scalar(select(func.count()).select_from(CourseXpEvent)
                .where(CourseXpEvent.user_id == 2)), 1)

    async def test_projection_failure_and_off_do_not_roll_back_successful_results(self):
        complete, headers, body = await self.prepare(1)
        with patch.object(results.CourseLearningLoopResultService, "project", side_effect=RuntimeError("private answer/token")), \
                patch.object(results, "report_server_failure") as report:
            response = await self.client.post(complete, headers=headers, json=body)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertNotIn("learning_loop_result", response.json())
        self.assertNotIn("private", response.text)
        report.assert_called_once_with("lessons", "server_exception", "v3_loop_result")
        complete, headers, body = await self.prepare(2)
        async with self.sessions() as db:
            await CourseLearningLoopService(db).save_settings(mode="off", veto=False)
            await db.commit()
        response = await self.client.post(complete, headers=headers, json=body)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertNotIn("learning_loop_result", response.json())

    async def test_optional_projection_times_out_on_real_owner_lock_after_official_commit(self):
        complete, headers, body = await self.prepare(1)
        response = await self.client.post(complete, headers=headers, json=body)
        self.assertEqual(response.status_code, 200, response.text)
        base = response.json()
        async with self.sessions() as blocker:
            await blocker.execute(select(User).where(User.id == 2).with_for_update())
            with patch.object(results, "RESULT_PROJECTION_TIMEOUT_SECONDS", .05), \
                    patch.object(results, "report_server_failure") as report:
                async with self.sessions() as db:
                    user = await db.get(User, 2)
                    accepted = await asyncio.wait_for(results.attach_learning_loop_result(db, user, base,
                        level="hsk1", lesson_order=2, session_id=body["session_id"],
                        client="iphone_pwa", capability=EXPERIMENT_ID), timeout=3)
            self.assertIs(accepted, base)
            report.assert_called_once_with("lessons", "server_exception", "v3_loop_result")
            await blocker.rollback()
        async with self.sessions() as db:
            self.assertEqual((await db.scalar(select(CourseProgress).where(CourseProgress.user_id == 2)))
                .completed_lessons_count, 2)
            self.assertEqual(await db.scalar(select(func.count()).select_from(CourseXpEvent)
                .where(CourseXpEvent.user_id == 2)), 1)
