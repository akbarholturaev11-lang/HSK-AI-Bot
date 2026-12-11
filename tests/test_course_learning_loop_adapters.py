"""Signed Telegram / cookie+CSRF / bearer -> PostgreSQL -> Admin read."""
import json
import os
import unittest
from datetime import datetime, timezone

from sqlalchemy import select

import app.main as main
from app.db.models.course_miniapp_event import CourseMiniAppEvent as Event
from app.services.course_learning_loop_service import (
    ASSIGNED_EVENT, CAPABILITY_HEADER, EXPERIMENT_ID, CourseLearningLoopService,
)
from tests import test_analytics_platform_chain as fixtures


@unittest.skipUnless(os.environ.get("ANALYTICS_TEST_DATABASE_URL"), "requires isolated analytics PostgreSQL")
class LearningLoopAdapterTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.CoursePlatformChainTests.asyncSetUp
    asyncTearDown = fixtures.CoursePlatformChainTests.asyncTearDown
    telegram_headers = fixtures.CoursePlatformChainTests.telegram_headers
    pwa_headers = fixtures.CoursePlatformChainTests.pwa_headers
    android_headers = fixtures.CoursePlatformChainTests.android_headers
    admin_read = fixtures.CoursePlatformChainTests.admin_read

    async def test_authenticated_map_enrollment_is_committed_before_admin_projection(self):
        self.learner.add_api_route("/api/v3/map", main.v3_course_map, methods=["GET"])
        self.learner.add_api_route("/api/v3/pwa/map", main.pwa_course_map, methods=["POST"])
        async with self.sessions() as db:
            await CourseLearningLoopService(db).save_settings(mode="ab", veto=False,
                                                              now=datetime.now(timezone.utc))
            await db.commit()
        headers = [self.telegram_headers(), await self.pwa_headers(), await self.android_headers()]
        for (method, path), auth in zip([
                ("GET", "/api/v3/map"), ("POST", "/api/v3/pwa/map"),
                ("GET", "/api/v3/android/course/map")], headers):
            old = await self.client.request(method, path, headers=auth)
            self.assertEqual(old.status_code, 200, old.text[:400])
            self.assertNotIn("learning_loop", old.json())
            response = await self.client.request(method, path, headers={**auth, CAPABILITY_HEADER: EXPERIMENT_ID})
            self.assertEqual(response.status_code, 200, response.text[:400])
            result = response.json()["learning_loop"]
            self.assertFalse(result["treatment_available"])
            self.assertEqual(response.json()["units"], old.json()["units"])
        async with self.sessions() as db:
            rows = (await db.scalars(select(Event).where(Event.event_name == ASSIGNED_EVENT))).all()
            self.assertEqual({row.user_id for row in rows}, {1, 2, 3})
            self.assertEqual({json.loads(row.payload_json)["client"] for row in rows},
                             {"telegram", "iphone_pwa", "android"})
        report = await self.admin_read("overall", section="experiments")
        metrics = report["metrics"]["learning_loop"]
        self.assertEqual(metrics["assigned_accounts"], 3)
        self.assertEqual(metrics["assignment_facts"], 3)
        self.assertIsNone(metrics["outcomes"]["analysis"])
        self.assertEqual(metrics["treatment_delivery"]["plans"]["treatment"]["facts"], 0)  # a map read plans nothing
        for private in ("Synthetic", "ab_enrolled_at", "payload_json", "7001"):
            self.assertNotIn(private, json.dumps(report))

    async def test_capability_is_not_authentication_or_an_owner_override(self):
        self.learner.add_api_route("/api/v3/map", main.v3_course_map, methods=["GET"])
        self.learner.add_api_route("/api/v3/pwa/map", main.pwa_course_map, methods=["POST"])
        async with self.sessions() as db:
            await CourseLearningLoopService(db).save_settings(mode="ab", veto=False,
                                                              now=datetime.now(timezone.utc))
            await db.commit()
        for method, path in [("GET", "/api/v3/map"), ("POST", "/api/v3/pwa/map"),
                             ("GET", "/api/v3/android/course/map")]:
            result = await self.client.request(method, path, headers={CAPABILITY_HEADER: EXPERIMENT_ID},
                                               params={"user_id": 1, "arm": "treatment"})
            self.assertGreaterEqual(result.status_code, 400)
        async with self.sessions() as db:
            self.assertEqual((await db.scalars(select(Event).where(Event.event_name == ASSIGNED_EVENT))).all(), [])
