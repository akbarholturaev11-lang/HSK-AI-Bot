"""P7 learner business bridge between HSK AI (parent) and HSK AI Shop.

Shop S14.01a–S14.04a: a bounded, replay-safe, directional exchange with its
own credentials. It is deliberately separate from the P3 customer issuer
(``shop_customer_auth_service``) and from the Admin owner bridge:

* Shop → parent: Shop-signed EdDSA JWS (Premium QR claim tokens and catalog
  snapshots), verified with ``SHOP_P7_SHOP_PUBLIC_KEY``.
* Parent → Shop: parent-signed EdDSA JWS milestone proofs, signed with
  ``SHOP_P7_SIGNING_KEY``.

Every token carries ``iss``/``aud``/``purpose``/``iat``/``exp``/``jti`` and the
``hskai-p7+jwt`` type, so a P7 token can never pass as a P3 sign-in token or
an owner-bridge assertion. Everything is OFF until every value is valid.
"""

from __future__ import annotations

import base64
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlsplit

import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

TOKEN_TYPE = "hskai-p7+jwt"
PURPOSE_PREMIUM_QR = "premium_qr_claim"
PURPOSE_CATALOG_SNAPSHOT = "catalog_snapshot"
PURPOSE_MILESTONE = "learner_milestone_proof"
SHOP_PURPOSES = frozenset({PURPOSE_PREMIUM_QR, PURPOSE_CATALOG_SNAPSHOT})
MAX_TOKEN_CHARS = 16_384
LEEWAY_SECONDS = 60
_JTI = re.compile(r"^[A-Za-z0-9_-]{16,128}$")
_COUNTRY = re.compile(r"^[A-Za-z]{2}$")


class P7Error(Exception):
    def __init__(self, code: str, status_code: int = 400):
        super().__init__(code)
        self.code = code
        self.status_code = status_code


def _https_origin(value: Any) -> str | None:
    raw = str(value or "").strip()
    try:
        parts = urlsplit(raw)
    except ValueError:
        return None
    if (parts.scheme != "https" or not parts.hostname or parts.username or parts.password
            or parts.path not in ("", "/") or parts.query or parts.fragment):
        return None
    return f"https://{parts.netloc}".lower()


def _raw_key(value: Any) -> bytes | None:
    text = str(value or "").strip()
    if not text:
        return None
    padded = text + "=" * (-len(text) % 4)
    for decoder in (base64.urlsafe_b64decode, base64.b64decode):
        try:
            raw = decoder(padded)
        except (ValueError, TypeError):
            continue
        if len(raw) == 32:
            return raw
    return None


@dataclass(frozen=True)
class P7Config:
    shop_origin: str
    parent_origin: str
    shop_public_key: Ed25519PublicKey
    signing_key: Ed25519PrivateKey


def p7_config(settings_obj: Any) -> P7Config | None:
    """Return the complete P7 configuration, or ``None`` (fail-closed)."""
    if not bool(getattr(settings_obj, "SHOP_P7_ENABLED", False)):
        return None
    shop = _https_origin(getattr(settings_obj, "SHOP_P7_SHOP_ORIGIN", ""))
    parent = _https_origin(getattr(settings_obj, "SHOP_P7_PARENT_ORIGIN", ""))
    public_raw = _raw_key(getattr(settings_obj, "SHOP_P7_SHOP_PUBLIC_KEY", ""))
    private_raw = _raw_key(getattr(settings_obj, "SHOP_P7_SIGNING_KEY", ""))
    if not shop or not parent or shop == parent or public_raw is None or private_raw is None:
        return None
    signing = Ed25519PrivateKey.from_private_bytes(private_raw)
    public = Ed25519PublicKey.from_public_bytes(public_raw)
    # A parent key that equals the Shop key would let either side forge the other.
    if signing.public_key().public_bytes_raw() == public.public_bytes_raw():
        return None
    return P7Config(shop_origin=shop, parent_origin=parent, shop_public_key=public, signing_key=signing)


def verify_shop_token(token: Any, config: P7Config, *, purpose: str, now: datetime | None = None,
                      max_chars: int = MAX_TOKEN_CHARS) -> dict:
    """Verify a Shop-signed P7 token for exactly one purpose."""
    if purpose not in SHOP_PURPOSES:
        raise P7Error("p7_purpose_invalid", 400)
    if not isinstance(token, str) or not token or len(token) > max_chars or token.count(".") != 2:
        raise P7Error("p7_token_invalid", 400)
    try:
        header = jwt.get_unverified_header(token)
    except jwt.PyJWTError:
        raise P7Error("p7_token_invalid", 400) from None
    if header.get("alg") != "EdDSA" or header.get("typ") != TOKEN_TYPE:
        raise P7Error("p7_token_invalid", 400)
    moment = (now or datetime.now(timezone.utc)).timestamp()
    try:
        claims = jwt.decode(
            token, config.shop_public_key, algorithms=["EdDSA"], audience=config.parent_origin,
            issuer=config.shop_origin, leeway=LEEWAY_SECONDS,
            options={"require": ["iss", "aud", "iat", "exp", "jti", "purpose"], "verify_iat": False,
                     "verify_exp": False},
        )
    except jwt.PyJWTError:
        raise P7Error("p7_token_invalid", 400) from None
    iat, exp = claims.get("iat"), claims.get("exp")
    if (claims.get("purpose") != purpose or not isinstance(claims.get("jti"), str)
            or not _JTI.fullmatch(claims["jti"]) or type(iat) is not int or type(exp) is not int
            or iat > moment + LEEWAY_SECONDS or exp <= iat):
        raise P7Error("p7_token_invalid", 400)
    if exp + LEEWAY_SECONDS <= moment:
        raise P7Error("p7_token_expired", 410)
    return claims


def sign_parent_proof(config: P7Config, claims: dict) -> str:
    """Sign a parent → Shop proof; the caller supplies purpose-specific claims."""
    payload = {**claims, "iss": config.parent_origin, "aud": config.shop_origin}
    return jwt.encode(payload, config.signing_key, algorithm="EdDSA", headers={"typ": TOKEN_TYPE})


def request_country(headers: Any, settings_obj: Any) -> str | None:
    """Server-side IP country from the configured trusted proxy header only.

    No geo service, GPS, language, currency or timezone fallback: with no
    trusted header the country is unknown and TJ-only features stay hidden.
    """
    name = str(getattr(settings_obj, "SHOP_P7_COUNTRY_HEADER", "") or "").strip()
    if not name:
        return None
    value = str(headers.get(name, "") or "").strip()
    return value.upper() if _COUNTRY.fullmatch(value) else None
