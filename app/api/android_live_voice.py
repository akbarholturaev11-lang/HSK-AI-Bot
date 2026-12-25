"""Shared Live relay for Android, Telegram Mini App, and the learner PWA."""

from __future__ import annotations

import asyncio

import anyio
import base64
import json
import logging
import statistics
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Callable, Literal
from urllib.parse import urlparse

from fastapi import APIRouter, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from starlette.websockets import WebSocketState
from sqlalchemy import or_, select, update

from app.db.models.voice_practice_session import VoicePracticeSession
from app.services.account_identity import account_user_id, actual_telegram_id, owner_clause
from app.services.android_live_voice_service import (
    connect_gemini_live,
    live_voice_available,
    live_voice_model,
    pwa_live_voice_available,
)
from app.services.ai_service import AIUsageResult
from app.services.desktop_auth_service import DesktopAuthError, DesktopAuthService
from app.services.qwen_live_service import connect_qwen_live
from app.services.pwa_auth_service import (
    PWA_SESSION_COOKIE, PwaAuthError, PwaAuthService, pwa_allowed_origins, pwa_enabled,
)
from app.services.telegram_webapp_auth import extract_fresh_verified_webapp_user_id
from app.services.voice_practice_service import (
    MAX_DIALOGS_PER_SESSION,
    VoicePracticeError,
    VoicePracticeService,
)


logger = logging.getLogger(__name__)
MAX_AUDIO_CHUNK_BYTES = 16_000
PCM_INPUT_BYTES_PER_SECOND = 16_000 * 2
PCM_OUTPUT_BYTES_PER_SECOND = 24_000 * 2
# How long a finished call waits for its last turn to be checked and stored.
SAVE_GRACE_SECONDS = 4
# After this part of it, waiting turns are stored without their check.
CHECK_GRACE_SECONDS = 1.5


@dataclass(frozen=True)
class LiveSessionContext:
    id: str
    user_telegram_id: int | None
    mode: str
    role: str
    level: str
    language: str
    voice: str
    target_words: list
    plan_json: dict
    history: list
    live_resumption_handle: str | None
    live_started_at: datetime | None


def _bearer_token(value: str | None) -> str:
    scheme, separator, token = str(value or "").partition(" ")
    return token.strip() if separator and scheme.lower() == "bearer" else ""


@dataclass
class LiveTurn:
    """One exchange: what the learner said or typed, and the partner's reply."""

    number: int
    spoken: str = ""
    typed: str = ""
    reply: str = ""
    audio_bytes: int = 0
    usage: AIUsageResult | None = None

    @property
    def user_text(self) -> str:
        return f"{self.spoken.strip()} {self.typed}".strip()

    @property
    def replied(self) -> bool:
        return bool(self.reply or self.audio_bytes)


def _append_transcript(current: str, chunk: str) -> str:
    """Add the next piece of a transcript.

    Chinese pieces may repeat the end of the previous one, which is dropped.
    In Uzbek, Russian and Tajik a repeated letter is spelling and the spaces
    separate words, so those pieces are added as they are.
    """
    chunk = str(chunk or "")
    if not current:
        return chunk.lstrip()
    if not "\u4e00" <= chunk[:1] <= "\u9fff":
        return current + chunk
    if chunk.startswith(current):
        return chunk
    overlap = min(len(current), len(chunk))
    while overlap and current[-overlap:] != chunk[:overlap]:
        overlap -= 1
    return current + chunk[overlap:]


def _usage_result(metadata, model: str) -> AIUsageResult | None:
    if not metadata:
        return None
    prompt_tokens = int(
        getattr(metadata, "prompt_token_count", 0)
        or getattr(metadata, "input_token_count", 0)
        or 0
    )
    completion_tokens = int(
        getattr(metadata, "response_token_count", 0)
        or getattr(metadata, "candidate_token_count", 0)
        or getattr(metadata, "output_token_count", 0)
        or 0
    )
    total_tokens = int(getattr(metadata, "total_token_count", 0) or prompt_tokens + completion_tokens)
    if not prompt_tokens and not completion_tokens:
        return None
    return AIUsageResult(
        content="",
        model=model,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
    )


async def _receive_live_responses(provider_session):
    """The SDK receive iterator ends after each turn, not after the session."""
    while True:
        received = False
        async for response in provider_session.receive():
            received = True
            yield response
        if not received:
            return


