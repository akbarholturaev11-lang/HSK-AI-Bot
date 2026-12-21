"""Tests for isolated fail-closed Admin PWA -> HSK AI SHOP owner bridge."""
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import re
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
)
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.admin_api.pwa_bootstrap import create_admin_pwa_bootstrap_router
from app.admin_api.pwa_sessions import ADMIN_PWA_COOKIE_NAME
from app.admin_api.pwa_shop_bridge import (
    BRIDGE_AUDIENCE,
    BRIDGE_ISSUER,
    BRIDGE_MAX_ASSERTION_LENGTH,
    BRIDGE_MAX_LIFETIME_SECONDS,
    BRIDGE_SCOPE_OWNER,
    BRIDGE_SCOPE_STEP_UP,
    STEP_UP_ACTION_NAME,
    STEP_UP_TARGET,
    create_admin_pwa_shop_bridge_router,
    load_bridge_private_key,
    shop_bridge_configured,
    sign_shop_bridge_assertion,
)
from app.admin_api.pwa_step_up import begin_step_up, verify_step_up
from app.db.models.admin_pwa import AdminPwaSession
from app.db.models.admin_pwa_step_up import AdminPwaStepUp
from app.db.models.admin_pwa_authority import AdminPwaAuthority
from app.db.models.admin_pwa_webauthn import AdminPwaCredential
from app.db.models.user import User

# Real wall-clock anchor: the bootstrap router checks session expiry with the
# real clock, so a fixed date would turn this suite into a time bomb.
NOW = datetime.now(timezone.utc).replace(microsecond=0)
ADMIN_ORIGIN = "https://hskai.app"
SHOP_ORIGIN = "https://shop.example.com"
WRONG_ORIGIN = "https://other.example.com"
WEBAUTHN_COOKIE = "W" * 64
OTHER_COOKIE = "G" * 64
CRED_ID = b"shop-bridge-cred-id"
USER_HANDLE = b"H" * 32
VALID_SHA256 = "a" * 64

_SUBJECT_RE = re.compile(r"^[A-Za-z0-9:._-]{1,128}$")
_JTI_RE = re.compile(r"^[A-Za-z0-9_-]{16,64}$")


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(part: str) -> bytes:
    padded = part + ("=" * ((4 - len(part) % 4) % 4))
    return base64.urlsafe_b64decode(padded.encode("ascii"))


def _decode_and_verify_jws(assertion: str, public_key) -> tuple[dict, dict, bytes]:
    assert len(assertion) <= BRIDGE_MAX_ASSERTION_LENGTH
    parts = assertion.split(".")
    assert len(parts) == 3
    header_b64, payload_b64, sig_b64 = parts
    sig = _b64url_decode(sig_b64)
    assert len(sig) == 64
    public_key.verify(sig, f"{header_b64}.{payload_b64}".encode("ascii"))
    header = json.loads(_b64url_decode(header_b64).decode("utf-8"))
    payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    return header, payload, sig


class _AsyncSessionAdapter:
    def __init__(self, session: Session):
        self.session = session

    def add(self, obj):
        self.session.add(obj)

    async def execute(self, query):
        return self.session.execute(query)

    async def get(self, model, ident):
        return self.session.get(model, ident)

    async def flush(self):
        self.session.flush()

    def in_transaction(self):
        return self.session.in_transaction()

    @asynccontextmanager
    async def begin(self):
        with self.session.begin():
            yield self


def _make_keypair() -> tuple[Ed25519PrivateKey, str, str]:
    priv = Ed25519PrivateKey.generate()
    raw_b64 = _b64url(priv.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption()))
    pem = priv.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption()).decode("utf-8")
    return priv, raw_b64, pem


