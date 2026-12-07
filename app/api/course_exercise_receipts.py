"""Authenticated Learning Loop lifecycle; all responses are private/no-store."""
from __future__ import annotations

import asyncio
import logging
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.api.course_adaptive import HEADERS, _RequestError, _payload, authenticated_course_user
from app.services.course_exercise_receipt_service import (
    BASE, CourseExerciseReceiptService, LearningLoopModeCache, Purpose, ReceiptError,
)
from app.services.course_learning_loop_service import (
    CAPABILITY_HEADER, OBSERVATION_PENDING_MAX_MS, OBSERVATION_REASONS,
)
from app.services.course_knowledge_collection_service import BASE as COLLECTION_BASE, CourseKnowledgeCollectionService
from app.services.desktop_auth_service import DesktopAuthError
from app.services.monitoring.backend import report_server_failure
from app.services.pwa_auth_service import PwaAuthError
from app.services.tts_service import TTSUnavailable, synthesize_chinese_mp3

log = logging.getLogger(__name__)


class IssueRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    request_id: UUID
    level: Literal["hsk1", "hsk2", "hsk3", "hsk4", "nhsk1", "nhsk2", "nhsk3"]
    lesson_order: int = Field(ge=1, le=10000)
    language: Literal["uz", "ru", "tj"]
    item_id: str = Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_.:-]+$")
    purpose: Purpose


class OwnedRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    receipt_id: UUID
    purpose: Purpose


class AnswerRequest(OwnedRequest):
    selected_index: int | None = Field(default=None, ge=0, le=7)
    selected_tokens: list[str] | None = Field(default=None, min_length=1, max_length=30)

    @model_validator(mode="after")
    def one_answer(self):
        if (self.selected_index is None) == (self.selected_tokens is None):
            raise ValueError("exactly one response is required")
        if self.selected_tokens is not None and any(not 0 < len(value) <= 200 for value in self.selected_tokens):
            raise ValueError("invalid response token")
        return self


class ShownRequest(OwnedRequest):
    session_id: UUID


class AudioRequest(OwnedRequest):
    # A disclosed line by position; text and voice come from the frozen receipt.
    part: Literal["turn", "model", "continuation"]
    index: int = Field(default=0, ge=0, le=5)


class ObserveRequest(OwnedRequest):
    # A closed vocabulary only: no text, URL, answer, transcript or timing
    # beyond the device outbox age, which the server bounds and never trusts
    # as the fact's time.
    kind: Literal["exit", "audio", "fallback"]
    reason: Literal["lesson_closed", "app_closed", "role", "plain", "start_expired", "start_failed",
                    "render_failed", "answer_unavailable"]
    pending_ms: int = Field(default=0, ge=0, le=OBSERVATION_PENDING_MAX_MS)

    @model_validator(mode="after")
    def known_reason(self):
        if self.reason not in OBSERVATION_REASONS[self.kind]:
            raise ValueError("reason does not belong to kind")
        return self


class CollectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    after: str | None = Field(default=None, min_length=1, max_length=16)
    limit: int = Field(default=20, ge=1, le=50)


