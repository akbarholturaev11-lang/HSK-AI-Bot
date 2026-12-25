"""One lesson back for a watched video (app/services/limit_restore.py).

``{"video": id}`` starts a viewing and answers its ``view_id``;
``{"view_id": n}`` ends it and gives the lesson. The same contract for the
Telegram Mini App, the learner PWA and Android Direct.
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from app.api.course_adaptive import Surface, _RequestError, authenticated_course_user
from app.api.monitoring_intake import read_bounded_json
from app.services import limit_restore, pro_offer
from app.services.desktop_auth_service import DesktopAuthError
from app.services.monitoring.intake import IntakeRejected
from app.services.pwa_auth_service import PwaAuthError

logger = logging.getLogger(__name__)
AD_CLIENT: dict[Surface, str] = {"telegram": "miniapp", "iphone_pwa": "pwa", "android": "android"}


class RestoreRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    video: str | None = Field(default=None, pattern=r"^[a-z_]{2,16}:[A-Za-z0-9_-]{1,64}$")
    view_id: int | None = Field(default=None, ge=1, le=2147483647)

    @model_validator(mode="after")
    def one_step(self):
        if (self.video is None) == (self.view_id is None):
            raise ValueError("video or view_id")
        return self


def create_limit_restore_router(*, session_factory, settings_obj) -> APIRouter:
    router = APIRouter(tags=["limit-restore"])

    def _answer(content: dict, status_code: int = 200) -> JSONResponse:
        return JSONResponse(content, status_code=status_code, headers={"Cache-Control": "no-store"})

    def _route(surface: Surface):
        async def restore(request: Request) -> JSONResponse:
            try:
                body = RestoreRequest.model_validate(await read_bounded_json(request, 256))
                async with session_factory() as session:
                    user = await authenticated_course_user(session, request, surface, settings_obj)
                    if body.video is not None:
                        if not pro_offer.is_open(settings_obj, user.id):  # the video lives in the limit window alone
                            raise limit_restore.RestoreError("restore_not_available")
                        view_id = await limit_restore.start(
                            session, user, settings_obj, video_id=body.video, client=AD_CLIENT[surface],
                            country=limit_restore.phone_place(request, settings_obj))
                        result = {"ok": True, "view_id": view_id}
                    else:
                        await limit_restore.finish(session, user, view_id=body.view_id)
                        result = {"ok": True}
                    await session.commit()
                return _answer(result)
            except (IntakeRejected, ValidationError):
                return _answer({"ok": False, "error": "restore_request_invalid"}, 422)
            except (limit_restore.RestoreError, _RequestError, PwaAuthError, DesktopAuthError) as exc:
                return _answer({"ok": False, "error": exc.code}, exc.status_code)
        return restore

    # Literal paths, so route inventories (monitoring, analytics) see every one.
    router.add_api_route("/api/v3/limits/restore", _route("telegram"), methods=["POST"])
    router.add_api_route("/api/v3/pwa/limits/restore", _route("iphone_pwa"), methods=["POST"])
    router.add_api_route("/api/v3/android/limits/restore", _route("android"), methods=["POST"])
    return router