def _build_env(*, bridge_enabled: bool = True, shop_origin: str = SHOP_ORIGIN, raw_key: str | None = None):
    priv, default_raw_key, _ = _make_keypair()
    key_value = default_raw_key if raw_key is None else raw_key

    engine = create_engine("sqlite+pysqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    # W1: every session check also reads the canonical owner authority.
    for model in (User, AdminPwaSession, AdminPwaCredential, AdminPwaStepUp, AdminPwaAuthority):
        model.__table__.create(engine)
    session = Session(engine)
    session.add(User(id=14, telegram_id=9001, status="active"))
    session.add(
        AdminPwaSession(
            id="11111111-1111-1111-1111-111111111111",
            user_id=14,
            token_hash=hashlib.sha256(WEBAUTHN_COOKIE.encode()).hexdigest(),
            auth_method="webauthn",
            created_at=NOW,
            expires_at=NOW + timedelta(hours=8),
        )
    )
    session.add(
        AdminPwaSession(
            id="22222222-2222-2222-2222-222222222222",
            user_id=14,
            token_hash=hashlib.sha256(OTHER_COOKIE.encode()).hexdigest(),
            auth_method="google_telegram",
            created_at=NOW,
            expires_at=NOW + timedelta(hours=8),
        )
    )
    session.add(
        AdminPwaCredential(
            id="33333333-3333-3333-3333-333333333333",
            user_id=14,
            credential_id=CRED_ID,
            public_key=b"stored-cose-key",
            user_handle=USER_HANDLE,
            sign_count=0,
            device_type="multi_device",
            backed_up=True,
            created_at=NOW,
        )
    )
    session.commit()

    settings = SimpleNamespace(
        ADMIN_PWA_ENABLED=True,
        ADMIN_PWA_PUBLIC_ORIGIN=ADMIN_ORIGIN,
        ADMIN_PWA_SHOP_BRIDGE_ENABLED=bridge_enabled,
        ADMIN_PWA_SHOP_API_ORIGIN=shop_origin,
        ADMIN_PWA_SHOP_BRIDGE_PRIVATE_KEY=key_value,
        admin_id_list=[9001],
    )

    @asynccontextmanager
    async def session_factory():
        yield _AsyncSessionAdapter(session)

    app = FastAPI()
    app.include_router(
        create_admin_pwa_bootstrap_router(settings_obj=settings, session_factory=session_factory)
    )
    app.include_router(
        create_admin_pwa_shop_bridge_router(
            settings_obj=settings,
            session_factory=session_factory,
            now_fn=lambda: NOW,
        )
    )
    client = TestClient(app, base_url=ADMIN_ORIGIN)
    return client, priv, settings, session, engine


def _post_headers(origin: str = ADMIN_ORIGIN) -> dict[str, str]:
    return {
        "Origin": origin,
        "Sec-Fetch-Site": "same-origin",
        "Content-Type": "application/json",
    }


def test_sign_assertion_format_header_claims_and_ttl_limit():
    priv, raw_b64, pem = _make_keypair()
    assert load_bridge_private_key(raw_b64) is not None
    assert load_bridge_private_key(pem) is not None
    assert load_bridge_private_key("") is None
    assert load_bridge_private_key("not-a-valid-key") is None

    assertion_1, exp_1 = sign_shop_bridge_assertion(
        private_key=priv,
        subject="admin:14",
        scope=BRIDGE_SCOPE_OWNER,
        now=NOW,
        ttl_seconds=120,
    )
    assertion_2, _ = sign_shop_bridge_assertion(
        private_key=priv,
        subject="admin:14",
        scope=BRIDGE_SCOPE_OWNER,
        now=NOW,
        ttl_seconds=60,
    )
    header, payload, _ = _decode_and_verify_jws(assertion_1, priv.public_key())
    _, payload_2, _ = _decode_and_verify_jws(assertion_2, priv.public_key())

    assert header == {"alg": "EdDSA", "typ": "JWT"}
    assert "kid" not in header

    assert payload["iss"] == BRIDGE_ISSUER
    assert payload["aud"] == BRIDGE_AUDIENCE
    assert payload["sub"] == "admin:14"
    assert _SUBJECT_RE.fullmatch(payload["sub"])
    assert payload["scope"] == BRIDGE_SCOPE_OWNER
    assert _JTI_RE.fullmatch(payload["jti"])
    assert payload["jti"] != payload_2["jti"]
    assert payload["iat"] == int(NOW.timestamp())
    assert payload["exp"] == int(NOW.timestamp()) + 120
    assert payload["exp"] - payload["iat"] <= BRIDGE_MAX_LIFETIME_SECONDS
    assert exp_1 == NOW + timedelta(seconds=120)
    assert "action" not in payload
    assert "payload_hash" not in payload

    with pytest.raises(ValueError, match="invalid_bridge_ttl"):
        sign_shop_bridge_assertion(
            private_key=priv, subject="admin:14", scope=BRIDGE_SCOPE_OWNER, now=NOW, ttl_seconds=121
        )
    with pytest.raises(ValueError, match="invalid_bridge_ttl"):
        sign_shop_bridge_assertion(
            private_key=priv, subject="admin:14", scope=BRIDGE_SCOPE_OWNER, now=NOW, ttl_seconds=0
        )


def test_sign_step_up_assertion_requires_valid_action_and_payload_hash():
    priv, _, _ = _make_keypair()
    assertion, _ = sign_shop_bridge_assertion(
        private_key=priv,
        subject="admin:14",
        scope=BRIDGE_SCOPE_STEP_UP,
        now=NOW,
        action="pause.set",
        payload_hash=VALID_SHA256,
    )
    header, payload, _ = _decode_and_verify_jws(assertion, priv.public_key())
    assert header == {"alg": "EdDSA", "typ": "JWT"}
    assert payload["scope"] == BRIDGE_SCOPE_STEP_UP
    assert payload["action"] == "pause.set"
    assert payload["payload_hash"] == VALID_SHA256

    for bad_action in ("", "x" * 65):
        with pytest.raises(ValueError, match="invalid_bridge_action"):
            sign_shop_bridge_assertion(
                private_key=priv,
                subject="admin:14",
                scope=BRIDGE_SCOPE_STEP_UP,
                now=NOW,
                action=bad_action,
                payload_hash=VALID_SHA256,
            )

    for bad_hash in ("A" * 64, "a" * 63, "z" * 64, ""):
        with pytest.raises(ValueError, match="invalid_bridge_payload_hash"):
            sign_shop_bridge_assertion(
                private_key=priv,
                subject="admin:14",
                scope=BRIDGE_SCOPE_STEP_UP,
                now=NOW,
                action="pause.set",
                payload_hash=bad_hash,
            )


def test_assertion_endpoint_issues_valid_jws_and_rejects_unauthorized():
    client, priv, _, session, engine = _build_env(bridge_enabled=True)
    try:
        r_unauth = client.post("/api/admin/v1/shop/bridge/assertion", json={}, headers=_post_headers())
        assert r_unauth.status_code == 401

        r_non_webauthn = client.post(
            "/api/admin/v1/shop/bridge/assertion",
            json={},
            headers=_post_headers(),
            cookies={ADMIN_PWA_COOKIE_NAME: OTHER_COOKIE},
        )
        assert r_non_webauthn.status_code == 403

        r_origin = client.post(
            "/api/admin/v1/shop/bridge/assertion",
            json={},
            headers=_post_headers(origin=WRONG_ORIGIN),
            cookies={ADMIN_PWA_COOKIE_NAME: WEBAUTHN_COOKIE},
        )
        assert r_origin.status_code == 403

        r_extra = client.post(
            "/api/admin/v1/shop/bridge/assertion",
            json={"extra": True},
            headers=_post_headers(),
            cookies={ADMIN_PWA_COOKIE_NAME: WEBAUTHN_COOKIE},
        )
        assert r_extra.status_code == 400

        r_ok = client.post(
            "/api/admin/v1/shop/bridge/assertion",
            json={},
            headers=_post_headers(),
            cookies={ADMIN_PWA_COOKIE_NAME: WEBAUTHN_COOKIE},
        )
        assert r_ok.status_code == 200
        assert r_ok.headers["cache-control"] == "no-store"
        body = r_ok.json()
        assert body["ok"] is True
        assert body["shop_origin"] == SHOP_ORIGIN
        header, payload, _ = _decode_and_verify_jws(body["assertion"], priv.public_key())
        assert header == {"alg": "EdDSA", "typ": "JWT"}
        assert payload["iss"] == BRIDGE_ISSUER
        assert payload["aud"] == BRIDGE_AUDIENCE
        assert payload["sub"] == "admin:14"
        assert payload["scope"] == BRIDGE_SCOPE_OWNER
        assert 0 < payload["exp"] - payload["iat"] <= BRIDGE_MAX_LIFETIME_SECONDS
    finally:
        session.close()
        engine.dispose()


def test_step_up_endpoint_requires_verified_passkey_and_binds_action_hash():
    client, priv, settings, session, engine = _build_env(bridge_enabled=True)
    db = _AsyncSessionAdapter(session)
    try:
        with (
            patch("app.admin_api.pwa_step_up.generate_authentication_options", side_effect=lambda **kw: kw),
            patch(
                "app.admin_api.pwa_step_up.options_to_json",
                side_effect=lambda opts: json.dumps({"rpId": opts["rp_id"], "challenge": _b64url(opts["challenge"])}),
            ),
            patch(
                "app.admin_api.pwa_step_up.verify_authentication_response",
                return_value=SimpleNamespace(
                    credential_id=CRED_ID,
                    user_verified=True,
                    new_sign_count=1,
                    credential_device_type="multi_device",
                    credential_backed_up=True,
                ),
            ),
        ):
            started = asyncio.run(begin_step_up(
                db,
                session_cookie=WEBAUTHN_COOKIE,
                action=STEP_UP_ACTION_NAME,
                target=STEP_UP_TARGET,
                payload={"shop_action": "pause.set", "payload_hash": VALID_SHA256},
                settings_obj=settings,
                now=NOW,
            ))
            assert started is not None
            r_unverified = client.post(
                "/api/admin/v1/shop/bridge/step-up",
                json={"step_up_id": started.step_up_id, "action": "pause.set", "payload_hash": VALID_SHA256},
                headers=_post_headers(),
                cookies={ADMIN_PWA_COOKIE_NAME: WEBAUTHN_COOKIE},
            )
            assert r_unverified.status_code == 403

            verified = asyncio.run(verify_step_up(
                db,
                session_cookie=WEBAUTHN_COOKIE,
                step_up_id=started.step_up_id,
                credential={
                    "id": _b64url(CRED_ID),
                    "rawId": _b64url(CRED_ID),
                    "type": "public-key",
                    "response": {
                        "authenticatorData": "AA",
                        "clientDataJSON": "AA",
                        "signature": "AA",
                        "userHandle": _b64url(USER_HANDLE),
                    },
                },
                settings_obj=settings,
                now=NOW,
            ))
            assert verified is True

        r_bad_hash = client.post(
            "/api/admin/v1/shop/bridge/step-up",
            json={"step_up_id": started.step_up_id, "action": "pause.set", "payload_hash": "NOT-HEX"},
            headers=_post_headers(),
            cookies={ADMIN_PWA_COOKIE_NAME: WEBAUTHN_COOKIE},
        )
        assert r_bad_hash.status_code == 400

        r_mismatch = client.post(
            "/api/admin/v1/shop/bridge/step-up",
            json={"step_up_id": started.step_up_id, "action": "refund.approve", "payload_hash": VALID_SHA256},
            headers=_post_headers(),
            cookies={ADMIN_PWA_COOKIE_NAME: WEBAUTHN_COOKIE},
        )
        assert r_mismatch.status_code == 403

        r_ok = client.post(
            "/api/admin/v1/shop/bridge/step-up",
            json={"step_up_id": started.step_up_id, "action": "pause.set", "payload_hash": VALID_SHA256},
            headers=_post_headers(),
            cookies={ADMIN_PWA_COOKIE_NAME: WEBAUTHN_COOKIE},
        )
        assert r_ok.status_code == 200
        header, payload, _ = _decode_and_verify_jws(r_ok.json()["assertion"], priv.public_key())
        assert header == {"alg": "EdDSA", "typ": "JWT"}
        assert payload["scope"] == BRIDGE_SCOPE_STEP_UP
        assert payload["action"] == "pause.set"
        assert payload["payload_hash"] == VALID_SHA256
        assert 0 < payload["exp"] - payload["iat"] <= BRIDGE_MAX_LIFETIME_SECONDS

        r_replay = client.post(
            "/api/admin/v1/shop/bridge/step-up",
            json={"step_up_id": started.step_up_id, "action": "pause.set", "payload_hash": VALID_SHA256},
            headers=_post_headers(),
            cookies={ADMIN_PWA_COOKIE_NAME: WEBAUTHN_COOKIE},
        )
        assert r_replay.status_code == 403
    finally:
        session.close()
        engine.dispose()


@pytest.mark.parametrize(
    ("enabled", "origin", "key_override"),
    [
        (False, SHOP_ORIGIN, None),
        (True, "", None),
        (True, "http://shop.example.com", None),
        (True, "https://shop.example.com/path", None),
        (True, SHOP_ORIGIN, ""),
        (True, SHOP_ORIGIN, "invalid-key"),
    ],
)
def test_fail_closed_when_disabled_or_misconfigured(enabled: bool, origin: str, key_override: str | None):
    client, _, settings, session, engine = _build_env(
        bridge_enabled=enabled, shop_origin=origin, raw_key=key_override
    )
    try:
        assert shop_bridge_configured(settings) is False

        r_assert = client.post(
            "/api/admin/v1/shop/bridge/assertion",
            json={},
            headers=_post_headers(),
            cookies={ADMIN_PWA_COOKIE_NAME: WEBAUTHN_COOKIE},
        )
        assert r_assert.status_code == 404
        assert r_assert.json()["error"] == "shop_bridge_disabled"

        r_step = client.post(
            "/api/admin/v1/shop/bridge/step-up",
            json={"step_up_id": "x", "action": "pause.set", "payload_hash": VALID_SHA256},
            headers=_post_headers(),
            cookies={ADMIN_PWA_COOKIE_NAME: WEBAUTHN_COOKIE},
        )
        assert r_step.status_code == 404
        assert r_step.json()["error"] == "shop_bridge_disabled"

        r_me = client.get("/api/admin/v1/me", cookies={ADMIN_PWA_COOKIE_NAME: WEBAUTHN_COOKIE})
        assert r_me.status_code == 200
        assert "shop_available" not in r_me.json()
        assert "shop_origin" not in r_me.json()

        r_shell = client.get("/admin/")
        assert r_shell.status_code == 200
        assert "connect-src 'self';" in r_shell.headers["content-security-policy"]
    finally:
        session.close()
        engine.dispose()


def test_bootstrap_me_and_csp_expose_shop_origin_only_when_enabled():
    client, _, _, session, engine = _build_env(bridge_enabled=True)
    try:
        r_me_webauthn = client.get("/api/admin/v1/me", cookies={ADMIN_PWA_COOKIE_NAME: WEBAUTHN_COOKIE})
        assert r_me_webauthn.status_code == 200
        assert r_me_webauthn.json()["shop_available"] is True
        assert r_me_webauthn.json()["shop_origin"] == SHOP_ORIGIN

        r_me_other = client.get("/api/admin/v1/me", cookies={ADMIN_PWA_COOKIE_NAME: OTHER_COOKIE})
        assert r_me_other.status_code == 200
        assert "shop_available" not in r_me_other.json()
        assert "shop_origin" not in r_me_other.json()

        r_shell = client.get("/admin/")
        assert r_shell.status_code == 200
        assert f"connect-src 'self' {SHOP_ORIGIN};" in r_shell.headers["content-security-policy"]
    finally:
        session.close()
        engine.dispose()


def test_frontend_gates_shop_section_behind_flag_and_uses_owner_bridge_contract():
    app_js = Path("app/static/admin-pwa/app.js").read_text(encoding="utf-8")
    assert "function shopBridgeAvailable()" in app_js
    assert "state.actor?.shop_available" in app_js
    assert "/api/v1/owner-bridge" in app_js
    assert "shop/bridge/assertion" in app_js
    assert "shop/bridge/step-up" in app_js
    assert "/step-up/bridge" in app_js


def test_frontend_shop_context_keeps_four_sections_and_seven_hsk_routes():
    """S41/D27: one panel, two business contexts, no fifth Shop section."""
    app_js = Path("app/static/admin-pwa/app.js").read_text(encoding="utf-8")
    assert ("const shopRoutes=[['shopProducts','bag'],['shopBatches','box'],"
            "['shopFinance','wallet'],['shopDemand','chart']];") in app_js
    assert ("const routes=[['home','home'],['stats','chart'],['users','users'],['payments','wallet'],"
            "['course','book'],['marketing','mega'],['system','settings']];") in app_js
    assert "function visibleRoutes(){return inShopContext()?shopRoutes:routes;}" in app_js
    # Tapping the business name opens the choice; an unconnected Shop stays
    # visible as «not connected» and can never be chosen (owner, 2026-12-21).
    assert "function brandSwitch(place){" in app_js
    assert "const connected=id==='hsk'||shopBridgeAvailable();" in app_js
    assert "${connected?'':'disabled aria-disabled=\"true\"'}" in app_js
    assert "if(next==='shop'&&!shopBridgeAvailable())return;" in app_js
    # Switching never carries Shop reads, drawers or back steps across contexts.
    assert "closeDrawer();sectionBackStack.length=0;" in app_js
    assert "shopBridgeState.me=null;shopBridgeState.overview=null;" in app_js
    # The separate /pauses read was folded into /overview (no duplicate read).
    assert "shopBridgeApi('/pauses')" not in app_js
    assert "shopBearerInFlight" in app_js
