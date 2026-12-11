"""Role voice for a Learning Loop line: the frozen receipt names text and voice.

The route takes a line position only. The service resolves the speaker role and
Chinese text from the owner's receipt (see test_course_exercise_receipts for the
disclosure rules), the DB session closes before any provider IO, and a provider
failure is optional media: the page keeps the text and its plain voice.
"""
import tempfile
import unittest
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.api import course_exercise_receipts as api
from app.services.course_exercise_receipt_service import ReceiptError
from app.services.tts_service import TTSUnavailable

PREFIXES = ("/api/v3", "/api/v3/pwa", "/api/v3/android")
SURFACES = ("telegram", "iphone_pwa", "android")


class LearningLoopAudioRouteTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        test = self
        self.open_sessions, self.lookups, self.line_error = 0, [], None
        self.folder = tempfile.TemporaryDirectory()
        self.clip = Path(self.folder.name) / "line.mp3"
        self.clip.write_bytes(b"ID3" + b"\x00" * 200)

        @asynccontextmanager
        async def sessions():
            test.open_sessions += 1
            try:
                yield SimpleNamespace()
            finally:
                test.open_sessions -= 1

        class Service:
            def __init__(self, session):
                pass

            async def audio_line(self, user, **values):
                test.lookups.append(values)
                if test.line_error:
                    raise test.line_error
                return "B", "没关系！"

        async def synthesize(text, *, speaker):
            # No DB connection is held across provider IO.
            test.assertEqual(test.open_sessions, 0)
            test.synthesized.append((speaker, text))
            if test.tts_error:
                raise test.tts_error
            return test.clip

        self.synthesized, self.tts_error = [], None
        app = FastAPI()
        app.include_router(api.create_course_exercise_receipts_router(
            session_factory=sessions, settings_obj=SimpleNamespace(), service_factory=Service))
        self.client = AsyncClient(transport=ASGITransport(app=app), base_url="https://hsk.test")
        self.patches = [patch.object(api, "authenticated_course_user", AsyncMock(return_value=SimpleNamespace(id=7))),
                        patch.object(api, "synthesize_chinese_mp3", synthesize)]
        for item in self.patches:
            item.start()

    async def asyncTearDown(self):
        for item in self.patches:
            item.stop()
        await self.client.aclose()
        self.folder.cleanup()

    async def post(self, prefix, **body):
        payload = {"receipt_id": str(uuid4()), "purpose": "formative", "part": "turn", **body}
        return await self.client.post(prefix + "/learning-loop/receipts/audio", json=payload)

    async def test_every_transport_speaks_the_frozen_line_in_its_role_voice_without_caching(self):
        for prefix, surface in zip(PREFIXES, SURFACES):
            with self.subTest(prefix=prefix):
                response = await self.post(prefix, part="continuation", index=1)
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(response.headers["content-type"], "audio/mpeg")
                self.assertEqual(response.headers["cache-control"], "no-store")
                self.assertEqual(response.content, self.clip.read_bytes())
                self.assertEqual(self.lookups[-1]["client"], surface)
                self.assertEqual((self.lookups[-1]["part"], self.lookups[-1]["index"]), ("continuation", 1))
        self.assertEqual(self.synthesized, [("B", "没关系！")] * 3)

    async def test_a_gemini_preset_clip_keeps_its_wav_codec(self):
        self.clip = Path(self.folder.name) / "line.wav"
        self.clip.write_bytes(b"RIFF" + b"\x00" * 200)
        response = await self.post("/api/v3/pwa", part="model")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers["content-type"], "audio/wav")
        self.assertEqual(response.content, self.clip.read_bytes())

    async def test_the_client_cannot_choose_text_voice_or_an_out_of_range_line(self):
        for body in ({"text": "你好"}, {"speaker": "A"}, {"voice": "Kore"}, {"part": "answer"},
                     {"index": 6}, {"index": -1}, {"index": "1"}):
            with self.subTest(body=body):
                response = await self.post("/api/v3", **body)
                self.assertEqual(response.status_code, 422)
        self.assertEqual(self.lookups, [])
        self.assertEqual(self.synthesized, [])

    async def test_withheld_or_foreign_lines_stop_before_any_provider_call(self):
        for error, status in ((ReceiptError("learning_loop_not_revealed"), 409),
                              (ReceiptError("learning_loop_receipt_not_found", 404), 404),
                              (ReceiptError("learning_loop_audio_unavailable", 404), 404)):
            with self.subTest(error=error.code):
                self.line_error = error
                response = await self.post("/api/v3/pwa", part="model")
                self.assertEqual(response.status_code, status)
                self.assertEqual(response.json(), {"ok": False, "error": error.code})
        self.assertEqual(self.synthesized, [])

    async def test_provider_failure_is_optional_media_and_a_server_fault_is_reported_without_text(self):
        self.tts_error = TTSUnavailable("speaker_audio_unavailable")
        with patch.object(api, "report_server_failure") as report:
            response = await self.post("/api/v3")
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json(), {"ok": False, "error": "learning_loop_audio_unavailable"})
            report.assert_not_called()
            self.tts_error, self.line_error = None, RuntimeError("private 没关系 token")
            response = await self.post("/api/v3/android")
            self.assertEqual(response.status_code, 503)
            self.assertNotIn("没关系", response.text)
            report.assert_called_once_with("lessons", "server_exception", "v3_loop_audio")
