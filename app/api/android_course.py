"""Bearer-authenticated Course v3 transport for the native Android client.

Like the auth adapter, this is transport only. Access rules, XP, streak,
mistakes and completion idempotency all live in the shared course service; the
Android client cannot reach a different code path or a different decision.

The request models are reused from the desktop adapter so both clients are
validated by exactly the same constraints. The completion event id is expected
to look like ``android:<uuid>``, which already fits the shared pattern.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import quote
from typing import Annotated, Callable, Literal

from fastapi import APIRouter, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from starlette.background import BackgroundTask
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.api.desktop_course import (
    DesktopCourseCompleteRequest,
    DesktopCourseLanguageRequest,
    DesktopCourseNotificationsRequest,
    bearer_access_token,
    course_error_response,
    validated_course_payload,
)
from app.api.miniapp_preferences import MomentAck
from app.services import play_limit_note, pro_offer
from app.services.limit_restore import phone_place
from app.services import course_optin
from app.services.android_course_service import AndroidCourseService, with_android_card_count
from app.services.pro_offer import OfferReport
from app.services.hsk30_feature_service import Hsk30FeatureService
from app.services import learner_zone
from app.services.course_v3_dictionary import (
    dictionary_for_language,
    dictionary_version,
)
from app.services.desktop_auth_service import DesktopAuthError, DesktopAuthService
from app.services.desktop_course_service import DesktopCourseError
from app.services.smart_reminder_preferences import SmartReminderError
from app.services.course_optin import OptinReport
from app.services.study_time import StudyTimeChange
from app.services.smart_widget_context import WidgetContextRequest
from app.services.course_learning_loop_service import CAPABILITY_HEADER


logger = logging.getLogger(__name__)

MIN_LESSON_ORDER = 1
MAX_LESSON_ORDER = 500
MIN_TZ_OFFSET_MINUTES = -720
MAX_TZ_OFFSET_MINUTES = 840
ANDROID_TTS_VOICE = "zh-CN-XiaoxiaoNeural"
ANDROID_TTS_RATE = "-10%"
ANDROID_TTS_CACHE_DIR = Path(tempfile.gettempdir()) / "pomp-hsk-ai-android-tts"
ANDROID_TTS_HEADERS = {
    "Cache-Control": "private, max-age=31536000, immutable",
    "X-Content-Type-Options": "nosniff",
}
_ANDROID_TTS_GENERATION_LOCK = asyncio.Lock()


class AndroidOnboardingRequest(BaseModel):
    """Native equivalent of the Mini App onboarding payload."""

    model_config = ConfigDict(extra="forbid")

    level: Literal["beginner", "hsk1", "hsk2", "hsk3", "hsk4", "nhsk1", "nhsk2", "nhsk3"]
    goal: Literal[
        "hsk_exam",
        "study_china",
        "work_china",
        "daily_communication",
        "travel",
    ]
    daily_minutes: Literal[5, 10, 15, 20, 30] = 10
    start_mode: Literal["lesson_1", "continue", "placement"] = "lesson_1"
    language: Literal["uz", "ru", "tj"] | None = None
    timezone_offset_minutes: int = Field(
        default=0,
        ge=MIN_TZ_OFFSET_MINUTES,
        le=MAX_TZ_OFFSET_MINUTES,
    )
    activation_variant: str | None = Field(default="direct_start_v1", max_length=32)
    goals: list[str] | None = Field(default=None, min_length=1, max_length=5)
    streak_target_days: Literal[7, 14, 30, 50] | None = None
    preferred_focus: Literal["vocabulary", "grammar", "listening", "speaking", "none"] | None = None


class AndroidCourseTrackSwitchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_track: Literal["hsk20", "hsk30"]
    level: Literal["beginner", "hsk1", "hsk2", "hsk3", "hsk4", "nhsk1", "nhsk2", "nhsk3"] | None = None


class AndroidStudyPreferencesRequest(BaseModel):
    """One progressive-personalization answer, matching Mini App preferences."""

    model_config = ConfigDict(extra="forbid")

    goal: Literal[
        "hsk_exam",
        "study_china",
        "work_china",
        "daily_communication",
        "travel",
    ] | None = None
    daily_minutes: Literal[5, 10, 15, 20, 30] | None = None
    # The Mini App has written this since the goal stopped being a JS variable
    # (`miniapp_preferences.py`). Android kept its own copy in device storage
    # and never sent it, so one account showed two different goals.
    daily_goal_xp: Annotated[int, Field(ge=10, le=500)] | None = None
    preferred_focus: Literal[
        "speaking",
        "listening",
        "vocabulary",
        "grammar",
        "none",
    ] | None = None
    # ALR-16/17 (Android parity): the streak goal picked in the moment and
    # the moment's once-only report, with the same rules as the Mini App.
    streak_target_days: Literal[7, 14, 30, 50, 75, 100, 150, 200, 250, 300, 365] | None = None
    moment: MomentAck | None = None
    # ALR-05: the Pro learner's explicit monthly streak repair.
    streak_repair: bool = False
    # ALR-31: the learner's own study time, as in the Mini App and the PWA.
    study_time: StudyTimeChange | None = None
    # What the learner did with a Pro offer, as on the web clients.
    pro_offer: OfferReport | None = None
    # What happened to a reminder ask or a widget offer on this phone.
    optin: OptinReport | None = None

    @model_validator(mode="after")
    def _at_least_one_change(self):
        if (
            self.goal is None
            and self.pro_offer is None
            and self.daily_minutes is None
            and self.preferred_focus is None
            and self.daily_goal_xp is None
            and self.streak_target_days is None
            and self.moment is None
            and not self.streak_repair
            and self.study_time is None
            and self.optin is None
        ):
            raise ValueError("at least one study preference is required")
        return self


class AndroidLessonRun(BaseModel):
    """The lesson's run of correct answers: cards graded, longest run, run at the end."""

    model_config = ConfigDict(extra="forbid")

    graded: int = Field(ge=0, le=1000)
    max: int = Field(ge=0, le=10000)
    end: int = Field(ge=0, le=10000)


