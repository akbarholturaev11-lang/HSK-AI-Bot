"""Qwen Live over a real local WebSocket that plays the provider's side.

These prove our half of the protocol only; the real service needs the owner's key.
"""
import asyncio
import base64
import json
import unittest
from types import SimpleNamespace

from google.genai import types
from websockets.asyncio.server import serve

from app.services.ai_usage_budget_service import MODEL_PRICING_USD_PER_1M
from app.services.android_live_voice_service import live_voice_available, live_voice_model
from app.services.qwen_live_service import QwenLiveError, connect_qwen_live

MODEL = "qwen-audio-3.1-realtime-flash"
SOUND = base64.b64encode(b"\x01\x00" * 4).decode()


def _item(language="uz"):
    return SimpleNamespace(
        role="friend", level="hsk1", language=language, voice="female",
        target_words=[], plan_json={}, history=[], live_resumption_handle=None,
    )


class QwenLiveSessionTests(unittest.IsolatedAsyncioTestCase):
    async def _run(self, script, *, act=None, first=({"type": "session.created"}, {"type": "session.updated"})):
        """Play `script` after the setup and return (request, received, replies)."""
        received, replies, request = [], [], {}
        acted = asyncio.Event()

        async def provider(socket):
            request.update(path=socket.request.path, key=socket.request.headers["Authorization"])
            received.append(json.loads(await socket.recv()))
            for event in first:
                await socket.send(json.dumps(event))
            for event in script:
                if event == "client acts":
                    await acted.wait()
                    continue
                await socket.send(json.dumps(event))
            if act is not None:
                try:
                    async with asyncio.timeout(0.2):
                        async for message in socket:
                            received.append(json.loads(message))
                except TimeoutError:
                    pass

        async with serve(provider, "127.0.0.1", 0) as server:
            port = server.sockets[0].getsockname()[1]
            settings = SimpleNamespace(
                QWEN_API_KEY="test-only", QWEN_LIVE_MODEL=MODEL,
                QWEN_REALTIME_URL=f"ws://127.0.0.1:{port}/api-ws/v1/realtime",
            )
            async with connect_qwen_live(settings, _item()) as session:
                async def read():
                    async for reply in session.receive():
                        replies.append(reply)

                reader = asyncio.create_task(read())
                if act is not None:
                    while script and not replies:
                        await asyncio.sleep(0.001)
                    await act(session)
                    acted.set()
                await reader
        return request, received, replies

    @staticmethod
    def _seen(replies):
        out = []
        for reply in replies:
            content = reply.server_content
            for name in ("input_transcription", "output_transcription"):
                if getattr(content, name, None):
                    out.append((name, getattr(content, name).text))
            if getattr(content, "model_turn", None):
                out.append(("sound", content.model_turn.parts[0].inline_data.data))
            out += [(flag, True) for flag in ("interrupted", "turn_complete") if getattr(content, flag, False)]
        return out

    async def test_setup_sends_the_model_key_language_and_audio_shape(self):
        request, received, _ = await self._run([])
        self.assertEqual(request, {"path": f"/api-ws/v1/realtime?model={MODEL}", "key": "Bearer test-only"})
        self.assertEqual(received[0]["type"], "session.update")
        session = received[0]["session"]
        self.assertEqual((session["input_audio_format"], session["output_audio_format"]), ("pcm", "pcm"))
        self.assertEqual(session["modalities"], ["text", "audio"])
        self.assertIn("Uzbek", session["instructions"])

    async def test_a_refused_setup_reports_only_the_code(self):
        with self.assertRaises(QwenLiveError) as raised:
            await self._run([], first=[{"type": "error", "error": {"code": "InvalidApiKey", "message": "sk-secret"}}])
        self.assertEqual(str(raised.exception), "InvalidApiKey")

    async def test_a_turn_streams_words_sound_and_usage(self):
        _, _, replies = await self._run([
            {"type": "input_audio_buffer.speech_started", "item_id": "u1"},
            {"type": "conversation.item.input_audio_transcription.delta", "item_id": "u1", "text": "我", "stash": "作天"},
            {"type": "conversation.item.input_audio_transcription.completed", "item_id": "u1", "transcript": "我昨天去"},
            {"type": "response.created", "response": {"id": "r1"}},
            {"type": "response.audio_transcript.delta", "delta": "Siz"},
            {"type": "response.audio.delta", "delta": SOUND},
            {"type": "response.done", "response": {"usage": {"input_tokens": 90, "output_tokens": 30, "total_tokens": 120}}},
            # A late correction of an answered line must not open a new turn.
            {"type": "conversation.item.input_audio_transcription.completed", "item_id": "u1", "transcript": "我昨天去"},
        ])
        self.assertEqual(self._seen(replies), [
            ("interrupted", True), ("input_transcription", "我作天"), ("input_transcription", "我昨天去"),
            ("output_transcription", "Siz"), ("sound", SOUND), ("turn_complete", True),
        ])
        self.assertTrue(replies[1].server_content.input_transcription.whole)
        usage = replies[-1].usage_metadata
        self.assertEqual((usage.input_token_count, usage.output_token_count, usage.total_token_count), (90, 30, 120))

    async def test_speaking_over_a_reply_drops_its_rest_but_not_the_new_words(self):
        _, _, replies = await self._run([
            {"type": "conversation.item.input_audio_transcription.completed", "item_id": "u1", "transcript": "你好"},
            {"type": "response.created"},
            {"type": "response.audio_transcript.delta", "delta": "你好，"},
            {"type": "input_audio_buffer.speech_started", "item_id": "u2"},
            {"type": "response.audio_transcript.delta", "delta": "今天"},
            {"type": "response.audio.delta", "delta": SOUND},
            {"type": "conversation.item.input_audio_transcription.delta", "item_id": "u2", "text": "等", "stash": ""},
            {"type": "response.done", "response": {"status": "cancelled"}},
            {"type": "conversation.item.input_audio_transcription.completed", "item_id": "u2", "transcript": "等一下"},
        ])
        self.assertEqual(self._seen(replies), [
            ("input_transcription", "你好"), ("output_transcription", "你好，"), ("interrupted", True),
            ("input_transcription", "等"), ("turn_complete", True), ("input_transcription", "等一下"),
        ])

    async def test_a_pause_inside_a_line_keeps_both_halves_in_one_turn(self):
        _, _, replies = await self._run([
            {"type": "conversation.item.input_audio_transcription.completed", "item_id": "u1", "transcript": "我想"},
            {"type": "response.created"},
            {"type": "input_audio_buffer.speech_started", "item_id": "u2"},
            {"type": "response.done", "response": {"usage": {"input_tokens": 5}}},
            {"type": "conversation.item.input_audio_transcription.completed", "item_id": "u2", "transcript": "喝茶"},
        ])
        self.assertEqual(self._seen(replies), [
            ("input_transcription", "我想"), ("interrupted", True), ("input_transcription", "我想 喝茶"),
        ])

    async def test_microphone_and_typed_text_reach_the_provider(self):
        async def act(session):
            await session.send_realtime_input(audio=types.Blob(data=b"\x01\x00", mime_type="audio/pcm;rate=16000"))
            await session.send_realtime_input(text="这个怎么说？")

        _, received, _ = await self._run([
            {"type": "response.created"}, {"type": "response.audio_transcript.delta", "delta": "你好"},
            "client acts",
        ], act=act)
        self.assertEqual([event["type"] for event in received[1:]], [
            "input_audio_buffer.append", "response.cancel", "conversation.item.create", "response.create",
        ])
        self.assertEqual(base64.b64decode(received[1]["audio"]), b"\x01\x00")
        self.assertEqual(received[3]["item"]["content"], [{"type": "input_text", "text": "这个怎么说？"}])

    async def test_only_a_rejected_request_leaves_the_call_open(self):
        rejected = {"type": "error", "error": {"type": "invalid_request_error", "code": "no_active_response"}}
        with self.assertLogs("app.services.qwen_live_service", "WARNING"):
            _, _, replies = await self._run([rejected, {"type": "input_audio_buffer.speech_started"}])
        self.assertEqual(self._seen(replies), [("interrupted", True)])
        with self.assertRaises(QwenLiveError):
            await self._run([{"type": "error", "error": {"type": "server_error", "code": "Throttling"}}])


