"""Qwen-Audio as the Live voice, in the shape the relay reads from Gemini.

Written from Alibaba's official `dashscope` 2.1.7 client and Model Studio pages.
It has not yet been run against the real service: that needs the owner's key.
"""

from __future__ import annotations

import asyncio
import base64
import json
import logging
from contextlib import asynccontextmanager
from types import SimpleNamespace
from urllib.parse import urlencode

from websockets.asyncio.client import connect

from app.services.android_live_voice_service import live_voice_system_instruction


logger = logging.getLogger(__name__)
CONNECT_TIMEOUT_SECONDS = 10


class QwenLiveError(RuntimeError):
    """The provider refused or broke the session; carries only its error code."""


def _error_code(event: dict) -> str:
    error = event.get("error")
    error = error if isinstance(error, dict) else {}
    return str(error.get("code") or error.get("type") or "unknown")[:80]


def _content(**fields):
    return SimpleNamespace(server_content=SimpleNamespace(**fields))


class QwenLiveSession:
    def __init__(self, socket):
        self._socket = socket
        self._heard: dict[str, str] = {}  # the learner's lines not answered yet
        self._answered: set[str] = set()  # late corrections of older lines are dropped
        self._replying = False
        self._produced = False  # this reply already has words or sound
        self._cut_off = False  # the rest of this reply must not be heard

    def _close_lines(self) -> None:
        self._answered.update(self._heard)
        self._heard.clear()

    def _cut(self) -> None:
        if self._replying:
            self._cut_off = True
            if self._produced:
                self._close_lines()

    async def _send(self, event_type: str, **fields) -> None:
        await self._socket.send(json.dumps({"type": event_type, **fields}, ensure_ascii=False))

    async def configure(self, instructions: str) -> None:
        # No voice is named: the model's own default (`longanqian_v3.1`) is used.
        await self._send("session.update", session={
            "modalities": ["text", "audio"],
            "instructions": instructions,
            "input_audio_format": "pcm",
            "output_audio_format": "pcm",
            "turn_detection": {"type": "server_vad", "silence_duration_ms": 800},
        })
        async for message in self._socket:
            event = json.loads(message)
            if event.get("type") == "session.updated":
                return
            if event.get("type") == "error":
                raise QwenLiveError(_error_code(event))
        raise QwenLiveError("closed_before_ready")

    async def send_realtime_input(self, *, audio=None, text: str | None = None) -> None:
        if audio is not None:
            await self._send("input_audio_buffer.append", audio=base64.b64encode(audio.data).decode("ascii"))
        if text:
            if self._replying:
                self._cut()
                await self._send("response.cancel")
            await self._send("conversation.item.create", item={
                "type": "message", "role": "user", "content": [{"type": "input_text", "text": text}],
            })
            await self._send("response.create", response={})

    async def receive(self):
        """Yield Gemini-shaped messages until the provider closes the socket."""
        async for message in self._socket:
            response = self._translate(json.loads(message))
            if response is not None:
                yield response

    def _translate(self, event: dict):
        kind = str(event.get("type") or "")
        if kind == "input_audio_buffer.speech_started":
            # The learner speaks: what is still queued on the device must stop,
            # and so must the rest of a reply that is still being produced.
            self._cut()
            return _content(interrupted=True)
        if kind.startswith("conversation.item.input_audio_transcription."):
            line = event.get("transcript")
            if line is None:
                # `text` is the settled part, `stash` is still being corrected.
                line = f"{event.get('text') or ''}{event.get('stash') or ''}"
            item_id = str(event.get("item_id") or "")
            if not line or item_id in self._answered:
                return None
            self._heard[item_id] = str(line)
            return _content(input_transcription=SimpleNamespace(
                text=" ".join(self._heard.values()), whole=True,
            ))
        if kind == "response.created":
            self._replying, self._produced, self._cut_off = True, False, False
            return None
        if kind == "response.audio_transcript.delta" and not self._cut_off:
            self._produced = True
            return _content(output_transcription=SimpleNamespace(text=event.get("delta") or ""))
        if kind == "response.audio.delta" and not self._cut_off:
            self._produced = True
            return _content(model_turn=SimpleNamespace(parts=[
                SimpleNamespace(inline_data=SimpleNamespace(data=event.get("delta") or "")),
            ]))
        if kind == "response.done":
            usage = (event.get("response") or {}).get("usage") or {}
            unheard = self._cut_off and not self._produced
            if not self._cut_off:
                self._close_lines()
            self._replying = self._cut_off = False
            return SimpleNamespace(
                usage_metadata=SimpleNamespace(
                    input_token_count=usage.get("input_tokens"),
                    output_token_count=usage.get("output_tokens"),
                    total_token_count=usage.get("total_tokens"),
                ),
                # A reply stopped before its first sound answered nothing: the
                # learner is still in the same exchange.
                server_content=None if unheard else SimpleNamespace(turn_complete=True),
            )
        if kind == "error":
            if (event.get("error") or {}).get("type") != "invalid_request_error":
                raise QwenLiveError(_error_code(event))
            # One rejected request (for example, cancelling a reply that has
            # just ended) does not end the conversation.
            logger.warning("Qwen Live rejected a request: %s", _error_code(event))
        return None


@asynccontextmanager
async def connect_qwen_live(settings_obj, item):
    """Open one server-side Qwen connection; the key never reaches a client."""
    url = f"{settings_obj.QWEN_REALTIME_URL}?{urlencode({'model': settings_obj.QWEN_LIVE_MODEL})}"
    async with connect(
        url,
        additional_headers={"Authorization": f"Bearer {settings_obj.QWEN_API_KEY}"},
        open_timeout=CONNECT_TIMEOUT_SECONDS,
        max_size=4 * 1024 * 1024,
    ) as socket:
        session = QwenLiveSession(socket)
        async with asyncio.timeout(CONNECT_TIMEOUT_SECONDS):
            await session.configure(live_voice_system_instruction(item))
        yield session