class AndroidCourseCompleteRequest(DesktopCourseCompleteRequest):
    """Completion, plus the reference of the ad that opened a locked lesson.

    The desktop clients have no ad flow, so their model stays closed. Here the
    reference is optional and proves nothing by itself: the server looks up the
    view it recorded against it.
    """

    access_ref: str = Field(default="", max_length=160)
    expected_level: str | None = Field(default=None, min_length=1, max_length=20)
    # Sent only when the course map carries `run`; bounded in course_moments.
    run: AndroidLessonRun | None = None


class AndroidLessonUnlockRequest(BaseModel):
    """Skip-ahead test result for a locked lesson.

    The server owns the active band. An optional expected level only rejects
    a quiz submitted after that band changed; it can never select another band.
    """

    model_config = ConfigDict(extra="forbid")

    lesson_order: int = Field(ge=MIN_LESSON_ORDER, le=MAX_LESSON_ORDER)
    score: int = Field(default=0, ge=0, le=100)
    expected_level: str | None = Field(default=None, min_length=1, max_length=20)


class AndroidFoundationCompleteRequest(BaseModel):
    """Completion payload for the shared Starter 0/Foundation flow."""

    model_config = ConfigDict(extra="forbid")

    foundation_id: Literal["starter0_hsk1"]
    foundation_version: Literal[1]
    speaking_bonus: bool = False
    event_id: str = Field(min_length=1, max_length=120)


def _unavailable() -> JSONResponse:
    return course_error_response(
        DesktopCourseError("android_course_unavailable", status_code=503)
    )