def create_course_exercise_receipts_router(*, session_factory, settings_obj, service_factory=None, collection_factory=None):
    router = APIRouter(tags=["course-exercise-receipts"])
    cache = LearningLoopModeCache()
    make_service = service_factory or (lambda session: CourseExerciseReceiptService(session, mode_cache=cache))
    make_collection = collection_factory or (lambda session: CourseKnowledgeCollectionService(session, mode_cache=cache))

    def collection_endpoint(surface):
        async def handle(request: Request):
            try:
                payload = await _payload(request, CollectionRequest)
                async with session_factory() as session:
                    user = await authenticated_course_user(session, request, surface, settings_obj)
                    result = await make_collection(session).project(user, **payload.model_dump(),
                        capability=request.headers.get(CAPABILITY_HEADER))
                    # No assignment, activity, profile, mastery or reward write.
                return JSONResponse(result, headers=HEADERS)
            except (_RequestError, PwaAuthError, DesktopAuthError) as exc:
                code = str(getattr(exc, "code", "learning_loop_auth_required")).replace("adaptive_", "learning_loop_")
                return JSONResponse({"ok": False, "error": code},
                    status_code=getattr(exc, "status_code", 401), headers=HEADERS)
            except Exception:
                report_server_failure("lessons", "server_exception", "v3_loop_collection")
                return JSONResponse({**COLLECTION_BASE, "ok": False, "error": "learning_loop_unavailable"},
                    status_code=503, headers=HEADERS)
        return handle

    def audio_endpoint(surface):
        async def handle(request: Request):
            try:
                payload = await _payload(request, AudioRequest)
                async with session_factory() as session:
                    user = await authenticated_course_user(session, request, surface, settings_obj)
                    values = payload.model_dump()
                    values["receipt_id"] = str(values["receipt_id"])
                    speaker, text = await make_service(session).audio_line(user, **values, client=surface)
                # The session is closed here: no DB connection is held across provider IO.
                try:
                    path = await synthesize_chinese_mp3(text, speaker=speaker)
                    audio = await asyncio.to_thread(path.read_bytes)
                except (TTSUnavailable, ValueError, OSError) as exc:
                    # Optional media: the client keeps the text and its plain voice.
                    log.warning("learning loop role audio unavailable: %s", type(exc).__name__)
                    return JSONResponse({"ok": False, "error": "learning_loop_audio_unavailable"},
                        status_code=503, headers=HEADERS)
                return Response(audio, media_type="audio/wav" if path.suffix == ".wav" else "audio/mpeg",
                    headers=HEADERS)
            except (ReceiptError, _RequestError, PwaAuthError, DesktopAuthError) as exc:
                code = str(getattr(exc, "code", "learning_loop_auth_required")).replace("adaptive_", "learning_loop_")
                return JSONResponse({"ok": False, "error": code},
                    status_code=getattr(exc, "status_code", 401), headers=HEADERS)
            except Exception:  # no line text, identity or exception text in telemetry
                report_server_failure("lessons", "server_exception", "v3_loop_audio")
                return JSONResponse({"ok": False, "error": "learning_loop_unavailable"}, status_code=503, headers=HEADERS)
        return handle

    def endpoint(action, surface):
        async def handle(request: Request):
            try:
                model = (IssueRequest if action == "issue" else AnswerRequest if action == "answer"
                         else ShownRequest if action == "shown" else ObserveRequest if action == "observe"
                         else OwnedRequest)
                payload = await _payload(request, model)
                async with session_factory() as session:
                    user = await authenticated_course_user(session, request, surface, settings_obj)
                    service = make_service(session)
                    values = payload.model_dump()
                    if action == "issue":
                        values["request_id"] = str(values["request_id"])
                        result = await service.issue(user, **values, client=surface,
                            capability=request.headers.get(CAPABILITY_HEADER))
                    else:
                        values["receipt_id"] = str(values["receipt_id"])
                        if action == "answer":
                            values["answer"] = values.pop("selected_tokens")
                            index = values.pop("selected_index")
                            if values["answer"] is None:
                                values["answer"] = index
                        result = await getattr(service, action)(user, **values, client=surface)
                    # Including help and first-answer facts: never release a
                    # key/verdict/question from an uncommitted transaction.
                    await session.commit()
                return JSONResponse(result, headers=HEADERS)
            except (ReceiptError, _RequestError, PwaAuthError, DesktopAuthError) as exc:
                code = str(getattr(exc, "code", "learning_loop_auth_required")).replace("adaptive_", "learning_loop_")
                return JSONResponse({"ok": False, "error": code},
                    status_code=getattr(exc, "status_code", 401), headers=HEADERS)
            except Exception:  # no question, answer, identity or exception text in telemetry
                report_server_failure("lessons", "server_exception", "v3_loop_" + action)
                result = dict(BASE) if action == "issue" else {"ok": False, "error": "learning_loop_unavailable"}
                return JSONResponse(result, status_code=200 if action == "issue" else 503, headers=HEADERS)
        return handle

    # Literal registrations keep every real route visible to the existing
    # source inventory/monitoring guard, as well as FastAPI at runtime.
    router.add_api_route("/api/v3/learning-loop/receipts/issue", endpoint("issue", "telegram"), methods=["POST"])
    router.add_api_route("/api/v3/learning-loop/receipts/start", endpoint("start", "telegram"), methods=["POST"])
    router.add_api_route("/api/v3/learning-loop/receipts/shown", endpoint("shown", "telegram"), methods=["POST"])
    router.add_api_route("/api/v3/learning-loop/receipts/reveal", endpoint("reveal", "telegram"), methods=["POST"])
    router.add_api_route("/api/v3/learning-loop/receipts/answer", endpoint("answer", "telegram"), methods=["POST"])
    router.add_api_route("/api/v3/pwa/learning-loop/receipts/issue", endpoint("issue", "iphone_pwa"), methods=["POST"])
    router.add_api_route("/api/v3/pwa/learning-loop/receipts/start", endpoint("start", "iphone_pwa"), methods=["POST"])
    router.add_api_route("/api/v3/pwa/learning-loop/receipts/shown", endpoint("shown", "iphone_pwa"), methods=["POST"])
    router.add_api_route("/api/v3/pwa/learning-loop/receipts/reveal", endpoint("reveal", "iphone_pwa"), methods=["POST"])
    router.add_api_route("/api/v3/pwa/learning-loop/receipts/answer", endpoint("answer", "iphone_pwa"), methods=["POST"])
    router.add_api_route("/api/v3/android/learning-loop/receipts/issue", endpoint("issue", "android"), methods=["POST"])
    router.add_api_route("/api/v3/android/learning-loop/receipts/start", endpoint("start", "android"), methods=["POST"])
    router.add_api_route("/api/v3/android/learning-loop/receipts/shown", endpoint("shown", "android"), methods=["POST"])
    router.add_api_route("/api/v3/android/learning-loop/receipts/reveal", endpoint("reveal", "android"), methods=["POST"])
    router.add_api_route("/api/v3/android/learning-loop/receipts/answer", endpoint("answer", "android"), methods=["POST"])
    router.add_api_route("/api/v3/learning-loop/receipts/observe", endpoint("observe", "telegram"), methods=["POST"])
    router.add_api_route("/api/v3/pwa/learning-loop/receipts/observe", endpoint("observe", "iphone_pwa"), methods=["POST"])
    router.add_api_route("/api/v3/android/learning-loop/receipts/observe", endpoint("observe", "android"), methods=["POST"])
    router.add_api_route("/api/v3/learning-loop/receipts/audio", audio_endpoint("telegram"), methods=["POST"])
    router.add_api_route("/api/v3/pwa/learning-loop/receipts/audio", audio_endpoint("iphone_pwa"), methods=["POST"])
    router.add_api_route("/api/v3/android/learning-loop/receipts/audio", audio_endpoint("android"), methods=["POST"])
    router.add_api_route("/api/v3/learning-loop/collection", collection_endpoint("telegram"), methods=["POST"])
    router.add_api_route("/api/v3/pwa/learning-loop/collection", collection_endpoint("iphone_pwa"), methods=["POST"])
    router.add_api_route("/api/v3/android/learning-loop/collection", collection_endpoint("android"), methods=["POST"])
    return router
