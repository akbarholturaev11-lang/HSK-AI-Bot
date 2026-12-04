"""Real compiled packs -> authenticated receipt -> frozen verdict -> Admin."""
import json
import os
import unittest
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch

from sqlalchemy import func, select

from app.api.course_exercise_receipts import create_course_exercise_receipts_router
from app.db.models.course_exercise_receipt import CourseExerciseReceipt as Receipt
from app.db.models.course_progress import CourseProgress
from app.db.models.user import User
from app.services.course_exercise_receipt_service import load_receipt_snapshot
from app.services.course_learning_loop_service import CAPABILITY_HEADER, EXPERIMENT_ID, CourseLearningLoopService, assignment_bucket
from tests import test_analytics_platform_chain as fixture


@unittest.skipUnless(os.environ.get("ANALYTICS_TEST_DATABASE_URL"), "requires isolated local analytics PostgreSQL")
class CompiledLearningLoopChainTests(unittest.IsolatedAsyncioTestCase):
    asyncTearDown = fixture.CoursePlatformChainTests.asyncTearDown
    telegram_headers = fixture.CoursePlatformChainTests.telegram_headers
    pwa_headers = fixture.CoursePlatformChainTests.pwa_headers
    android_headers = fixture.CoursePlatformChainTests.android_headers
    admin_read = fixture.CoursePlatformChainTests.admin_read

    async def asyncSetUp(self):
        await fixture.CoursePlatformChainTests.asyncSetUp(self)
        self.learner.include_router(create_course_exercise_receipts_router(
            session_factory=self.sessions, settings_obj=self.settings))
        async with self.sessions() as db:
            await CourseLearningLoopService(db).save_settings(mode="ab", veto=False, now=datetime.now(timezone.utc))
            await db.commit()
        for uid, client in ((1, "telegram"), (2, "iphone_pwa"), (3, "android")):
            async with self.sessions() as db:
                user = await db.get(User, uid)
                await CourseLearningLoopService(db).resolve_map(user, client=client, capability=EXPERIMENT_ID)
                progress = await db.scalar(select(CourseProgress).where(CourseProgress.user_id == uid))
                if progress:
                    progress.level, progress.completed_lessons_count = "hsk1", 1
                else:
                    db.add(CourseProgress(user_id=uid, level="hsk1", completed_lessons_count=1))
                await db.commit()

    async def test_real_private_content_preserves_arm_owner_key_embargo_and_admin_diagnostics(self):
        auth = [self.telegram_headers(), await self.pwa_headers(), await self.android_headers()]
        accepted = 0
        for uid, prefix, headers in zip((1, 2, 3), ("/api/v3", "/api/v3/pwa", "/api/v3/android"), auth):
            headers = {**headers, CAPABILITY_HEADER: EXPERIMENT_ID}
            base = prefix + "/learning-loop/receipts/"
            body = dict(request_id=str(uuid4()), level="hsk1", lesson_order=2,
                language="uz", item_id="hsk1.respond_apology.v1.mission", purpose="mission")
            response = await self.client.post(base + "issue", headers=headers, json=body)
            self.assertEqual(response.status_code, 200, response.text)
            if assignment_bucket(uid) >= 50:
                self.assertFalse(response.json()["enabled"])
                continue
            accepted += 1
            item = response.json()["receipt"]
            self.assertFalse(item["key_exposed"])
            self.assertEqual(item["presentation"]["turns"], [])
            for private in ("answer_index", "answer_tokens", "correct_answer", "Méi guānxi", "model", "continuation"):
                self.assertNotIn(private, response.text)
            owned = dict(receipt_id=item["id"], purpose="mission")
            self.assertEqual((await self.client.post(base + "start", headers=headers, json=owned)).status_code, 200)
            snapshot = load_receipt_snapshot(level="hsk1", lesson_order=2, language="uz",
                item_id=body["item_id"], purpose="mission")
            result = await self.client.post(base + "answer", headers=headers,
                json={**owned, "selected_index": snapshot.question.answer_index})
            self.assertTrue(result.json()["verified"], result.text)
            self.assertEqual(result.json()["presentation"]["model"]["zh"], "没关系！")
            self.assertEqual(result.json()["presentation"]["model"]["pinyin"], "Méi guānxi!")
            async with self.sessions() as db:
                row = await db.get(Receipt, item["id"])
                self.assertIsNotNone(row.first_response_at)
                self.assertTrue(json.loads(row.verdict_json)["verified"])
            # A later scene is formative practice. Its local key cannot become
            # an unaided mission or positive proficiency claim.
            scene = await self.client.post(base + "issue", headers=headers, json={**body,
                "request_id": str(uuid4()), "purpose": "formative", "item_id": "hsk1.respond_apology.v1.scene"})
            self.assertTrue(scene.json()["receipt"]["key_exposed"])
            self.assertEqual(len(scene.json()["receipt"]["presentation"]["turns"]), 1)
        self.assertGreater(accepted, 0)
        report = await self.admin_read("overall", section="experiments")
        self.assertEqual(report["metrics"]["learning_loop"]["receipts"]["answered"], accepted)
        self.assertIsNone(report["metrics"]["learning_loop"]["outcomes"])
        for private in ("没关系", "Méi guānxi", "answer_index", "selected_index", "payload_json"):
            self.assertNotIn(private, json.dumps(report))

    async def test_reviewed_display_reaches_all_locales_without_renewing_cross_locale_evidence(self):
        source = Path(__file__).resolve().parents[1] / "app/static/course_v3_data/hsk1/lesson_33.json"
        frozen = source.read_bytes()
        self.assertIn("ishlaymen", frozen.decode())
        async with self.sessions() as db:
            for uid in (1, 2, 3):
                progress = await db.scalar(select(CourseProgress).where(CourseProgress.user_id == uid))
                progress.completed_lessons_count = 32
            await db.commit()
        auth = [self.telegram_headers(), await self.pwa_headers(), await self.android_headers()]
        answered = 0
        for uid, prefix, headers in zip((1, 2, 3), ("/api/v3", "/api/v3/pwa", "/api/v3/android"), auth):
            if assignment_bucket(uid) >= 50:
                continue
            headers = {**headers, CAPABILITY_HEADER: EXPERIMENT_ID}
            base = prefix + "/learning-loop/receipts/"
            started = []
            for lang in ("uz", "ru", "tj"):
                response = await self.client.post(base + "issue", headers=headers, json=dict(
                    request_id=str(uuid4()), level="hsk1", lesson_order=33, language=lang,
                    item_id="hsk1.state_workplace.v1.mission", purpose="mission"))
                self.assertEqual(response.status_code, 200, response.text)
                self.assertTrue(response.json()["enabled"], response.text)
                item = response.json()["receipt"]
                self.assertEqual(item["presentation"]["turns"], [])
                for private in ("answer_tokens", "display_overrides", "original_digest", "qa_note", "model"):
                    self.assertNotIn(private, response.text)
                owned = dict(receipt_id=item["id"], purpose="mission")
                self.assertEqual((await self.client.post(base + "start", headers=headers, json=owned)).status_code, 200)
                snapshot = load_receipt_snapshot(level="hsk1", lesson_order=33, language=lang,
                    item_id="hsk1.state_workplace.v1.mission", purpose="mission")
                started.append((lang, owned, snapshot))
            # All three were issued while unseen. A committed first answer
            # makes the already-started other locale variants aided too.
            for index, (lang, owned, snapshot) in enumerate(started):
                body = {**owned, "selected_tokens": snapshot.question.answer_tokens}
                response = await self.client.post(base + "answer", headers=headers, json=body)
                self.assertEqual(response.status_code, 200, response.text)
                result = response.json()
                self.assertTrue(result["correct"])
                self.assertEqual(result["verified"], index == 0)
                model = result["presentation"]["model"]
                self.assertEqual(model["translation"], snapshot.presentation.turns[1].translation)
                self.assertEqual(model["zh"], "我在学校工作。")
                self.assertEqual(model["pinyin"], "Wǒ zài xuéxiào gōngzuò.")
                if lang == "uz":
                    self.assertEqual(model["translation"], "Men maktabda ishlayman.")
                async with self.sessions() as db:
                    row = await db.get(Receipt, owned["receipt_id"])
                    self.assertEqual(json.loads(row.verdict_json), result)
                retry = await self.client.post(base + "answer", headers=headers, json=body)
                self.assertEqual(retry.json(), result)
                answered += 1
        self.assertGreater(answered, 0)
        report = await self.admin_read("overall", section="experiments")
        self.assertEqual(report["metrics"]["learning_loop"]["receipts"]["answered"], answered)
        self.assertIsNone(report["metrics"]["learning_loop"]["outcomes"])
        for private in ("ishlayman", "answer_tokens", "display_overrides", "original_digest", "qa_note"):
            self.assertNotIn(private, json.dumps(report))
        self.assertEqual(source.read_bytes(), frozen)

    async def test_invalid_compiled_model_uses_existing_sanitized_failure_and_base_fallback(self):
        auth = [self.telegram_headers(), await self.pwa_headers(), await self.android_headers()]
        index = next(i for i, uid in enumerate((1, 2, 3)) if assignment_bucket(uid) < 50)
        prefix = ("/api/v3", "/api/v3/pwa", "/api/v3/android")[index]
        with patch("app.services.course_exercise_receipt_service.ReceiptSnapshot.model_validate",
                   side_effect=ValueError("private model/key")), \
             patch("app.api.course_exercise_receipts.report_server_failure") as report:
            response = await self.client.post(prefix + "/learning-loop/receipts/issue",
                headers={**auth[index], CAPABILITY_HEADER: EXPERIMENT_ID}, json={
                    "request_id": str(uuid4()), "level": "hsk1", "lesson_order": 2,
                    "language": "uz", "item_id": "hsk1.respond_apology.v1.mission", "purpose": "mission"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["enabled"])
        self.assertNotIn("private", response.text)
        report.assert_called_once_with("lessons", "server_exception", "v3_loop_issue")
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(Receipt)), 0)
