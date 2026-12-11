"""Signed transports -> committed private receipt/facts -> existing Admin read."""
import json
import os
import unittest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from sqlalchemy import func, select

from app.api.course_exercise_receipts import create_course_exercise_receipts_router
from app.db.models.course_exercise_receipt import CourseExerciseReceipt as Receipt
from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.db.models.user import User
from app.services import course_exercise_receipt_service as receipts
from app.services.course_exercise_receipt_service import CourseExerciseReceiptService, LearningLoopModeCache
from app.services.course_learning_loop_service import CAPABILITY_HEADER, EXPERIMENT_ID, CourseLearningLoopService
from tests import test_analytics_platform_chain as fixtures
from tests.test_course_exercise_receipts import snapshot


@unittest.skipUnless(os.environ.get("ANALYTICS_TEST_DATABASE_URL"), "requires isolated local analytics PostgreSQL")
class ReceiptAdapterTests(unittest.IsolatedAsyncioTestCase):
    asyncTearDown = fixtures.CoursePlatformChainTests.asyncTearDown
    telegram_headers = fixtures.CoursePlatformChainTests.telegram_headers
    pwa_headers = fixtures.CoursePlatformChainTests.pwa_headers
    android_headers = fixtures.CoursePlatformChainTests.android_headers
    admin_read = fixtures.CoursePlatformChainTests.admin_read

    async def asyncSetUp(self):
        # Transport mechanics on a fixture probe; the frozen probe policy is
        # tested in ProbePolicyTests (SQLite and real PostgreSQL).
        policy = patch.object(receipts, "probe_admissible", AsyncMock(return_value=True))
        policy.start()
        self.addCleanup(policy.stop)
        await fixtures.CoursePlatformChainTests.asyncSetUp(self)
        cache = LearningLoopModeCache()
        self.learner.include_router(create_course_exercise_receipts_router(session_factory=self.sessions,
            settings_obj=self.settings, service_factory=lambda db: CourseExerciseReceiptService(db,
                mode_cache=cache, snapshot_loader=lambda **_: snapshot())))
        self.auth = [self.telegram_headers(), await self.pwa_headers(), await self.android_headers()]
        self.paths = ["/api/v3", "/api/v3/pwa", "/api/v3/android"]
        async with self.sessions() as db:
            service = CourseLearningLoopService(db)
            await service.save_settings(mode="ab", veto=False, now=datetime.now(timezone.utc))
            await db.commit()
        for uid, client in ((1, "telegram"), (2, "iphone_pwa"), (3, "android")):
            async with self.sessions() as db:
                await CourseLearningLoopService(db).resolve_map(await db.get(User, uid), client=client, capability=EXPERIMENT_ID)
                await db.commit()

    async def call(self, prefix, action, auth, payload):
        return await self.client.post(prefix + "/learning-loop/receipts/" + action,
            headers={**auth, CAPABILITY_HEADER: EXPERIMENT_ID}, json=payload)

    def body(self):
        return dict(request_id=str(uuid4()), level="hsk1", lesson_order=1, language="uz", item_id="greeting.1", purpose="probe_immediate")

    async def test_all_three_authenticated_transports_commit_before_disclosure_and_reach_admin(self):
        for prefix, auth in zip(self.paths, self.auth):
            body = self.body()
            result = await self.call(prefix, "issue", auth, body)
            self.assertEqual(result.status_code, 200, result.text)
            self.assertEqual(result.headers["cache-control"], "no-store")
            rid = result.json()["receipt"]["id"]
            self.assertNotIn("answer_index", result.text)
            async with self.sessions() as db:
                row = await db.get(Receipt, rid)
                self.assertIsNotNone(row)
                self.assertEqual(await db.scalar(select(func.count()).select_from(Event).where(Event.user_id == row.user_id,
                    Event.event_name == "learning_loop_receipt_issued")), 1)
            owned = dict(receipt_id=rid, purpose="probe_immediate")
            self.assertEqual((await self.call(prefix, "start", auth, owned)).status_code, 200)
            shown_body={**owned,"session_id":str(uuid4())}
            shown=await self.call(prefix,"shown",auth,shown_body)
            self.assertTrue(shown.json()["shown"],shown.text)
            self.assertEqual((await self.call(prefix,"shown",auth,shown_body)).json(),shown.json())
            answered = await self.call(prefix, "answer", auth, {**owned, "selected_index": 0})
            self.assertTrue(answered.json()["verified"], answered.text)
            retry = await self.call(prefix, "answer", auth, {**owned, "selected_index": 0})
            self.assertEqual(answered.json(), retry.json())
        report = await self.admin_read("overall", section="experiments")
        self.assertEqual(report["metrics"]["learning_loop"]["receipts"], dict(issued=3, started=3, shown=3, revealed=0, answered=3))
        self.assertIsNone(report["metrics"]["learning_loop"]["outcomes"]["analysis"])
        for private in ("greeting", "Salom", "receipt_private_explanation", "source_refs", "selected_index", "1001"):
            self.assertNotIn(private, json.dumps(report))

    async def test_role_audio_is_owner_bound_on_every_transport_and_absent_without_a_scene(self):
        # This probe has no presentation, so there is no line to voice; a foreign
        # owner or a missing proof never reaches the line lookup at all.
        for index, (prefix, auth) in enumerate(zip(self.paths, self.auth)):
            body = self.body()
            rid = (await self.call(prefix, "issue", auth, body)).json()["receipt"]["id"]
            owned = dict(receipt_id=rid, purpose="probe_immediate", part="turn", index=0)
            with patch("app.api.course_exercise_receipts.synthesize_chinese_mp3") as synthesize:
                response = await self.call(prefix, "audio", auth, owned)
                self.assertEqual(response.status_code, 404, response.text)
                self.assertEqual(response.json()["error"], "learning_loop_audio_unavailable")
                self.assertEqual(response.headers["cache-control"], "no-store")
                foreign = await self.call(prefix, "audio", self.auth[(index + 1) % 3], owned)
                self.assertGreaterEqual(foreign.status_code, 400)
                self.assertGreaterEqual((await self.call(prefix, "audio", {}, owned)).status_code, 400)
                synthesize.assert_not_called()

    async def test_identity_overrides_bad_csrf_bad_bearer_and_wrong_owner_never_get_a_key(self):
        for prefix in self.paths:
            self.assertGreaterEqual((await self.call(prefix, "issue", {}, self.body())).status_code, 400)
        self.assertEqual((await self.call(self.paths[1], "issue", {**self.auth[1], "X-HSK-PWA-CSRF": "wrong"}, self.body())).status_code, 403)
        for extra in ({"user_id": 1}, {"answer_index": 0}, {"arm": "treatment"}, {"key_exposed": True}):
            self.assertEqual((await self.call(self.paths[0], "issue", self.auth[0], {**self.body(), **extra})).status_code, 422)
        body = self.body()
        issued = await self.call(self.paths[0], "issue", self.auth[0], body)
        owned = dict(receipt_id=issued.json()["receipt"]["id"], purpose="probe_immediate")
        self.assertEqual((await self.call(self.paths[1], "reveal", self.auth[1], owned)).status_code, 404)
        self.assertEqual((await self.call(self.paths[0], "reveal", self.auth[0], owned)).status_code, 409)

    async def test_failed_commit_releases_no_question_or_key_and_rolls_back_receipt(self):
        from sqlalchemy.ext.asyncio import AsyncSession
        with patch.object(AsyncSession, "commit", side_effect=RuntimeError("private token/answer")):
            response = await self.call(self.paths[0], "issue", self.auth[0], self.body())
        self.assertFalse(response.json()["enabled"])
        self.assertNotIn("question", response.text)
        self.assertNotIn("private token", response.text)
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(Receipt)), 0)

    async def test_observations_on_every_transport_are_deduped_private_and_reach_admin(self):
        """4.2: signed transport -> committed passive fact -> PostgreSQL aggregate -> Admin."""
        from types import SimpleNamespace
        from app.services.course_lesson_plan_service import PlannedProbe
        rids, captured = [], []
        for index, (prefix, auth) in enumerate(zip(self.paths, self.auth)):
            rid = (await self.call(prefix, "issue", auth, self.body())).json()["receipt"]["id"]
            rids.append(rid)
            owned = dict(receipt_id=rid, purpose="probe_immediate")
            early = await self.call(prefix, "observe", auth, {**owned, "kind": "exit", "reason": "lesson_closed"})
            self.assertEqual(early.status_code, 409, early.text)
            self.assertEqual((await self.call(prefix, "start", auth, owned)).status_code, 200)
            for pending in (90_000, 0):  # A late outbox replay is the same fact.
                body = {**owned, "kind": "exit", "reason": "lesson_closed", "pending_ms": pending}
                captured.append(body)
                response = await self.call(prefix, "observe", auth, body)
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(response.headers["cache-control"], "no-store")
                self.assertEqual(response.json(), {"ok": True, "recorded": True})
            fallback = await self.call(prefix, "observe", auth, {**owned, "kind": "fallback", "reason": "answer_unavailable"})
            self.assertEqual(fallback.status_code, 200)
            foreign = await self.call(prefix, "observe", self.auth[(index + 1) % 3],
                                      {**owned, "kind": "fallback", "reason": "render_failed"})
            self.assertGreaterEqual(foreign.status_code, 400)  # never another owner's fact
            for bad in ({"kind": "exit", "reason": "role"}, {"kind": "audio", "reason": "role", "heard": "你好"},
                        {"kind": "exit", "reason": "lesson_closed", "pending_ms": 129_600_001}):
                self.assertEqual((await self.call(prefix, "observe", auth, {**owned, **bad})).status_code, 422)
        async with self.sessions() as db:
            rows = (await db.scalars(select(Event).where(Event.event_name == "learning_loop_receipt_exit"))).all()
            self.assertEqual(len(rows), 3)
            self.assertEqual({json.loads(row.payload_json)["pending"] for row in rows}, {"late"})
            self.assertEqual({json.loads(row.payload_json)["client"] for row in rows}, {"telegram", "iphone_pwa", "android"})
            probe = PlannedProbe("hsk1.greeting.probe.1", "probe_immediate", "hsk1", 1)
            for uid, treatment in ((1, True), (2, False)):
                self.assertTrue(await receipts.record_plan_observation(db, uid,
                    SimpleNamespace(probe=probe, treatment=treatment, language="uz"),
                    {"learning_loop": {"probe": {"item_id": probe.item_id}, "items": [], "non_delivery": "reserved_slots"}},
                    client="android", level="hsk1", lesson_order=1))
        report = await self.admin_read("overall", section="experiments")
        delivery = report["metrics"]["learning_loop"]["treatment_delivery"]
        self.assertEqual(delivery["observations"]["exit"], {"facts": 3, "accounts": 3,
                                                            "reasons": {"lesson_closed": 3, "app_closed": 0}})
        self.assertEqual(delivery["observations"]["fallback"]["reasons"]["answer_unavailable"], 3)
        self.assertEqual((delivery["late_observations"], delivery["unrecognized_facts"]), (3, 0))
        self.assertEqual(delivery["plans"]["treatment"]["delivery"]["reserved_slots"], 1)
        self.assertEqual(delivery["plans"]["control"]["probe"]["placed"], 1)
        raw = json.dumps(report, ensure_ascii=False)
        for private in rids + ["greeting", "Salom", "你好", "receipt_private_explanation", "1001"]:
            self.assertNotIn(private, raw)
        # The captured requests carried no answer, text, URL or identity.
        for body in captured:
            self.assertEqual(set(body), {"receipt_id", "purpose", "kind", "reason", "pending_ms"})
