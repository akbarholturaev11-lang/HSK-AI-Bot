"""Canonical owner key metadata and signed, atomic removal. No new enrollment path."""
import json
import logging
from datetime import datetime, timezone
from typing import Any, Callable
from uuid import uuid4

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select

from app.admin_api.pwa_access_grants import CommandError
from app.admin_api.pwa_approval import _allowed, _utc
from app.admin_api.pwa_google_transport import _PRIVATE_HEADERS, _approval_bot_username, _reply
from app.admin_api.pwa_owner_protection import (
    lock_owner_security_change,
    require_owner_recovery_after_revocation,
)
from app.admin_api.pwa_sessions import ADMIN_PWA_COOKIE_NAME
from app.admin_api.pwa_step_up import (
    _OWNER_PASSKEY_REVOKE,
    _UUID,
    _locked_session_with_access,
    consume_step_up_in_mutation,
    operation_digest,
)
from app.admin_api.pwa_webauthn_transport import _body, _guard_post
from app.db.models.admin_pwa import AdminPwaSession
from app.db.models.admin_pwa_command import AdminPwaCommandAudit
from app.db.models.admin_pwa_step_up import AdminPwaStepUp
from app.db.models.admin_pwa_webauthn import AdminPwaCredential

logger = logging.getLogger(__name__)
_MAX_LIST = 32
_DEVICE_TYPES = frozenset(("single_device", "multi_device"))


def _stamp(now=None):
    return _utc(now or datetime.now(timezone.utc))


def _ready(settings_obj):
    return getattr(settings_obj, "ADMIN_PWA_CANONICAL_OWNER_ENABLED", False) is True


def _operation(key_id):
    return {"action": _OWNER_PASSKEY_REVOKE, "target": key_id,
            "payload": {"credential_record_id": key_id}}


def _require_live(session, stamp, proof=None):
    if (session is None or session.revoked_at is not None or _utc(session.expires_at) <= stamp
            or (proof is not None and _utc(proof.expires_at) <= stamp)):
        raise CommandError("admin_pwa_step_up_denied", 403)


async def list_owner_passkeys(db, *, session_cookie, settings_obj, now=None):
    """Project opaque row IDs, device type and creation date only."""
    async with db.begin():
        pair = await _locked_session_with_access(
            db, session_cookie, settings_obj, _stamp(now), canonical_security=True,
        )
        if pair is None:
            raise CommandError("admin_pwa_unauthorized", 403)
        session, _, access = pair
        rows = (await db.execute(select(
            AdminPwaCredential.id, AdminPwaCredential.device_type, AdminPwaCredential.created_at,
        ).where(
            AdminPwaCredential.user_id == access.user_id,
            AdminPwaCredential.revoked_at.is_(None),
        ).order_by(AdminPwaCredential.created_at.desc(), AdminPwaCredential.id)
            .limit(_MAX_LIST + 1))).all()
        _require_live(session, _stamp(now))
        return {
            "keys": [{"id": row.id, "device_type": row.device_type if row.device_type in _DEVICE_TYPES else None,
                      "created_at": _utc(row.created_at).isoformat()} for row in rows[:_MAX_LIST]],
            "has_more": len(rows) > _MAX_LIST,
            # The approved enrollment is still the existing browser-bound
            # Google + private Bot flow. This is not a new enrollment grant
            # and does not imply provider reachability or physical possession.
            "telegram_pairing_configured": (
                _approval_bot_username(settings_obj) is not None
                and access.telegram_id is not None and _allowed(access.telegram_id, settings_obj)
            ),
        }


async def prepare_owner_passkey_revocation(db, *, key_id, session_cookie, settings_obj, now=None):
    if not isinstance(key_id, str) or not _UUID.fullmatch(key_id):
        raise CommandError("admin_pwa_invalid_payload", 400)
    async with db.begin():
        await lock_owner_security_change(db)
        pair = await _locked_session_with_access(
            db, session_cookie, settings_obj, _stamp(now), canonical_security=True,
        )
        if pair is None:
            raise CommandError("admin_pwa_unauthorized", 403)
        session, _, access = pair
        await require_owner_recovery_after_revocation(
            db, user_id=access.user_id, credential_record_id=key_id, now=_stamp(now),
        )
        _require_live(session, _stamp(now))
        return {"operation": _operation(key_id)}