class QwenLiveChoiceTests(unittest.TestCase):
    def _settings(self, **overrides):
        values = {
            "ANDROID_VOICE_LIVE_ENABLED": True, "ANDROID_VOICE_LIVE_ALLOWED_USERS": "*",
            "ANDROID_VOICE_LIVE_MODEL": "gemini-3.8-live", "ANDROID_VOICE_LIVE_SESSION_BUDGET_USD": 0.15,
            "GEMINI_API_KEY": "test-only", "QWEN_API_KEY": "test-only", "QWEN_LIVE_MODEL": MODEL,
            "QWEN_REALTIME_URL": "wss://workspace.example.com/api-ws/v1/realtime", "QWEN_LIVE_ALLOWED_USERS": "4242",
        }
        return SimpleNamespace(**{**values, **overrides})

    def test_only_listed_learners_get_qwen(self):
        self.assertEqual(live_voice_model(self._settings(), 4242), MODEL)
        self.assertEqual(live_voice_model(self._settings(), 7), "gemini-3.8-live")
        self.assertEqual(live_voice_model(self._settings(QWEN_LIVE_ALLOWED_USERS="*"), 7), MODEL)

    def test_the_shipped_defaults_keep_everyone_on_gemini(self):
        from app.config import Settings

        fields = Settings.model_fields
        shipped = {name: fields[name].default for name in fields if name.startswith("QWEN_")}
        self.assertEqual(shipped, {
            "QWEN_API_KEY": "", "QWEN_REALTIME_URL": "", "QWEN_LIVE_MODEL": MODEL, "QWEN_LIVE_ALLOWED_USERS": "",
        })
        self.assertEqual(live_voice_model(self._settings(**shipped), 4242), "gemini-3.8-live")

    def test_an_unfinished_or_unpriced_setup_stays_on_gemini(self):
        self.assertIn(MODEL, MODEL_PRICING_USD_PER_1M)
        for override in (
            {"QWEN_API_KEY": ""}, {"QWEN_REALTIME_URL": ""}, {"QWEN_REALTIME_URL": "ws://workspace.example.com"},
            {"QWEN_LIVE_MODEL": "qwen-audio-9-realtime"}, {"QWEN_LIVE_ALLOWED_USERS": "4242,nope"},
        ):
            with self.subTest(override=override):
                self.assertEqual(live_voice_model(self._settings(**override), 4242), "gemini-3.8-live")

    def test_qwen_never_opens_live_that_the_live_switch_keeps_closed(self):
        self.assertFalse(live_voice_available(self._settings(ANDROID_VOICE_LIVE_ENABLED=False), 4242))


if __name__ == "__main__":
    unittest.main()