def _timezone_offset(request: Request) -> int | None:
    """Device timezone offset in minutes, bounded. Absent means 'unchanged'."""

    raw = request.query_params.get("tz")
    if raw is None:
        return None
    try:
        offset = int(raw)
    except (TypeError, ValueError) as exc:
        raise DesktopCourseError(
            "desktop_course_request_invalid",
            status_code=422,
        ) from exc
    if not MIN_TZ_OFFSET_MINUTES <= offset <= MAX_TZ_OFFSET_MINUTES:
        raise DesktopCourseError(
            "desktop_course_request_invalid",
            status_code=422,
        )
    return offset


def _offer_client(request: Request, settings_obj) -> dict:
    """Which build asks and where the phone is; an app that does not say it gets no offer."""
    channel = request.headers.get("X-HSK-Android-Channel")
    if channel is None:
        return {}
    zone = (request.headers.get("X-HSK-Time-Zone") or "")[:64]
    return {"offer_client": (pro_offer.android_client(channel), zone), "country": phone_place(request, settings_obj)}


def _widget_request(request: Request) -> WidgetContextRequest | None:
    """Optional protocol pair; old clients keep the original map contract."""
    keys = ("widget_context_version", "widget_context_epoch")
    if not any(key in request.query_params for key in keys):
        return None
    if (set(request.query_params) - {"tz", *keys} or
            any(len(request.query_params.getlist(key)) != 1 for key in keys) or
            len(request.query_params.getlist("tz")) > 1 or
            len(request.headers.getlist("Authorization")) > 1 or
            request.headers.get("X-Telegram-Init-Data") or
            request.query_params.get(keys[0]) not in {"1", "2"}):
        raise DesktopCourseError("widget_context_request_invalid", status_code=422)
    try:
        return WidgetContextRequest(version=int(request.query_params[keys[0]]), epoch=request.query_params[keys[1]])
    except ValueError:
        raise DesktopCourseError("widget_context_request_invalid", status_code=422) from None


def _android_tts_text(value: str | None) -> str:
    text = str(value or "").strip()
    if not text or len(text) > 240 or not re.search(r"[\u4e00-\u9fff]", text):
        raise DesktopCourseError("android_tts_bad_text", status_code=400)
    return text


async def _android_tts_file(text: str) -> Path:
    """Use the same server MP3 cache and failover as the Mini App."""
    from app.services.tts_service import synthesize_chinese_mp3

    try:
        return await synthesize_chinese_mp3(text, rate=ANDROID_TTS_RATE)
    except Exception as exc:
        logger.warning("Android TTS providers unavailable: %s", type(exc).__name__)
        raise DesktopCourseError("android_tts_failed", status_code=502) from exc


ANDROID_STROKE_SOURCE = "https://cdn.jsdelivr.net/npm/hanzi-writer-data@2.0.1"
ANDROID_STROKE_CACHE_DIR = Path(tempfile.gettempdir()) / "pomp-hsk-ai-android-strokes"
ANDROID_STROKE_BUNDLED_DIR = Path(__file__).resolve().parents[2] / "android/app/src/main/assets/strokes"
ANDROID_STROKE_HEADERS = {
    "Cache-Control": "private, max-age=604800",
    "X-Content-Type-Options": "nosniff",
}
_ANDROID_STROKE_LOCK = asyncio.Lock()


def _android_stroke_char(value: str) -> str:
    """Exactly one Chinese character, or nothing.

    The character becomes a filename and a URL segment, so anything else is
    refused here rather than sanitised further down.
    """
    char = str(value or "").strip()
    if len(char) != 1 or not re.match(r"[\u4e00-\u9fff]", char):
        raise DesktopCourseError("android_request_invalid", status_code=422)
    return char


