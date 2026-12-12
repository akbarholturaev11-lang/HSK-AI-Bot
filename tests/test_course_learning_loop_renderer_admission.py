"""Task 3.3 server admission: capable treatment lesson reads get one planned item.

The planner already owns budget/priority (2.2) and the receipt owner already
owns issue authority (1.4). These checks pin the narrow read-only wiring: who
may receive a plan item, stable choice across reloads, no private model in the
plan and the next-part question only for an actually admitted mission.
"""
import json
import unittest
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

import app.db.models  # noqa: F401
from app.db.base import Base
from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.db.models.user import User
from app.services import course_exercise_receipt_service as receipts
from app.services.course_learning_loop_content import load_part_content
from app.services.course_learning_loop_service import CourseLearningLoopService, EXPERIMENT_ID, assignment_bucket
from app.services.course_lesson_plan_service import lesson_plan_for
from tests.test_course_learning_loop_service import STAMP

LEVEL, PART = "hsk1", 12
SETTINGS = SimpleNamespace(COURSE_LESSON_PLAN_ENABLED=True, COURSE_LESSON_PLAN_ALLOWLIST="",
                           COURSE_LESSON_PLAN_ROLLOUT_PERCENT=100)


def lesson(order=PART):
    with open(f"app/static/course_v3_data/{LEVEL}/lesson_{order:02d}.json", encoding="utf-8") as source:
        return json.load(source)


class RendererAdmissionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite://", poolclass=StaticPool)
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        self.cache = receipts.LearningLoopModeCache(clock=lambda: 0.0)
        ids = range(1, 40)
        self.treatment = next(uid for uid in ids if assignment_bucket(uid) < 50)
        self.control = next(uid for uid in ids if assignment_bucket(uid) >= 50)
        async with self.sessions() as db:
            db.add_all([User(id=uid, telegram_id=None, level=LEVEL, language=lang, status="active",
                payment_status="approved", start_date=STAMP - timedelta(days=1),
                end_date=STAMP + timedelta(days=365), created_at=STAMP)
                for uid, lang in ((self.treatment, "tj"), (self.control, "uz"))])
            await CourseLearningLoopService(db).save_settings(mode="ab", veto=False, now=STAMP)
            await db.commit()
        for uid in (self.treatment, self.control):
            async with self.sessions() as db:
                await CourseLearningLoopService(db).resolve_map(await db.get(User, uid), client="iphone_pwa",
                    capability=EXPERIMENT_ID, now=STAMP)
                await db.commit()

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def context(self, uid=None, **changes):
        values = dict(level=LEVEL, lesson_order=PART, capability=EXPERIMENT_ID, mode_cache=self.cache, now=STAMP)
        values.update(changes)
        async with self.sessions() as db:
            return await receipts.learning_loop_lesson_context(db, await db.get(User, uid or self.treatment), **values)

    async def plan(self, uid=None, **changes):
        context = await self.context(uid, **changes)
        async with self.sessions() as db:
            return context, await lesson_plan_for(db, SETTINGS, user_id=uid or self.treatment,
                level=LEVEL, lesson_order=PART, lesson=lesson(), learning_loop=context)

    async def test_capable_treatment_read_gets_one_answer_safe_item_after_retrieval(self):
        context, plan = await self.plan()
        self.assertIsNotNone(context)
        self.assertEqual(context.language, "tj")
        self.assertEqual(set(context.admissible_task_ids), set(load_part_content(level=LEVEL, lesson_order=PART).available_task_ids))
        loop = plan["learning_loop"]
        self.assertEqual(len(loop["items"]), 1)
        item = loop["items"][0]
        self.assertIn(item["family"], {"scene", "mission"})
        self.assertEqual(loop["anchor"]["after_ref"], loop["retrieval_ref"])
        raw = json.dumps(plan, ensure_ascii=False)
        for private in ("他是我同学", "answer_tokens", "answer_index", "Tā shì wǒ tóngxué", '"model"'):
            self.assertNotIn(private, raw)
        # Reload, resume and the next-part promise all see the same seeded choice.
        again, replan = await self.plan()
        self.assertEqual(again.receipt_id, context.receipt_id)
        self.assertEqual(replan["learning_loop"]["items"], loop["items"])

    async def test_every_other_case_keeps_the_exact_base_plan(self):
        _, base = await self.plan(capability=None)
        self.assertNotIn("learning_loop", base or {})
        for uid, changes in ((self.control, {}), (None, {"capability": "learning_loop_v1,other"}),
                             (None, {"level": "hsk2"}), (None, {"lesson_order": 9999})):
            with self.subTest(uid=uid, changes=changes):
                self.assertIsNone(await self.context(uid, **changes))
        for mode, veto in (("ab", True), ("shadow", False), ("off", False)):
            async with self.sessions() as db:
                await CourseLearningLoopService(db).save_settings(mode=mode, veto=veto, now=STAMP)
                await db.commit()
            self.cache.sample = None
            with self.subTest(mode=mode, veto=veto):
                self.assertIsNone(await self.context())
        async with self.sessions() as db:
            reads = await db.scalar(select(func.count()).select_from(Event))
        self.assertEqual(reads, 2)  # Only the two setUp assignments; no read writes.

    async def test_former_gap_is_treatment_only_and_stale_material_still_falls_back(self):
        context = await self.context(lesson_order=1)
        self.assertEqual(context.admissible_task_ids, {"hsk1.word_1.v1.mission"})
        self.assertIsNone(await self.context(self.control, lesson_order=1))
        with patch.object(receipts, "load_part_content", return_value=None):
            self.assertIsNone(await self.context(lesson_order=1))

    async def test_known_mission_key_leaves_only_the_formative_scene(self):
        snapshot = receipts.load_receipt_snapshot(level=LEVEL, lesson_order=PART, language="tj",
            item_id="hsk1.introduce_classmate.v1.mission", purpose="mission")
        async with self.sessions() as db:
            await CourseLearningLoopService(db)._fact(self.treatment, "learning_loop_receipt_key_exposed",
                snapshot.exposure_key(LEVEL, PART), {"version": 1}, STAMP)
            await db.commit()
        context, plan = await self.plan()
        self.assertEqual(set(context.admissible_task_ids), {"hsk1.introduce_classmate.v1.scene"})
        self.assertEqual(plan["learning_loop"]["items"][0]["family"], "scene")
        self.assertNotIn("can_do", plan["learning_loop"])

    async def test_material_failure_is_reported_and_returns_base(self):
        with patch.object(receipts, "load_part_content", side_effect=ValueError("digest")), \
                patch.object(receipts, "report_server_failure") as report:
            self.assertIsNone(await self.context())
        report.assert_called_once_with("lessons", "server_exception", "v3_loop_plan")

    async def test_next_question_needs_the_next_plan_to_admit_the_mission(self):
        async with self.sessions() as db:
            user = await db.get(User, self.treatment)
            self.assertEqual(await receipts.next_part_admission(db, user, SETTINGS, level=LEVEL,
                lesson_order=PART - 1, capability=None), (None, (), ()))
            last = receipts.total_parts(LEVEL)
            self.assertEqual(await receipts.next_part_admission(db, user, SETTINGS, level=LEVEL,
                lesson_order=last, capability=EXPERIMENT_ID), (None, (), ()))
            content = load_part_content(level=LEVEL, lesson_order=PART)
            scene_plan = {"learning_loop": {"items": [{"item_id": content.can_do.id + ".scene", "family": "scene"}]}}
            mission_plan = {"learning_loop": {"items": [{"item_id": content.can_do.id + ".mission", "family": "mission"}],
                                              "can_do": {"id": content.can_do.id}}}
            for plan, expected in ((scene_plan, ()), (mission_plan, (content.can_do.id + ".mission",))):
                async def fixed(*_args, plan=plan, **_kwargs):
                    return plan
                with self.subTest(family=plan["learning_loop"]["items"][0]["family"]), \
                        patch("app.services.course_lesson_plan_service.lesson_plan_for", fixed):
                    admitted = await receipts.next_part_admission(db, user, SETTINGS, level=LEVEL,
                        lesson_order=PART - 1, capability=EXPERIMENT_ID)
                    self.assertEqual(admitted[1], expected)
                    if expected:
                        self.assertEqual(admitted[0].lesson_order, PART)
                        self.assertEqual(set(admitted[2]), set(content.can_do.required_teaching_refs))

    async def test_next_admission_failure_keeps_the_title_fallback(self):
        async def broken(*_args, **_kwargs):
            raise RuntimeError("planner")
        async with self.sessions() as db:
            user = await db.get(User, self.treatment)
            with patch("app.services.course_lesson_plan_service.lesson_plan_for", broken), \
                    patch.object(receipts, "report_server_failure") as report:
                self.assertEqual(await receipts.next_part_admission(db, user, SETTINGS, level=LEVEL,
                    lesson_order=PART - 1, capability=EXPERIMENT_ID), (None, (), ()))
        report.assert_called_once_with("lessons", "server_exception", "v3_loop_next")


if __name__ == "__main__":
    unittest.main()
