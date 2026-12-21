"""Isolated, fail-closed parent-admin to HSK AI SHOP owner bridge.

Signs short-lived compact EdDSA (Ed25519) JWS assertions matching the exact
contract verified by ``HSK AI SHOP/backend/src/auth/bridge.ts``:
- Header: strictly ``{"alg": "EdDSA", "typ": "JWT"}`` (never ``kid``).
- Claims: ``iss="hsk-ai-admin"``, ``aud="hsk-ai-shop"``, ``sub``, ``scope``,
  ``iat``, ``exp`` (``exp - iat <= 120``), ``jti`` (16..64 URL-safe chars).
- Step-up assertions (``scope="shop.owner.step_up"``) additionally require a
  consumed WebAuthn passkey step-up receipt bound to the exact ``action``
  (1..64 chars) and ``payload_hash`` (64 lowercase hex SHA-256).

Disabled by default (fail-closed) when the feature flag, HTTPS Shop origin, or
Ed25519 signing key is absent or invalid. Does not touch learner PWA or
analytics flows.
"""
from __future__ import annotations

import base64
import json
import logging
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Callable
from urllib.parse import urlsplit

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import load_pem_private_key
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.admin_api.pwa_google_transport import _PRIVATE_HEADERS, _reply
from app.admin_api.pwa_sessions import ADMIN_PWA_COOKIE_NAME, authenticate_admin_pwa_session
from app.admin_api.pwa_step_up import consume_step_up_in_mutation
from app.admin_api.pwa_webauthn_transport import _body, _guard_post

logger = logging.getLogger(__name__)

BRIDGE_ISSUER = "hsk-ai-admin"
BRIDGE_AUDIENCE = "hsk-ai-shop"
BRIDGE_SCOPE_OWNER = "shop.owner"
BRIDGE_SCOPE_STEP_UP = "shop.owner.step_up"
BRIDGE_DEFAULT_TTL_SECONDS = 60
BRIDGE_MAX_LIFETIME_SECONDS = 120
BRIDGE_MAX_ASSERTION_LENGTH = 2048
STEP_UP_ACTION_NAME = "shop.bridge_step_up"
STEP_UP_TARGET = "shop"

_SUBJECT_RE = re.compile(r"^[A-Za-z0-9:._-]{1,128}$")
_JTI_RE = re.compile(r"^[A-Za-z0-9_-]{16,64}$")
_SHA256_HEX_RE = re.compile(r"^[0-9a-f]{64}$")
_ALLOWED_SCOPES = frozenset({BRIDGE_SCOPE_OWNER, BRIDGE_SCOPE_STEP_UP})


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _valid_https_origin(value: str) -> str | None:
    if not isinstance(value, str):
        return None
    raw = value.strip()
    if not raw:
        return None
    try:
        parsed = urlsplit(raw)
    except Exception:
        return None
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
    ):
        return None
    return f"https://{parsed.netloc}"


def load_bridge_private_key(raw: str) -> Ed25519PrivateKey | None:
    """Parse an Ed25519 private key from raw 32-byte base64/base64url or PEM."""
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    if not text:
        return None
    if text.startswith("-----BEGIN"):
        try:
            loaded = load_pem_private_key(text.encode("utf-8"), password=None)
        except Exception:
            return None
        return loaded if isinstance(loaded, Ed25519PrivateKey) else None
    padded = text + ("=" * ((4 - len(text) % 4) % 4))
    for decoder in (base64.urlsafe_b64decode, base64.b64decode):
        try:
            seed = decoder(padded.encode("ascii"))
        except Exception:
            continue
        if len(seed) == 32:
            try:
                return Ed25519PrivateKey.from_private_bytes(seed)
            except Exception:
                return None
    return None


def shop_bridge_origin(settings_obj: Any) -> str | None:
    """Return the validated Shop HTTPS origin when bridge is fully configured."""
    if not bool(getattr(settings_obj, "ADMIN_PWA_ENABLED", False)):
        return None
    if not bool(getattr(settings_obj, "ADMIN_PWA_SHOP_BRIDGE_ENABLED", False)):
        return None
    if _valid_https_origin(str(getattr(settings_obj, "ADMIN_PWA_PUBLIC_ORIGIN", "") or "")) is None:
        return None
    origin = _valid_https_origin(str(getattr(settings_obj, "ADMIN_PWA_SHOP_API_ORIGIN", "") or ""))
    if origin is None:
        return None
    if load_bridge_private_key(str(getattr(settings_obj, "ADMIN_PWA_SHOP_BRIDGE_PRIVATE_KEY", "") or "")) is None:
        return None
    return origin


