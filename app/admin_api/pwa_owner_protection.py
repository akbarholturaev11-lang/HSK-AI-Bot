"""Internal last-owner policy for future signed Admin PWA security commands.

This module registers no routes, issues no grants, and does not mutate any
records. The signed command must keep the transaction through its final write
and audit, and take the common advisory lock before per-command row locks.
"""
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select, text

from app.admin_api.pwa_access_grants import CommandError
from app.admin_api.pwa_sessions import _utc
from app.db.models.admin_pwa_authority import AdminPwaAuthority
from app.db.models.admin_pwa_webauthn import AdminPwaCredential
from app.db.models.user import User

# Coordinate owner/passkey removals against each other. Not the unrelated
# anonymous WebAuthn challenge lock. No global database or user-table lock.
_PG_OWNER_SECURITY_KEY = 661792048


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
    if await db.scalar(remaining_credentials.limit(1)) is None:
        raise CommandError("admin_pwa_last_passkey", 409)
