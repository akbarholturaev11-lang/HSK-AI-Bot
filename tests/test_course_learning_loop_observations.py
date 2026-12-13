"""Task 4.2: the passive Learning Loop observability chain (design D14).

Exit/audio/fallback facts about an owned receipt and one offered/non-delivery
fact per planned read go to deduped storage at the server-accepted time, and
the Admin reader aggregates them completely in SQL. Observing never changes
the receipt, grading, progress or rewards, and a failed observation leaves
committed study intact.
"""
import json
import logging
import unittest
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

import httpx
from pydantic import ValidationError
from sqlalchemy import func, insert, select

from app.api.course_exercise_receipts import ObserveRequest
from app.db.models.course_exercise_receipt import CourseExerciseReceipt as Receipt
from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.db.models.course_xp_event import CourseXpEvent
from app.db.models.user import User
from app.services import course_exercise_receipt_service as receipts
from app.services.course_learning_loop_service import (
    EXPERIMENT_ID, RUN_SOURCE, OBSERVATION_EVENTS, OBSERVATION_PENDING_MAX_MS, PLAN_EVENT, CourseLearningLoopService,
    allocation_counts, delivery_counts,
)
from app.services.course_lesson_plan_service import PlannedProbe
from tests.test_course_exercise_receipts import ReceiptTests, snapshot
from tests.test_course_learning_loop_renderer_admission import RendererAdmissionTests
from tests.test_course_learning_loop_service import STAMP

PRIVATE = ("你好", "nǐ hǎo", "Salom", "Rahmat", "receipt_private_explanation", "greeting.1")
OBSERVATION_KEYS = {"version", "purpose", "client", "reason", "stage", "family", "objective_id",
                    "response_mode", "pending_s", "pending"}


class ObservationTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = ReceiptTests.asyncSetUp
    asyncTearDown = ReceiptTests.asyncTearDown
    service = ReceiptTests.service
    issue = ReceiptTests.issue
    act = ReceiptTests.act

    async def facts(self, name):
        async with self.sessions() as db:
            return (await db.scalars(select(Event).where(Event.event_name == name).order_by(Event.id))).all()

    async def receipt(self, rid):
        async with self.sessions() as db:
            row = await db.get(Receipt, rid)
            return {column: getattr(row, column) for column in (
                "started_at", "revealed_at", "first_response_at", "response_json", "verdict_json",
                "key_exposed", "slot_open", "snapshot_digest", "expires_at")}

    async def test_owned_deduped_and_stamped_when_the_server_accepts_it(self):
        rid = (await self.issue())["receipt"]["id"]
        with self.assertRaises(receipts.ReceiptError) as raised:
            await self.act("observe", rid, kind="exit", reason="lesson_closed")
        self.assertEqual(raised.exception.code, "learning_loop_not_started")
        # A fallback can be about a receipt that never started.
        await self.act("observe", rid, kind="fallback", reason="start_expired")
        await self.act("start", rid)
        accepted = self.stamp = self.stamp + timedelta(minutes=5)
        # Held on the phone for the whole outbox life, then sent: still today.
        self.assertEqual(await self.act("observe", rid, kind="exit", reason="lesson_closed",
                                        pending_ms=OBSERVATION_PENDING_MAX_MS), {"ok": True, "recorded": True})
        self.stamp += timedelta(hours=2)
        await self.act("observe", rid, kind="exit", reason="lesson_closed", pending_ms=10)  # replay
        await self.act("observe", rid, kind="exit", reason="app_closed", pending_ms=1500)
        exits = await self.facts(OBSERVATION_EVENTS["exit"])
        self.assertEqual(len(exits), 2)
        first = exits[0]
        self.assertEqual(receipts._utc(first.created_at), accepted)
        self.assertEqual(first.dedupe_key, f"{EXPERIMENT_ID}:receipt:{rid}:exit:lesson_closed")
        payload = json.loads(first.payload_json)
        self.assertEqual(set(payload), OBSERVATION_KEYS)
        self.assertEqual((payload["pending_s"], payload["pending"], payload["stage"], payload["family"]),
                         (OBSERVATION_PENDING_MAX_MS // 1000, "late", "started", "probe"))
        self.assertEqual(json.loads(exits[1].payload_json)["pending"], "prompt")
        self.assertIsNone(first.session_id)
        for row in exits:
            for private in PRIVATE:
                self.assertNotIn(private, row.payload_json)
        fallback = (await self.facts(OBSERVATION_EVENTS["fallback"]))[0]
        self.assertEqual(json.loads(fallback.payload_json)["stage"], "issued")

    async def test_only_the_owner_and_the_closed_vocabulary_are_accepted(self):
        rid = (await self.issue())["receipt"]["id"]
        await self.act("start", rid)
        with self.assertRaises(receipts.ReceiptError) as raised:
            await self.act("observe", rid, uid=2, kind="fallback", reason="render_failed")
        self.assertEqual(raised.exception.status_code, 404)
        with self.assertRaises(receipts.ReceiptError) as raised:
            await self.act("observe", rid, purpose="mission", kind="exit", reason="lesson_closed")
        self.assertEqual(raised.exception.code, "learning_loop_receipt_purpose_mismatch")
        for kind, reason, pending in (("exit", "role", 0), ("audio", "lesson_closed", 0), ("talk", "role", 0),
                                      ("exit", "lesson_closed", -1), ("exit", "lesson_closed", True),
                                      ("exit", "lesson_closed", OBSERVATION_PENDING_MAX_MS + 1)):
            with self.subTest(kind=kind, reason=reason, pending=pending), \
                    self.assertRaises(receipts.ReceiptError) as raised:
                await self.act("observe", rid, kind=kind, reason=reason, pending_ms=pending)
            self.assertEqual(raised.exception.status_code, 422)
        # A probe has no role voice to report.
        with self.assertRaises(receipts.ReceiptError) as raised:
            await self.act("observe", rid, kind="audio", reason="role")
        self.assertEqual(raised.exception.status_code, 404)
        self.stamp += timedelta(days=91)
        with self.assertRaises(receipts.ReceiptError) as raised:
            await self.act("observe", rid, kind="exit", reason="lesson_closed")
        self.assertEqual(raised.exception.status_code, 410)
        self.assertEqual(await self.facts(OBSERVATION_EVENTS["exit"]), [])

    def test_the_request_is_strict_and_carries_no_text(self):
        body = dict(receipt_id="6f1d2a4e-58b1-4c1e-9a43-0d6b0a5c7e21", purpose="mission", kind="audio", reason="role")
        self.assertEqual(ObserveRequest.model_validate_json(json.dumps(body)).pending_ms, 0)
        for extra in ({"heard": "你好"}, {"url": "https://x"}, {"text": "x"}, {"reason": "plain", "kind": "exit"},
                      {"pending_ms": OBSERVATION_PENDING_MAX_MS + 1}, {"pending_ms": "5"}, {"pending_ms": 1.5}):
            with self.subTest(extra=extra), self.assertRaises(ValidationError):
                ObserveRequest.model_validate_json(json.dumps({**body, **extra}))

    async def test_observing_changes_no_study_and_its_failure_rolls_back_none(self):
        rid = (await self.issue())["receipt"]["id"]
        await self.act("start", rid)
        verdict = await self.act("answer", rid, answer=0)
        before = await self.receipt(rid)
        async with self.sessions() as db:
            active = (await db.get(User, 1)).last_active_at
            xp = await db.scalar(select(func.count()).select_from(CourseXpEvent))
        await self.act("observe", rid, kind="exit", reason="lesson_closed")
        await self.act("observe", rid, kind="fallback", reason="answer_unavailable")
        self.assertEqual(await self.receipt(rid), before)
        self.assertEqual(json.loads((await self.facts(OBSERVATION_EVENTS["exit"]))[0].payload_json)["stage"], "answered")
        with patch.object(CourseLearningLoopService, "_fact", side_effect=RuntimeError("storage")):
            with self.assertRaises(RuntimeError):
                await self.act("observe", rid, kind="exit", reason="app_closed")
        self.assertEqual(await self.receipt(rid), before)
        self.assertEqual(await self.act("answer", rid, answer=0), verdict)
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(CourseXpEvent)), xp)
            self.assertEqual((await db.get(User, 1)).last_active_at, active)  # passive: no activity

    async def test_admin_aggregate_is_complete_in_sql_with_no_detail_cap(self):
        async with self.sessions() as db:
            rows = [dict(user_id=1 + n % 2, telegram_id=None, event_name=OBSERVATION_EVENTS["fallback"],
                         source=RUN_SOURCE, dedupe_key=f"bulk:{n}", created_at=STAMP,
                         payload_json=json.dumps({"reason": "render_failed", "pending": "late" if n < 7 else "prompt"},
                                                 sort_keys=True, separators=(",", ":")))
                    for n in range(5001)]
            rows.append(dict(user_id=1, telegram_id=None, event_name=OBSERVATION_EVENTS["audio"], source=RUN_SOURCE,
                             dedupe_key="bad", created_at=STAMP, payload_json='{"reason":"sung","pending":"prompt"}'))
            rows += [dict(user_id=uid, telegram_id=None, event_name=PLAN_EVENT, source=RUN_SOURCE,
                          dedupe_key=f"plan:{uid}:{n}", created_at=STAMP, payload_json=json.dumps(payload,
                              sort_keys=True, separators=(",", ":")))
                     for n, (uid, payload) in enumerate([
                         (1, {"arm": "treatment", "probe": "placed", "treatment": "placed"}),
                         (1, {"arm": "treatment", "probe": "not_placed", "treatment": "reservation_budget"}),
                         (2, {"arm": "control", "probe": "placed", "treatment": "none"}),
                         (2, {"arm": "control", "probe": "not_placed", "treatment": "none"}),
                         (2, {"arm": "control", "probe": "none", "treatment": "none"}),
                         (2, {"arm": "sideways", "probe": "placed", "treatment": "none"})])]
            await db.execute(insert(Event), rows)
            await db.commit()
            report = await delivery_counts(db, since=STAMP - timedelta(days=1), now=STAMP)
            outside = await delivery_counts(db, since=STAMP + timedelta(seconds=1), now=STAMP + timedelta(days=1))
            full = await allocation_counts(db, since=STAMP - timedelta(days=1), now=STAMP)
        fallback = report["observations"]["fallback"]
        self.assertEqual((fallback["facts"], fallback["accounts"], fallback["reasons"]["render_failed"]), (5001, 2, 5001))
        self.assertEqual(report["late_observations"], 7)
        self.assertEqual(report["observations"]["audio"]["facts"], 0)
        self.assertEqual(report["unrecognized_facts"], 2)
        self.assertEqual(report["plans"]["treatment"]["facts"], 2)
        self.assertEqual(report["plans"]["treatment"]["accounts"], 1)
        self.assertEqual(report["plans"]["treatment"]["probe"], {"placed": 1, "not_placed": 1, "none": 0})
        self.assertEqual(report["plans"]["treatment"]["delivery"]["reservation_budget"], 1)
        self.assertEqual(report["plans"]["control"]["probe"], {"placed": 1, "not_placed": 1, "none": 1})
        self.assertNotIn("delivery", report["plans"]["control"])
        self.assertEqual(report["time_basis"], "server_accepted")
        self.assertEqual(outside["observations"]["fallback"]["facts"], 0)
        self.assertEqual(full["treatment_delivery"], report)
        self.assertIsNone(full["outcomes"])
        for private in PRIVATE + ("bulk:", "plan:"):
            self.assertNotIn(private, json.dumps(full, ensure_ascii=False))


class PlanObservationTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = RendererAdmissionTests.asyncSetUp
    asyncTearDown = RendererAdmissionTests.asyncTearDown
    context = RendererAdmissionTests.context
    plan = RendererAdmissionTests.plan

    def test_summary_names_offer_and_non_delivery_without_item_or_key(self):
        probe = PlannedProbe("hsk1.l.1.probe.3", "probe_delayed", "hsk1", 4)
        treatment = SimpleNamespace(probe=probe, treatment=True)
        control = SimpleNamespace(probe=probe, treatment=False)
        cases = [
            (treatment, {"learning_loop": {"probe": {"item_id": probe.item_id}, "items": [{"family": "scene"}],
                                           "slot_limit": 2}},
             dict(arm="treatment", probe="placed", treatment="placed", family="scene", probe_reason=None)),
            (treatment, {"learning_loop": {"probe_non_delivery": "no_budget", "items": [],
                                           "non_delivery": "reservation_budget", "slot_limit": 1}},
             dict(arm="treatment", probe="not_placed", treatment="reservation_budget", probe_reason="no_budget")),
            (treatment, None, dict(arm="treatment", probe="not_placed", treatment="no_plan")),
            (control, None, dict(arm="control", probe="not_placed", treatment="none", probe_reason=None)),
            (SimpleNamespace(probe=None, treatment=True), {"learning_loop": {"items": [], "non_delivery": "no_retrieval"}},
             dict(arm="treatment", probe="none", probe_purpose=None, treatment="no_retrieval")),
        ]
        for context, plan, expected in cases:
            with self.subTest(expected=expected):
                summary = receipts.plan_observation(context, plan)
                self.assertEqual({key: summary[key] for key in expected}, expected)
                self.assertNotIn(probe.item_id, json.dumps(summary))
        self.assertEqual(receipts.plan_observation(treatment, None)["probe_purpose"], "probe_delayed")
        self.assertIsNone(receipts.plan_observation(None, {"learning_loop": {}}))

    async def test_a_planned_read_commits_one_fact_per_part_and_never_fails_the_lesson(self):
        context, plan = await self.plan()
        self.assertEqual(len(plan["learning_loop"]["items"]), 1)
        for _ in range(2):  # Reloads and resumes keep the first fact.
            async with self.sessions() as db:
                self.assertTrue(await receipts.record_plan_observation(db, self.treatment, context, plan,
                    client="iphone_pwa", level="hsk1", lesson_order=12, now=STAMP))
        async with self.sessions() as db:
            rows = (await db.scalars(select(Event).where(Event.event_name == PLAN_EVENT))).all()
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual((row.user_id, row.level, row.lesson_order, row.source), (self.treatment, "hsk1", 12, RUN_SOURCE))
        payload = json.loads(row.payload_json)
        self.assertEqual((payload["arm"], payload["treatment"], payload["client"]), ("treatment", "placed", "iphone_pwa"))
        self.assertEqual(payload["delivery_version"], "paced_words_v1")
        raw = row.payload_json
        for private in (plan["learning_loop"]["items"][0]["item_id"], "answer", "他是我同学", context.receipt_id):
            self.assertNotIn(private, raw)
        async with self.sessions() as db:
            report = await allocation_counts(db, since=STAMP - timedelta(days=1), now=STAMP + timedelta(days=1))
        self.assertEqual(report["treatment_delivery"]["plans"]["treatment"]["facts"], 1)
        self.assertEqual(report["treatment_delivery"]["plans"]["treatment"]["delivery"]["placed"], 1)
        # A storage failure is quiet and leaves the session usable.
        async with self.sessions() as db:
            with patch.object(CourseLearningLoopService, "_fact", side_effect=RuntimeError("storage")):
                self.assertFalse(await receipts.record_plan_observation(db, self.treatment, context, plan,
                    client="android", level="hsk1", lesson_order=12))
            self.assertEqual(await db.scalar(select(func.count()).select_from(Event)
                .where(Event.event_name == PLAN_EVENT)), 1)
        async with self.sessions() as db:
            self.assertFalse(await receipts.record_plan_observation(db, self.treatment, None, plan,
                client="android", level="hsk1", lesson_order=12))


class ClientLogPrivacyTests(unittest.IsolatedAsyncioTestCase):
    async def test_recognised_speech_and_urls_never_reach_the_log(self):
        import app.main as main
        transport = httpx.ASGITransport(app=main.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            with self.assertLogs(level=logging.WARNING) as logs:
                response = await client.post("/api/v3/clientlog", json={"event": "mic_result", "msg": "ok", "ctx": {
                    "mime": "audio/mp4", "size": 2048, "heard": "你好", "Heard": "谢谢", "url": "https://x/?t=1",
                    "token": "secret", "transcript": "nǐ hǎo"}})
        self.assertEqual(response.status_code, 200)
        line = "\n".join(logs.output)
        self.assertIn("audio/mp4", line)
        for private in ("你好", "谢谢", "https://x", "secret", "nǐ hǎo"):
            self.assertNotIn(private, line)


if __name__ == "__main__":
    unittest.main()
