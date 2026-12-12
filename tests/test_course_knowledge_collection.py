"""Real receipt -> durable word evidence -> bounded read-only projection."""
import hashlib
import json
from datetime import timedelta
import unittest
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import event, func, select

from app.db.models.course_exercise_receipt import CourseExerciseReceipt as Receipt
from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.db.models.course_miniapp_profile import CourseMiniAppProfile
from app.db.models.course_mistake import CourseMistake
from app.db.models.course_word_mastery import CourseWordMastery
from app.db.models.user import User
from app.repositories.user_repo import UserRepository
from app.services import course_knowledge_collection_service as collection
from app.services.course_exercise_receipt_service import CourseExerciseReceiptService, ReceiptError, purge_expired_receipts
from app.services.course_learning_loop_service import EXPERIMENT_ID, RUN_SOURCE, CourseLearningLoopService
from app.services.course_v3_parts import total_parts
from tests import test_course_exercise_receipts as fixtures
from tests.test_course_learning_loop_service import STAMP


def word_snapshot(*, item_id="word.1", reverse=False, mode="recognition_choice", purpose="formative",
                  level="hsk1", language="uz", index=0, **changes):
    raw = (collection.SOURCE_ROOT / level / "lesson_01.json").read_bytes()
    word = json.loads(raw)["active_words"][index]
    zh, meaning = word["zh"], word["meaning"][language]
    question = (dict(prompt=meaning, tokens=list(zh), answer_tokens=list(zh)) if mode == "tiles" else
        dict(prompt=meaning if reverse else zh, options=[zh if reverse else meaning, "unrelated"], answer_index=0))
    values = dict(item_id=item_id, purpose=purpose, objective_id="word.0", response_mode=mode,
        source_sha=hashlib.sha256(raw).hexdigest(), source_refs=[f"active_words.{index}"],
        language=language, question=question)
    values.update(changes)
    return fixtures.snapshot(**values)


class CollectionTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.ReceiptTests.asyncSetUp
    asyncTearDown = fixtures.ReceiptTests.asyncTearDown

    def service(self, db, loader=None):
        return CourseExerciseReceiptService(db, mode_cache=self.cache,
            snapshot_loader=loader or (lambda **_: self.task), now=lambda: self.stamp)

    async def answer_word(self, *, task=None, selected=0, help_first=False, user_id=2):
        self.task = task or word_snapshot()
        async with self.sessions() as db:
            user = await db.get(User, user_id)
            values = dict(request_id=str(uuid4()), level=user.level, lesson_order=1, language=self.task.language,
                item_id=self.task.item_id, purpose=self.task.purpose, client="android", capability=EXPERIMENT_ID)
            service = self.service(db)
            issued = await service.issue(user, **values)
            if not issued["enabled"]:
                await db.commit()
                return issued, None
            args = dict(receipt_id=issued["receipt"]["id"], purpose=self.task.purpose, client="android")
            await service.start(user, **args)
            if help_first:
                await service.reveal(user, **args)
            result = await service.answer(user, **args,
                answer=list(self.task.question.answer_tokens) if self.task.response_mode == "tiles" else selected)
            await db.commit()
        return issued, result

    async def project(self, user_id=2, **kwargs):
        async with self.sessions() as db:
            return await collection.CourseKnowledgeCollectionService(db, mode_cache=self.cache,
                now=lambda: self.stamp).project(await db.get(User, user_id), capability=EXPERIMENT_ID, **kwargs)

    async def mastery(self, user_id=2):
        async with self.sessions() as db:
            return list((await db.scalars(select(CourseWordMastery).where(CourseWordMastery.user_id == user_id))).all())

    async def add(self, *rows):
        async with self.sessions() as db:
            db.add_all(rows)
            await db.commit()

    async def test_server_word_verdict_updates_only_recognition_once_and_is_passive(self):
        issued, result = await self.answer_word()
        self.assertTrue(result["verified"])
        rows = await self.mastery()
        self.assertEqual([(r.zh, r.skill, r.correct_count, r.box) for r in rows], [("你", "recognition", 1, 1)])
        async with self.sessions() as db:
            user = await db.get(User, 2)
            retry = await self.service(db).answer(user, receipt_id=issued["receipt"]["id"],
                purpose="formative", client="android", answer=0)
            self.assertEqual(retry, result)
            await db.commit()
            self.assertEqual(await db.scalar(select(func.count()).select_from(Event).where(
                Event.event_name == "learning_loop_receipt_answered")), 1)
            self.assertEqual(user.daily_practice_streak, 0)
        self.assertEqual((await self.mastery())[0].correct_count, 1)
        item = (await self.project())["collection"]["items"][0]
        self.assertEqual(item["modes"]["recognition_choice"]["status"], "task_success")
        self.assertEqual(item["modes"]["pronunciation"]["status"], "unassessed")
        self.assertFalse((await self.project())["collection"]["scope"]["knowledge_outcome"])

    async def test_delayed_recall_requires_twenty_four_elapsed_hours_and_unseen_form(self):
        for seconds, expected in ((86399, False), (86400, True), (7 * 86400, True)):
            with self.subTest(seconds=seconds):
                # Independent words isolate the three elapsed-time examples.
                index = (86399, 86400, 7 * 86400).index(seconds)
                start = self.stamp
                await self.answer_word(task=word_snapshot(item_id=f"w{index}.a", index=index))
                self.stamp = start + timedelta(seconds=seconds)
                await self.answer_word(task=word_snapshot(item_id=f"w{index}.b", index=index, reverse=True))
                result = await self.project()
                word = json.loads((collection.SOURCE_ROOT / "hsk1/lesson_01.json").read_bytes())["active_words"][index]["zh"]
                item = next(i for i in result["collection"]["items"] if i["zh"] == word)
                recalled = item["modes"]["recognition_choice"]["delayed_recall"]
                self.assertEqual(recalled is not None, expected)
                if expected:
                    self.assertEqual(recalled["interval_seconds"], seconds)

    async def test_renamed_item_locale_and_option_order_cannot_make_a_known_form_unseen(self):
        await self.answer_word()
        self.stamp += timedelta(days=2)
        for task in (word_snapshot(item_id="renamed"), word_snapshot(item_id="ru.word", language="ru"),
                     word_snapshot(item_id="new.rubric", rubric_version="choice.2"),
                     word_snapshot(item_id="shuffled", question=dict(prompt="你", options=["unrelated",
                         word_snapshot().question.options[0]], answer_index=1))):
            with self.subTest(item=task.item_id):
                issued, result = await self.answer_word(task=task)
                self.assertFalse(issued["enabled"])
                self.assertIsNone(result)
        self.assertIsNone((await self.project())["collection"]["items"][0]["modes"]["recognition_choice"]["delayed_recall"])

    async def test_equivalent_used_before_twenty_four_hours_cannot_be_renamed_after_the_boundary(self):
        await self.answer_word()
        self.stamp += timedelta(hours=23, minutes=59)
        await self.answer_word(task=word_snapshot(item_id="early.reverse", reverse=True))
        self.stamp += timedelta(minutes=2)
        issued, _ = await self.answer_word(task=word_snapshot(item_id="late.rename", reverse=True))
        self.assertFalse(issued["enabled"])
        self.assertIsNone((await self.project())["collection"]["items"][0]["modes"]["recognition_choice"]["delayed_recall"])

    async def test_a_common_probe_model_fences_later_word_claims_without_creating_collection_or_srs(self):
        await self.answer_word(task=word_snapshot(purpose="probe_immediate"))
        self.stamp += timedelta(days=1)
        issued, _ = await self.answer_word(task=word_snapshot(item_id="renamed.formative"))
        self.assertFalse(issued["enabled"])
        self.assertEqual(await self.mastery(), [])
        self.assertEqual((await self.project())["collection"]["exposed_words"], 0)

    async def test_help_and_key_exposure_are_practice_not_verified_or_srs_success(self):
        for index, key_exposed in ((0, False), (1, True)):
            _, verdict = await self.answer_word(task=word_snapshot(item_id=f"help.{index}", index=index,
                key_exposed=key_exposed), help_first=not key_exposed)
            self.assertFalse(verdict["verified"])
        self.assertEqual(await self.mastery(), [])
        for item in (await self.project())["collection"]["items"]:
            mode = item["modes"]["recognition_choice"]
            self.assertEqual(mode["status"], "unassessed")
            self.assertIsNotNone(mode["last_practice_at"])

    async def test_modes_never_prove_or_schedule_one_another_and_pronunciation_stays_unknown(self):
        await self.answer_word()
        self.stamp += timedelta(days=1)
        await self.answer_word(task=word_snapshot(item_id="listen", reverse=True, mode="listening_choice"))
        await self.answer_word(task=word_snapshot(item_id="tiles", reverse=True, mode="tiles"))
        self.assertEqual([(row.skill, row.correct_count) for row in await self.mastery()], [("recognition", 1)])
        modes = (await self.project())["collection"]["items"][0]["modes"]
        for mode in ("recognition_choice", "tiles"):
            self.assertEqual(modes[mode]["status"], "task_success")
            self.assertIsNone(modes[mode]["delayed_recall"])
        self.assertEqual(modes["pronunciation"]["status"], "unassessed")
        self.assertEqual(modes["listening_choice"]["status"], "unassessed")
        self.assertIsNone(modes["listening_choice"]["last_assessment"])

    async def test_due_date_is_orthogonal_and_legacy_boxes_or_repaired_mistakes_never_verify(self):
        today = (self.stamp + timedelta(hours=14)).date()
        await self.add(CourseMiniAppProfile(user_id=2, timezone_offset_minutes=840),
            CourseWordMastery(user_id=2, skill="pronunciation", zh="你", box=4, due_on=today,
                correct_count=99, wrong_count=0, last_result_at=self.stamp),
            CourseMistake(user_id=2, mistake_key="repair", category="character", source="recognition",
                level="hsk1", correct_answer="好", prompt="private prompt", wrong_count=3,
                resolved_count=3, last_seen_at=self.stamp, first_seen_at=self.stamp))
        result = await self.project()
        items = {i["zh"]: i for i in result["collection"]["items"]}
        mode = items["你"]["modes"]["pronunciation"]
        self.assertTrue(mode["due_for_review"])
        self.assertEqual(mode["status"], "unassessed")
        self.assertEqual(items["好"]["modes"]["recognition_choice"]["status"], "unassessed")
        self.assertIn("recognition", items["好"]["mistake_history"])
        self.assertNotIn("private prompt", json.dumps(result))
        self.stamp += timedelta(days=1)
        self.assertEqual((await self.project())["collection"]["skill_counts"]["pronunciation"]["assessed_words"], 0)

    async def test_later_assessed_failure_is_dated_and_cannot_hide_behind_an_old_success(self):
        await self.answer_word()
        self.stamp += timedelta(days=2)
        _, verdict = await self.answer_word(task=word_snapshot(item_id="failed.equivalent", reverse=True), selected=1)
        self.assertFalse(verdict["correct"])
        mode = (await self.project())["collection"]["items"][0]["modes"]["recognition_choice"]
        self.assertEqual(mode["status"], "task_difficulty")
        self.assertEqual(mode["last_assessment"], {"at": self.stamp.isoformat(), "correct": False})
        self.assertIsNotNone(mode["last_success_at"])
        self.assertIsNone(mode["delayed_recall"])
        self.assertEqual((await self.mastery())[0].box, 0)

    async def test_probes_control_sentence_tasks_and_source_drift_do_not_write_word_mastery(self):
        for uid in (1, 2):
            _, result = await self.answer_word(user_id=uid, task=word_snapshot(purpose="probe_immediate"))
            self.assertTrue(result["verified"])
            self.assertEqual(await self.mastery(uid), [])
        # A sentence may reference a word, but the canonical word rubric must match.
        for changes in (dict(source_refs=["dialogues.0.dialogue.0"]), dict(source_sha="f" * 64),
                        dict(question=dict(prompt="你去哪里？", options=["school", "home"], answer_index=0))):
            self.task = word_snapshot(item_id=str(uuid4()), **changes)
            _, result = await self.answer_word(task=self.task)
            self.assertTrue(result["verified"])
        self.assertEqual(await self.mastery(), [])
        self.assertFalse((await self.project(1))["enabled"])
        self.assertEqual((await self.project())["collection"]["exposed_words"], 0)

    async def test_receipt_expiry_keeps_durable_evidence_account_purge_removes_it(self):
        issued, _ = await self.answer_word()
        self.stamp += timedelta(days=91)
        async with self.sessions() as db:
            self.assertEqual(await purge_expired_receipts(db, now=self.stamp), 1)
            await db.commit()
            self.assertIsNone(await db.get(Receipt, issued["receipt"]["id"]))
        # The global experiment is already OFF, so retained evidence must not
        # re-enable its optional Profile UI after receipt retention expires.
        self.assertEqual(await self.project(),collection.BASE)
        self.assertEqual([(r.zh,r.skill,r.correct_count) for r in await self.mastery()],[("你","recognition",1)])
        async with self.sessions() as db:
            fact=await db.scalar(select(Event).where(Event.user_id==2,
                Event.event_name=='learning_loop_receipt_answered'))
            payload=json.loads(fact.payload_json)
            self.assertTrue(payload['verified'])
            self.assertEqual(payload['collection']['word'],'你')
        async with self.sessions() as db:
            await UserRepository(db).delete_by_user_id(2)
            await db.commit()
            self.assertEqual(await db.scalar(select(func.count()).select_from(Event).where(Event.user_id == 2)), 0)
            self.assertEqual(await db.scalar(select(func.count()).select_from(CourseWordMastery)), 0)

    async def test_optional_schedule_failure_keeps_first_verdict_and_durable_fact(self):
        with patch.object(collection.CourseWordMasteryService, "apply_results", side_effect=RuntimeError("private answer")), \
                patch.object(collection, "report_server_failure") as report:
            issued, verdict = await self.answer_word()
        self.assertTrue(verdict["verified"])
        report.assert_called_once_with("lessons", "server_exception", "v3_loop_mastery")
        self.assertEqual(await self.mastery(), [])
        self.assertEqual((await self.project())["collection"]["items"][0]["modes"]["recognition_choice"]["status"], "task_success")
        async with self.sessions() as db:
            self.assertIsNotNone((await db.get(Receipt, issued["receipt"]["id"])).first_response_at)

    async def test_exact_completed_parts_not_progress_prefix_and_earlier_band_scope_requires_complete_history(self):
        await self.add(Event(user_id=2, event_name="lesson_completed", source="android_course", level="hsk1",
            lesson_order=1, created_at=self.stamp, dedupe_key="actual.1"),
            Event(user_id=2, event_name="lesson_completed", source="client", level="hsk1",
            lesson_order=99, created_at=self.stamp, dedupe_key="forged"))
        first = await self.project(limit=1)
        self.assertEqual(first["collection"]["exposed_words"], 3)
        self.assertIsNotNone(first["collection"]["next_after"])
        second = await self.project(after=first["collection"]["next_after"], limit=1)
        self.assertNotEqual(first["collection"]["items"][0]["zh"], second["collection"]["items"][0]["zh"])
        async with self.sessions() as db:
            (await db.get(User, 2)).level = "hsk2"
            await db.commit()
        scope = (await self.project())["collection"]["scope"]
        self.assertEqual(scope["kind"], "current_band")
        self.assertEqual(scope["earlier_band_history"], "unknown")
        await self.add(*[Event(user_id=2, event_name="lesson_completed", source="course_v3", level="hsk1",
            lesson_order=i, created_at=self.stamp, dedupe_key=f"actual.{i}") for i in range(2, total_parts("hsk1") + 1)])
        scoped = (await self.project())["collection"]
        scope = scoped["scope"]
        self.assertEqual(scope["kind"], "current_and_confirmed_earlier_bands")
        self.assertEqual(scope["levels"], ["hsk1", "hsk2"])
        self.assertEqual(scoped["level_coverage"]["level"], "hsk2")
        self.assertEqual(scoped["level_coverage"]["vocabulary_words_total"],
                         len(collection.words_for_exact_level("hsk2")))
        self.assertLess(scoped["level_coverage"]["vocabulary_words"], scoped["vocabulary_words"])

    async def test_query_budget_bounds_owner_isolation_and_reads_do_not_write(self):
        await self.answer_word()
        queries = []
        def capture(_conn, _cursor, statement, _params, _context, _many):
            queries.append(statement)
        event.listen(self.engine.sync_engine, "before_cursor_execute", capture)
        try:
            result = await self.project()
        finally:
            event.remove(self.engine.sync_engine, "before_cursor_execute", capture)
        # One auth fixture lookup + assignment + five bounded projection reads.
        self.assertLessEqual(len(queries), 8, queries)
        self.assertTrue(all(q.lstrip().upper().startswith("SELECT") for q in queries), queries)
        self.assertEqual(result["collection"]["exposed_words"], 1)
        self.assertFalse((await self.project(1))["enabled"])
        with patch.object(collection, "FACT_LIMIT", 0):
            result = await self.project()
        self.assertEqual(result["collection"]["scope"]["receipt_history"], "bounded")
        self.assertEqual(result["collection"]["items"][0]["modes"]["recognition_choice"]["status"], "unassessed")
        async with self.sessions() as db:
            await CourseLearningLoopService(db).save_settings(mode="off", veto=True, now=self.stamp)
            await db.commit()
        self.clock += 15.001
        self.assertFalse((await self.project())["enabled"])

    async def test_hsk30_only_word_uses_the_same_unchanged_srs_schedule(self):
        from app.services.hsk30_feature_service import Hsk30FeatureService
        async with self.sessions() as db:
            await Hsk30FeatureService(db).set_enabled(True)
            (await db.get(User, 2)).level = "nhsk1"
            await db.commit()
        await self.answer_word(task=word_snapshot(level="nhsk1", index=1))
        rows = await self.mastery()
        self.assertEqual([(row.zh, row.skill, row.box) for row in rows], [("大家", "recognition", 1)])

    async def test_malformed_or_changed_sense_provenance_never_becomes_a_positive_claim(self):
        await self.answer_word()
        async with self.sessions() as db:
            row = await db.scalar(select(Event).where(Event.event_name == "learning_loop_receipt_answered"))
            original = json.loads(row.payload_json)
            event_id = row.id
        for field, value in (("word_scope", "0" * 64), ("skill", "pronunciation"), ("version", True)):
            async with self.sessions() as db:
                row = await db.get(Event, event_id)
                data = json.loads(json.dumps(original))
                data["collection"][field] = value
                row.payload_json = json.dumps(data)
                await db.commit()
            result = (await self.project())["collection"]
            self.assertTrue(result["scope"]["invalid_provenance"])
            self.assertEqual(result["items"][0]["modes"]["recognition_choice"]["status"], "unassessed")
        async with self.sessions() as db:
            row = await db.get(Event, event_id)
            row.payload_json = json.dumps({**original, "unaided": 1})
            await db.commit()
        self.assertEqual((await self.project())["collection"]["skill_counts"]["recognition_choice"]["assessed_words"], 0)

    async def test_new_collection_reads_do_not_create_assignment_or_release_stale_positive(self):
        async with self.sessions() as db:
            db.add(User(id=6, telegram_id=None, level="hsk1", language="uz", status="free", payment_status="none"))
            await db.commit()
        self.assertFalse((await self.project(6))["enabled"])
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(Event).where(Event.user_id == 6)), 0)
        await self.answer_word()
        real_read = collection.CourseLearningLoopService._assignment
        async def delayed_read(service, user_id):
            result = await real_read(service, user_id)
            self.clock += 15.001
            return result
        with patch.object(collection.CourseLearningLoopService, "_assignment", delayed_read):
            self.assertFalse((await self.project())["enabled"])

    async def test_missing_current_band_is_unavailable_not_lower_band_or_zero_knowledge(self):
        with patch.object(collection, "words_for_exact_level", return_value=[]):
            with self.assertRaisesRegex(ValueError, "content_unavailable"):
                await self.project()
        with patch.object(collection, "MAX_WORDS", 1):
            data = (await self.project())["collection"]
        self.assertTrue(data["scope"]["vocabulary_limit_reached"])
        self.assertEqual(data["scope"]["counts_are"], "observed_lower_bounds")
        self.assertEqual(data["vocabulary_words"], 1)

    async def test_non_word_probe_history_cannot_consume_the_word_evidence_read_budget(self):
        await self.answer_word()
        await self.add(*[Event(user_id=2, source=RUN_SOURCE, event_name="learning_loop_receipt_answered",
            dedupe_key=f"{EXPERIMENT_ID}:receipt:{uuid4()}:answered", created_at=self.stamp + timedelta(seconds=i),
            payload_json=json.dumps({"version": 1, "purpose": "probe_immediate"})) for i in (1, 2)])
        self.stamp += timedelta(seconds=3)
        with patch.object(collection, "FACT_LIMIT", 1):
            data = (await self.project())["collection"]
        self.assertEqual(data["scope"]["receipt_history"], "retained")
        self.assertEqual(data["items"][0]["modes"]["recognition_choice"]["status"], "task_success")
