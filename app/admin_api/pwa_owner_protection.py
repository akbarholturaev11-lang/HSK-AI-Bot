"""Internal last-owner policy for future signed Admin PWA security commands.

This module registers no routes, issues no grants, and does not mutate any
records. The signed command must keep the transaction through its final write
and audit, and take the common advisory lock before per-command row locks.
"""
from datetime import datetime, timezone
from typing import Any

from cryptography.exceptions import UnsupportedAlgorithm
from cryptography.hazmat.primitives.asymmetric.ec import EllipticCurvePublicKey, SECP256R1
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey
from sqlalchemy import func, select, text
from webauthn.registration.generate_registration_options import default_supported_pub_key_algs
from webauthn.helpers import decode_credential_public_key, decoded_public_key_to_cryptography
from webauthn.helpers.cose import COSEAlgorithmIdentifier
from webauthn.helpers.exceptions import WebAuthnException

from app.admin_api.pwa_access_grants import CommandError
from app.admin_api.pwa_sessions import _utc
from app.db.models.admin_pwa_authority import AdminPwaAuthority
from app.db.models.admin_pwa_webauthn import AdminPwaCredential
from app.db.models.user import User

# Coordinate owner/passkey removals against each other. Not the unrelated
# anonymous WebAuthn challenge lock. No global database or user-table lock.
_PG_OWNER_SECURITY_KEY = 661792048
# Same advertised algorithms as registration and verifier key families.
_KEY_TYPES = {
    COSEAlgorithmIdentifier.EDDSA: Ed25519PublicKey,
    COSEAlgorithmIdentifier.ECDSA_SHA_256: EllipticCurvePublicKey,
    COSEAlgorithmIdentifier.RSASSA_PKCS1_v1_5_SHA_256: RSAPublicKey,
}
_MAX_WEBAUTHN_SIGN_COUNT = (1 << 32) - 1
# RFC 8812 §2 (WebAuthn COSE RS256): constructor success alone is not enough.
_MIN_RS256_BITS = 2048


async def lock_owner_security_change(db: Any) -> None:
    """Acquire this before command/proof/credential/User locks in a writer."""
    if not db.in_transaction():
        raise RuntimeError("Owner security checks require an explicit transaction")
    dialect = db.get_bind().dialect.name
    if dialect == "postgresql":
        await db.execute(
            text("SELECT pg_advisory_xact_lock(:key)"), {"key": _PG_OWNER_SECURITY_KEY},
        )
    elif dialect != "sqlite":
        raise RuntimeError("Unsupported database for owner security checks")


def _active_owner_ids(now: datetime):
    return (
        select(AdminPwaAuthority.user_id)
        .join(User, User.id == AdminPwaAuthority.user_id)
        .where(
            AdminPwaAuthority.role == "owner",
            AdminPwaAuthority.revoked_at.is_(None),
            AdminPwaAuthority.granted_at <= now,
            func.lower(func.trim(func.coalesce(User.status, ""))) != "blocked",
        )
    )


def _usable_public_key(raw: bytes) -> bool:
    # Share the COSE decoder and cryptography construction that the pinned
    # verifier uses. An unrevoked row is not proof that its bytes can be used.
    try:
        decoded = decode_credential_public_key(raw)
        key_type = _KEY_TYPES.get(decoded.alg)
        if decoded.alg not in default_supported_pub_key_algs or key_type is None:
            return False
        key = decoded_public_key_to_cryptography(decoded)
        if not isinstance(key, key_type):
            return False
        if isinstance(key, EllipticCurvePublicKey):
            return isinstance(key.curve, SECP256R1)
        if isinstance(key, RSAPublicKey):
            return key.key_size >= _MIN_RS256_BITS
        return True
    except (WebAuthnException, UnsupportedAlgorithm, IndexError, KeyError,
            TypeError, ValueError, OverflowError, RecursionError):
        return False


async def _any_usable_admin_passkey(db: Any, candidates) -> bool:
    # Filter before projecting binary material. The existing verifier
    # accepts IDs at most 1024 bytes and an exact 32-byte handle; registration
    # caps COSE data at 2048 bytes. A saturated counter cannot advance.
    bounded = candidates.with_only_columns(AdminPwaCredential.public_key).where(
        func.length(AdminPwaCredential.credential_id).between(1, 1024),
        func.length(AdminPwaCredential.user_handle) == 32,
        func.length(AdminPwaCredential.public_key).between(1, 2048),
        AdminPwaCredential.sign_count >= 0,
        AdminPwaCredential.sign_count < _MAX_WEBAUTHN_SIGN_COUNT,
    )
    results = await db.stream_scalars(bounded.execution_options(yield_per=8))
    try:
        async for public_key in results:
            if _usable_public_key(public_key):
                return True
        return False
    finally:
        await results.close()


async def require_owner_recovery_after_revocation(
    db: Any, *, user_id: int, credential_record_id: str | None = None,
    now: datetime | None = None,
) -> None:
    """Return only if there will still be a usable canonical owner and key.

    A future writer obtains the common lock BEFORE its exact signed-command
    validation, then calls this while holding the original target locks. The
    id here is the existing credential ROW id, not a raw WebAuthn credential.
    """
    # Re-entrant for the same PG transaction; serializes direct guard users
    # too. Never acquire a credential lock here after the caller's User lock.
    await lock_owner_security_change(db)
    if type(user_id) is not int or user_id <= 0:
        raise CommandError("admin_pwa_owner_target_changed", 409)
    current_owners = _active_owner_ids(_utc(now or datetime.now(timezone.utc)))
    target_id = await db.scalar(current_owners.where(AdminPwaAuthority.user_id == user_id))
    if target_id is None:
        raise CommandError("admin_pwa_owner_target_changed", 409)

    active_credentials = select(AdminPwaCredential.id).where(
        AdminPwaCredential.revoked_at.is_(None),
    )
    if credential_record_id is None:
        remaining_owners = current_owners.where(AdminPwaAuthority.user_id != user_id)
        if await db.scalar(remaining_owners.limit(1)) is None:
            raise CommandError("admin_pwa_last_owner", 409)
        remaining_credentials = active_credentials.where(
            AdminPwaCredential.user_id.in_(remaining_owners),
        )
    else:
        if not isinstance(credential_record_id, str) or not credential_record_id:
            raise CommandError("admin_pwa_passkey_target_changed", 409)
        target = await db.scalar(active_credentials.where(
            AdminPwaCredential.user_id == user_id,
            AdminPwaCredential.id == credential_record_id,
        ))
        if target is None:
            raise CommandError("admin_pwa_passkey_target_changed", 409)
        remaining_credentials = active_credentials.where(
            AdminPwaCredential.user_id.in_(current_owners),
            AdminPwaCredential.id != credential_record_id,
        )
    if not await _any_usable_admin_passkey(db, remaining_credentials):
        raise CommandError("admin_pwa_last_passkey", 409)
