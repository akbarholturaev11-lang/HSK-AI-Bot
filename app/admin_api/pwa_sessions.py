"""Fail-closed, database-backed Admin PWA cookie-session verification.

This module deliberately does NOT issue sessions or implement Google/Telegram or
WebAuthn authentication. A login callback must prove BOTH identity and admin
approval before any session can be minted in a later, separately tested change.
"""

import hashlib
import hmac
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import and_, false, func, or_, select

from app.db.models.admin_pwa import AdminPwaSession
from app.db.models.admin_pwa_authority import AdminPwaAuthority
from app.db.models.user import User


ADMIN_PWA_COOKIE_NAME = "__Host-hskai_admin"
_COOKIE_PATTERN = re.compile(r"^[A-Za-z0-9_-]{40,192}$")


@dataclass(frozen=True)
class AdminPwaActor:
    user_id: int
    telegram_id: int | None
    auth_method: str
    canonical_owner: bool = False


@dataclass(frozen=True)
class AdminPwaOwnerAccess:
    user_id: int
    telegram_id: int | None
    canonical_mode: bool
    authority: AdminPwaAuthority | None


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _authorized_admin(user: Any, settings_obj: Any) -> bool:
    """Legacy Telegram gate kept by adapters not yet migrated to canonical authority."""
    raw = getattr(user, "telegram_id", None)
    try:
        tid = int(raw) if raw is not None else 0
        allowed = getattr(settings_obj, "admin_id_list", [])
        return (tid > 0 and tid in allowed
                and str(getattr(user, "status", "")).strip().lower() != "blocked")
    except (ValueError, TypeError):
        return False


def linked_admin_telegram_id(user: Any) -> int | None:
    raw = getattr(user, "telegram_id", None)
    return raw if type(raw) is int and raw > 0 else None


def _legacy_owner_ids(settings_obj: Any, *, canonical_mode: bool) -> tuple[int, ...]:
    if getattr(settings_obj, "ADMIN_PWA_LEGACY_OWNER_FALLBACK_ENABLED", True) is not True:
        return ()
    try:
        configured = tuple(getattr(settings_obj, "admin_id_list", ()))
    except (TypeError, ValueError):
        return ()
    verified = tuple(value for value in configured if type(value) is int and 0 < value <= (1 << 63) - 1)
    if canonical_mode and (len(verified) != len(configured) or len(set(verified)) != 1):
        return ()
    return verified


def _current_pwa_owner_filter(settings_obj: Any, *, now: datetime):
    """SQL projection of the same policy, for bounded worker pre-selection.

    An advisory candidate is not a claim. Hold the principal and recheck
    current access in the actual worker transaction before applying effects.
    """
    mode = getattr(settings_obj, "ADMIN_PWA_CANONICAL_OWNER_ENABLED", False) is True
    legacy_ids = _legacy_owner_ids(settings_obj, canonical_mode=mode)
    legacy = User.telegram_id.in_(legacy_ids) if legacy_ids else false()
    authority_history = select(AdminPwaAuthority.user_id).correlate(None).exists()
    active_authority = select(AdminPwaAuthority.user_id).where(
        AdminPwaAuthority.user_id == User.id,
        AdminPwaAuthority.role == "owner",
        AdminPwaAuthority.revoked_at.is_(None),
        AdminPwaAuthority.granted_at <= _utc(now),
    ).correlate(User).exists()
    eligible = (
        or_(active_authority, and_(legacy, ~authority_history))
        if mode else and_(legacy, or_(active_authority, ~authority_history))
    )
    return and_(
        User.id > 0,
        func.lower(func.trim(func.coalesce(User.status, ""), " \t\n\r\v\f")) != "blocked",
        eligible,
    )


