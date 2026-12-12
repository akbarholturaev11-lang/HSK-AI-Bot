"""Receipt evidence -> confirmed result, independent from official rewards."""
import json
import unittest
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import delete, event as sql_event, func, select

from app.db.models.course_exercise_receipt import CourseExerciseReceipt as Receipt
from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.db.models.course_miniapp_profile import CourseMiniAppProfile
from app.db.models.course_progress import CourseProgress
from app.db.models.course_word_mastery import CourseWordMastery
from app.db.models.user import User
from app.services.course_exercise_receipt_service import CourseExerciseReceiptService, load_receipt_snapshot
from app.services.course_learning_loop_content import load_part_content
from app.services.course_learning_loop_result_service import (
    BASELINE_EVENT, DEMONSTRATED_EVENT, CourseLearningLoopResultService,
    attach_learning_loop_result, collection_change,
    demonstration_key,
)
from app.services.course_learning_loop_service import CourseLearningLoopService, EXPERIMENT_ID, RUN_SOURCE, allocation_counts
from tests import test_course_exercise_receipts as fixtures


class LearningLoopResultTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.ReceiptTests.asyncSetUp
    asyncTearDown = fixtures.ReceiptTests.asyncTearDown

    def service(self, db):
        return CourseExerciseReceiptService(db, mode_cache=self.cache, now=lambda: self.stamp)

    async def practise(self, *, language="uz", help_first=False, correct=True, shown=True, order=2):
        sid = str(uuid4())
        content = load_part_content(level="hsk1", lesson_order=order)
        item_id = content.can_do.task_ids[0]
        async with self.sessions() as db:
            user = await db.get(User, 2)
            if not await db.scalar(select(CourseProgress).where(CourseProgress.user_id == 2)):
                db.add(CourseProgress(user_id=2, level="hsk1", completed_lessons_count=order - 1))
                await db.flush()
            service = self.service(db)
            issued = await service.issue(user, request_id=str(uuid4()), level="hsk1", lesson_order=order,
                language=language, item_id=item_id, purpose="mission",
                client="android", capability=EXPERIMENT_ID)
            args = dict(receipt_id=issued["receipt"]["id"], purpose="mission", client="android")
            await service.start(user, **args)
            if shown:
                await service.shown(user, **args, session_id=sid)
            if help_first:
                await service.reveal(user, **args)
            task = load_receipt_snapshot(level="hsk1", lesson_order=order, language=language,
                item_id=item_id, purpose="mission")
            if task.response_mode == "tiles":
                answer = list(task.question.answer_tokens)
                if not correct:
                    answer = list(reversed(answer))
            else:
                answer = task.question.answer_index if correct else (task.question.answer_index + 1) % len(task.question.options)
            verdict = await service.answer(user, **args, answer=answer)
            await db.commit()
        return sid, args, verdict

    async def confirm(self, sid, *, user_id=2, order=2):
        self.stamp += timedelta(seconds=1)
        async with self.sessions() as db:
            db.add(Event(user_id=user_id, event_name="lesson_completed", source="android_course", level="hsk1",
                lesson_order=order, session_id=sid, dedupe_key="test-completion:" + sid, created_at=self.stamp))
            await db.commit()

    async def project(self, sid, *, order=2, **kwargs):
        async with self.sessions() as db:
            return await CourseLearningLoopResultService(db, mode_cache=self.cache, now=lambda: self.stamp).project(
                await db.get(User, 2), level="hsk1", lesson_order=order, session_id=sid,
                client="android", capability=EXPERIMENT_ID, **kwargs)

    async def test_real_mission_needs_confirmation_and_keeps_model_out_of_durable_facts(self):
        sid, _, verdict = await self.practise()
        self.assertTrue(verdict["verified"])
        self.assertIsNone(await self.project(sid))
        await self.confirm(sid)
        result = await self.project(sid)
        self.assertEqual(result["mission"]["status"], "demonstrated_in_task_mode")
        self.assertEqual(result["mission"]["response_mode"], "recognition_choice")
        self.assertEqual(result["mission"]["example"]["zh"], "没关系！")
        self.assertEqual(result["goal"]["demonstrated_by_mode"]["pronunciation"], 0)
        self.assertEqual(result["goal"]["demonstrated_by_mode"]["recognition_choice"], 1)
        self.assertFalse(result["knowledge_outcome"])
        self.assertGreater(result["collection"]["change"]["exposed_words"], 0)
        self.assertEqual(result["collection"]["change_window"], "since_first_shown")
        self.assertIsNone(result["continue"]["question"])
        async with self.sessions() as db:
            rows = list(await db.scalars(select(Event).where(Event.event_name.in_((BASELINE_EVENT, DEMONSTRATED_EVENT)))))
            self.assertEqual(len(rows), 2)
            for text in ("没关系", "Méi", "selected_index", "answer_index", "prompt"):
                self.assertNotIn(text, " ".join(row.payload_json for row in rows))
            self.assertEqual(await db.scalar(select(func.count()).select_from(CourseWordMastery)), 0)

    async def test_assisted_or_wrong_is_practice_and_no_independent_demonstration(self):
        sid, _, _ = await self.practise(help_first=True)
        await self.confirm(sid)
        result = await self.project(sid)
        self.assertEqual(result["mission"]["status"], "practised")
        self.assertIsNone(result["mission"]["earlier_demonstration_at"])
        self.assertEqual(sum(result["goal"]["demonstrated_by_mode"].values()), 0)

    async def test_first_wrong_response_is_practice(self):
        sid, _, _ = await self.practise(correct=False)
        await self.confirm(sid)
        result = await self.project(sid)
        self.assertEqual(result["mission"]["status"], "practised")
        self.assertEqual(sum(result["goal"]["demonstrated_by_mode"].values()), 0)

    async def test_shown_session_is_immutable_and_does_not_create_new_baselines_on_retry(self):
        sid, args, _ = await self.practise()
        changed = str(uuid4())
        async with self.sessions() as db:
            await self.service(db).shown(await db.get(User, 2), **args, session_id=changed)
            await db.commit()
            self.assertEqual(await db.scalar(select(func.count()).select_from(Event).where(Event.event_name == BASELINE_EVENT)), 1)
        await self.confirm(changed)
        result = await self.project(changed)
        self.assertIsNone(result["mission"])
        self.assertIsNone(result["collection"]["change"])
        self.assertEqual(result["mission_fallback"], "topic_only")

    async def test_answer_without_matching_shown_acknowledgement_cannot_claim_current_mission(self):
        sid, _, _ = await self.practise(shown=False)
        await self.confirm(sid)
        result = await self.project(sid)
        self.assertIsNone(result["mission"])
        self.assertEqual(result["collection"]["missing_change_reason"], "no_comparable_snapshot")

    async def test_duplicate_off_wrong_owner_and_source_drift_keep_base_result(self):
        sid, _, _ = await self.practise()
        await self.confirm(sid)
        self.assertIsNone(await self.project(sid, duplicate=True))
        with patch("app.services.course_learning_loop_result_service.load_part_content", return_value=None):
            self.assertIsNone((await self.project(sid))["mission"])
        async with self.sessions() as db:
            row = await db.scalar(select(Event).where(Event.event_name == "lesson_completed"))
            row.user_id = 1
            await db.commit()
        self.assertIsNone(await self.project(sid))
        async with self.sessions() as db:
            await CourseLearningLoopService(db).save_settings(mode="off", veto=False, now=self.stamp)
            await db.commit()
        self.cache.sample = None
        self.assertIsNone(await self.project(sid))

    async def test_expiry_keeps_dated_demonstrations_and_purge_removes_personal_evidence(self):
        sid, _, _ = await self.practise()
        await self.confirm(sid)
        async with self.sessions() as db:
            await db.execute(delete(Receipt).where(Receipt.user_id == 2))
            await db.commit()
        result = await self.project(sid)
        self.assertIsNone(result["mission"])
        self.assertEqual(result["goal"]["demonstrated_by_mode"]["recognition_choice"], 1)
        async with self.sessions() as db:
            report = await allocation_counts(db, since=self.stamp - timedelta(days=1), now=self.stamp)
            self.assertEqual(report["result_evidence"]["demonstration_facts"], 1)
            self.assertIsNone(report["outcomes"])
            from app.repositories.user_repo import UserRepository
            await UserRepository(db).delete_by_user_id(2)
            await db.commit()
            self.assertEqual(await db.scalar(select(func.count()).select_from(Event).where(Event.user_id == 2)), 0)

    async def test_saved_goal_changes_emphasis_with_current_band_coverage(self):
        sid, _, _ = await self.practise()
        await self.confirm(sid)
        async with self.sessions() as db:
            db.add(CourseMiniAppProfile(user_id=2, goal="travel"))
            await db.commit()
        result = await self.project(sid)
        self.assertEqual(result["goal"]["emphasis"], "demonstrated_tasks")
        async with self.sessions() as db:
            (await db.scalar(select(CourseMiniAppProfile).where(CourseMiniAppProfile.user_id == 2))).goal = "hsk_exam"
            await db.commit()
        result = await self.project(sid)
        self.assertEqual(result["goal"]["emphasis"], "recognition_coverage")
        self.assertEqual(result["goal"]["recognition_coverage"]["level"], "hsk1")

    async def test_next_question_requires_real_next_mission_and_teaching_refs(self):
        sid, _, _ = await self.practise()
        await self.confirm(sid)
        content = load_part_content(level="hsk1", lesson_order=3)
        args = dict(next_content=content, next_task_ids=content.can_do.task_ids,
                    next_teaching_refs=content.can_do.required_teaching_refs)
        self.assertIsNotNone((await self.project(sid, **args))["continue"]["question"])
        self.assertIsNone((await self.project(sid, **{**args, "next_task_ids": ()}))["continue"]["question"])
        self.assertIsNone((await self.project(sid, **{**args, "next_teaching_refs": ()}))["continue"]["question"])

    async def test_delta_rejects_scope_changes_and_malformed_baselines(self):
        self.assertIsNone(collection_change({"spoof": True}, {}))
        sid, _, _ = await self.practise()
        await self.confirm(sid)
        current = (await self.project(sid))["collection"]["current"]
        before = json.loads(json.dumps(current))
        before["scope"]["vocabulary_version"] = "changed"
        self.assertIsNone(collection_change(before, current))
        before = json.loads(json.dumps(current))
        before["scope"]["receipt_history"] = "bounded"
        self.assertIsNone(collection_change(before, current))

    async def test_old_capability_and_duplicate_paths_do_not_read_or_write(self):
        # A facade that would fail on any IO proves the legacy fast path.
        class NoIO:
            def __getattr__(self, _):
                raise AssertionError("legacy result must not access the database")
        for capability, duplicate in ((None, False), ("other", False), (EXPERIMENT_ID, True)):
            base = {"ok": True, "duplicate": duplicate}
            result = await attach_learning_loop_result(NoIO(), None, base, level="hsk1", lesson_order=2,
                session_id=str(uuid4()), client="android", capability=capability)
            self.assertIs(result, base)

    async def _localized_case(self, language):
        sid, _, _ = await self.practise(language=language)
        await self.confirm(sid)
        async with self.sessions() as db:
            (await db.get(User, 2)).language = language
            await db.commit()
        result = await self.project(sid)
        material = load_part_content(level="hsk1", lesson_order=2).can_do
        self.assertEqual(result["mission"]["statement"], material.statement.at(language))
        self.assertEqual(result["mission"]["example"]["translation"], material.model[language])

    async def test_russian_uses_the_reviewed_model(self):
        await self._localized_case("ru")

    async def test_tajik_uses_the_reviewed_model(self):
        await self._localized_case("tj")

    async def test_tiles_are_a_dated_task_mode_not_pronunciation(self):
        sid, _, _ = await self.practise(order=33)
        await self.confirm(sid, order=33)
        result = await self.project(sid, order=33)
        self.assertEqual(result["mission"]["response_mode"], "tiles")
        self.assertEqual(result["goal"]["demonstrated_by_mode"]["tiles"], 1)
        self.assertEqual(result["goal"]["demonstrated_by_mode"]["pronunciation"], 0)
        self.assertIsNotNone(result["goal"]["last_demonstrated_at_by_mode"]["tiles"])

    async def test_first_verdict_and_baseline_are_not_rewritten_on_retry(self):
        sid, args, verdict = await self.practise()
        task = load_receipt_snapshot(level="hsk1", lesson_order=2, language="uz",
            item_id="hsk1.respond_apology.v1.mission", purpose="mission")
        self.stamp += timedelta(hours=25)
        async with self.sessions() as db:
            repeat = await self.service(db).answer(await db.get(User, 2), **args, answer=task.question.answer_index)
            self.assertEqual(repeat, verdict)
            await db.commit()
            for name in (DEMONSTRATED_EVENT, BASELINE_EVENT):
                self.assertEqual(await db.scalar(select(func.count()).select_from(Event).where(Event.event_name == name)), 1)

    async def test_bounded_history_is_content_free_and_has_no_query_per_fact_or_raw_response_read(self):
        sid, _, _ = await self.practise()
        await self.confirm(sid)
        async with self.sessions() as db:
            raw = await db.scalar(select(Event.payload_json).where(Event.event_name == DEMONSTRATED_EVENT))
            original = json.loads(raw)
            for index in range(2005):
                fact = {**original, "can_do": f"synthetic.task.{index}.v1"}
                db.add(Event(user_id=2, source=RUN_SOURCE, event_name=DEMONSTRATED_EVENT,
                    dedupe_key=demonstration_key(fact), payload_json=json.dumps(fact), created_at=self.stamp))
            await db.commit()
        statements = []
        def capture(_conn, _cursor, statement, _params, _context, _many):
            if statement.lstrip().upper().startswith("SELECT"):
                statements.append(statement)
        sql_event.listen(self.engine.sync_engine, "before_cursor_execute", capture)
        try:
            result = await self.project(sid)
        finally:
            sql_event.remove(self.engine.sync_engine, "before_cursor_execute", capture)
        self.assertEqual(result["goal"]["history"], "bounded")
        self.assertEqual(result["goal"]["demonstrated_by_mode"]["recognition_choice"], 2000)
        self.assertLessEqual(len(statements), 15)
        self.assertFalse(any(".response_json" in statement for statement in statements))
        self.assertLess(len(json.dumps(result, ensure_ascii=False).encode()), 16384)

    async def test_result_events_cannot_be_forged_through_client_analytics(self):
        from app.services.course_miniapp_analytics_service import CourseMiniAppAnalyticsService
        async with self.sessions() as db:
            service = CourseMiniAppAnalyticsService(db)
            for name in (DEMONSTRATED_EVENT, BASELINE_EVENT):
                result = await service.record_client_event(event_name=name, user_id=2,
                    source="client", payload={"verified": True})
                self.assertFalse(result["ok"])
            self.assertEqual(await db.scalar(select(func.count()).select_from(Event)
                .where(Event.event_name.in_((DEMONSTRATED_EVENT, BASELINE_EVENT)))), 0)

    async def test_band_transition_keeps_the_confirmed_parts_scope(self):
        sid, _, _ = await self.practise()
        await self.confirm(sid)
        async with self.sessions() as db:
            (await db.get(User, 2)).level = "hsk2"
            await db.commit()
        result = await self.project(sid)
        self.assertEqual(result["collection"]["current"]["scope"]["level"], "hsk1")
        self.assertEqual(result["goal"]["recognition_coverage"]["level"], "hsk1")
        self.assertEqual(result["mission"]["status"], "demonstrated_in_task_mode")
