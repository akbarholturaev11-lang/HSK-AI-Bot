"""Learner side of the P7 HSK AI ⇄ HSK AI Shop bridge (§11.3, §11.4).

One contract for the Telegram Mini App, the iPhone PWA and Android, using the
same account authentication as the other ``/api/v3`` learner routes:

* ``POST …/shop/qr/claim`` — claim one Shop Premium QR code as a personal
  Pro offer (``{"token": "<Shop P7 token>"}``).
* ``POST …/shop/milestones`` — signed proofs for reached milestones that the
  Shop exchanges for LakLak coupons (``{}``).

Server to server, the Shop publishes its signed catalog snapshot to
``POST /api/shop/p7/catalog-snapshot`` (``{"snapshot": "<Shop P7 token>"}``);
the signature is the authentication, and only a newer revision is stored.

Everything answers ``shop_unavailable`` until P7 is configured, and the
owner policies are OFF by default. Tokens and proofs are never logged.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.api.course_adaptive import Surface, _RequestError, authenticated_course_user
from app.services.desktop_auth_service import DesktopAuthError
from app.services.pwa_auth_service import PwaAuthError
from app.services.shop_catalog_snapshot import SNAPSHOT_MAX_CHARS, accept_snapshot
from app.services.shop_milestones import milestone_proofs
from app.services.shop_p7 import MAX_TOKEN_CHARS, P7Error, request_country
from app.services.shop_premium_qr import claim_premium_qr

logger = logging.getLogger(__name__)
HEADERS = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}
MAX_BODY_BYTES = MAX_TOKEN_CHARS + 256


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class ClaimRequest(_Strict):
    token: str = Field(min_length=1, max_length=MAX_TOKEN_CHARS)


class EmptyRequest(_Strict):
    pass


class SnapshotRequest(_Strict):
    snapshot: str = Field(min_length=1, max_length=SNAPSHOT_MAX_CHARS)


def _error(code: str, status_code: int) -> JSONResponse:
    return JSONResponse({"ok": False, "error": code}, status_code=status_code, headers=HEADERS)


async def _payload(request: Request, model, max_bytes: int = MAX_BODY_BYTES):
    if request.query_params:
        raise _RequestError("shop_request_invalid", 422)
    content_type = str(request.headers.get("Content-Type", "") or "")
    if content_type.split(";", 1)[0].strip().lower() != "application/json":
        raise _RequestError("shop_request_invalid", 415)
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > max_bytes:
            raise _RequestError("shop_request_too_large", 413)
    try:
        return model.model_validate_json(bytes(body))
    except (ValidationError, ValueError, TypeError):
        raise _RequestError("shop_request_invalid", 422) from None


def create_shop_learner_router(*, session_factory, settings_obj):
    router = APIRouter(tags=["shop-learner"])

    async def _run(request: Request, surface: Surface, model, action) -> JSONResponse:
        try:
            payload = await _payload(request, model)
            async with session_factory() as session:
                user = await authenticated_course_user(session, request, surface, settings_obj)
                result = await action(session, user, payload)
                # Refusals raise before this point, so nothing they touched commits.
                await session.commit()
            return JSONResponse({"ok": True, **result}, headers=HEADERS)
        except P7Error as exc:
            return _error(exc.code, exc.status_code)
        except _RequestError as exc:
            return _error(exc.code, exc.status_code)
        except PwaAuthError as exc:
            return _error(exc.code, exc.status_code)
        except DesktopAuthError as exc:
            return _error(getattr(exc, "code", "android_auth_required"), getattr(exc, "status_code", 401))
        except Exception:  # noqa: BLE001 — never echo a token; the lesson continues
            logger.error("Shop learner request failed (%s)", surface)
            return _error("shop_unavailable", 503)

    def _claim(surface: Surface):
        async def claim(request: Request) -> JSONResponse:
            return await _run(request, surface, ClaimRequest,
                              lambda session, user, payload: claim_premium_qr(
                                  session, user, payload.token, settings_obj))
        return claim

    def _milestones(surface: Surface):
        async def milestones(request: Request) -> JSONResponse:
            country = request_country(request.headers, settings_obj)
            return await _run(request, surface, EmptyRequest,
                              lambda session, user, payload: milestone_proofs(
                                  session, user, settings_obj, country=country))
        return milestones

    @router.post("/api/shop/p7/catalog-snapshot")
    async def catalog_snapshot(request: Request) -> JSONResponse:
        try:
            payload = await _payload(request, SnapshotRequest, SNAPSHOT_MAX_CHARS + 256)
            async with session_factory() as session:
                result = await accept_snapshot(session, payload.snapshot, settings_obj)
                await session.commit()
            return JSONResponse({"ok": True, **result}, headers=HEADERS)
        except P7Error as exc:
            return _error(exc.code, exc.status_code)
        except _RequestError as exc:
            return _error(exc.code, exc.status_code)
        except Exception:  # noqa: BLE001 — never echo the snapshot
            logger.error("Shop catalog snapshot intake failed")
            return _error("shop_unavailable", 503)

    # Literal paths, so route inventories (monitoring, analytics) see every one.
    router.add_api_route("/api/v3/shop/qr/claim", _claim("telegram"), methods=["POST"])
    router.add_api_route("/api/v3/pwa/shop/qr/claim", _claim("iphone_pwa"), methods=["POST"])
    router.add_api_route("/api/v3/android/shop/qr/claim", _claim("android"), methods=["POST"])
    router.add_api_route("/api/v3/shop/milestones", _milestones("telegram"), methods=["POST"])
    router.add_api_route("/api/v3/pwa/shop/milestones", _milestones("iphone_pwa"), methods=["POST"])
    router.add_api_route("/api/v3/android/shop/milestones", _milestones("android"), methods=["POST"])
    return router
