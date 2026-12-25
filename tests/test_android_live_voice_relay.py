"""Exercise the WebSocket relay with the pinned SDK's real per-turn iterator."""
import asyncio
import json
import threading
import time
import unittest
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from google.genai.live import AsyncSession

from app.api.android_live_voice import create_android_live_voice_router
from app.services.android_live_voice_service import connect_gemini_live
from app.services.qwen_live_service import QwenLiveSession
from app.services.voice_practice_service import VoicePracticeError


class LiveChineseTranscriptionConfigTests(unittest.IsolatedAsyncioTestCase):
    async def test_sdk_sends_chinese_input_hint_for_each_explanation_language(self):
        """Exercise the pinned SDK's real Developer API setup serialization."""
        for language, language_name in (("uz", "Uzbek"), ("ru", "Russian"), ("tj", "Tajik")):
            with self.subTest(language=language):
                messages = []

                async def send(message):
                    messages.append(json.loads(message))

                @asynccontextmanager
                async def websocket(*args, **kwargs):
                    yield SimpleNamespace(
                        send=send,
                        recv=AsyncMock(return_value='{"setupComplete": {}}'),
                    )

                settings = SimpleNamespace(
                    GEMINI_API_KEY="test-only",
                    ANDROID_VOICE_LIVE_MODEL="gemini-3.8-live",
                )
                item = SimpleNamespace(
                    role="friend", level="hsk1", language=language, voice="female",
                    target_words=[], plan_json={}, history=[], live_resumption_handle=None,
                )
                with patch("google.genai.live.ws_connect", websocket):
                    async with connect_gemini_live(settings, item):
                        pass

                setup = messages[0]["setup"]
                self.assertEqual(setup["model"], "models/gemini-3.8-live")
                # SDK 2.15 emits the original proto field name here. ProtoJSON
                # accepts it as well as its languageCodes JSON alias.
                self.assertEqual(setup["inputAudioTranscription"], {"language_codes": ["zh-CN"]})
                # Chinese audio and the account's explanation language remain distinct.
                self.assertEqual(setup["outputAudioTranscription"], {})
                self.assertIn(language_name, str(setup["systemInstruction"]))


def _message(heard=None, said=None, audio=b"", interrupted=False, done=False, tokens=None):
    """One provider message in the SDK's shape."""
    return SimpleNamespace(
        session_resumption_update=None,
        usage_metadata=SimpleNamespace(prompt_token_count=tokens, response_token_count=tokens) if tokens else None,
        server_content=SimpleNamespace(
            input_transcription=SimpleNamespace(text=heard) if heard else None,
            output_transcription=SimpleNamespace(text=said) if said else None,
            interrupted=interrupted, turn_complete=done,
            model_turn=SimpleNamespace(parts=[SimpleNamespace(inline_data=SimpleNamespace(data=audio))]) if audio else None,
        ),
    )


SOUND = b"\x00\x00" * 10


class _Provider:
    # Use the SDK implementation: receive() breaks on turn_complete.
    receive = AsyncSession.receive

    def __init__(self, messages):
        self.messages = list(messages)
        self.sent = []

    async def _receive(self):
        await asyncio.sleep(0)
        if self.messages and self.messages[0] == "wait for typed text":
            while not any("text" in item for item in self.sent):
                await asyncio.sleep(0.001)
            self.messages.pop(0)
        if self.messages:
            return self.messages.pop(0)
        await asyncio.Event().wait()

    async def send_realtime_input(self, **kwargs):
        self.sent.append(kwargs)


def _turns(count):
    return [
        _message(heard=f"你好{index}", said="你好吗？", audio=SOUND, done=True, tokens=10)
        for index in range(count)
    ]