async def revoke_owner_passkey(db, *, key_id, step_up_id, session_cookie, settings_obj, now=None):
    command = _operation(key_id)
    digest = operation_digest(**command)
    if digest is None:
        raise CommandError("admin_pwa_invalid_payload", 400)
    async with db.begin():
        # The exact owner-only consume path takes common advisory, proof,
        # both credential rows and then Session/User/Authority, in that order.
        if not await consume_step_up_in_mutation(
                db, session_cookie=session_cookie, step_up_id=step_up_id,
                settings_obj=settings_obj, now=now, **command):
            raise CommandError("admin_pwa_step_up_denied", 403)
        proof = await db.get(AdminPwaStepUp, step_up_id, populate_existing=True)
        session = await db.get(AdminPwaSession, proof.session_id, populate_existing=True)
        target = await db.get(AdminPwaCredential, key_id, populate_existing=True)
        if target is None or target.user_id != proof.user_id or target.revoked_at is not None:
            raise CommandError("admin_pwa_passkey_target_changed", 409)
        await require_owner_recovery_after_revocation(
            db, user_id=proof.user_id, credential_record_id=key_id, now=_stamp(now),
        )
        stamp = _stamp(now)
        _require_live(session, stamp, proof)
        target.revoked_at = stamp
        db.add(AdminPwaCommandAudit(
            id=str(uuid4()), step_up_id=proof.id, actor_user_id=proof.user_id,
            target_user_id=proof.user_id, action=command["action"], target=key_id,
            payload_hash=digest, result_json=json.dumps({"status": "revoked"}, separators=(",", ":")),
            created_at=stamp,
        ))
        await db.flush()
        _require_live(session, _stamp(now), proof)
        return {"status": "revoked"}


def create_admin_pwa_passkey_management_router(*, settings_obj: Any,
                                                session_factory: Callable | None = None) -> APIRouter:
    router = APIRouter(tags=["admin-pwa-owner-passkeys"])

    async def handle(request: Request, surface: str):
        failure = _guard_post(request, settings_obj)
        if failure is not None:
            return failure
        if not _ready(settings_obj):
            return _reply(404, "not_found")
        if session_factory is None:
            return _reply(503, "admin_pwa_auth_not_ready")
        cookie = request.cookies.get(ADMIN_PWA_COOKIE_NAME, "")
        if not cookie:
            return _reply(401, "admin_pwa_unauthorized")
        body = await _body(request, 512)
        fields = {
            "list": set(), "prepare": {"credential_record_id"},
            "revoke": {"credential_record_id", "step_up_id"},
        }[surface]
        if (body is None or set(body) != fields
                or any(not isinstance(body[key], str) or not _UUID.fullmatch(body[key]) for key in fields)):
            return _reply(400, "admin_pwa_invalid_payload")
        try:
            async with session_factory() as db:
                args = {"session_cookie": cookie, "settings_obj": settings_obj}
                if surface == "list":
                    data = await list_owner_passkeys(db, **args)
                elif surface == "prepare":
                    data = await prepare_owner_passkey_revocation(db, key_id=body["credential_record_id"], **args)
                else:
                    data = await revoke_owner_passkey(
                        db, key_id=body["credential_record_id"], step_up_id=body["step_up_id"], **args,
                    )
        except CommandError as exc:
            return _reply(exc.status, str(exc))
        except Exception as exc:
            # DB/crypto exceptions may include credential-related parameters.
            logger.warning("Admin PWA key management unavailable (%s)", type(exc).__name__)
            return _reply(503, "admin_pwa_auth_unavailable")
        return JSONResponse(content={"ok": True, **data}, headers=_PRIVATE_HEADERS)

    @router.post("/api/admin/v1/auth/passkeys/list")
    async def list_keys(request: Request):
        return await handle(request, "list")

    @router.post("/api/admin/v1/auth/passkeys/prepare-revoke")
    async def prepare(request: Request):
        return await handle(request, "prepare")

    @router.post("/api/admin/v1/auth/passkeys/revoke")
    async def revoke(request: Request):
        return await handle(request, "revoke")

    return router