async def _current_pwa_owner_access(
    db: Any, user: Any, settings_obj: Any, *, now: datetime, lock: bool = False,
    allow_legacy: bool = True,
) -> AdminPwaOwnerAccess | None:
    """Check present, server-owned authority for the canonical Admin PWA account.

    Before the first grant the default OFF preserves the legacy check; ON only
    allows a singleton fallback. Neither mode may override a stored revocation
    or fall back to a non-owner while authority history exists.
    """
    user_id = getattr(user, "id", None)
    if (type(user_id) is not int or user_id <= 0
            or str(getattr(user, "status", "")).strip().lower() == "blocked"):
        return None
    canonical_mode = getattr(settings_obj, "ADMIN_PWA_CANONICAL_OWNER_ENABLED", False) is True
    if not canonical_mode and not allow_legacy:
        return None
    query = select(AdminPwaAuthority).where(AdminPwaAuthority.user_id == user_id)
    if lock:
        query = query.with_for_update()
    authority = (await db.execute(query.execution_options(populate_existing=True))).scalar_one_or_none()
    real_telegram_id = linked_admin_telegram_id(user)
    legacy_allowed = allow_legacy and real_telegram_id in _legacy_owner_ids(
        settings_obj, canonical_mode=canonical_mode,
    )
    if authority is not None:
        active = (authority.role == "owner" and authority.revoked_at is None
                  and _utc(authority.granted_at) <= _utc(now))
        # Flag-off limits a live owner to their previously permitted legacy
        # path, but never masks a later revocation or gives another user access.
        if not active or not (canonical_mode or legacy_allowed):
            return None
        return AdminPwaOwnerAccess(user_id, linked_admin_telegram_id(user), canonical_mode, authority)

    if not legacy_allowed:
        return None
    existing = (await db.execute(select(AdminPwaAuthority.user_id).limit(1))).scalar_one_or_none()
    if existing is not None:
        return None
    return AdminPwaOwnerAccess(user_id, linked_admin_telegram_id(user), canonical_mode, None)


async def _authorized_pwa_owner(
    db: Any, user: Any, settings_obj: Any, *, now: datetime, lock: bool = False,
    allow_legacy: bool = True,
) -> bool:
    return await _current_pwa_owner_access(
        db, user, settings_obj, now=now, lock=lock, allow_legacy=allow_legacy,
    ) is not None


async def authenticate_admin_pwa_session(db: Any, cookie: str, settings_obj: Any, *, now: datetime | None = None) -> AdminPwaActor | None:
    """Validate token hash, DB revocation/expiry, and *current* admin rights.

    No bearer headers, client user IDs or Telegram initData can replace this
    cookie. Null is a deliberate 401 result, not a fallback to any other auth.
    """
    if not isinstance(cookie, str) or not _COOKIE_PATTERN.fullmatch(cookie):
        return None
    token_hash = hashlib.sha256(cookie.encode("ascii")).hexdigest()
    row = (await db.execute(select(AdminPwaSession).where(AdminPwaSession.token_hash == token_hash))).scalar_one_or_none()
    if row is None or row.revoked_at is not None:
        return None
    current_time = now or datetime.now(timezone.utc)
    if _utc(row.expires_at) <= _utc(current_time):
        return None
    if not hmac.compare_digest(str(row.token_hash), token_hash):
        return None
    if row.auth_method not in ("google_telegram", "webauthn"):
        return None
    user = await db.get(User, row.user_id)
    access = await _current_pwa_owner_access(db, user, settings_obj, now=current_time)
    if access is None:
        return None
    return AdminPwaActor(
        user_id=user.id, telegram_id=access.telegram_id, auth_method=row.auth_method,
        canonical_owner=access.canonical_mode and access.authority is not None,
    )


async def revoke_admin_pwa_session(
    db: Any, cookie: str, *, now: datetime | None = None,
) -> bool:
    """Idempotent cookie-only logout. Do not require admin access to log out.

    Caller must separately require HTTPS canonical origin and CSRF on POST.
    """
    if not isinstance(cookie, str) or not _COOKIE_PATTERN.fullmatch(cookie):
        return False
    from sqlalchemy import update
    current = _utc(now or datetime.now(timezone.utc))
    digest = hashlib.sha256(cookie.encode("ascii")).hexdigest()
    async with db.begin():
        outcome = await db.execute(update(AdminPwaSession).where(
            AdminPwaSession.token_hash == digest,
            AdminPwaSession.revoked_at.is_(None),
        ).values(revoked_at=current).execution_options(
            synchronize_session=False,
        ))
        return outcome.rowcount == 1
