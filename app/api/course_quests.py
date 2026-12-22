"""Quests on the three learner surfaces: opening a chest. The page itself is drawn from the course map."""
from __future__ import annotations

from datetime import date
from typing import Literal

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict

from app.api.course_adaptive import HEADERS, _RequestError, _payload, authenticated_course_user
from app.services.course_quests_service import CourseQuestsService, QuestsError
from app.services.desktop_auth_service import DesktopAuthError
from app.services.monitoring.backend import report_server_failure
from app.services.pwa_auth_service import PwaAuthError


class ChestRequest(BaseModel):
    """`day`: the day the chest was earned; for the week, its Monday."""

    model_config = ConfigDict(extra="forbid", strict=True)
    chest: Literal["first", "all", "both", "week"]
    day: date


def create_course_quests_router(*, session_factory, settings_obj):
    router = APIRouter(tags=["course-quests"])

    def endpoint(surface):
        async def handle(request: Request):
            try:
                payload = await _payload(request, ChestRequest)
                async with session_factory() as session:
                    user = await authenticated_course_user(session, request, surface, settings_obj)
                    result = await CourseQuestsService(session, settings_obj).open_chest(
                        user, payload.chest, payload.day)
                    await session.commit()
                return JSONResponse(result, headers=HEADERS)
            except (QuestsError, _RequestError, PwaAuthError, DesktopAuthError) as exc:
                code = str(getattr(exc, "code", "quests_auth_required")).replace("adaptive_", "quests_")
                return JSONResponse({"ok": False, "error": code},
                                    status_code=getattr(exc, "status_code", 401), headers=HEADERS)
            except Exception:  # no learner data or exception text in telemetry
                report_server_failure("learning_rewards", "server_exception", "v3_quests_chest")
                return JSONResponse({"ok": False, "error": "quests_unavailable"}, status_code=503, headers=HEADERS)
        return handle

    # Literal registrations keep every real route visible to the source inventory/monitoring guard.
    router.add_api_route("/api/v3/quests/chest", endpoint("telegram"), methods=["POST"])
    router.add_api_route("/api/v3/pwa/quests/chest", endpoint("iphone_pwa"), methods=["POST"])
    router.add_api_route("/api/v3/android/quests/chest", endpoint("android"), methods=["POST"])
    return router
