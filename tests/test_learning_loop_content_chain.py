"""Real compiled packs -> authenticated receipt -> frozen verdict -> Admin."""
import json
import os
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch

from sqlalchemy import delete, event as sql_event, func, select

from app.api.course_exercise_receipts import create_course_exercise_receipts_router
from app.db.models.course_exercise_receipt import CourseExerciseReceipt as Receipt
from app.db.models.course_progress import CourseProgress
from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.db.models.user import User
from app.services.course_exercise_receipt_service import load_receipt_snapshot
from app.services.course_learning_loop_content import load_part_content
from app.services.course_lesson_plan_service import learning_loop_plan_context
from app.services.course_learning_loop_service import CAPABILITY_HEADER, EXPERIMENT_ID, RUN_SOURCE, CourseLearningLoopService, assignment_bucket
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

    async def test_paced_word_mission_is_private_treatment_only_and_never_awards_a_part(self):
        auth = [self.telegram_headers(), await self.pwa_headers(), await self.android_headers()]
        accepted = 0
        for uid, prefix, headers in zip((1, 2, 3), ("/api/v3", "/api/v3/pwa", "/api/v3/android"), auth):
            headers = {**headers, CAPABILITY_HEADER: EXPERIMENT_ID}
            base = prefix + "/learning-loop/receipts/"
            body = dict(request_id=str(uuid4()), level="hsk1", lesson_order=1, language="uz",
                        purpose="mission", item_id="hsk1.word_1.v1.mission")
            response = await self.client.post(base + "issue", headers=headers, json=body)
            self.assertEqual(response.status_code, 200)
            if assignment_bucket(uid) >= 50:
                self.assertFalse(response.json()["enabled"])
                continue
            receipt = response.json()["receipt"]
            self.assertNotIn("answer_index", receipt["question"])
            self.assertNotIn("model", receipt["presentation"])
            self.assertFalse(receipt["presentation"]["turns"])
            owned = dict(receipt_id=receipt["id"], purpose="mission")
            self.assertEqual((await self.client.post(base+"start", headers=headers, json=owned)).status_code, 200)
            snapshot = load_receipt_snapshot(level="hsk1", lesson_order=1, language="uz",
                item_id=body["item_id"], purpose="mission")
            result = await self.client.post(base+"answer", headers=headers,
                json={**owned, "selected_index": snapshot.question.answer_index})
            self.assertTrue(result.json()["verified"])
            self.assertEqual(result.json()["presentation"]["model"]["zh"],
                             snapshot.question.options[snapshot.question.answer_index])
            async with self.sessions() as db:
                progress = await db.scalar(select(CourseProgress).where(CourseProgress.user_id == uid))
                self.assertEqual(progress.completed_lessons_count, 1)
                issued = await db.scalar(select(Event.payload_json).where(Event.user_id == uid,
                    Event.source == RUN_SOURCE, Event.event_name == "learning_loop_receipt_issued"))
                self.assertEqual(json.loads(issued)["delivery_version"], "paced_words_v1")
            accepted += 1
        self.assertGreater(accepted, 0)
        report = await self.admin_read("overall", section="experiments")
        loop = report["metrics"]["learning_loop"]
        self.assertEqual(loop["receipts"]["issued"], accepted)
        self.assertIsNotNone(loop["outcomes"]["evaluation_window"]["activated_at"])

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
        self.assertIsNone(report["metrics"]["learning_loop"]["outcomes"]["analysis"])
        for private in ("没关系", "Méi guānxi", "answer_index", "selected_index", "payload_json"):
            self.assertNotIn(private, json.dumps(report))

    async def test_reviewed_display_reaches_all_locales_without_renewing_cross_locale_evidence(self):
        source = Path(__file__).resolve().parents[1] / "app/static/course_v3_data/hsk1/lesson_33.json"
        frozen = source.read_bytes()
        self.assertNotIn("ishlaymen", frozen.decode())  # corrected in the lesson itself, 2026-12-25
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
                if lang == "uz":
                    premature = await self.client.post(base + "shown", headers=headers,
                        json={**owned, "session_id": str(uuid4())})
                    self.assertEqual(premature.status_code, 409)
                self.assertEqual((await self.client.post(base + "start", headers=headers, json=owned)).status_code, 200)
                snapshot = load_receipt_snapshot(level="hsk1", lesson_order=33, language=lang,
                    item_id="hsk1.state_workplace.v1.mission", purpose="mission")
                started.append((lang, owned, snapshot))
            material = load_part_content(level="hsk1", lesson_order=33)
            context_args = dict(user_id=uid, receipt_id=started[0][1]["receipt_id"], content=material,
                source_sha=material.source_sha, admissible_task_ids=material.available_task_ids, authorized=True)
            async with self.sessions() as db:
                context = await learning_loop_plan_context(db, **context_args)
                self.assertEqual(context.shown_families, ())  # Issued/started is not shown.
            sid = str(uuid4())
            shown_body = {**started[0][1], "session_id": sid}
            forged = await self.client.post(base + "shown", headers=headers,
                json={**shown_body, "family": "scene"})
            self.assertEqual(forged.status_code, 422)
            wrong_owner = await self.client.post("/api/v3/learning-loop/receipts/shown",
                headers=self.telegram_headers(), json=shown_body)
            self.assertNotEqual(wrong_owner.status_code, 200)
            shown = await self.client.post(base + "shown", headers=headers, json=shown_body)
            self.assertEqual(shown.json(), {"ok": True, "shown": True})
            retry = await self.client.post(base + "shown", headers=headers,
                json={**shown_body, "session_id": str(uuid4())})
            self.assertEqual(retry.json(), shown.json())
            async with self.sessions() as db:
                event = await db.scalar(select(Event).where(Event.user_id == uid,
                    Event.event_name == "learning_loop_receipt_shown"))
                self.assertEqual(event.session_id, sid)
                self.assertNotIn("answer", event.payload_json)
                context = await learning_loop_plan_context(db, **context_args)
                self.assertEqual(context.shown_families, ("mission",))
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
        self.assertEqual(report["metrics"]["learning_loop"]["receipts"]["shown"], answered // 3)
        self.assertIsNone(report["metrics"]["learning_loop"]["outcomes"]["analysis"])
        for private in ("ishlayman", "answer_tokens", "display_overrides", "original_digest", "qa_note"):
            self.assertNotIn(private, json.dumps(report))
        self.assertEqual(source.read_bytes(), frozen)

    async def test_history_is_owned_bounded_recent_and_weakness_needs_current_unaided_server_verdict(self):
        material = load_part_content(level="hsk1", lesson_order=33)
        objective = material.can_do
        now = datetime.now(timezone.utc)
        base = dict(version=1, family="scene", purpose="mission", objective_id=objective.id,
            source_sha=material.source_sha, rubric_version=objective.rubric_version,
            response_mode=objective.response_mode, correct=False, unaided=True, key_exposed=False)
        async with self.sessions() as db:
            for index in range(7):
                db.add(Event(user_id=2, event_name="learning_loop_receipt_shown", source=RUN_SOURCE,
                    session_id=str(uuid4()), dedupe_key="history:"+str(index),
                    created_at=now-timedelta(seconds=index), payload_json=json.dumps(base)))
            for index, (uid, delta) in enumerate(((1, 0), (2, -31), (2, 1))):
                db.add(Event(user_id=uid, event_name="learning_loop_receipt_shown", source=RUN_SOURCE,
                    session_id=str(uuid4()), dedupe_key="excluded:"+str(index),
                    created_at=now+timedelta(days=delta), payload_json=json.dumps({**base,"family":"mission"})))
            for index, change in enumerate(({}, {"unaided":False}, {"source_sha":"b"*64},
                    {"response_mode":"listening_choice"}, {"rubric_version":"old"}, {"correct":True},
                    {"key_exposed":True}, {"objective_id":"other"}, {"version":2})):
                db.add(Event(user_id=2, event_name="learning_loop_receipt_answered", source=RUN_SOURCE,
                    dedupe_key="weak:"+str(index), created_at=now-timedelta(seconds=index),
                    payload_json=json.dumps({**base, **change})))
            await db.commit()
            args = dict(user_id=2, receipt_id=str(uuid4()), content=material, source_sha=material.source_sha,
                admissible_task_ids=material.available_task_ids, authorized=True, now=now)
            reads = []
            def counted_read(*_args):
                reads.append(1)
            sql_event.listen(self.engine.sync_engine, "before_cursor_execute", counted_read)
            try:
                context = await learning_loop_plan_context(db, **args)
            finally:
                sql_event.remove(self.engine.sync_engine, "before_cursor_execute", counted_read)
            self.assertEqual(len(reads), 1)
            self.assertEqual(context.shown_families, ("scene",)*6)
            self.assertEqual(context.weak_modes, frozenset({objective.response_mode}))
            await db.execute(delete(Event).where(Event.user_id == 2, Event.dedupe_key == "weak:0"))
            await db.commit()
            invalid_only = await learning_loop_plan_context(db, **args)
            self.assertEqual(invalid_only.weak_modes, frozenset())
            newest_session = str(uuid4())
            for index in range(30):
                db.add(Event(user_id=2, event_name="learning_loop_receipt_shown", source=RUN_SOURCE,
                    session_id=newest_session, dedupe_key="limit:"+str(index),
                    created_at=now+timedelta(microseconds=index+1), payload_json=json.dumps(base)))
            await db.commit()
            args["now"] = now + timedelta(seconds=1)
            context = await learning_loop_plan_context(db, **args)
            self.assertEqual(len(context.shown_families), 24)
            # A large newer probe diagnostic stream must not displace any of
            # the 24 relevant treatment history facts at the SQL boundary.
            for index in range(40):
                db.add(Event(user_id=2,event_name="learning_loop_receipt_shown",source=RUN_SOURCE,
                    session_id=newest_session,dedupe_key="probe-history:"+str(index),
                    created_at=now+timedelta(microseconds=100+index),
                    payload_json=json.dumps({**base,"purpose":"probe_immediate","family":"probe"},separators=(",",":"))))
            await db.commit()
            context=await learning_loop_plan_context(db,**args)
            self.assertEqual(len(context.shown_families),24)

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