async def _android_stroke_file(char: str) -> Path:
    """The stroke outlines for one character, cached on disk.

    Android prefers its versioned offline dataset and can fetch/cache an
    additional character on the server. The public Mini App endpoint serves
    only bundled data and never starts anonymous upstream requests.
    """
    ANDROID_STROKE_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = ANDROID_STROKE_CACHE_DIR / f"{ord(char)}.json"
    if path.is_file() and path.stat().st_size > 0:
        return path

    # Reuse the versioned, offline dataset already shipped with Android.
    bundled = ANDROID_STROKE_BUNDLED_DIR / f"{ord(char)}.json"
    if bundled.is_file():
        return bundled

    async with _ANDROID_STROKE_LOCK:
        if path.is_file() and path.stat().st_size > 0:
            return path
        tmp = path.with_suffix(".json.tmp")
        try:
            import httpx

            async with httpx.AsyncClient(timeout=6.0) as client:
                response = await client.get(
                    f"{ANDROID_STROKE_SOURCE}/{quote(char)}.json"
                )
            if response.status_code == 404:
                raise DesktopCourseError("android_stroke_not_found", status_code=404)
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict) or not payload.get("strokes"):
                raise RuntimeError("empty stroke payload")
            tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, path)
        except DesktopCourseError:
            raise
        except Exception as exc:
            logger.warning("Android stroke fetch failed for %s: %s", char, exc)
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
            raise DesktopCourseError(
                "android_stroke_unavailable", status_code=502
            ) from exc
    return path


# Learning Loop (3.4): only a client that renders scene/mission items
# declares the capability; others keep the exact base lesson plan.
def _loop_capability(request: Request) -> dict:
    value = request.headers.get(CAPABILITY_HEADER)
    return {} if value is None else {"learning_loop_capability": value}


# Explicit N1 transfer-practice capability flag. Older Android APKs do
# not know conditional retry navigation, so do not send a retry bank to
# them. The three independent exit questions remain available to all.
def _legacy_n1_lesson_payload(result: dict, *, supports_transfer: bool) -> dict:
    if (
        supports_transfer or not isinstance(result, dict)
        or result.get("level") != "nhsk1"
    ):
        return result
    lesson = result.get("lesson")
    if not isinstance(lesson, dict):
        return result
    sections = lesson.get("sections")
    if not isinstance(sections, list):
        return result
    stripped = [
        section for section in sections
        if not (isinstance(section, dict) and section.get("section_purpose") == "learning_repair_bank")
    ]
    if len(stripped) == len(sections):
        return result
    # This is an outward-only projection; never modify stored/static
    # course JSON or the server-authoritative mistake material references.
    return with_android_card_count({**result, "lesson": {**lesson, "sections": stripped}})


