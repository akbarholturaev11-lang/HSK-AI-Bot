"""Lenta on the three learner surfaces; every answer is private/no-store."""
from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.api.course_adaptive import HEADERS, _payload, _RequestError, authenticated_course_user
from app.services.assistant_service import AssistantError
from app.services.desktop_auth_service import DesktopAuthError
from app.services.monitoring.backend import report_server_failure
from app.services.pwa_auth_service import PwaAuthError
from app.services.story_series_service import StoryError, StorySeriesService

SeriesId = Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]{3,32}$")]
Hanzi = Annotated[str, StringConstraints(min_length=1, max_length=16)]


class _Request(BaseModel):
    model_config = ConfigDict(extra="forbid")
    language: Literal["uz", "ru", "tj"] | None = None


class _PartRequest(_Request):
    series: SeriesId
    part: int = Field(ge=1, le=99)


class FeedRequest(_Request):
    series: SeriesId | None = None
    part: int | None = Field(default=None, ge=1, le=99)
    channel: Literal["direct", "play"] | None = None

    @model_validator(mode="after")
    def part_of_a_series(self):
        if self.part is not None and self.series is None:
            raise ValueError("a part needs its series")
        return self


class StartRequest(_PartRequest):
    channel: Literal["direct", "play"] | None = None


class FinishRequest(_PartRequest):
    answer: int | None = Field(default=None, ge=0, le=9)
    lookups: dict[Hanzi, Annotated[int, Field(ge=1, le=99)]] = Field(default_factory=dict, max_length=60)


class SeenPart(BaseModel):
    """A video that was on the screen and is not over: the seconds that were played, and where Lenta was closed in it."""

    model_config = ConfigDict(extra="forbid")
    series: SeriesId
    part: int = Field(ge=1, le=99)
    seconds: int = Field(ge=0, le=999)
    place: int | None = Field(default=None, ge=0, le=999)


class SeenRequest(_Request):
    parts: list[SeenPart] = Field(min_length=1, max_length=20)


class WordsRequest(_Request):
    """Without a word: the list. With one: save it, or take it out."""

    word: Hanzi | None = None
    saved: bool = True


class AskRequest(_PartRequest):
    id: UUID
    line: int = Field(ge=0, le=99)
    word: Hanzi | None = None
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


def create_story_series_router(*, session_factory, settings_obj, service_factory=None):
    router = APIRouter(tags=["story-series"])
    make_service = service_factory or (lambda session, surface: StorySeriesService(
        session, settings_obj, surface=surface, session_factory=session_factory))
    bodies = {"feed": FeedRequest, "start": StartRequest, "finish": FinishRequest, "seen": SeenRequest,
              "words": WordsRequest, "ask": AskRequest}

    def endpoint(command, surface):
        async def handle(request: Request):
            try:
                payload = (await _payload(request, bodies[command])).model_dump()
                if command in ("finish", "seen", "words"):
                    payload.pop("language")
                async with session_factory() as session:
                    user = await authenticated_course_user(session, request, surface, settings_obj)
                    service = make_service(session, surface)
                    result = await getattr(service, command)(user, **payload)
                    if command != "feed":
                        await session.commit()
                return JSONResponse(result, status_code=200 if result["ok"] else 403, headers=HEADERS,
                                    background=service.background)
            except AssistantError as exc:
                return JSONResponse({**exc.details, "ok": False, "error": exc.code}, status_code=exc.status,
                                    headers=HEADERS)
            except (StoryError, _RequestError, PwaAuthError, DesktopAuthError) as exc:
                code = str(getattr(exc, "code", "story_auth_required")).replace("adaptive_", "story_")
                return JSONResponse({"ok": False, "error": code}, status_code=getattr(exc, "status_code", 401),
                                    headers=HEADERS)
            except Exception:  # no word, question, answer or exception text in telemetry
                report_server_failure("story_series", "server_exception", "v3_stories_" + command)
                return JSONResponse({"ok": False, "error": "stories_unavailable"}, status_code=503, headers=HEADERS)
        return handle

    # Literal registrations keep every real route visible to the source
    # inventory and the monitoring guard, as well as to FastAPI at runtime.
    router.add_api_route("/api/v3/stories/feed", endpoint("feed", "telegram"), methods=["POST"])
    router.add_api_route("/api/v3/stories/start", endpoint("start", "telegram"), methods=["POST"])
    router.add_api_route("/api/v3/stories/finish", endpoint("finish", "telegram"), methods=["POST"])
    router.add_api_route("/api/v3/stories/seen", endpoint("seen", "telegram"), methods=["POST"])
    router.add_api_route("/api/v3/stories/words", endpoint("words", "telegram"), methods=["POST"])
    router.add_api_route("/api/v3/stories/ask", endpoint("ask", "telegram"), methods=["POST"])
    router.add_api_route("/api/v3/pwa/stories/feed", endpoint("feed", "iphone_pwa"), methods=["POST"])
    router.add_api_route("/api/v3/pwa/stories/start", endpoint("start", "iphone_pwa"), methods=["POST"])
    router.add_api_route("/api/v3/pwa/stories/finish", endpoint("finish", "iphone_pwa"), methods=["POST"])
    router.add_api_route("/api/v3/pwa/stories/seen", endpoint("seen", "iphone_pwa"), methods=["POST"])
    router.add_api_route("/api/v3/pwa/stories/words", endpoint("words", "iphone_pwa"), methods=["POST"])
    router.add_api_route("/api/v3/pwa/stories/ask", endpoint("ask", "iphone_pwa"), methods=["POST"])
    router.add_api_route("/api/v3/android/stories/feed", endpoint("feed", "android"), methods=["POST"])
    router.add_api_route("/api/v3/android/stories/start", endpoint("start", "android"), methods=["POST"])
    router.add_api_route("/api/v3/android/stories/finish", endpoint("finish", "android"), methods=["POST"])
    router.add_api_route("/api/v3/android/stories/seen", endpoint("seen", "android"), methods=["POST"])
    router.add_api_route("/api/v3/android/stories/words", endpoint("words", "android"), methods=["POST"])
    router.add_api_route("/api/v3/android/stories/ask", endpoint("ask", "android"), methods=["POST"])
    return router
