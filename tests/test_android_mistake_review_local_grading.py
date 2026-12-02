"""NXT-001 3.7: the Android Mistakes review grades on the device.

The Android review start route passes `local_grading` to the shared service,
so each question carries its key (the same serializer the PWA uses). The
answer route accepts the device's verdict as `local_correct`, never uses it,
and logs only a disagreement. An older Android build that omits both fields
gets today's request contract.
"""

import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.api.android_features import create_android_features_router
from app.db.base import Base
from app.services import mistake_drill_bank as bank
from app.services import mistake_drill_factory as drills
from app.services.desktop_auth_service import DesktopAuthService
from app.services.mistake_target_resolver import _word_target

SESSION = "mistake-review:7:v1:android"


def _settings():
    return SimpleNamespace(
        BOT_USERNAME="pomp_test_bot",
        ANDROID_RELEASE_MANIFEST_URL="",
    )


class AndroidMistakeReviewLocalGradingTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:", poolclass=StaticPool)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        self.calls = []
        self.verdict = True
        question = drills.build_question(
            dict(_word_target(bank.lookup_word("你")), id=1, category="word"),
            "meaning_choice", language="uz", seed="android",
        )
        self.question = question
        outer = self

        class FakeMistakeService:
            def __init__(self, session):
                self.session = session

            async def start_review(self, actor, **kwargs):
                outer.calls.append(("start", actor, kwargs))
                public = drills.public_question(question, local_grading=kwargs.get("local_grading", False))
                return {"ok": True, "session": {"id": SESSION, "questions": [public]}}

            async def answer_review_question(self, actor, **kwargs):
                outer.calls.append(("answer", actor, kwargs))
                return {"ok": True, "correct": outer.verdict, "question_id": kwargs["question_id"]}

        app = FastAPI()
        app.include_router(
            create_android_features_router(
                session_factory=self.sessions,
                settings_obj=_settings(),
                mistake_service_factory=FakeMistakeService,
            )
        )
        self.auth = patch.object(
            DesktopAuthService,
            "authenticate",
            AsyncMock(return_value=SimpleNamespace(user=SimpleNamespace(telegram_id=4242))),
        )
        self.auth.start()
        self.addCleanup(self.auth.stop)
        self.client = AsyncClient(transport=ASGITransport(app=app), base_url="http://android.test")

    async def asyncTearDown(self):
        await self.client.aclose()
        await self.engine.dispose()

    def _headers(self):
        return {"Authorization": "Bearer token", "Content-Type": "application/json"}

    async def _start(self, **extra):
        return await self.client.post(
            "/api/v3/android/mistakes/review/start",
            headers=self._headers(),
            json={"access_ref": "ref-1", "category": "word", "formats": ["meaning_choice"],
                  "language": "uz", **extra},
        )

    async def test_local_grading_is_passed_to_the_service_and_the_question_carries_its_key(self):
        response = await self._start(local_grading=True)
        self.assertEqual(response.status_code, 200)
        kind, actor, kwargs = self.calls[0]
        self.assertEqual((kind, actor), ("start", 4242))
        self.assertIs(kwargs["local_grading"], True)
        self.assertEqual(kwargs["analytics_client"], "android")
        public = response.json()["session"]["questions"][0]
        self.assertEqual(public["key"]["answer_index"], self.question["answer_index"])
        self.assertNotIn("answer_index", public)

    async def test_an_older_build_without_the_field_gets_no_key(self):
        response = await self._start()
        self.assertEqual(response.status_code, 200)
        self.assertIs(self.calls[0][2]["local_grading"], False)
        self.assertNotIn("key", response.json()["session"]["questions"][0])

    async def test_local_grading_must_be_a_boolean(self):
        response = await self._start(local_grading={"yes": 1})
        self.assertEqual(response.status_code, 422)
        self.assertEqual(self.calls, [])

    async def test_the_device_verdict_is_never_used_and_a_mismatch_is_only_logged(self):
        self.verdict = False
        with self.assertLogs("app.services.mistake_drill_factory", level="WARNING") as logged:
            response = await self.client.post(
                "/api/v3/android/mistakes/review/answer",
                headers=self._headers(),
                json={"session_id": SESSION, "question_id": "q-1", "selected_index": 0,
                      "local_correct": True},
            )
        self.assertEqual(response.status_code, 200)
        self.assertIs(response.json()["correct"], False)
        _, _, kwargs = self.calls[0]
        self.assertNotIn("local_correct", kwargs)
        self.assertEqual(kwargs["selected_index"], 0)
        self.assertIn("Local grading mismatch (android, mistakes): q-1", logged.output[0])

    async def test_an_answer_without_the_device_verdict_keeps_todays_contract(self):
        with patch.object(drills, "log_local_grading_mismatch", wraps=drills.log_local_grading_mismatch) as log:
            response = await self.client.post(
                "/api/v3/android/mistakes/review/answer",
                headers=self._headers(),
                json={"session_id": SESSION, "question_id": "q-1", "selected_tokens": ["我", "是"]},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.calls[0][2]["selected_index"], ["我", "是"])
        self.assertIsNone(log.call_args.args[3])


if __name__ == "__main__":
    unittest.main()