def create_android_course_router(
    *,
    session_factory,
    settings_obj,
    service_factory: Callable[..., AndroidCourseService] = AndroidCourseService,
    bot=None,
) -> APIRouter:
    router = APIRouter(tags=["android-course"])

    @router.get("/api/v3/android/course/map")
    async def android_course_map(request: Request):
        try:
            offset = _timezone_offset(request)
            widget = _widget_request(request)
            optional = {"widget_request": widget} if widget is not None else {}
            if request.headers.get(CAPABILITY_HEADER) is not None:
                optional["learning_loop_capability"] = request.headers[CAPABILITY_HEADER]
            async with session_factory() as session:
                result = await service_factory(session, settings_obj).course_map(
                    bearer_access_token(request),
                    timezone_offset_minutes=learner_zone.learner_offset(request, offset, settings_obj),
                    **optional, **_offer_client(request, settings_obj),
                )
                result.update(learner_zone.map_fields(request, offset, settings_obj))
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, DesktopCourseError) as exc:
            return course_error_response(exc)
        except SmartReminderError as exc:
            return JSONResponse({"ok": False, "error": exc.code}, status_code=exc.status,
                                headers={"Cache-Control": "no-store"})
        except Exception:
            logger.exception("Android course map failed")
            return _unavailable()

    @router.get("/api/v3/android/course/onboarding/preview")
    async def android_onboarding_preview(request: Request):
        """Public course metadata only; no learner data or track entitlement."""
        headers = {"Cache-Control": "no-store"}
        if request.query_params:
            return JSONResponse({"ok": False, "error": "android_request_invalid"}, 422, headers=headers)
        if not getattr(settings_obj, "ANDROID_LI_ONBOARDING_ENABLED", False):
            return JSONResponse({"ok": True, "li_enabled": False}, headers=headers)
        try:
            async with session_factory() as session:
                feature = Hsk30FeatureService(session)
                enabled = bool(await feature.is_enabled())
                levels = await feature.live_levels() if enabled else []
                asks = await course_optin.onboarding(session, None, None, settings_obj, channel="android")
            return JSONResponse({
                "ok": True, "li_enabled": True, **({"optin": True} if asks else {}),
                "hsk30": {"enabled": enabled, "allowed": False, "live_levels": list(levels)},
            }, headers=headers)
        except Exception:
            logger.exception("Android onboarding preview unavailable")
            return _unavailable()

    @router.get("/api/v3/android/course/onboarding")
    async def android_onboarding_status(request: Request):
        try:
            if request.query_params:
                raise DesktopCourseError("android_request_invalid", status_code=422)
            async with session_factory() as session:
                result = await service_factory(session, settings_obj).onboarding_status(
                    bearer_access_token(request)
                )
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, DesktopCourseError) as exc:
            return course_error_response(exc)
        except Exception:
            logger.exception("Android onboarding status failed")
            return _unavailable()

    @router.post("/api/v3/android/course/onboarding")
    async def android_onboarding_complete(request: Request):
        try:
            payload = await validated_course_payload(request, AndroidOnboardingRequest)
            async with session_factory() as session:
                result = await service_factory(session, settings_obj).complete_onboarding(
                    bearer_access_token(request),
                    level=payload.level,
                    goal=payload.goal,
                    daily_minutes=payload.daily_minutes,
                    start_mode=payload.start_mode,
                    language=payload.language,
                    timezone_offset_minutes=learner_zone.learner_offset(
                        request, payload.timezone_offset_minutes, settings_obj),
                    activation_variant=payload.activation_variant,
                    **({"goals": payload.goals, "streak_target_days": payload.streak_target_days,
                        "preferred_focus": payload.preferred_focus}
                       if any(value is not None for value in (payload.goals, payload.streak_target_days, payload.preferred_focus)) else {}),
                )
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, DesktopCourseError) as exc:
            return course_error_response(exc)
        except Exception:
            logger.exception("Android onboarding completion failed")
            return _unavailable()

    @router.post("/api/v3/android/course/tracks/switch")
    async def android_course_track_switch(request: Request):
        try:
            payload = await validated_course_payload(
                request,
                AndroidCourseTrackSwitchRequest,
            )
            async with session_factory() as session:
                result = await service_factory(session, settings_obj).switch_course_track(
                    bearer_access_token(request),
                    target_track=payload.target_track,
                    level=payload.level,
                )
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, DesktopCourseError) as exc:
            return course_error_response(exc)
        except Exception:
            logger.exception("Android course track switch failed")
            return _unavailable()

    @router.post("/api/v3/android/course/hsk30/promo-shown")
    async def android_hsk30_promo_shown(request: Request):
        try:
            if request.query_params or await request.body():
                raise DesktopCourseError("android_request_invalid", status_code=422)
            async with session_factory() as session:
                result = await service_factory(
                    session,
                    settings_obj,
                ).mark_hsk30_promo_shown(
                    bearer_access_token(request)
                )
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, DesktopCourseError) as exc:
            return course_error_response(exc)
        except Exception:
            logger.exception("Android HSK 3.0 promo mark failed")
            return _unavailable()

    @router.get("/api/v3/android/course/foundation")
    async def android_foundation(request: Request):
        try:
            if request.query_params:
                raise DesktopCourseError("android_request_invalid", status_code=422)
            async with session_factory() as session:
                result = await service_factory(session, settings_obj).foundation(
                    bearer_access_token(request)
                )
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, DesktopCourseError) as exc:
            return course_error_response(exc)
        except Exception:
            logger.exception("Android foundation load failed")
            return _unavailable()

    @router.post("/api/v3/android/course/foundation/complete")
    async def android_foundation_complete(request: Request):
        try:
            payload = await validated_course_payload(
                request,
                AndroidFoundationCompleteRequest,
            )
            async with session_factory() as session:
                result = await service_factory(session, settings_obj).complete_foundation(
                    bearer_access_token(request),
                    foundation_id=payload.foundation_id,
                    foundation_version=payload.foundation_version,
                    speaking_bonus=payload.speaking_bonus,
                    event_id=payload.event_id,
                )
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, DesktopCourseError) as exc:
            return course_error_response(exc)
        except Exception:
            logger.exception("Android foundation completion failed")
            return _unavailable()

    @router.get("/api/v3/android/course/skip-test/{lesson_order}")
    async def android_skip_test_questions(request: Request, lesson_order: int):
        try:
            if request.query_params:
                raise DesktopCourseError("invalid_request", status_code=422)
            if not MIN_LESSON_ORDER <= lesson_order <= MAX_LESSON_ORDER:
                raise DesktopCourseError("invalid_lesson_order", status_code=422)
            async with session_factory() as session:
                result = await service_factory(session, settings_obj).skip_test_questions(
                    bearer_access_token(request),
                    lesson_order=lesson_order,
                )
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, DesktopCourseError) as exc:
            return course_error_response(exc)
        except Exception:
            logger.exception("Android skip test questions failed")
            return _unavailable()

    @router.get("/api/v3/android/course/lesson/{lesson_order}")
    async def android_course_lesson(request: Request, lesson_order: int):
        try:
            if not MIN_LESSON_ORDER <= lesson_order <= MAX_LESSON_ORDER:
                raise DesktopCourseError("invalid_lesson_order", status_code=422)
            # An ad-opened lesson carries the reference of the view that
            # opened it; the service verifies it against what it recorded.
            access_ref = str(request.query_params.get("access_ref") or "").strip()[:160]
            async with session_factory() as session:
                result = await service_factory(session, settings_obj).lesson(
                    bearer_access_token(request),
                    lesson_order=lesson_order,
                    access_ref=access_ref,
                    **_loop_capability(request), **_offer_client(request, settings_obj),
                )
            result = _legacy_n1_lesson_payload(
                result,
                supports_transfer=(
                    request.headers.get("x-hsk-n1-transfer", "").strip().lower() == "v1"
                ),
            )
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, DesktopCourseError) as exc:
            return course_error_response(exc)
        except Exception:
            logger.exception("Android course lesson failed")
            return _unavailable()

    @router.get("/api/v3/android/tts")
    async def android_tts(request: Request, text: str = ""):
        try:
            async with session_factory() as session:
                await DesktopAuthService(session, settings_obj).authenticate(
                    bearer_access_token(request)
                )
            phrase = _android_tts_text(text)
            path = await _android_tts_file(phrase)
            return FileResponse(
                path,
                media_type="audio/wav" if path.suffix == ".wav" else "audio/mpeg",
                headers=ANDROID_TTS_HEADERS,
            )
        except (DesktopAuthError, DesktopCourseError) as exc:
            return course_error_response(exc)
        except Exception:
            logger.exception("Android TTS failed")
            return _unavailable()

    @router.get("/api/v3/stroke")
    async def public_stroke(char: str = ""):
        """Public teaching data; no account, progress or entitlement information."""
        try:
            character = _android_stroke_char(char)
            path = ANDROID_STROKE_BUNDLED_DIR / f"{ord(character)}.json"
            if not path.is_file():
                raise DesktopCourseError("stroke_not_found", status_code=404)
            return FileResponse(path, media_type="application/json", headers={
                "Cache-Control": "public, max-age=604800",
                "X-Content-Type-Options": "nosniff",
            })
        except DesktopCourseError as exc:
            return course_error_response(exc)

    @router.get("/api/v3/android/stroke")
    async def android_stroke(request: Request, char: str = ""):
        """Stroke outlines for one character, so the app can show how it is written."""
        try:
            async with session_factory() as session:
                await DesktopAuthService(session, settings_obj).authenticate(
                    bearer_access_token(request)
                )
            path = await _android_stroke_file(_android_stroke_char(char))
            return FileResponse(
                path,
                media_type="application/json",
                headers=ANDROID_STROKE_HEADERS,
            )
        except (DesktopAuthError, DesktopCourseError) as exc:
            return course_error_response(exc)
        except Exception:
            logger.exception("Android stroke lookup failed")
            return _unavailable()

    @router.post("/api/v3/android/course/complete")
    async def android_course_complete(request: Request):
        try:
            payload = await validated_course_payload(
                request,
                AndroidCourseCompleteRequest,
            )
            async with session_factory() as session:
                service = (
                    service_factory(session, settings_obj, bot=bot)
                    if bot is not None
                    else service_factory(session, settings_obj)
                )
                optional = {}
                if request.headers.get("X-HSK-Course-Capabilities") == "learning_loop_v1":
                    optional["learning_loop_capability"] = "learning_loop_v1"
                if payload.run is not None:
                    optional["run"] = payload.run.model_dump()
                result = await service.complete(
                    bearer_access_token(request),
                    lesson_order=payload.lesson_order,
                    event_id=payload.event_id,
                    mistakes=[
                        mistake.model_dump(exclude_none=True)
                        for mistake in payload.mistakes
                    ],
                    access_ref=payload.access_ref,
                    expected_level=payload.expected_level,
                    **optional,
                )
            learner = getattr(service, "finished_by", None)
            note = (BackgroundTask(play_limit_note.send, session_factory, settings_obj, bot, learner)
                    if bot is not None and play_limit_note.wanted(
                        settings_obj, learner, request.headers.get("X-HSK-Android-Channel")) else None)
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"}, background=note)
        except (DesktopAuthError, DesktopCourseError) as exc:
            return course_error_response(exc)
        except Exception:
            logger.exception("Android course completion failed")
            return _unavailable()

    @router.post("/api/v3/android/lesson/unlock")
    async def android_lesson_unlock(request: Request):
        """The Mini App's skip-ahead test, on the same shared rules.

        A spent daily allowance closes this route too, so the test cannot be
        used to step past the limit the next lesson is already refusing.
        """
        try:
            payload = await validated_course_payload(
                request,
                AndroidLessonUnlockRequest,
            )
            async with session_factory() as session:
                result = await service_factory(session, settings_obj).unlock_lesson(
                    bearer_access_token(request),
                    lesson_order=payload.lesson_order,
                    score=payload.score,
                    expected_level=payload.expected_level,
                )
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, DesktopCourseError) as exc:
            return course_error_response(exc)
        except Exception:
            logger.exception("Android lesson unlock failed")
            return _unavailable()

    @router.post("/api/v3/android/course/reward-chest/open")
    async def android_reward_chest_open(request: Request):
        """Open the same server-owned XP chest exposed by the Mini App."""
        try:
            if await request.body():
                raise DesktopCourseError("android_request_invalid", status_code=422)
            async with session_factory() as session:
                result = await service_factory(session, settings_obj).open_reward_chest(
                    bearer_access_token(request)
                )
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, DesktopCourseError) as exc:
            return course_error_response(exc)
        except Exception:
            logger.exception("Android reward chest failed")
            return _unavailable()

    @router.get("/api/v3/android/course/year-review")
    async def android_year_review(request: Request):
        """ALR-19: the signed-in learner's own year in review (read-only)."""
        try:
            if request.query_params:
                raise DesktopCourseError("android_request_invalid", status_code=422)
            async with session_factory() as session:
                result = await service_factory(session, settings_obj).year_review(
                    bearer_access_token(request)
                )
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, DesktopCourseError) as exc:
            return course_error_response(exc)
        except Exception:
            logger.exception("Android year review failed")
            return _unavailable()

    @router.get("/api/v3/android/course/streak-month")
    async def android_streak_month(request: Request):
        """One month of the signed-in learner's own streak calendar (read-only)."""
        try:
            asked = request.query_params.get("month")
            if set(request.query_params) - {"month"}:
                raise DesktopCourseError("android_request_invalid", status_code=422)
            async with session_factory() as session:
                result = await service_factory(session, settings_obj).streak_month(
                    bearer_access_token(request), asked
                )
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, DesktopCourseError) as exc:
            return course_error_response(exc)
        except Exception:
            logger.exception("Android streak month failed")
            return _unavailable()

    @router.post("/api/v3/android/preferences/study")
    async def android_study_preferences(request: Request):
        try:
            payload = await validated_course_payload(request, AndroidStudyPreferencesRequest)
            async with session_factory() as session:
                result = await service_factory(session, settings_obj).set_study_preferences(
                    bearer_access_token(request),
                    goal=payload.goal,
                    daily_minutes=payload.daily_minutes,
                    preferred_focus=payload.preferred_focus,
                    daily_goal_xp=payload.daily_goal_xp,
                    streak_target_days=payload.streak_target_days,
                    moment=payload.moment,
                    streak_repair=payload.streak_repair,
                    study_time=payload.study_time,
                    **({"offer_report": payload.pro_offer, "offer_client": pro_offer.android_client(
                        request.headers.get("X-HSK-Android-Channel"))} if payload.pro_offer else {}),
                    optin=payload.optin,
                )
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, DesktopCourseError) as exc:
            return course_error_response(exc)
        except Exception:
            logger.exception("Android study preferences update failed")
            return _unavailable()

    @router.post("/api/v3/android/preferences/language")
    async def android_course_language(request: Request):
        try:
            payload = await validated_course_payload(
                request,
                DesktopCourseLanguageRequest,
            )
            async with session_factory() as session:
                result = await service_factory(session, settings_obj).set_language(
                    bearer_access_token(request),
                    language=payload.language,
                )
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, DesktopCourseError) as exc:
            return course_error_response(exc)
        except Exception:
            logger.exception("Android course language update failed")
            return _unavailable()

    @router.get("/api/v3/android/dictionary")
    async def android_dictionary(request: Request):
        try:
            if request.query_params:
                raise DesktopCourseError("android_request_invalid", status_code=422)
            async with session_factory() as session:
                context = await DesktopAuthService(session, settings_obj).authenticate(
                    bearer_access_token(request),
                )
                user = context.user
                language = getattr(user, "language", None)

            version = dictionary_version()
            etag = f'W/"dictionary-{version}"'
            if version and request.headers.get("If-None-Match") == etag:
                return Response(
                    status_code=304,
                    headers={"ETag": etag, "Cache-Control": "private, max-age=0"},
                )

            words = dictionary_for_language(language)
            return JSONResponse(
                content={
                    "ok": True,
                    "version": version,
                    "language": str(language or "ru"),
                    "words": words,
                },
                headers={
                    "ETag": etag,
                    "Cache-Control": "private, max-age=0",
                },
            )
        except (DesktopAuthError, DesktopCourseError) as exc:
            return course_error_response(exc)
        except Exception:
            logger.exception("Android dictionary failed")
            return _unavailable()

    @router.post("/api/v3/android/preferences/notifications")
    async def android_course_notifications(request: Request):
        try:
            payload = await validated_course_payload(
                request,
                DesktopCourseNotificationsRequest,
            )
            async with session_factory() as session:
                result = await service_factory(session, settings_obj).set_notifications(
                    bearer_access_token(request),
                    enabled=payload.enabled,
                )
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
        except (DesktopAuthError, DesktopCourseError) as exc:
            return course_error_response(exc)
        except Exception:
            logger.exception("Android course notifications update failed")
            return _unavailable()

    return router