def create_android_live_voice_router(
    *,
    session_factory,
    settings_obj,
    voice_service_factory: Callable[..., VoicePracticeService] = VoicePracticeService,
    provider_connector=None,
) -> APIRouter:
    router = APIRouter(tags=["android-live-voice"])

    def miniapp_user_id(init_data: str) -> int | None:
        return extract_fresh_verified_webapp_user_id(
            init_data, settings_obj.BOT_TOKEN, max_age_seconds=86400,
        )

    @router.post("/api/voice-practice/session/mode")
    async def miniapp_voice_mode(request: Request):
        try:
            payload = await request.json()
            if not isinstance(payload, dict):
                raise ValueError("Expected an object")
            telegram_id = miniapp_user_id(str(payload.get("initData") or ""))
            if not telegram_id:
                raise VoicePracticeError("INVALID_INIT_DATA", "Invalid Telegram init data.", 401)
            mode = str(payload.get("mode") or "")
            if mode == "live" and not live_voice_available(settings_obj, telegram_id):
                raise VoicePracticeError("live_voice_unavailable", "Live voice is unavailable.", 403)
            async with session_factory() as session:
                result = await voice_service_factory(session).set_session_mode(
                    telegram_id, session_id=str(payload.get("session_id") or ""), mode=mode,
                )
            return result
        except VoicePracticeError as exc:
            return JSONResponse(status_code=exc.status_code, content={
                "ok": False, "code": exc.code, "message": exc.message,
            })
        except (ValueError, TypeError):
            return JSONResponse(status_code=422, content={"ok": False, "code": "INVALID_REQUEST"})

    @router.websocket("/api/v3/android/voice/live")
    async def android_live_voice(websocket: WebSocket):
        await relay(websocket, transport="android")

    @router.websocket("/api/voice-practice/live")
    async def miniapp_live_voice(websocket: WebSocket):
        await relay(websocket, transport="miniapp")

    @router.websocket("/api/v3/pwa/voice/live")
    async def pwa_live_voice(websocket: WebSocket):
        if (not pwa_enabled(settings_obj)
                or not getattr(settings_obj, "PWA_VOICE_LIVE_ENABLED", False)
                or websocket.headers.get("origin") not in pwa_allowed_origins(settings_obj)):
            await websocket.close(code=1008)
            return
        await relay(websocket, transport="pwa")

    async def relay(websocket: WebSocket, *, transport: Literal["android", "miniapp", "pwa"]):
        await websocket.accept()
        token = _bearer_token(websocket.headers.get("Authorization"))
        session_id = str(websocket.query_params.get("session_id") or "").strip()
        miniapp_telegram_id = None
        pwa_csrf = None
        opened_at = time.monotonic()
        # One line per call goes to the log: no ids and no words.
        call = {"model": "-", "resumed": False, "turns": 0, "interruptions": 0, "end": "client_left"}
        reply_waits: list[float] = []

        def log_call() -> None:
            # Production keeps warnings and drops info, so this is a warning.
            logger.warning(
                "LIVE_VOICE client=%s model=%s resumed=%s seconds=%d turns=%d interruptions=%d reply_ms=%s end=%s",
                transport, call["model"], call["resumed"], time.monotonic() - opened_at,
                call["turns"], call["interruptions"],
                int(statistics.median(reply_waits) * 1000) if reply_waits else "-", call["end"],
            )

        async def refuse(code: str) -> None:
            call["end"] = code
            try:
                await websocket.send_json({"type": "error", "code": code})
                await websocket.close(code=1008)
            except (WebSocketDisconnect, RuntimeError):
                pass

        if transport != "android":
            # Browser credentials stay in the first frame, never in URLs or logs.
            try:
                if transport == "miniapp":
                    origin = urlparse(websocket.headers.get("origin", ""))
                    if origin.scheme not in {"http", "https"} or origin.netloc.lower() != websocket.headers.get("host", "").lower():
                        raise ValueError("Invalid origin")
                frame = await asyncio.wait_for(websocket.receive(), timeout=5)
                auth = frame.get("text")
                if not isinstance(auth, str) or len(auth) > 16384:
                    raise ValueError("Auth frame too large")
                payload = json.loads(auth)
                if not isinstance(payload, dict) or payload.get("type") != "auth":
                    raise ValueError("Expected auth frame")
                if transport == "miniapp":
                    miniapp_telegram_id = miniapp_user_id(str(payload.get("initData") or ""))
                    if not miniapp_telegram_id:
                        raise ValueError("Invalid auth")
                else:
                    if set(payload) != {"type", "session_id", "csrf"} or not isinstance(payload["csrf"], str):
                        raise ValueError("Invalid auth")
                    pwa_csrf = payload["csrf"]
                session_id = (str(payload.get("session_id") or "").strip()
                              if transport == "miniapp" else payload.get("session_id"))
                if not isinstance(session_id, str) or not 8 <= len(session_id) <= 120:
                    raise ValueError("Invalid auth")
            except (ValueError, TypeError, asyncio.TimeoutError, WebSocketDisconnect):
                await refuse("pwa_request_invalid" if transport == "pwa" else "INVALID_INIT_DATA")
                log_call()
                return
        elif not token or not 8 <= len(session_id) <= 120:
            await refuse("android_request_invalid")
            log_call()
            return

        connection_token = str(uuid.uuid4())
        actor = None
        live_item = None
        configured_max_seconds = max(
            30,
            min(180, int(getattr(settings_obj, "ANDROID_VOICE_LIVE_MAX_SECONDS", 180))),
        )
        max_seconds = configured_max_seconds
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=max_seconds + 20)
        try:
            async with session_factory() as session:
                if transport == "pwa":
                    owner, _ = await PwaAuthService(session, settings_obj).mutation_actor(
                        websocket.cookies.get(PWA_SESSION_COOKIE), pwa_csrf,
                    )
                    actor = SimpleNamespace(id=owner.id, telegram_id=owner.telegram_id)
                    allowed = pwa_live_voice_available(settings_obj, actor)
                    if allowed:
                        await voice_service_factory(session).validate_live_session(actor, session_id=session_id)
                elif transport == "miniapp":
                    actor = int(miniapp_telegram_id)
                    await voice_service_factory(session).validate_live_session(actor, session_id=session_id)
                    allowed = live_voice_available(settings_obj, actor)
                else:
                    context = await DesktopAuthService(session, settings_obj).authenticate(token)
                    actor = context.user
                    allowed = live_voice_available(settings_obj, actor)
                if not allowed:
                    raise DesktopAuthError("live_voice_unavailable", status_code=403)
                claimed = await session.execute(
                    update(VoicePracticeSession)
                    .where(
                        VoicePracticeSession.id == session_id,
                        owner_clause(VoicePracticeSession, actor),
                        VoicePracticeSession.mode == "live",
                        VoicePracticeSession.status == "active",
                        or_(
                            VoicePracticeSession.live_connection_expires_at.is_(None),
                            VoicePracticeSession.live_connection_expires_at < datetime.now(timezone.utc),
                        ),
                    )
                    .values(
                        live_connection_token=connection_token,
                        live_connection_expires_at=expires_at,
                    )
                )
                if claimed.rowcount != 1:
                    raise VoicePracticeError("LIVE_SESSION_BUSY", "Live session is not available.", 409)
                await session.commit()
                result = await session.execute(
                    select(VoicePracticeSession).where(
                        VoicePracticeSession.id == session_id,
                        owner_clause(VoicePracticeSession, actor),
                        VoicePracticeSession.live_connection_token == connection_token,
                    )
                )
                row = result.scalar_one_or_none()
                if row is None:
                    raise VoicePracticeError("SESSION_NOT_FOUND", "Voice session not found.", 404)
                live_item = LiveSessionContext(
                    id=row.id,
                    user_telegram_id=actual_telegram_id(actor),
                    mode=row.mode,
                    role=row.role,
                    level=row.level,
                    language=row.language,
                    voice=row.voice,
                    target_words=list(row.target_words or []),
                    plan_json=dict(row.plan_json or {}),
                    history=list(row.history or []),
                    live_resumption_handle=row.live_resumption_handle,
                    live_started_at=row.live_started_at,
                )
                started_at = live_item.live_started_at or datetime.now(timezone.utc)
                if started_at.tzinfo is None:
                    started_at = started_at.replace(tzinfo=timezone.utc)
                max_seconds = max(
                    0,
                    int(
                        (
                            started_at
                            + timedelta(seconds=configured_max_seconds)
                            - datetime.now(timezone.utc)
                        ).total_seconds()
                    ),
                )

            if max_seconds <= 0:
                await refuse("live_session_expired")
                return

            model = live_voice_model(settings_obj, actor)
            call.update(model=model, resumed=bool(live_item.history))
            connect = provider_connector or (
                connect_qwen_live if model.startswith("qwen") else connect_gemini_live
            )
            async with connect(settings_obj, live_item) as provider_session:
                from google.genai import types

                await websocket.send_json(
                    {
                        "type": "ready",
                        "input_sample_rate": 16000,
                        "output_sample_rate": 24000,
                        "max_dialogs": MAX_DIALOGS_PER_SESSION,
                        "max_seconds": max_seconds,
                    }
                )

                send_lock = asyncio.Lock()

                async def send_event(payload: dict) -> None:
                    async with send_lock:
                        # A client that has left ends the call in
                        # receive_from_client; its last turn is still stored.
                        if WebSocketState.DISCONNECTED in (websocket.client_state, websocket.application_state):
                            return
                        try:
                            await websocket.send_json(payload)
                        except WebSocketDisconnect:
                            pass

                input_audio_bytes = 0
                output_audio_bytes = 0
                turn = LiveTurn(number=1)
                # The provider reports the cost of a reply the learner cut off
                # only after the cut, so that turn waits here for it.
                cut_off: LiveTurn | None = None
                typed_waiting: list[str] = []
                last_words_at: float | None = None
                finished: asyncio.Queue[LiveTurn | None] = asyncio.Queue()

                async def show_user_text() -> None:
                    nonlocal last_words_at
                    last_words_at = time.monotonic()
                    await send_event({"type": "user_text", "turn": turn.number, "text": turn.user_text})

                async def take_typed() -> None:
                    """A typed line belongs to the first turn not answered yet."""
                    if typed_waiting and not turn.replied:
                        turn.typed = " ".join([turn.typed, *typed_waiting]).strip()
                        typed_waiting.clear()
                        await show_user_text()

                def finish(done: LiveTurn) -> None:
                    if done.usage is None and done.replied:
                        # Conservative fallback: streamed audio is charged
                        # once for each completed model turn.
                        prompt_tokens = int(
                            (
                                input_audio_bytes / PCM_INPUT_BYTES_PER_SECOND
                                + output_audio_bytes / PCM_OUTPUT_BYTES_PER_SECOND
                            )
                            * done.number
                            * 25
                        ) + 1000
                        output_tokens = int(done.audio_bytes / PCM_OUTPUT_BYTES_PER_SECOND * 25)
                        done.usage = AIUsageResult(
                            content="",
                            model=model,
                            prompt_tokens=prompt_tokens,
                            completion_tokens=output_tokens,
                            total_tokens=prompt_tokens + output_tokens,
                        )
                    finished.put_nowait(done)

                async def receive_from_client():
                    nonlocal input_audio_bytes
                    started_at = time.monotonic()
                    while True:
                        message = await websocket.receive()
                        if message.get("type") == "websocket.disconnect":
                            return
                        text = message.get("text")
                        if text is not None:
                            if len(text) > 1000:
                                call["end"] = "android_request_invalid"
                                await send_event({"type": "error", "code": "android_request_invalid"})
                                return
                            try:
                                command = json.loads(text)
                            except json.JSONDecodeError:
                                call["end"] = "android_request_invalid"
                                await send_event({"type": "error", "code": "android_request_invalid"})
                                return
                            if command.get("type") == "stop":
                                call["end"] = "stop"
                                return
                            if command.get("type") == "text":
                                typed_text = str(command.get("text") or "").strip()[:200]
                                if typed_text:
                                    typed_waiting.append(typed_text)
                                    await take_typed()
                                    await provider_session.send_realtime_input(text=typed_text)
                                continue
                            if command.get("type") == "ping":
                                await send_event({"type": "pong"})
                            continue
                        audio = message.get("bytes")
                        if not audio:
                            continue
                        if len(audio) > MAX_AUDIO_CHUNK_BYTES:
                            call["end"] = "live_audio_chunk_too_large"
                            await send_event({"type": "error", "code": "live_audio_chunk_too_large"})
                            return
                        input_audio_bytes += len(audio)
                        elapsed = max(0.0, time.monotonic() - started_at)
                        # A small lead tolerates network batching while preventing
                        # clients from replaying minutes of audio in a short burst.
                        if input_audio_bytes / PCM_INPUT_BYTES_PER_SECOND > elapsed + 5:
                            call["end"] = "live_audio_rate_exceeded"
                            await send_event({"type": "error", "code": "live_audio_rate_exceeded"})
                            return
                        await provider_session.send_realtime_input(
                            audio=types.Blob(
                                data=audio,
                                mime_type="audio/pcm;rate=16000",
                            )
                        )

                async def relay_provider():
                    """Pass words and sound on as they come; never wait for a check."""
                    nonlocal turn, cut_off, output_audio_bytes, last_words_at
                    async for response in _receive_live_responses(provider_session):
                        resumption = getattr(response, "session_resumption_update", None)
                        resumption_handle = str(getattr(resumption, "new_handle", "") or "")
                        if resumption_handle:
                            async with session_factory() as session:
                                await session.execute(
                                    update(VoicePracticeSession)
                                    .where(
                                        VoicePracticeSession.id == session_id,
                                        owner_clause(VoicePracticeSession, actor),
                                        VoicePracticeSession.live_connection_token == connection_token,
                                    )
                                    .values(live_resumption_handle=resumption_handle)
                                )
                                await session.commit()
                        usage = _usage_result(getattr(response, "usage_metadata", None), model)
                        if usage is not None:
                            (cut_off or turn).usage = usage
                        content = getattr(response, "server_content", None)
                        if content is None:
                            continue
                        heard = getattr(content, "input_transcription", None)
                        heard_text = str(getattr(heard, "text", "") or "")
                        if heard_text:
                            # Qwen sends the whole line again with each update.
                            turn.spoken = (
                                heard_text if getattr(heard, "whole", False)
                                else _append_transcript(turn.spoken, heard_text)
                            )
                            await show_user_text()
                        if getattr(content, "interrupted", False):
                            await send_event({"type": "interrupted"})
                            if turn.replied:
                                call["interruptions"] += 1
                                cut_off, turn = turn, LiveTurn(number=turn.number + 1)
                                await take_typed()
                            continue
                        said = getattr(content, "output_transcription", None)
                        said_text = str(getattr(said, "text", "") or "")
                        model_turn = getattr(content, "model_turn", None)
                        sounds = []
                        for part in (getattr(model_turn, "parts", None) or []) if model_turn else []:
                            inline = getattr(part, "inline_data", None)
                            data = getattr(inline, "data", b"") if inline else b""
                            if isinstance(data, str):
                                try:
                                    data = base64.b64decode(data, validate=True)
                                except ValueError:
                                    data = b""
                            if data:
                                sounds.append(bytes(data))
                        if (said_text or sounds) and cut_off is not None:
                            finish(cut_off)
                            cut_off = None
                        if said_text:
                            turn.reply = _append_transcript(turn.reply, said_text)
                            await send_event({
                                "type": "ai_text", "turn": turn.number, "text": turn.reply.strip(), "final": False,
                            })
                        for audio in sounds:
                            if not turn.audio_bytes and last_words_at is not None:
                                reply_waits.append(time.monotonic() - last_words_at)
                                last_words_at = None
                            turn.audio_bytes += len(audio)
                            output_audio_bytes += len(audio)
                            await send_event({"type": "audio", "data": base64.b64encode(audio).decode("ascii")})
                        if getattr(content, "turn_complete", False):
                            if cut_off is not None:
                                # This closes the reply that was cut off; the
                                # learner's next words are already in `turn`.
                                finish(cut_off)
                                cut_off = None
                                continue
                            if turn.replied:
                                await send_event({
                                    "type": "ai_text", "turn": turn.number, "text": turn.reply.strip(), "final": True,
                                })
                            finish(turn)
                            turn = LiveTurn(number=turn.number + 1)
                            await take_typed()

                async def save_turns() -> str | None:
                    """Check and store finished turns in order, beside the voice.

                    Returns the limit that ends the call, if one was reached.
                    """
                    budget_cap = max(
                        0.01,
                        float(getattr(settings_obj, "ANDROID_VOICE_LIVE_SESSION_BUDGET_USD", 0.15) or 0.15),
                    )
                    while (done := await finished.get()) is not None:
                        spoken_reply = done.reply.strip()
                        complete = bool(done.user_text and spoken_reply)
                        if not complete and done.usage is None:
                            continue
                        async with session_factory() as session:
                            if transport == "pwa":
                                # Recheck after provider I/O so a logout/account
                                # switch during the call cannot persist a turn.
                                await PwaAuthService(session, settings_obj).mutation_actor(
                                    websocket.cookies.get(PWA_SESSION_COOKIE), pwa_csrf,
                                )
                            service = voice_service_factory(session)
                            if complete:
                                result = await service.process_live_turn(
                                    actor,
                                    session_id=session_id,
                                    transcription=done.user_text,
                                    assistant_text=spoken_reply,
                                    provider_usage=done.usage,
                                    hurry=call_over,
                                )
                            else:
                                result = await service.record_live_usage(
                                    actor, session_id=session_id, provider_usage=done.usage,
                                )
                        if complete:
                            call["turns"] += 1
                            await send_event({"type": "turn_complete", **result, "turn": done.number})
                        if result.get("session_should_end"):
                            return "session_limit"
                        if float(result.get("session_cost_usd") or 0.0) >= budget_cap:
                            return "budget_limit"
                    return None

                call_over = asyncio.Event()
                saver = asyncio.create_task(save_turns())
                voice = [asyncio.create_task(receive_from_client()), asyncio.create_task(relay_provider())]
                done, _ = await asyncio.wait(
                    {saver, *voice}, timeout=max_seconds, return_when=asyncio.FIRST_COMPLETED,
                )
                for task in voice:
                    task.cancel()
                await asyncio.gather(*voice, return_exceptions=True)
                if not saver.done():
                    # The last words of the call are kept too.
                    if cut_off is not None:
                        finish(cut_off)
                    finish(turn)
                    finished.put_nowait(None)
                    asyncio.get_running_loop().call_later(CHECK_GRACE_SECONDS, call_over.set)
                    await asyncio.wait({saver}, timeout=SAVE_GRACE_SECONDS)
                    if not saver.done():
                        saver.cancel()
                        await asyncio.gather(saver, return_exceptions=True)
                limit = "time_limit" if not done else None
                for task in (*(task for task in voice if task in done), saver):
                    error = None if task.cancelled() else task.exception()
                    if error is None:
                        continue
                    if task is saver and voice[0] in done and isinstance(error, (PwaAuthError, VoicePracticeError)):
                        # The learner has already ended the conversation; a
                        # refusal to store its last turn is not news to them.
                        continue
                    raise error
                if not saver.cancelled() and not saver.exception():
                    limit = saver.result() or limit
                if limit:
                    call["end"] = limit
                    await send_event({"type": limit})
                elif voice[1] in done:
                    call["end"] = "provider_closed"
                if WebSocketState.DISCONNECTED not in (websocket.client_state, websocket.application_state):
                    await websocket.close(code=1000)
        except (DesktopAuthError, PwaAuthError, VoicePracticeError) as exc:
            await refuse(getattr(exc, "code", "live_voice_unavailable"))
        except WebSocketDisconnect:
            pass
        except Exception:  # noqa: BLE001
            call["end"] = "failed"
            from app.services.monitoring import catalog
            from app.services.monitoring.backend import report_server_failure
            path = getattr(websocket.scope.get("route"), "path", None)
            mapped = catalog.ROUTE_MAP.get(path)
            if actor is not None and mapped:
                feature, site = mapped
                platform = {"android": "android", "pwa": "iphone_pwa", "miniapp": "telegram"}[transport]
                report_server_failure(feature, "server_exception", site, platform)
            logger.exception("Live Voice relay failed for user %s", account_user_id(actor) or actual_telegram_id(actor) or "unknown")
            try:
                await websocket.send_json({"type": "error", "code": "live_voice_unavailable"})
                await websocket.close(code=1011)
            except Exception:  # noqa: BLE001
                pass
        finally:
            log_call()
            if actor is not None:
                try:
                    with anyio.CancelScope(shield=True):
                        async with session_factory() as session:
                            await session.execute(
                                update(VoicePracticeSession)
                                .where(
                                    VoicePracticeSession.id == session_id,
                                    owner_clause(VoicePracticeSession, actor),
                                    VoicePracticeSession.live_connection_token == connection_token,
                                )
                                .values(
                                    live_connection_token=None,
                                    live_connection_expires_at=None,
                                )
                            )
                            await session.commit()
                except Exception:  # noqa: BLE001 — expiry is the fallback release
                    logger.exception("Live Voice lock release failed")

    return router