def shop_bridge_configured(settings_obj: Any) -> bool:
    return shop_bridge_origin(settings_obj) is not None


def owner_subject(user_id: int) -> str:
    subject = f"admin:{int(user_id)}"
    if not _SUBJECT_RE.fullmatch(subject):
        raise ValueError("invalid_bridge_subject")
    return subject


def sign_shop_bridge_assertion(
    *,
    private_key: Ed25519PrivateKey,
    subject: str,
    scope: str,
    now: datetime | None = None,
    ttl_seconds: int = BRIDGE_DEFAULT_TTL_SECONDS,
    action: str | None = None,
    payload_hash: str | None = None,
    jti: str | None = None,
) -> tuple[str, datetime]:
    """Sign a compact EdDSA JWS assertion strictly matching Shop bridge.ts."""
    if scope not in _ALLOWED_SCOPES:
        raise ValueError("invalid_bridge_scope")
    if not isinstance(subject, str) or not _SUBJECT_RE.fullmatch(subject):
        raise ValueError("invalid_bridge_subject")
    if not isinstance(ttl_seconds, int) or isinstance(ttl_seconds, bool) or not (1 <= ttl_seconds <= BRIDGE_MAX_LIFETIME_SECONDS):
        raise ValueError("invalid_bridge_ttl")

    token_jti = jti if jti is not None else secrets.token_urlsafe(24)
    if not isinstance(token_jti, str) or not _JTI_RE.fullmatch(token_jti):
        raise ValueError("invalid_bridge_jti")

    stamp = now if now is not None else datetime.now(timezone.utc)
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    else:
        stamp = stamp.astimezone(timezone.utc)
    iat = int(stamp.timestamp())
    exp = iat + ttl_seconds

    header = {"alg": "EdDSA", "typ": "JWT"}
    payload: dict[str, Any] = {
        "iss": BRIDGE_ISSUER,
        "aud": BRIDGE_AUDIENCE,
        "sub": subject,
        "scope": scope,
        "iat": iat,
        "exp": exp,
        "jti": token_jti,
    }
    if scope == BRIDGE_SCOPE_STEP_UP:
        if not isinstance(action, str) or not (1 <= len(action) <= 64):
            raise ValueError("invalid_bridge_action")
        if not isinstance(payload_hash, str) or not _SHA256_HEX_RE.fullmatch(payload_hash):
            raise ValueError("invalid_bridge_payload_hash")
        payload["action"] = action
        payload["payload_hash"] = payload_hash
    else:
        if action is not None or payload_hash is not None:
            raise ValueError("unexpected_step_up_claims")

    header_b64 = _b64url(json.dumps(header, separators=(",", ":"), ensure_ascii=True).encode("utf-8"))
    payload_b64 = _b64url(json.dumps(payload, separators=(",", ":"), ensure_ascii=True).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    signature_b64 = _b64url(private_key.sign(signing_input))
    assertion = f"{header_b64}.{payload_b64}.{signature_b64}"
    if len(assertion) > BRIDGE_MAX_ASSERTION_LENGTH:
        raise ValueError("bridge_assertion_too_long")
    return assertion, datetime.fromtimestamp(exp, tz=timezone.utc)


def create_admin_pwa_shop_bridge_router(
    *,
    settings_obj: Any,
    session_factory: Callable | None = None,
    now_fn: Callable[[], datetime] | None = None,
) -> APIRouter:
    router = APIRouter(tags=["admin-pwa-shop-bridge"])

    def _current_time() -> datetime:
        return now_fn() if now_fn is not None else datetime.now(timezone.utc)

    def _bridge_ready(request: Request) -> tuple[str | None, Ed25519PrivateKey | None, JSONResponse | None]:
        failure = _guard_post(request, settings_obj)
        if failure is not None:
            return None, None, failure
        origin = shop_bridge_origin(settings_obj)
        if origin is None:
            return None, None, _reply(404, "shop_bridge_disabled")
        key = load_bridge_private_key(str(getattr(settings_obj, "ADMIN_PWA_SHOP_BRIDGE_PRIVATE_KEY", "") or ""))
        if key is None:
            return None, None, _reply(404, "shop_bridge_disabled")
        if session_factory is None:
            return None, None, _reply(503, "admin_pwa_auth_not_ready")
        return origin, key, None

    @router.post("/api/admin/v1/shop/bridge/assertion")
    async def issue_owner_assertion(request: Request):
        origin, key, failure = _bridge_ready(request)
        if failure is not None or origin is None or key is None:
            return failure
        cookie = request.cookies.get(ADMIN_PWA_COOKIE_NAME, "")
        if not cookie:
            return _reply(401, "admin_pwa_unauthorized")
        body = await _body(request, 256)
        if body is None or body != {}:
            return _reply(400, "admin_pwa_invalid_payload")
        try:
            async with session_factory() as db:
                actor = await authenticate_admin_pwa_session(db, cookie, settings_obj, now=_current_time())
        except Exception:
            logger.exception("Admin PWA shop bridge session check unavailable")
            return _reply(503, "admin_pwa_auth_unavailable")
        if actor is None:
            return _reply(401, "admin_pwa_unauthorized")
        if actor.auth_method != "webauthn":
            return _reply(403, "admin_pwa_webauthn_required")
        assertion, expires_at = sign_shop_bridge_assertion(
            private_key=key,
            subject=owner_subject(actor.user_id),
            scope=BRIDGE_SCOPE_OWNER,
            now=_current_time(),
        )
        return JSONResponse(
            content={
                "ok": True,
                "assertion": assertion,
                "expires_at": expires_at.isoformat(),
                "shop_origin": origin,
            },
            headers=_PRIVATE_HEADERS,
        )

    @router.post("/api/admin/v1/shop/bridge/step-up")
    async def issue_step_up_assertion(request: Request):
        origin, key, failure = _bridge_ready(request)
        if failure is not None or origin is None or key is None:
            return failure
        cookie = request.cookies.get(ADMIN_PWA_COOKIE_NAME, "")
        if not cookie:
            return _reply(401, "admin_pwa_unauthorized")
        body = await _body(request, 1024)
        if body is None or set(body) != {"step_up_id", "action", "payload_hash"}:
            return _reply(400, "admin_pwa_invalid_payload")
        step_up_id = body["step_up_id"]
        action = body["action"]
        payload_hash = body["payload_hash"]
        if (
            not isinstance(step_up_id, str)
            or not isinstance(action, str)
            or not (1 <= len(action) <= 64)
            or not isinstance(payload_hash, str)
            or not _SHA256_HEX_RE.fullmatch(payload_hash)
        ):
            return _reply(400, "admin_pwa_invalid_payload")
        stamp = _current_time()
        try:
            async with session_factory() as db:
                async with db.begin():
                    consumed = await consume_step_up_in_mutation(
                        db,
                        session_cookie=cookie,
                        step_up_id=step_up_id,
                        action=STEP_UP_ACTION_NAME,
                        target=STEP_UP_TARGET,
                        payload={"shop_action": action, "payload_hash": payload_hash},
                        settings_obj=settings_obj,
                        now=stamp,
                    )
                    if not consumed:
                        return _reply(403, "admin_pwa_step_up_denied")
                    actor = await authenticate_admin_pwa_session(db, cookie, settings_obj, now=stamp)
                    if actor is None or actor.auth_method != "webauthn":
                        return _reply(403, "admin_pwa_step_up_denied")
        except Exception:
            logger.exception("Admin PWA shop bridge step-up unavailable")
            return _reply(503, "admin_pwa_auth_unavailable")
        assertion, expires_at = sign_shop_bridge_assertion(
            private_key=key,
            subject=owner_subject(actor.user_id),
            scope=BRIDGE_SCOPE_STEP_UP,
            now=stamp,
            action=action,
            payload_hash=payload_hash,
        )
        return JSONResponse(
            content={
                "ok": True,
                "assertion": assertion,
                "expires_at": expires_at.isoformat(),
                "shop_origin": origin,
            },
            headers=_PRIVATE_HEADERS,
        )

    return router
