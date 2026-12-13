"""Bearer-authenticated device-link adapter for the native Android client.

This module is a thin transport layer only. Every cryptographic, session,
device-binding and rate-limiting decision stays inside the shared
``DesktopAuthService``; nothing security-relevant is duplicated here.

The Android link flow keeps the exact security properties of the desktop flow:
the 8-character display code and polling secret are never placed in the
Telegram deep link, the bot receives only an opaque one-time request id,
approval is explicit, the code remains available as a manual fallback, and
refresh tokens rotate with reuse detection.
"""

from __future__ import annotations

import logging
from typing import Any, Callable, Literal

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from app.api.desktop_auth import (
    AppVersion,
    InstallationKey,
    LinkRequestId,
    OpaqueSecret,
    auth_error_response,
    bearer_access_token,
    validated_auth_payload,
)
from app.services.desktop_auth_service import DesktopAuthError, DesktopAuthService
from app.services.pwa_auth_service import PWA_HANDOFF_TTL_SECONDS, PwaAuthError, PwaAuthService
from app.services.monitoring.backend import report_server_failure


logger = logging.getLogger(__name__)

ANDROID_PLATFORM = "android"


class AndroidLinkStartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    platform: Literal["android"] = ANDROID_PLATFORM
    app_version: AppVersion
    installation_key: InstallationKey
    language: Literal["uz", "ru", "tj"] | None = None
    referral_code: str | None = Field(default=None, max_length=64)


class AndroidLinkStatusRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    link_request_id: LinkRequestId
    polling_secret: OpaqueSecret


class AndroidRefreshRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    refresh_token: OpaqueSecret


class AndroidRevokeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    revoke_device: bool = False


class AndroidWebsiteHandoffRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    destination: str = Field(strict=True, min_length=1, max_length=1024)


def _unavailable() -> JSONResponse:
    return auth_error_response(
        DesktopAuthError("android_auth_unavailable", status_code=503)
    )


def create_android_auth_router(
    *,
    session_factory,
    settings_obj: Any,
    service_factory: Callable[..., DesktopAuthService] = DesktopAuthService,
) -> APIRouter:
    router = APIRouter(tags=["android-auth"])

    @router.post("/api/v3/android-auth/website-handoff")
    async def android_website_handoff(request: Request):
        try:
            payload = await validated_auth_payload(request, AndroidWebsiteHandoffRequest)
            async with session_factory() as session:
                url = await PwaAuthService(session, settings_obj).issue_android_website_handoff(
                    access_token=bearer_access_token(request), destination=payload.destination,
                )
            return JSONResponse(
                {"ok": True, "url": url, "expires_in": PWA_HANDOFF_TTL_SECONDS},
                headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"},
            )
        except (DesktopAuthError, PwaAuthError) as exc:
            return auth_error_response(exc)
        except Exception:
            report_server_failure("auth_session", "server_exception", "v3_android_auth_website_handoff")
            return _unavailable()

    @router.post("/api/v3/android-auth/link/start")
    async def android_link_start(request: Request):
        try:
            payload = await validated_auth_payload(request, AndroidLinkStartRequest)
            async with session_factory() as session:
                result = await service_factory(session, settings_obj).start_link(
                    platform=ANDROID_PLATFORM,
                    app_version=payload.app_version,
                    installation_key=payload.installation_key.get_secret_value(),
                    language=payload.language,
                    **({"referral_code": payload.referral_code} if payload.referral_code else {}),
                )
                # The Android login screen already owns the signed-out language.
                # Persist it for signup and carry it in the bot deep link so a brand-new Telegram
                # account is greeted in the exact language selected in the app.
                if payload.language and result.get("bot_deep_link"):
                    result["bot_deep_link"] = f'{result["bot_deep_link"]}_{payload.language}'
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
        except DesktopAuthError as exc:
            return auth_error_response(exc)
        except Exception:
            logger.exception("Android link start failed")
            return _unavailable()

    @router.post("/api/v3/android-auth/link/status")
    async def android_link_status(request: Request):
        try:
            payload = await validated_auth_payload(request, AndroidLinkStatusRequest)
            async with session_factory() as session:
                result = await service_factory(session, settings_obj).poll_link(
                    link_request_id=payload.link_request_id,
                    polling_secret=payload.polling_secret.get_secret_value(),
                )
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
        except DesktopAuthError as exc:
            return auth_error_response(exc)
        except Exception:
            logger.exception("Android link status failed")
            return _unavailable()

    @router.post("/api/v3/android-auth/refresh")
    async def android_refresh(request: Request):
        try:
            payload = await validated_auth_payload(request, AndroidRefreshRequest)
            async with session_factory() as session:
                result = await service_factory(session, settings_obj).refresh(
                    payload.refresh_token.get_secret_value()
                )
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
        except DesktopAuthError as exc:
            return auth_error_response(exc)
        except Exception:
            logger.exception("Android refresh failed")
            return _unavailable()

    @router.post("/api/v3/android-auth/revoke")
    async def android_revoke(request: Request):
        try:
            payload = await validated_auth_payload(request, AndroidRevokeRequest)
            async with session_factory() as session:
                result = await service_factory(session, settings_obj).revoke(
                    bearer_access_token(request),
                    revoke_device=payload.revoke_device,
                )
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
        except DesktopAuthError as exc:
            return auth_error_response(exc)
        except Exception:
            logger.exception("Android revoke failed")
            return _unavailable()

    @router.get("/api/v3/android/bootstrap")
    async def android_bootstrap(
        request: Request,
        app_version: AppVersion | None = None,
    ):
        try:
            async with session_factory() as session:
                result = await service_factory(session, settings_obj).bootstrap(
                    bearer_access_token(request),
                    app_version=app_version,
                )
            return JSONResponse(content=result, headers={"Cache-Control": "no-store"})
        except DesktopAuthError as exc:
            return auth_error_response(exc)
        except Exception:
            logger.exception("Android bootstrap failed")
            return _unavailable()

    return router