class AndroidLiveVoiceRelayTests(unittest.TestCase):
    def _client(self, *, turns=8, messages=None, cost_per_turn=0.001, started_seconds_ago=0,
                provider_error=None, check=None, provider=None, **settings_overrides):
        settings = SimpleNamespace(
            ANDROID_VOICE_LIVE_ENABLED=True,
            ANDROID_VOICE_LIVE_ALLOWED_USERS="4242",
            ANDROID_VOICE_LIVE_MODEL="gemini-3.8-live",
            ANDROID_VOICE_LIVE_SESSION_BUDGET_USD=0.15,
            ANDROID_VOICE_LIVE_MAX_SECONDS=180,
            GEMINI_API_KEY="test-only", GEMINI_BILLING_TIER="paid", **settings_overrides,
        )
        item = SimpleNamespace(
            id="session-live", user_telegram_id=4242, mode="live", role="friend",
            level="hsk1", language="uz", voice="female", target_words=[],
            plan_json={}, history=[], live_resumption_handle=None,
            live_started_at=datetime.now(timezone.utc) - timedelta(seconds=started_seconds_ago),
        )
        db = SimpleNamespace(commit=AsyncMock(), execute=AsyncMock(return_value=SimpleNamespace(
            rowcount=1, scalar_one_or_none=lambda: item,
        )))

        @asynccontextmanager
        async def session_factory():
            yield db

        provider = provider or _Provider(_turns(turns) if messages is None else messages)

        @asynccontextmanager
        async def connector(settings_obj, live_item):
            if provider_error is not None:
                raise provider_error
            yield provider

        recorded = []

        async def save_turn(telegram_id, **kwargs):
            if check is not None:
                await check(kwargs)
            recorded.append(kwargs)
            return {
                "turn_count": len(recorded), "max_dialogs": 0,
                "session_should_end": False,
                "session_cost_usd": len(recorded) * cost_per_turn,
                "transcription": kwargs["transcription"],
                "chinese_reply": kwargs["assistant_text"],
            }

        async def save_cost(telegram_id, **kwargs):
            self.costs.append(kwargs["provider_usage"])
            return {"session_cost_usd": 0.0}

        self.costs = []
        app = FastAPI()
        app.include_router(create_android_live_voice_router(
            session_factory=session_factory, settings_obj=settings,
            voice_service_factory=lambda session: SimpleNamespace(
                process_live_turn=save_turn, record_live_usage=save_cost,
            ),
            provider_connector=connector,
        ))
        return TestClient(app), recorded

    def _authenticate(self):
        return patch("app.api.android_live_voice.DesktopAuthService.authenticate", AsyncMock(
            return_value=SimpleNamespace(user=SimpleNamespace(telegram_id=4242)),
        ))

    def _call(self, client):
        return client.websocket_connect(
            "/api/v3/android/voice/live?session_id=session-live",
            headers={"Authorization": "Bearer test-token"},
        )

    @staticmethod
    def _until(socket, kind, count=1):
        """Every event up to and including the count-th one of this kind."""
        events = []
        while sum(event["type"] == kind for event in events) < count:
            events.append(socket.receive_json())
        return events

    def test_one_connection_streams_and_saves_eight_turns_then_accepts_stop(self):
        client, recorded = self._client()
        with self._authenticate(), client, client.websocket_connect(
            "/api/v3/android/voice/live?session_id=session-live",
            headers={"Authorization": "Bearer test-token"},
        ) as socket:
            ready = socket.receive_json()
            self.assertEqual(ready["max_dialogs"], 0)
            self.assertGreater(ready["max_seconds"], 0)
            self.assertLessEqual(ready["max_seconds"], 180)
            events = self._until(socket, "turn_complete", 8)
            self.assertEqual(sum(event["type"] == "audio" for event in events), 8)
            checks = [event for event in events if event["type"] == "turn_complete"]
            self.assertEqual([check["turn"] for check in checks], list(range(1, 9)))
            self.assertEqual([check["turn_count"] for check in checks], list(range(1, 9)))
            self.assertFalse(any(check["session_should_end"] for check in checks))
            socket.send_json({"type": "stop"})
            self.assertEqual(socket.receive()["type"], "websocket.close")
        self.assertEqual(len(recorded), 8)
        self.assertTrue(all(turn["provider_usage"] is not None for turn in recorded))

    def test_session_budget_still_closes_the_connection(self):
        client, recorded = self._client(cost_per_turn=0.08)
        with self._authenticate(), client, client.websocket_connect(
            "/api/v3/android/voice/live?session_id=session-live",
            headers={"Authorization": "Bearer test-token"},
        ) as socket:
            self.assertEqual(socket.receive_json()["type"], "ready")
            events = self._until(socket, "budget_limit")
            self.assertEqual([event["turn"] for event in events if event["type"] == "turn_complete"], [1, 2])
            self.assertEqual(socket.receive()["type"], "websocket.close")
        self.assertEqual(len(recorded), 2)

    def test_unexpected_provider_failure_keeps_close_and_reports_safe_site(self):
        client, recorded = self._client(provider_error=RuntimeError("fixture provider outage"))
        with self._authenticate(), patch("app.services.monitoring.backend.report_server_failure") as report, \
                client, client.websocket_connect(
                    "/api/v3/android/voice/live?session_id=session-live",
                    headers={"Authorization": "Bearer test-token"},
                ) as socket:
            self.assertEqual(socket.receive_json(), {"type": "error", "code": "live_voice_unavailable"})
            self.assertEqual(socket.receive()["code"], 1011)
        report.assert_called_once_with("voice_practice", "server_exception", "android_voice_live", "android")
        self.assertFalse(recorded)

    def test_elapsed_session_time_still_closes_a_quiet_connection(self):
        client, recorded = self._client(turns=0, started_seconds_ago=177)
        with self._authenticate(), client, client.websocket_connect(
            "/api/v3/android/voice/live?session_id=session-live",
            headers={"Authorization": "Bearer test-token"},
        ) as socket:
            ready = socket.receive_json()
            self.assertGreater(ready["max_seconds"], 0)
            self.assertLessEqual(ready["max_seconds"], 3)
            self.assertEqual(socket.receive_json()["type"], "time_limit")
            self.assertEqual(socket.receive()["type"], "websocket.close")
        self.assertFalse(recorded)

    def test_words_and_the_next_reply_never_wait_for_the_check_of_the_last_turn(self):
        release = threading.Event()

        async def slow_check(turn):
            while not release.is_set():
                await asyncio.sleep(0.001)

        client, recorded = self._client(check=slow_check, messages=[
            _message(heard="我昨天"), _message(heard="去了"),
            _message(said="你去"), _message(said="哪儿了？", audio=SOUND), _message(done=True, tokens=10),
            _message(heard="学校"), _message(said="好！", audio=SOUND, done=True, tokens=10),
        ])
        with self._authenticate(), client, self._call(client) as socket:
            self.assertEqual(socket.receive_json()["type"], "ready")
            # The second reply is heard although the first is still being checked.
            events = self._until(socket, "audio", 2) + [socket.receive_json()]
            self.assertFalse(recorded)
            release.set()
            checks = self._until(socket, "turn_complete", 2)
            socket.send_json({"type": "stop"})
            socket.receive()
        words = [
            (event["type"], event["turn"], event["text"], event.get("final"))
            for event in events if event["type"] != "audio"
        ]
        self.assertEqual(words, [
            ("user_text", 1, "我昨天", None), ("user_text", 1, "我昨天去了", None),
            ("ai_text", 1, "你去", False), ("ai_text", 1, "你去哪儿了？", False),
            ("ai_text", 1, "你去哪儿了？", True),
            ("user_text", 2, "学校", None), ("ai_text", 2, "好！", False), ("ai_text", 2, "好！", True),
        ])
        self.assertEqual([(check["turn"], check["transcription"]) for check in checks],
                         [(1, "我昨天去了"), (2, "学校")])

    def test_an_interrupted_reply_keeps_its_words_cost_and_the_next_words(self):
        client, recorded = self._client(messages=[
            _message(heard="你好"), _message(said="你好，今天", audio=SOUND),
            _message(interrupted=True),
            # The learner's next words overtake the end of the cut-off reply.
            _message(heard="等一下"), _message(done=True, tokens=7),
            _message(said="好的。", audio=SOUND, done=True, tokens=9),
        ])
        with self._authenticate(), client, self._call(client) as socket:
            events = self._until(socket, "turn_complete", 2)
            socket.send_json({"type": "stop"})
            socket.receive()
        self.assertEqual(sum(event["type"] == "interrupted" for event in events), 1)
        self.assertEqual(
            [(turn["transcription"], turn["assistant_text"], turn["provider_usage"].prompt_tokens) for turn in recorded],
            [("你好", "你好，今天", 7), ("等一下", "好的。", 9)],
        )

    def test_a_turn_without_words_costs_money_but_is_not_a_dialogue_turn(self):
        client, recorded = self._client(messages=[
            _message(said="你好！", audio=SOUND, done=True, tokens=12), *_turns(1),
        ])
        with self._authenticate(), client, self._call(client) as socket:
            events = self._until(socket, "turn_complete")
            socket.send_json({"type": "stop"})
            socket.receive()
        self.assertEqual(events[-1]["turn"], 2)
        self.assertEqual(len(recorded), 1)
        self.assertEqual([cost.prompt_tokens for cost in self.costs], [12])

    def test_a_typed_line_belongs_to_the_turn_that_answers_it(self):
        client, recorded = self._client(messages=[
            *_turns(1), "wait for typed text", _message(said="很好！", audio=SOUND, done=True, tokens=10),
        ])
        with self._authenticate(), client, self._call(client) as socket:
            self._until(socket, "turn_complete")
            socket.send_json({"type": "text", "text": " 我不忙 "})
            events = self._until(socket, "turn_complete")
            socket.send_json({"type": "stop"})
            socket.receive()
        self.assertEqual(events[0], {"type": "user_text", "turn": 2, "text": "我不忙"})
        self.assertEqual((events[-1]["turn"], recorded[1]["transcription"]), (2, "我不忙"))

    def test_a_qwen_call_keeps_the_same_events_and_is_counted_under_its_own_model(self):
        class Socket:
            """Alibaba's documented events for two turns, the first one interrupted."""

            async def __aiter__(self):
                for event in (
                    {"type": "conversation.item.input_audio_transcription.delta", "item_id": "a", "text": "我", "stash": "作"},
                    {"type": "conversation.item.input_audio_transcription.completed", "item_id": "a", "transcript": "我昨天去"},
                    {"type": "response.created"},
                    {"type": "response.audio_transcript.delta", "delta": "Нужно"},
                    {"type": "response.audio_transcript.delta", "delta": " «了»"},
                    {"type": "input_audio_buffer.speech_started"},
                    {"type": "conversation.item.input_audio_transcription.delta", "item_id": "b", "text": "好", "stash": ""},
                    {"type": "response.done", "response": {"usage": {"input_tokens": 40, "output_tokens": 5}}},
                    {"type": "response.created"},
                    {"type": "response.audio_transcript.delta", "delta": "很好！"},
                    {"type": "response.done", "response": {"usage": {"input_tokens": 60, "output_tokens": 9}}},
                ):
                    yield json.dumps(event)
                await asyncio.Event().wait()

        model = "qwen-audio-3.1-realtime-flash"
        client, recorded = self._client(
            provider=QwenLiveSession(Socket()), QWEN_API_KEY="test-only", QWEN_LIVE_MODEL=model,
            QWEN_REALTIME_URL="wss://workspace.example.com/api-ws/v1/realtime", QWEN_LIVE_ALLOWED_USERS="4242",
        )
        with self._authenticate(), client, self._call(client) as socket:
            events = self._until(socket, "turn_complete", 2)
            socket.send_json({"type": "stop"})
            socket.receive()
        self.assertEqual(
            [event["text"] for event in events if event["type"] == "user_text"], ["我作", "我昨天去", "好"],
        )
        self.assertEqual([
            (turn["transcription"], turn["assistant_text"], turn["provider_usage"].model,
             turn["provider_usage"].prompt_tokens, turn["provider_usage"].completion_tokens)
            for turn in recorded
        ], [("我昨天去", "Нужно «了»", model, 40, 5), ("好", "很好！", model, 60, 9)])

    def test_an_explanation_in_the_learners_language_keeps_its_spaces(self):
        client, recorded = self._client(messages=[
            _message(heard="我昨天去"), _message(said="Siz"), _message(said=" 了 ni"), _message(said=" unutdin"),
            _message(said="ngiz."), _message(said=" 我昨天去了。", audio=SOUND, done=True, tokens=10),
        ])
        with self._authenticate(), client, self._call(client) as socket:
            self._until(socket, "turn_complete")
            socket.send_json({"type": "stop"})
            socket.receive()
        self.assertEqual(recorded[0]["assistant_text"], "Siz 了 ni unutdinngiz. 我昨天去了。")

    def test_access_lost_during_the_call_ends_it_with_the_reason(self):
        async def refuse(turn):
            raise VoicePracticeError("ai_budget_cooldown", "Budget used.", 403)

        client, recorded = self._client(check=refuse)
        with self._authenticate(), client, self._call(client) as socket:
            self.assertEqual(self._until(socket, "error")[-1]["code"], "ai_budget_cooldown")
            self.assertEqual(socket.receive()["code"], 1008)
        self.assertFalse(recorded)

    def test_the_last_turn_is_stored_after_the_learner_hangs_up(self):
        async def slow_check(turn):
            await asyncio.sleep(0.2)

        client, recorded = self._client(turns=1, check=slow_check)
        with self._authenticate(), client, self._call(client) as socket:
            self._until(socket, "audio")
            socket.close()
            # Leaving the block would stop the test server's own task.
            for _ in range(200):
                if recorded:
                    break
                time.sleep(0.01)
        self.assertEqual([turn["transcription"] for turn in recorded], ["你好0"])

    def test_each_call_leaves_one_log_line_without_ids_or_words(self):
        client, _ = self._client(turns=2)
        with self._authenticate(), client, self.assertLogs("app.api.android_live_voice", "WARNING") as logs:
            with self._call(client) as socket:
                self._until(socket, "turn_complete", 2)
                socket.send_json({"type": "stop"})
                socket.receive()
        self.assertEqual(len(logs.records), 1)
        line = logs.records[0].getMessage()
        self.assertRegex(line, r"^LIVE_VOICE client=android model=gemini-3\.8-live resumed=False seconds=\d+ "
                               r"turns=2 interruptions=0 reply_ms=\d+ end=stop$")
        for private in ("4242", "session-live", "你好"):
            self.assertNotIn(private, line)
