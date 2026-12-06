"""Receipt evidence is purpose-bound, private, immutable and separate from study."""
import json
import tempfile
from datetime import timedelta
from pathlib import Path
import unittest
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

import app.db.models  # noqa: F401
from app.db.base import Base
from app.db.models.course_exercise_receipt import CourseExerciseReceipt as Receipt
from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.db.models.course_xp_event import CourseXpEvent
from app.db.models.user import User
from app.repositories.user_repo import UserRepository
from app.services import course_exercise_receipt_service as receipts
from app.services.course_learning_loop_service import CourseLearningLoopService, EXPERIMENT_ID, LearningLoopSettings
from tests.test_course_learning_loop_service import STAMP


def snapshot(**changes):
    value = dict(version=1, item_id="greeting.1", purpose="probe_immediate", objective_id="greeting",
        response_mode="recognition_choice", rubric_version="choice.1", source_sha="a" * 64,
        source_refs=["dialogue.1"], language="uz", question=dict(prompt="你好", pinyin="nǐ hǎo",
            translation="", options=["Salom", "Rahmat"], answer_index=0,
            explanation="receipt_private_explanation"))
    value.update(changes)
    return receipts.ReceiptSnapshot.model_validate(value)


class ModeCacheTests(unittest.IsolatedAsyncioTestCase):
    async def test_hard_age_includes_read_time_and_rejects_restart_and_clock_reset(self):
        clock = [100.0]
        cache = receipts.LearningLoopModeCache(clock=lambda: clock[0])
        config = LearningLoopSettings(mode="ab", activated_at=STAMP)
        read = AsyncMock(return_value=config)
        with patch.object(CourseLearningLoopService, "get_settings", read):
            sample = await cache.get(None)
            clock[0] = 115
            self.assertIs(await cache.get(None), sample)
            self.assertEqual(read.await_count, 1)
            clock[0] = 115.001
            self.assertIsNot(await cache.get(None), sample)
            self.assertEqual(read.await_count, 2)
            clock[0] = 1
            self.assertFalse(cache.fresh(sample))
            with patch.object(receipts.os, "getpid", return_value=-1):
                self.assertFalse(cache.fresh(cache.sample))
        async def slow_read(_service):
            clock[0] += 15.001
            return config
        cache = receipts.LearningLoopModeCache(clock=lambda: clock[0])
        with patch.object(CourseLearningLoopService, "get_settings", slow_read):
            self.assertIsNone(await cache.get(None))
        self.assertIsNone(receipts.LearningLoopModeCache().sample)

    def test_strict_key_and_response_mode_contract(self):
        for changes in (dict(purpose="mission", key_exposed=True), dict(response_mode="tiles"),
                        dict(source_sha="bad"), dict(question=dict(prompt="x", options=["a", "b"], answer_index=8))):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                snapshot(**changes)

    def test_missing_and_changed_source_never_fall_back_to_legacy_exposed_questions(self):
        import hashlib
        with tempfile.TemporaryDirectory() as root:
            private, course = Path(root) / "private", Path(root) / "course"
            (private / "hsk1").mkdir(parents=True)
            (course / "hsk1").mkdir(parents=True)
            source = course / "hsk1" / "lesson_01.json"
            source.write_text('{"private_test_source":1}')
            sha = hashlib.sha256(source.read_bytes()).hexdigest()
            value = snapshot(source_sha=sha)
            args = dict(level="hsk1", lesson_order=1, language="uz", item_id=value.item_id, purpose=value.purpose)
            with patch.object(receipts, "PRIVATE_CONTENT", private), patch.object(receipts, "COURSE_CONTENT", course):
                self.assertIsNone(receipts.load_receipt_snapshot(**args))
                sidecar = private / "hsk1" / "lesson_1_uz.json"
                sidecar.write_text(json.dumps(dict(version=1, source_sha=sha, tasks=[value.model_dump()])))
                self.assertEqual(receipts.load_receipt_snapshot(**args), value)
                source.write_text('{"private_test_source":2}')
                self.assertIsNone(receipts.load_receipt_snapshot(**args))
                self.assertIsNone(receipts.load_receipt_snapshot(**{**args, "level": "../hsk1"}))


class ReceiptTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite://", poolclass=StaticPool)
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        self.stamp, self.clock = STAMP, 0.0
        self.cache = receipts.LearningLoopModeCache(clock=lambda: self.clock)
        async with self.sessions() as db:
            db.add_all([User(id=uid, telegram_id=None, level="hsk1", language="uz", status="active", payment_status="approved",
                start_date=STAMP-timedelta(days=1), end_date=STAMP+timedelta(days=365), created_at=STAMP)
                for uid in (1, 2)])
            await CourseLearningLoopService(db).save_settings(mode="ab", veto=False, now=STAMP)
            await db.commit()
        for uid in (1, 2):
            async with self.sessions() as db:
                await CourseLearningLoopService(db).resolve_map(await db.get(User, uid), client="android", capability=EXPERIMENT_ID, now=STAMP)
                await db.commit()

    async def asyncTearDown(self):
        await self.engine.dispose()

    def service(self, db, loader=None):
        return receipts.CourseExerciseReceiptService(db, mode_cache=self.cache,
            snapshot_loader=loader or (lambda **_: snapshot()), now=lambda: self.stamp)

    async def issue(self, uid=1, request_id=None, **changes):
        values = dict(request_id=request_id or str(uuid4()), level="hsk1", lesson_order=1,
            language="uz", item_id="greeting.1", purpose="probe_immediate", client="android", capability=EXPERIMENT_ID)
        values.update(changes)
        async with self.sessions() as db:
            result = await self.service(db).issue(await db.get(User, uid), **values)
            await db.commit()
            return result

    async def act(self, action, receipt_id, uid=1, **changes):
        values = dict(receipt_id=receipt_id, purpose="probe_immediate", client="android")
        values.update(changes)
        async with self.sessions() as db:
            result = await getattr(self.service(db), action)(await db.get(User, uid), **values)
            await db.commit()
            return result

    async def test_server_preallocated_planner_seed_is_the_immutable_receipt_id(self):
        request, opaque = str(uuid4()), uuid4()
        issued = await self.issue(request_id=request, preallocated_id=opaque)
        self.assertEqual(issued["receipt"]["id"], str(opaque))
        self.assertEqual(await self.issue(request_id=request, preallocated_id=uuid4()), issued)
        async with self.sessions() as db:
            row = await db.get(Receipt, str(opaque))
            self.assertEqual(row.request_id, request)

    async def test_question_keys_are_withheld_exact_retry_cannot_renew_or_change_purpose(self):
        request = str(uuid4())
        issued = await self.issue(request_id=request)
        body = issued["receipt"]
        for private in ("answer_index", "explanation", "receipt_private_explanation", "source_refs", "assignment"):
            self.assertNotIn(private, json.dumps(issued))
        self.stamp += timedelta(seconds=2)
        self.assertEqual(await self.issue(request_id=request), issued)
        with self.assertRaisesRegex(receipts.ReceiptError, "request_conflict"):
            await self.issue(request_id=request, purpose="probe_delayed")
        # At most one unstarted item ahead across all clients/sessions.
        self.assertFalse((await self.issue())["enabled"])
        self.stamp = STAMP + timedelta(seconds=45)
        self.assertFalse((await self.issue(request_id=request))["enabled"])
        with self.assertRaisesRegex(receipts.ReceiptError, "start_expired"):
            await self.act("start", body["id"])
        newer = await self.issue()
        self.assertNotEqual(newer["receipt"]["id"], body["id"])
        async with self.sessions() as db:
            self.assertEqual((await db.get(Receipt, body["id"])).start_by.replace(tzinfo=STAMP.tzinfo), STAMP+timedelta(seconds=45))

    async def test_owner_start_purpose_and_first_answer_are_enforced(self):
        rid = (await self.issue())["receipt"]["id"]
        for action in ("start", "reveal", "answer"):
            with self.subTest(action=action), self.assertRaisesRegex(receipts.ReceiptError, "not_found"):
                await self.act(action, rid, uid=2, **({"answer": 0} if action == "answer" else {}))
        with self.assertRaisesRegex(receipts.ReceiptError, "not_started"):
            await self.act("answer", rid, answer=0)
        with self.assertRaisesRegex(receipts.ReceiptError, "purpose_mismatch"):
            await self.act("start", rid, purpose="mission")
        with self.assertRaisesRegex(receipts.ReceiptError, "purpose_mismatch"):
            await self.act("start", rid, client="iphone_pwa")
        await self.act("start", rid)
        for invalid in (True, 0.5, "0", -1, 8, [], ["foreign"]):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(receipts.ReceiptError, "answer_invalid"):
                await self.act("answer", rid, answer=invalid)
        result = await self.act("answer", rid, answer=0)
        self.assertTrue(result["verified"])
        self.assertTrue(result["unaided"])
        await self.act("reveal", rid)
        self.assertEqual(await self.act("answer", rid, answer=0), result)
        with self.assertRaisesRegex(receipts.ReceiptError, "answer_conflict"):
            await self.act("answer", rid, answer=1)

    async def test_reveal_first_and_exposed_formative_never_verify(self):
        rid = (await self.issue())["receipt"]["id"]
        await self.act("start", rid)
        await self.act("reveal", rid)
        result = await self.act("answer", rid, answer=0)
        self.assertFalse(result["verified"])
        self.assertFalse(result["unaided"])
        async with self.sessions() as db:
            service = self.service(db, lambda **_: snapshot(purpose="formative", key_exposed=True))
            # Use a treatment member; allocation remains fixed.
            from app.services.course_learning_loop_service import assignment_bucket
            uid = next(uid for uid in (1, 2) if assignment_bucket(uid) < 50)
            body = await service.issue(await db.get(User, uid), request_id=str(uuid4()), level="hsk1", lesson_order=1,
                language="uz", item_id="greeting.1", purpose="formative", client="android", capability=EXPERIMENT_ID)
            await db.commit()
        rid = body["receipt"]["id"]
        self.assertIn("answer_index", body["receipt"]["question"])
        await self.act("start", rid, uid=uid, purpose="formative")
        result = await self.act("answer", rid, uid=uid, purpose="formative", answer=0)
        self.assertFalse(result["verified"])

    async def test_audio_names_only_lines_the_owner_can_already_see_with_their_frozen_roles(self):
        turns = [dict(source_ref="dialogue.1", speaker="A", zh="对不起！", pinyin="Duìbuqǐ!", translation="Kechirasiz!"),
                 dict(source_ref="dialogue.2", speaker="B", zh="没关系！", pinyin="Méi guānxi!", translation="Hechqisi yo‘q!"),
                 dict(source_ref="dialogue.3", speaker="A", zh="谢谢你。", pinyin="Xièxie nǐ.", translation="Rahmat.")]
        staged = dict(scene_label="Ko‘chada", turns=turns, target_turn_index=1, setting="street", partner="panda")
        mission = snapshot(purpose="mission", question=dict(prompt="Do‘stingiz kechirim so‘radi", options=["谢谢！", "没关系！"],
            answer_index=1), presentation=dict(family="mission", **staged))
        scene = snapshot(purpose="formative", key_exposed=True, response_mode="tiles", question=dict(prompt="Javob bering",
            tokens=["关系", "没"], answer_tokens=["没", "关系"]), presentation=dict(family="scene", **staged))
        from app.services.course_learning_loop_service import assignment_bucket
        uid = next(uid for uid in (1, 2) if assignment_bucket(uid) < 50)
        other = 3 - uid
        rids = {}
        for item in (mission, scene):
            async with self.sessions() as db:
                body = await self.service(db, lambda **_: item).issue(await db.get(User, uid), request_id=str(uuid4()),
                    level="hsk1", lesson_order=1, language="uz", item_id="greeting.1", purpose=item.purpose,
                    client="android", capability=EXPERIMENT_ID)
                await db.commit()
            rids[item.purpose] = body["receipt"]["id"]
            if item is mission:  # at most one unstarted item ahead
                await self.act("start", rids["mission"], uid=uid, purpose="mission")

        async def line(purpose, part, index=0, owner=uid):
            async with self.sessions() as db:
                return await self.service(db, lambda **_: mission).audio_line(await db.get(User, owner),
                    receipt_id=rids[purpose], purpose=purpose, client="android", part=part, index=index)

        # Scene prefix lines are already on screen after issue, before start; nothing later is.
        self.assertEqual(await line("formative", "turn"), ("A", "对不起！"))
        with self.assertRaisesRegex(receipts.ReceiptError, "audio_unavailable"):
            await line("formative", "turn", 1)
        # A mission shows no line before its answer, and its model never leaves early.
        for part in ("model", "continuation"):
            with self.subTest(part=part), self.assertRaisesRegex(receipts.ReceiptError, "not_revealed"):
                await line("mission", part)
        # A scene's key is on the device from issue (recorded as revealed then), so its
        # model is not withheld; the page itself asks for it only after the answer.
        self.assertEqual(await line("formative", "model"), ("B", "没关系！"))
        with self.assertRaisesRegex(receipts.ReceiptError, "audio_unavailable"):
            await line("mission", "turn")
        with self.assertRaisesRegex(receipts.ReceiptError, "not_found"):
            await line("mission", "turn", owner=other)
        await self.act("answer", rids["mission"], uid=uid, purpose="mission", answer=0)
        self.assertEqual(await line("mission", "model"), ("B", "没关系！"))
        self.assertEqual(await line("mission", "continuation"), ("A", "谢谢你。"))
        with self.assertRaisesRegex(receipts.ReceiptError, "audio_unavailable"):
            await line("mission", "continuation", 1)
        # Read-only: the lookup adds no fact or event of its own.
        async with self.sessions() as db:
            names = (await db.scalars(select(Event.event_name).where(Event.user_id == uid))).all()
        self.assertNotIn("audio", " ".join(names))

    async def test_off_stops_new_authorizations_within_bound_but_preserves_started_answers(self):
        rid = (await self.issue())["receipt"]["id"]
        await self.act("start", rid)
        async with self.sessions() as db:
            await CourseLearningLoopService(db).save_settings(mode="off", veto=True, now=STAMP)
            await db.commit()
        # A stale positive is allowed only within the explicit 15s maximum.
        self.clock = 15.001
        self.assertFalse((await self.issue())["enabled"])
        self.stamp += timedelta(hours=4)
        result = await self.act("answer", rid, answer=0)
        self.assertTrue(result["verified"])

    async def test_stale_positive_authorization_plus_hard_start_deadline_is_less_than_sixty_seconds(self):
        first = (await self.issue())["receipt"]["id"]
        await self.act("start", first)
        async with self.sessions() as db:
            await CourseLearningLoopService(db).save_settings(mode="off", veto=True, now=STAMP)
            await db.commit()
        self.clock = 14.999
        self.stamp = STAMP+timedelta(seconds=14.999)
        last = (await self.issue())["receipt"]["id"]
        expired = (await self.issue(uid=2))["receipt"]["id"]
        self.clock = 15.001
        self.assertFalse((await self.issue())["enabled"])
        self.stamp = STAMP+timedelta(seconds=59.998)
        self.assertTrue((await self.act("start", last))["started"])
        self.stamp = STAMP+timedelta(seconds=60)
        with self.assertRaisesRegex(receipts.ReceiptError, "start_expired"):
            await self.act("start", expired, uid=2)

    async def test_access_sequence_missing_source_and_slow_authorization_fail_closed(self):
        with self.assertRaisesRegex(receipts.ReceiptError, "lesson_locked"):
            await self.issue(lesson_order=2)
        with self.assertRaisesRegex(receipts.ReceiptError, "context_changed"):
            await self.issue(level="hsk2")
        async with self.sessions() as db:
            user = await db.get(User, 1)
            service = self.service(db, lambda **_: None)
            kwargs = dict(request_id=str(uuid4()), level="hsk1", lesson_order=1, language="uz",
                item_id="greeting.1", purpose="probe_immediate", client="android", capability=EXPERIMENT_ID)
            self.assertFalse((await service.issue(user, **kwargs))["enabled"])
            def slow(**_):
                self.clock += 15.001
                return snapshot()
            service = self.service(db, slow)
            self.assertFalse((await service.issue(user, **kwargs))["enabled"])
            self.assertEqual(await db.scalar(select(func.count()).select_from(Receipt)), 0)

    async def test_free_trial_pending_expired_pro_foundation_and_blocked_keep_existing_access_policy(self):
        from app.services.entitlements.lesson_access import LessonAccessService
        from app.services.course_miniapp_access_service import COURSE_DAILY_EVENT_NAME
        # These states require the existing lesson reservation. Receipts may
        # neither spend one nor turn pending payment into an unlimited plan.
        for state in ("free", "trial", "pending", "expired"):
            async with self.sessions() as db:
                user = await db.get(User, 1)
                user.status = "expired" if state == "expired" else "free"
                user.payment_status = "pending" if state == "pending" else "none"
                user.end_date = STAMP-timedelta(days=1)
                user.pro_trial_ends_at = STAMP+timedelta(days=365) if state == "trial" else None
                await db.execute(delete(Event).where(Event.event_name == COURSE_DAILY_EVENT_NAME))
                await db.commit()
                service = self.service(db)
                with self.subTest(state=state), self.assertRaisesRegex(receipts.ReceiptError, "lesson_start_required"):
                    await service._access(user, "hsk1", 1)
                allowed = await LessonAccessService(db).status(user, level="hsk1", lesson_order=1, consume=True)
                self.assertTrue(allowed["allowed"], state)
                before = await db.scalar(select(func.count()).select_from(Event).where(Event.event_name == COURSE_DAILY_EVENT_NAME))
                await service._access(user, "hsk1", 1)
                self.assertEqual(await db.scalar(select(func.count()).select_from(Event).where(Event.event_name == COURSE_DAILY_EVENT_NAME)), before)
                await db.commit()
        async with self.sessions() as db:
            user = await db.get(User, 1)
            user.status, user.payment_status, user.end_date = "active", "approved", STAMP+timedelta(days=365)
            user.level = "beginner"
            await db.commit()
            with self.assertRaisesRegex(receipts.ReceiptError, "foundation_required"):
                await self.service(db)._access(user, "hsk1", 1)
            user.level, user.status = "hsk1", "blocked"
            await db.commit()
        with self.assertRaisesRegex(receipts.ReceiptError, "access_denied"):
            await self.issue()

    async def test_snapshot_is_immutable_and_corrupt_evidence_is_never_repaired_or_disclosed(self):
        rid = (await self.issue())["receipt"]["id"]
        await self.act("start", rid)
        async with self.sessions() as db:
            service = self.service(db, lambda **_: snapshot(question=dict(prompt="changed source", options=["a", "b"], answer_index=1)))
            result = await service.answer(await db.get(User, 1), receipt_id=rid, purpose="probe_immediate", client="android", answer=0)
            self.assertTrue(result["correct"])
            await db.commit()
            row = await db.get(Receipt, rid)
            row.snapshot_json = row.snapshot_json.replace('"answer_index":0', '"answer_index":1')
            await db.commit()
        with self.assertRaisesRegex(receipts.ReceiptError, "snapshot_invalid"):
            await self.act("reveal", rid)

    async def test_preissued_receipt_and_locale_purpose_or_retention_changes_cannot_make_a_known_key_unseen(self):
        first = (await self.issue())["receipt"]["id"]
        await self.act("start", first)
        second = (await self.issue())["receipt"]["id"]
        await self.act("start", second)
        self.assertTrue((await self.act("answer", first, answer=0))["verified"])
        self.assertFalse((await self.act("answer", second, answer=0))["unaided"])
        for purpose, language in (("probe_delayed", "uz"), ("probe_immediate", "ru")):
            async with self.sessions() as db:
                service = self.service(db, lambda **_: snapshot(purpose=purpose, language=language))
                result = await service.issue(await db.get(User, 1), request_id=str(uuid4()), level="hsk1", lesson_order=1,
                    language=language, item_id="greeting.1", purpose=purpose, client="android", capability=EXPERIMENT_ID)
                self.assertFalse(result["enabled"])
        async with self.sessions() as db:
            service = self.service(db, lambda **_: snapshot(source_sha="b"*64, rubric_version="choice.2"))
            result = await service.issue(await db.get(User, 1), request_id=str(uuid4()), level="hsk1", lesson_order=1,
                language="uz", item_id="greeting.1", purpose="probe_immediate", client="android", capability=EXPERIMENT_ID)
            self.assertFalse(result["enabled"])
        async with self.sessions() as db:
            await receipts.purge_expired_receipts(db, now=STAMP+timedelta(days=90))
            await db.commit()
        self.assertFalse((await self.issue())["enabled"])

    async def test_private_expiry_has_durable_answer_free_provenance_no_rewards_and_owner_purge(self):
        from app.services.course_learning_loop_service import allocation_counts
        rid = (await self.issue())["receipt"]["id"]
        await self.act("start", rid)
        await self.act("answer", rid, answer=0)
        async with self.sessions() as db:
            events = (await db.scalars(select(Event).where(Event.event_name.like("learning_loop_receipt_%")))).all()
            self.assertEqual(len(events), 4)
            for value in ("answer_index", "selected_index", "correct_answer", "receipt_private_explanation", "Salom"):
                self.assertNotIn(value, json.dumps([json.loads(row.payload_json) for row in events]))
            result = await allocation_counts(db, since=STAMP, now=self.stamp)
            self.assertEqual(result["receipts"], dict(issued=1, started=1, shown=0, revealed=0, answered=1))
            self.assertIsNone(result["outcomes"])
            self.assertEqual(await db.scalar(select(func.count()).select_from(CourseXpEvent)), 0)
            self.assertEqual(await receipts.purge_expired_receipts(db, now=STAMP+timedelta(days=90)-timedelta(microseconds=1)), 0)
            self.assertEqual(await receipts.purge_expired_receipts(db, now=STAMP+timedelta(days=90)), 1)
            self.assertEqual(await db.scalar(select(func.count()).select_from(Receipt)), 0)
            self.assertEqual(await db.scalar(select(func.count()).select_from(Event).where(Event.event_name.like("learning_loop_receipt_%"))), 4)
            await db.commit()
        other = (await self.issue(uid=2))["receipt"]["id"]
        async with self.sessions() as db:
            await UserRepository(db).delete_by_user_id(1)
            await db.commit()
            self.assertIsNotNone(await db.get(Receipt, other))
            self.assertEqual(await db.scalar(select(func.count()).select_from(Event).where(Event.user_id == 1)), 0)
