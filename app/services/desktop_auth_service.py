import base64
import hashlib
import hmac
import json
import logging
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

from sqlalchemy import and_, delete, func, or_, select, text, update
from sqlalchemy.exc import IntegrityError

from app.db.models.desktop import DesktopDevice, DesktopLinkRequest, DesktopSession
from app.db.models.user import User
from app.db.models.user_identity import UserIdentity
from app.repositories.user_repo import UserRepository
from app.services.course_miniapp_analytics_service import (
    CourseMiniAppAnalyticsService,
)
from app.services.desktop_update_service import parse_desktop_semver
from app.services.user_access_state_service import UserAccessStateService


DISPLAY_CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
DESKTOP_PLATFORMS = {"macos", "windows"}
MOBILE_PLATFORMS = {"android"}
# Telegram deep-link payloads are intentionally opaque. The Android client
# receives the polling secret separately and the bot only sees this one-time
# request identifier.
ANDROID_LINK_PREFIX = "android_link_"
# Separate bot proof for PWA, never routed through native Android polling.
PWA_LINK_PREFIX = "pwa_link_"
TELEGRAM_IDENTITY_LINK_PREFIX = "tg_identity_"
TELEGRAM_APPROVAL_MODE = "telegram_approval"
# Every native client allowed to open a Telegram device link. The desktop-only
# set stays separate so desktop consumers (downloads, release manifest, admin
# desktop statistics) keep their current meaning and are not silently widened.
NATIVE_PLATFORMS = DESKTOP_PLATFORMS | MOBILE_PLATFORMS
# The Telegram Mini App can attach a provider identity to the account it is
# already signed into. It is NOT a native platform: it has no installation of
# its own, never owns a device row and can never be exchanged for a session,
# so it is allowed only on intent="link" rows.
WEB_PLATFORMS = frozenset({"miniapp"})
LINK_ONLY_PLATFORMS = WEB_PLATFORMS
# Browser sign-in gets an isolated HttpOnly session; never a native bearer.
PWA_OAUTH_PLATFORMS = frozenset({"pwa"})

# How a link request is approved. The Telegram bot may only ever touch a
# "telegram" row, and an OAuth callback may only ever touch a provider row.
# Crossing those two would let one approval channel confirm the other's rows.
TELEGRAM_FLOW = "telegram"
OAUTH_FLOWS = frozenset({"google", "apple"})
LINK_FLOWS = frozenset({TELEGRAM_FLOW}) | OAUTH_FLOWS
# Telegram Mini App -> learner PWA one-time handoff. Deliberately NOT a member
# of LINK_FLOWS: `start_link` can never create such a row, the bot can never
# approve it and no provider callback matches it. Only PwaAuthService issues
# and redeems it, for an already verified learner. Android website transfers
# additionally bind the native source session and revalidate it at redemption.
MINIAPP_HANDOFF_FLOW = "miniapp"
ANDROID_WEBSITE_HANDOFF_FLOW = "android_pwa"
BROWSER_HANDOFF_FLOWS = (MINIAPP_HANDOFF_FLOW, ANDROID_WEBSITE_HANDOFF_FLOW)

# "signin" rows may be exchanged for a session. "link" rows only attach an
# identity to an already authenticated user and must NEVER mint tokens.
SIGNIN_INTENT = "signin"
LINK_INTENT = "link"
LINK_INTENTS = frozenset({SIGNIN_INTENT, LINK_INTENT})

logger = logging.getLogger(__name__)

# A transaction-scoped PostgreSQL advisory lock makes the unauthenticated
# link-start count-and-insert sequence atomic across workers and replicas. The
# number is a fixed application namespace, not derived from user input.
LINK_START_RATE_LIMIT_LOCK_KEY = 1_215_521_089


class DesktopAuthError(RuntimeError):
    def __init__(self, code: str, *, status_code: int):
        super().__init__(code)
        self.code = code
        self.status_code = status_code


@dataclass(frozen=True)
class DesktopAuthContext:
    session: DesktopSession
    device: DesktopDevice
    user: User
    claims: dict[str, Any]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _b64_encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode().rstrip("=")


def _b64_decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def analytics_prefix(platform: str | None) -> str:
    """Analytics namespace for a native platform.

    Android must never be counted as a desktop install, so its lifecycle
    events, analytics source and dedupe keys use their own prefix. Desktop
    platforms keep the exact names they already emit in production.
    """

    normalized = str(platform or "").strip().lower()
    return "android" if normalized in MOBILE_PLATFORMS else "desktop"


class DesktopAuthService:
    def __init__(self, session, settings_obj):
        self.session = session
        self.settings = settings_obj

    def _signing_secret(self) -> bytes:
        value = str(
            getattr(self.settings, "DESKTOP_AUTH_SIGNING_SECRET", "") or ""
        ).encode()
        if len(value) < 32:
            raise DesktopAuthError(
                "desktop_auth_unavailable",
                status_code=503,
            )
        return value

    def _hash(self, purpose: str, value: str) -> str:
        return hmac.new(
            self._signing_secret(),
            f"{purpose}:{value}".encode(),
            hashlib.sha256,
        ).hexdigest()

    @staticmethod
    def _require_telegram_flow(link_request) -> None:
        """The Telegram bot may only act on rows it is meant to approve.

        Without this the bot confirmation screen could approve, preview or
        cancel a Google/Apple row, which would hand a provider sign-in to
        whoever happened to hold the display code.
        """

        if str(getattr(link_request, "flow", TELEGRAM_FLOW) or TELEGRAM_FLOW) != TELEGRAM_FLOW:
            raise DesktopAuthError("desktop_link_invalid", status_code=404)

    @classmethod
    def _require_telegram_signin(cls, link_request) -> None:
        cls._require_telegram_flow(link_request)
        if str(link_request.intent or SIGNIN_INTENT) != SIGNIN_INTENT:
            raise DesktopAuthError("desktop_link_invalid", status_code=404)

    def identity_subject_hash(self, provider: str, subject: str) -> str:
        """Keyed hash of a provider ``sub`` claim.

        The raw subject is never stored: lookups are exact-match only, so a
        database dump must not hand out directly usable, cross-service
        linkable Google/Apple account identifiers.
        """

        return self._hash(
            "identity-subject", f"{str(provider).strip().lower()}:{subject}"
        )

    def identity_email_hash(self, email: str) -> str | None:
        """Keyed hash of an email address, for abuse analytics only.

        Account resolution must never read this value. An email address is
        attacker-influenceable, provider-scoped and recyclable, so matching on
        it would turn a provider login into account takeover.
        """

        normalized = str(email or "").strip().lower()
        if not normalized:
            return None
        return self._hash("identity-email", normalized)

    def _link_ttl(self) -> int:
        return max(
            120,
            min(
                1800,
                int(getattr(self.settings, "DESKTOP_AUTH_LINK_TTL_SECONDS", 600)),
            ),
        )

    def _access_ttl(self) -> int:
        return max(
            300,
            min(
                3600,
                int(getattr(self.settings, "DESKTOP_AUTH_ACCESS_TTL_SECONDS", 900)),
            ),
        )

    def _refresh_ttl(self) -> timedelta:
        days = max(
            1,
            min(
                90,
                int(getattr(self.settings, "DESKTOP_AUTH_REFRESH_TTL_DAYS", 30)),
            ),
        )
        return timedelta(days=days)

    def _record_retention(self) -> timedelta:
        days = max(
            1,
            min(
                365,
                int(
                    getattr(
                        self.settings,
                        "DESKTOP_AUTH_RECORD_RETENTION_DAYS",
                        30,
                    )
                ),
            ),
        )
        return timedelta(days=days)

    async def _acquire_link_start_rate_limit_lock(self) -> None:
        """Serialize public link-start admission on the production database.

        Railway uses PostgreSQL. SQLite is kept as a lightweight local/test
        backend and already serializes its writes; PostgreSQL needs an explicit
        cross-process lock so concurrent replicas cannot all pass the same
        count before inserting.
        """

        bind = self.session.get_bind()
        dialect = str(getattr(getattr(bind, "dialect", None), "name", ""))
        if dialect == "postgresql":
            await self.session.execute(
                text("SELECT pg_advisory_xact_lock(:lock_key)"),
                {"lock_key": LINK_START_RATE_LIMIT_LOCK_KEY},
            )

    async def cleanup_expired_records(
        self,
        *,
        now: datetime | None = None,
    ) -> dict[str, int]:
        """Delete native-auth records only after the configured retention.

        Devices are intentionally retained because they hold installation
        ownership and first-open analytics. Only already-expired link requests
        and expired/revoked sessions are eligible.
        """

        cleanup_now = _as_utc(now) or _utcnow()
        cutoff = cleanup_now - self._record_retention()
        link_result = await self.session.execute(
            delete(DesktopLinkRequest).where(
                DesktopLinkRequest.expires_at <= cutoff,
            )
        )
        session_result = await self.session.execute(
            delete(DesktopSession).where(
                or_(
                    DesktopSession.expires_at <= cutoff,
                    and_(
                        DesktopSession.revoked_at.is_not(None),
                        DesktopSession.revoked_at <= cutoff,
                    ),
                )
            )
        )
        await self.session.commit()
        return {
            "link_requests_deleted": max(0, int(link_result.rowcount or 0)),
            "sessions_deleted": max(0, int(session_result.rowcount or 0)),
        }

    @staticmethod
    def _display_code() -> str:
        return "".join(secrets.choice(DISPLAY_CODE_ALPHABET) for _ in range(8))

    @staticmethod
    def _refresh_token() -> str:
        return "pomp_r1_" + secrets.token_urlsafe(48)

    def _access_token(
        self,
        *,
        desktop_session: DesktopSession,
        device: DesktopDevice,
    ) -> tuple[str, int]:
        now = int(_utcnow().timestamp())
        ttl = self._access_ttl()
        header = {"alg": "HS256", "typ": "POMP"}
        payload = {
            "typ": "access",
            "sid": desktop_session.id,
            "did": device.id,
            "uid": device.user_id,
            "iat": now,
            "exp": now + ttl,
            "jti": uuid4().hex,
        }
        encoded_header = _b64_encode(
            json.dumps(header, separators=(",", ":"), sort_keys=True).encode()
        )
        encoded_payload = _b64_encode(
            json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()
        )
        signed = f"{encoded_header}.{encoded_payload}"
        signature = hmac.new(
            self._signing_secret(),
            signed.encode(),
            hashlib.sha256,
        ).digest()
        return f"{signed}.{_b64_encode(signature)}", ttl

    def _access_claims(self, token: str) -> dict[str, Any]:
        if not token or len(token) > 4096:
            raise DesktopAuthError("desktop_access_invalid", status_code=401)
        try:
            encoded_header, encoded_payload, encoded_signature = token.split(".")
            signed = f"{encoded_header}.{encoded_payload}"
            expected = hmac.new(
                self._signing_secret(),
                signed.encode(),
                hashlib.sha256,
            ).digest()
            if not hmac.compare_digest(expected, _b64_decode(encoded_signature)):
                raise ValueError("signature")
            header = json.loads(_b64_decode(encoded_header))
            payload = json.loads(_b64_decode(encoded_payload))
            if (
                header != {"alg": "HS256", "typ": "POMP"}
                or payload.get("typ") != "access"
                or int(payload.get("exp") or 0) <= int(_utcnow().timestamp())
                or not all(payload.get(key) for key in ("sid", "did", "uid"))
            ):
                raise ValueError("claims")
            return payload
        except DesktopAuthError:
            raise
        except Exception as exc:
            raise DesktopAuthError(
                "desktop_access_invalid", status_code=401
            ) from exc

    async def start_link(
        self,
        *,
        platform: str,
        app_version: str,
        installation_key: str,
        flow: str = TELEGRAM_FLOW,
        intent: str = SIGNIN_INTENT,
        bind_user_id: int | None = None,
        language: str | None = None,
        bind_session_id: str | None = None,
        referral_code: str | None = None,
    ) -> dict[str, Any]:
        self._signing_secret()
        if platform not in NATIVE_PLATFORMS | LINK_ONLY_PLATFORMS | PWA_OAUTH_PLATFORMS:
            raise DesktopAuthError("desktop_platform_invalid", status_code=422)
        # A Mini App row exists only to attach an identity. Allowing it to sign
        # in would mean minting a session for a platform that owns no device.
        if platform in LINK_ONLY_PLATFORMS and intent != LINK_INTENT:
            raise DesktopAuthError("desktop_platform_invalid", status_code=422)
        if platform in PWA_OAUTH_PLATFORMS and (flow not in LINK_FLOWS or intent != SIGNIN_INTENT):
            raise DesktopAuthError("desktop_platform_invalid", status_code=422)
        if flow not in LINK_FLOWS:
            raise DesktopAuthError("desktop_link_flow_invalid", status_code=422)
        if intent not in LINK_INTENTS:
            raise DesktopAuthError("desktop_link_intent_invalid", status_code=422)
        # A "link" row attaches an identity to one specific authenticated user,
        # so it is meaningless — and unsafe — without that binding. Conversely a
        # "signin" row must not carry one, or a callback could be steered onto
        # someone else's account.
        if intent == LINK_INTENT and not bind_user_id:
            raise DesktopAuthError("desktop_link_intent_invalid", status_code=422)
        if intent == SIGNIN_INTENT and bind_user_id:
            raise DesktopAuthError("desktop_link_intent_invalid", status_code=422)
        # Only the Telegram bot confirmation flow shows a code to a human.
        if flow != TELEGRAM_FLOW and intent not in LINK_INTENTS:
            raise DesktopAuthError("desktop_link_flow_invalid", status_code=422)
        if not 32 <= len(installation_key) <= 200:
            raise DesktopAuthError(
                "desktop_installation_key_invalid", status_code=422
            )

        if referral_code is not None and (not isinstance(referral_code, str) or len(referral_code) > 64):
            raise DesktopAuthError("desktop_referral_request_invalid", status_code=422)
        if intent != SIGNIN_INTENT and referral_code:
            raise DesktopAuthError("desktop_link_intent_invalid", status_code=422)
        await self._acquire_link_start_rate_limit_lock()
        now = _utcnow()
        installation_hash = self._hash("installation", installation_key)
        global_limit = max(
            1,
            int(
                getattr(
                    self.settings,
                    "DESKTOP_AUTH_LINK_GLOBAL_RATE_LIMIT_COUNT",
                    120,
                )
            ),
        )
        global_window = max(
            10,
            int(
                getattr(
                    self.settings,
                    "DESKTOP_AUTH_LINK_GLOBAL_RATE_LIMIT_WINDOW_SECONDS",
                    60,
                )
            ),
        )
        global_result = await self.session.execute(
            select(func.count())
            .select_from(DesktopLinkRequest)
            .where(
                DesktopLinkRequest.created_at
                >= now - timedelta(seconds=global_window),
                # This limiter protects the anonymous public start. Handoffs
                # are issued to verified learners under their own per-account
                # limit and must not be able to throttle everyone's sign-in.
                DesktopLinkRequest.flow.not_in(BROWSER_HANDOFF_FLOWS),
            )
        )
        if int(global_result.scalar() or 0) >= global_limit:
            raise DesktopAuthError("desktop_link_rate_limited", status_code=429)
        recent_result = await self.session.execute(
            select(func.count())
            .select_from(DesktopLinkRequest)
            .where(
                DesktopLinkRequest.installation_key_hash == installation_hash,
                DesktopLinkRequest.created_at >= now - timedelta(minutes=5),
            )
        )
        if int(recent_result.scalar() or 0) >= 5:
            raise DesktopAuthError("desktop_link_rate_limited", status_code=429)

        display_code = self._display_code()
        polling_secret = secrets.token_urlsafe(32)
        link_request = DesktopLinkRequest(
            id=str(uuid4()),
            display_code_hash=self._hash("display-code", display_code),
            polling_secret_hash=self._hash("polling", polling_secret),
            installation_key_hash=installation_hash,
            platform=platform,
            app_version=app_version,
            flow=flow,
            intent=intent,
            bind_user_id=int(bind_user_id) if bind_user_id else None,
            language=language if language in {"uz", "ru", "tj"} else None,
            bind_session_id=bind_session_id,
            referral_code=referral_code.strip() if referral_code else None,
            status="pending",
            expires_at=now + timedelta(seconds=self._link_ttl()),
        )
        self.session.add(link_request)
        await self.session.commit()

        username = (
            str(getattr(self.settings, "BOT_USERNAME", "") or "darsi_chini_bot")
            .strip()
            .lstrip("@")
            or "darsi_chini_bot"
        )
        bot_start_payload = (
            f"{ANDROID_LINK_PREFIX}{link_request.id}"
            if platform == "android"
            else f"{PWA_LINK_PREFIX}{link_request.id}_{language}"
            if platform == "pwa" and flow == TELEGRAM_FLOW and language in {"uz", "ru", "tj"}
            else f"{PWA_LINK_PREFIX}{link_request.id}"
            if platform == "pwa" and flow == TELEGRAM_FLOW
            else "desktop_link"
        )
        payload: dict[str, Any] = {
            "ok": True,
            "status": "pending",
            "link_request_id": link_request.id,
            "polling_secret": polling_secret,
            "expires_in": self._link_ttl(),
        }
        if flow == TELEGRAM_FLOW:
            payload["display_code"] = display_code
            # The display code remains a manual fallback. Never place it in a
            # Telegram deep-link, browser history or logs.
            payload["bot_deep_link"] = (
                f"https://t.me/{username}?start={bot_start_payload}"
            )
        return payload

    async def _telegram_link_origin(self, *, user_id, session_id, installation_hash, platform):
        """Lock/revalidate the native proof; revocation cannot pass this check."""
        origin = (await self.session.execute(select(DesktopSession)
            .where(DesktopSession.id == session_id)
            .with_for_update().execution_options(populate_existing=True))).scalar_one_or_none()
        now = _utcnow()
        if (origin is None or origin.revoked_at is not None
                or (_as_utc(origin.expires_at) or now) <= now):
            raise DesktopAuthError("desktop_session_revoked", status_code=401)
        device = (await self.session.execute(select(DesktopDevice)
            .where(DesktopDevice.id == origin.device_id)
            .with_for_update().execution_options(populate_existing=True))).scalar_one_or_none()
        if (device is None or device.revoked_at is not None
                or int(device.user_id) != int(user_id)
                or device.installation_key_hash != installation_hash
                or device.platform != platform):
            raise DesktopAuthError("desktop_session_revoked", status_code=401)
        return origin

    async def start_telegram_identity_link(self, *, user_id: int, session_id: str,
            platform: str, app_version: str, installation_key: str) -> dict[str, Any]:
        if platform not in NATIVE_PLATFORMS:
            raise DesktopAuthError("desktop_platform_invalid", status_code=422)
        await self._acquire_link_start_rate_limit_lock()
        user = await UserRepository(self.session).get_by_user_id(user_id, lock=True)
        if user is None or user.status == "blocked":
            raise DesktopAuthError("user_blocked", status_code=403)
        if user.telegram_id is not None:
            raise DesktopAuthError("oauth_identity_bound_to_other_user", status_code=409)
        await self._telegram_link_origin(user_id=user.id, session_id=session_id,
            installation_hash=self._hash("installation", installation_key), platform=platform)
        started = await self.start_link(platform=platform, app_version=app_version,
            installation_key=installation_key, flow=TELEGRAM_FLOW, intent=LINK_INTENT,
            bind_user_id=user.id, bind_session_id=session_id, language=user.language)
        username = str(getattr(self.settings, "BOT_USERNAME", "") or "darsi_chini_bot").strip().lstrip("@")
        return {key: started[key] for key in ("ok", "status", "link_request_id", "polling_secret", "expires_in")} | {
            "authorize_url": f"https://t.me/{username}?start={TELEGRAM_IDENTITY_LINK_PREFIX}{started['link_request_id']}"}

    async def _telegram_identity_request(self, link_request_id: str, *, user_id: int | None = None,
            polling_secret: str | None = None):
        # Read only the owner first, then lock user -> request -> origin session
        # -> device. A competing disconnect holds the same user lock.
        snapshot = (await self.session.execute(select(DesktopLinkRequest.bind_user_id,
            DesktopLinkRequest.flow, DesktopLinkRequest.intent)
            .where(DesktopLinkRequest.id == str(link_request_id or "")))).first()
        if (snapshot is None or snapshot.flow != TELEGRAM_FLOW or snapshot.intent != LINK_INTENT
                or not snapshot.bind_user_id or (user_id is not None and snapshot.bind_user_id != user_id)):
            raise DesktopAuthError("desktop_link_invalid", status_code=401)
        user = await UserRepository(self.session).get_by_user_id(snapshot.bind_user_id, lock=True)
        row = await self._locked_link_request_by_id(link_request_id)
        if (row.flow != TELEGRAM_FLOW or row.intent != LINK_INTENT or row.bind_user_id != snapshot.bind_user_id
                or (polling_secret is not None and not hmac.compare_digest(
                    str(row.polling_secret_hash or ""), self._hash("polling", polling_secret)))):
            raise DesktopAuthError("desktop_link_invalid", status_code=401)
        if user is None or user.status == "blocked":
            raise DesktopAuthError("user_blocked", status_code=403)
        await self._telegram_link_origin(user_id=user.id, session_id=row.bind_session_id,
            installation_hash=row.installation_key_hash, platform=row.platform)
        if (_as_utc(row.expires_at) or _utcnow()) <= _utcnow():
            if row.status != "linked":
                row.status = "expired"
                await self.session.commit()
            raise DesktopAuthError("desktop_link_expired", status_code=410)
        return user, row

    async def _telegram_identity_owner_available(self, user, row, telegram_id: int) -> None:
        if int(telegram_id) <= 0:
            raise DesktopAuthError("desktop_link_invalid", status_code=403)
        other = (await self.session.execute(select(User.id).where(
            User.telegram_id == int(telegram_id), User.id != user.id))).scalar_one_or_none()
        if other is not None or (user.telegram_id is not None and int(user.telegram_id) != int(telegram_id)):
            row.status = "denied"
            row.link_failure_code = "oauth_identity_bound_to_other_user"
            await self.session.commit()
            raise DesktopAuthError("oauth_identity_bound_to_other_user", status_code=409)

    async def telegram_identity_confirmation(self, *, link_request_id: str, telegram_id: int):
        user, row = await self._telegram_identity_request(link_request_id)
        if row.status != "pending" or row.consumed_at is not None:
            raise DesktopAuthError("desktop_link_consumed", status_code=409)
        if row.approved_telegram_id is not None and int(row.approved_telegram_id) != int(telegram_id):
            raise DesktopAuthError("desktop_link_invalid", status_code=403)
        await self._telegram_identity_owner_available(user, row, telegram_id)
        row.approved_telegram_id = int(telegram_id)
        await self.session.commit()
        return {"ok": True, "link_request_id": row.id, "user_id": user.id,
                "platform": row.platform, "app_version": row.app_version,
                "language": user.language if user.language in {"uz", "ru", "tj"} else "ru"}

    async def approve_telegram_identity(self, *, link_request_id: str, telegram_id: int):
        user, row = await self._telegram_identity_request(link_request_id)
        # Only the Telegram user shown the explicit target-account confirmation
        # may approve; an ordinary signin/code callback cannot authorize this.
        if int(row.approved_telegram_id or 0) != int(telegram_id):
            raise DesktopAuthError("desktop_link_invalid", status_code=403)
        await self._telegram_identity_owner_available(user, row, telegram_id)
        if row.status == "linked" and user.telegram_id == int(telegram_id):
            await self.session.commit()
            return {"ok": True, "status": "linked", "duplicate": True}
        if row.status != "pending" or row.consumed_at is not None:
            raise DesktopAuthError("desktop_link_consumed", status_code=409)
        try:
            async with self.session.begin_nested():
                user.telegram_id = int(telegram_id)
                await self.session.flush()
                await self.session.execute(update(DesktopDevice).where(DesktopDevice.user_id == user.id)
                    .values(telegram_id=int(telegram_id)))
        except IntegrityError:
            # A simultaneous ordinary Telegram signup or another target may
            # win the unique identity; never move/merge its data onto this user.
            row.status = "denied"
            row.link_failure_code = "oauth_identity_bound_to_other_user"
            await self.session.commit()
            raise DesktopAuthError("oauth_identity_bound_to_other_user", status_code=409) from None
        row.status = "linked"
        row.approved_user_id = user.id
        row.approved_at = _utcnow()
        await self.session.commit()
        return {"ok": True, "status": "linked", "duplicate": False}

    async def deny_telegram_identity(self, *, link_request_id: str, telegram_id: int):
        _, row = await self._telegram_identity_request(link_request_id)
        if int(row.approved_telegram_id or 0) != int(telegram_id):
            raise DesktopAuthError("desktop_link_invalid", status_code=403)
        if row.status != "pending" or row.consumed_at is not None:
            raise DesktopAuthError("desktop_link_consumed", status_code=409)
        row.status = "denied"
        await self.session.commit()
        return {"ok": True, "status": "denied"}

    async def cancel_telegram_identity_link(self, *, link_request_id: str, polling_secret: str,
            user_id: int, session_id: str):
        _, row = await self._telegram_identity_request(link_request_id,
            user_id=user_id, polling_secret=polling_secret)
        if row.bind_session_id != session_id:
            raise DesktopAuthError("desktop_link_invalid", status_code=401)
        if row.status == "pending":
            row.status = "denied"
        elif row.status not in {"denied", "linked"}:
            raise DesktopAuthError("desktop_link_consumed", status_code=409)
        await self.session.commit()
        return {"ok": True, "status": row.status, "provider": TELEGRAM_FLOW}

    async def telegram_identity_link_status(self, *, link_request_id: str, polling_secret: str, user_id: int):
        try:
            user, row = await self._telegram_identity_request(link_request_id,
                user_id=user_id, polling_secret=polling_secret)
        except DesktopAuthError as exc:
            if exc.code == "desktop_link_expired":
                return {"ok": True, "status": "expired", "provider": TELEGRAM_FLOW}
            raise
        if row.status == "linked" and (user.telegram_id != row.approved_telegram_id or row.approved_user_id != user.id):
            raise DesktopAuthError("desktop_link_invalid", status_code=409)
        result = {"ok": True, "status": row.status, "provider": TELEGRAM_FLOW}
        if row.link_failure_code:
            result["error"] = row.link_failure_code
        await self.session.commit()
        return result

    async def link_request_preview(
        self,
        *,
        link_request_id: str,
        platform: str | None = None,
    ) -> dict[str, Any]:
        """Return safe details for a payload-based Telegram link flow."""

        self._signing_secret()
        request_id = str(link_request_id or "").strip()
        if not request_id or len(request_id) > 64:
            raise DesktopAuthError("desktop_link_invalid", status_code=404)
        result = await self.session.execute(
            select(DesktopLinkRequest)
            .where(DesktopLinkRequest.id == request_id)
            .with_for_update().execution_options(populate_existing=True)
        )
        link_request = result.scalar_one_or_none()
        now = _utcnow()
        if not link_request:
            raise DesktopAuthError("desktop_link_invalid", status_code=404)
        self._require_telegram_signin(link_request)
        if platform and link_request.platform != platform:
            raise DesktopAuthError("desktop_link_invalid", status_code=403)
        if (_as_utc(link_request.expires_at) or now) <= now:
            link_request.status = "expired"
            await self.session.commit()
            raise DesktopAuthError("desktop_link_expired", status_code=410)
        if link_request.status != "pending" or link_request.consumed_at is not None:
            raise DesktopAuthError("desktop_link_consumed", status_code=409)
        expires_at = _as_utc(link_request.expires_at) or now
        return {
            "ok": True,
            "link_request_id": link_request.id,
            "platform": link_request.platform,
            "app_version": link_request.app_version,
            "referral_code": link_request.referral_code,
            "expires_in": max(0, int((expires_at - now).total_seconds())),
        }

    async def link_request_confirmation(
        self,
        *,
        link_request_id: str,
        telegram_id: int,
        platform: str = "android",
    ) -> dict[str, Any]:
        """Reserve a deep-link request to the Telegram user confirming it.

        The request id travels in the bot deep link, so the app never has to
        show a code and the learner never has to type one. Reservation is what
        keeps that safe: the first Telegram user who opens the link is the only
        one who can then approve or cancel it.
        """

        self._signing_secret()
        link_request = await self._locked_link_request_by_id(link_request_id)
        now = _utcnow()
        self._require_telegram_signin(link_request)
        if platform and link_request.platform != platform:
            raise DesktopAuthError("desktop_link_invalid", status_code=403)
        if (_as_utc(link_request.expires_at) or now) <= now:
            link_request.status = "expired"
            await self.session.commit()
            raise DesktopAuthError("desktop_link_expired", status_code=410)
        if link_request.status == "approved":
            if int(link_request.approved_telegram_id or 0) == int(telegram_id):
                await self.session.commit()
                return {
                    "ok": True,
                    "duplicate": True,
                    "link_request_id": link_request.id,
                    "platform": link_request.platform,
                    "app_version": link_request.app_version,
                    "expires_in": 0,
                }
            raise DesktopAuthError("desktop_link_already_approved", status_code=409)
        if link_request.status != "pending" or link_request.consumed_at is not None:
            raise DesktopAuthError("desktop_link_consumed", status_code=409)
        if (
            link_request.approved_telegram_id is not None
            and int(link_request.approved_telegram_id) != int(telegram_id)
        ):
            raise DesktopAuthError("desktop_link_invalid", status_code=403)
        link_request.approved_telegram_id = int(telegram_id)
        await self.session.commit()
        expires_at = _as_utc(link_request.expires_at) or now
        return {
            "ok": True,
            "duplicate": False,
            "link_request_id": link_request.id,
            "platform": link_request.platform,
            "app_version": link_request.app_version,
            "expires_in": max(0, int((expires_at - now).total_seconds())),
        }

    async def approve_link_request(
        self,
        *,
        link_request_id: str,
        telegram_id: int,
        platform: str = "android",
    ) -> dict[str, Any]:
        """Approve the request the Telegram user was just shown."""

        self._signing_secret()
        link_request = await self._locked_link_request_by_id(link_request_id)
        # The flow guard comes first: a provider row is not the bot's to touch,
        # whatever platform it names.
        self._require_telegram_signin(link_request)
        if platform and link_request.platform != platform:
            raise DesktopAuthError("desktop_link_invalid", status_code=403)
        return await self._approve_locked(link_request, telegram_id)

    async def cancel_link_request(
        self,
        *,
        link_request_id: str,
        telegram_id: int | None = None,
        platform: str = "android",
    ) -> dict[str, Any]:
        """Cancel that same request, from the same confirmation."""

        self._signing_secret()
        link_request = await self._locked_link_request_by_id(link_request_id)
        # The flow guard comes first: a provider row is not the bot's to touch,
        # whatever platform it names.
        self._require_telegram_signin(link_request)
        if platform and link_request.platform != platform:
            raise DesktopAuthError("desktop_link_invalid", status_code=403)
        return await self._cancel_locked(link_request, telegram_id)

    async def _locked_link_request_by_id(self, link_request_id: str):
        request_id = str(link_request_id or "").strip()
        if not request_id or len(request_id) > 64:
            raise DesktopAuthError("desktop_link_invalid", status_code=404)
        result = await self.session.execute(
            select(DesktopLinkRequest)
            .where(DesktopLinkRequest.id == request_id)
            .with_for_update().execution_options(populate_existing=True)
        )
        link_request = result.scalar_one_or_none()
        if not link_request:
            raise DesktopAuthError("desktop_link_invalid", status_code=404)
        return link_request

    async def approve_link(
        self,
        *,
        display_code: str,
        telegram_id: int,
    ) -> dict[str, Any]:
        normalized = str(display_code or "").strip().upper().replace("-", "")
        if len(normalized) != 8:
            raise DesktopAuthError("desktop_link_invalid", status_code=404)
        result = await self.session.execute(
            select(DesktopLinkRequest)
            .where(
                DesktopLinkRequest.display_code_hash
                == self._hash("display-code", normalized)
            )
            .with_for_update()
        )
        link_request = result.scalar_one_or_none()
        if not link_request:
            raise DesktopAuthError("desktop_link_invalid", status_code=404)
        return await self._approve_locked(link_request, telegram_id)

    async def _approve_locked(self, link_request, telegram_id: int) -> dict[str, Any]:
        """Bind a locked, pending request to the Telegram account approving it.

        One implementation for both ways in — the desktop code and the Android
        deep link — so the two can never drift apart on expiry, reuse or on who
        is allowed to approve.
        """

        now = _utcnow()
        self._require_telegram_signin(link_request)
        if (_as_utc(link_request.expires_at) or now) <= now:
            link_request.status = "expired"
            await self.session.commit()
            raise DesktopAuthError("desktop_link_expired", status_code=410)
        if link_request.status == "approved":
            if int(link_request.approved_telegram_id or 0) == int(telegram_id):
                await self.session.commit()
                return {
                    "ok": True,
                    "duplicate": True,
                    "platform": link_request.platform,
                }
            raise DesktopAuthError("desktop_link_already_approved", status_code=409)
        if link_request.status != "pending" or link_request.consumed_at is not None:
            raise DesktopAuthError("desktop_link_consumed", status_code=409)
        if (
            link_request.approved_telegram_id is not None
            and int(link_request.approved_telegram_id) != int(telegram_id)
        ):
            raise DesktopAuthError("desktop_link_invalid", status_code=403)

        user = await UserRepository(self.session).get_by_telegram_id_for_update(
            telegram_id
        )
        created_user = False
        if not user:
            # A private-chat confirmation proves the real Telegram identity.
            # Create only after that consent, with the same starter policy.
            if int(telegram_id) <= 0:
                raise DesktopAuthError("desktop_link_invalid", status_code=403)
            try:
                async with self.session.begin_nested():
                    user = await UserRepository(self.session).create(
                        telegram_id=int(telegram_id),
                        language=link_request.language or "tj",
                        learning_mode="course",
                    )
                    created_user = True
            except IntegrityError:
                user = await UserRepository(self.session).get_by_telegram_id_for_update(telegram_id)
                if user is None:
                    raise DesktopAuthError("desktop_link_invalid", status_code=409)
        if user.status == "blocked":
            raise DesktopAuthError("user_blocked", status_code=403)
        if created_user and getattr(link_request, "referral_code", None):
            from app.services.referral_service import ReferralService
            await ReferralService(self.session).attach_referral_if_needed(
                user, link_request.referral_code, commit=False,
            )
        link_request.status = "approved"
        link_request.approved_user_id = user.id
        link_request.approved_telegram_id = user.telegram_id
        link_request.approved_at = now
        await self.session.commit()
        return {
            "ok": True,
            "duplicate": False,
            "platform": link_request.platform,
        }

    async def link_preview(
        self,
        *,
        display_code: str,
        telegram_id: int | None = None,
    ) -> dict[str, Any]:
        """Return display-safe details before the Telegram user consents."""

        self._signing_secret()
        normalized = str(display_code or "").strip().upper().replace("-", "")
        if len(normalized) != 8:
            raise DesktopAuthError("desktop_link_invalid", status_code=404)
        query = select(DesktopLinkRequest).where(
            DesktopLinkRequest.display_code_hash
            == self._hash("display-code", normalized)
        )
        if telegram_id is not None:
            query = query.with_for_update()
        result = await self.session.execute(query)
        link_request = result.scalar_one_or_none()
        now = _utcnow()
        if (
            not link_request
            or link_request.status != "pending"
            or link_request.consumed_at is not None
        ):
            raise DesktopAuthError("desktop_link_invalid", status_code=404)
        self._require_telegram_signin(link_request)
        expires_at = _as_utc(link_request.expires_at) or now
        if expires_at <= now:
            raise DesktopAuthError("desktop_link_expired", status_code=410)
        if telegram_id is not None:
            if (
                link_request.approved_telegram_id is not None
                and int(link_request.approved_telegram_id) != int(telegram_id)
            ):
                raise DesktopAuthError("desktop_link_invalid", status_code=403)
            link_request.approved_telegram_id = int(telegram_id)
            await self.session.commit()
        return {
            "ok": True,
            "display_code": normalized,
            "platform": link_request.platform,
            "app_version": link_request.app_version,
            "expires_in": max(0, int((expires_at - now).total_seconds())),
        }

    async def cancel_link(
        self,
        *,
        display_code: str,
        telegram_id: int | None = None,
    ) -> dict[str, Any]:
        """Cancel a pending link from the explicit Telegram confirmation."""

        self._signing_secret()
        normalized = str(display_code or "").strip().upper().replace("-", "")
        if len(normalized) != 8:
            raise DesktopAuthError("desktop_link_invalid", status_code=404)
        result = await self.session.execute(
            select(DesktopLinkRequest)
            .where(
                DesktopLinkRequest.display_code_hash
                == self._hash("display-code", normalized)
            )
            .with_for_update()
        )
        link_request = result.scalar_one_or_none()
        if not link_request:
            raise DesktopAuthError("desktop_link_invalid", status_code=404)
        return await self._cancel_locked(link_request, telegram_id)

    async def _cancel_locked(
        self,
        link_request,
        telegram_id: int | None,
    ) -> dict[str, Any]:
        """Invalidate a locked, pending request. Shared for the same reason."""

        now = _utcnow()
        self._require_telegram_signin(link_request)
        if (_as_utc(link_request.expires_at) or now) <= now:
            link_request.status = "expired"
            await self.session.commit()
            raise DesktopAuthError("desktop_link_expired", status_code=410)
        if link_request.status != "pending" or link_request.consumed_at is not None:
            raise DesktopAuthError("desktop_link_consumed", status_code=409)
        if (
            telegram_id is not None
            and link_request.approved_telegram_id is not None
            and int(link_request.approved_telegram_id) != int(telegram_id)
        ):
            raise DesktopAuthError("desktop_link_invalid", status_code=403)
        link_request.status = "cancelled"
        await self.session.commit()
        return {"ok": True}

    async def poll_link(
        self,
        *,
        link_request_id: str,
        polling_secret: str,
    ) -> dict[str, Any]:
        if not 32 <= len(polling_secret) <= 512:
            raise DesktopAuthError("desktop_link_invalid", status_code=401)
        result = await self.session.execute(
            select(DesktopLinkRequest)
            .where(DesktopLinkRequest.id == link_request_id)
            .with_for_update()
        )
        link_request = result.scalar_one_or_none()
        now = _utcnow()
        if not link_request or not hmac.compare_digest(
            str(getattr(link_request, "polling_secret_hash", "") or ""),
            self._hash("polling", polling_secret),
        ):
            raise DesktopAuthError("desktop_link_invalid", status_code=401)
        # Browser OAuth proofs must only mint an HttpOnly PWA session through
        # the owner-bound callback, never a native access/refresh token pair.
        if link_request.platform in PWA_OAUTH_PLATFORMS:
            raise DesktopAuthError("desktop_link_invalid", status_code=409)
        # THE critical guard of the provider-identity feature. A "link" row
        # exists only to attach a Google/Apple identity to an ALREADY
        # authenticated user. If one could be polled here it would mint a full
        # session for whoever owns that provider account — i.e. "connect
        # Google" would silently become "sign in as this user".
        if str(getattr(link_request, "intent", SIGNIN_INTENT) or SIGNIN_INTENT) != SIGNIN_INTENT:
            raise DesktopAuthError("desktop_link_invalid", status_code=409)
        if (_as_utc(link_request.expires_at) or now) <= now:
            link_request.status = "expired"
            await self.session.commit()
            raise DesktopAuthError("desktop_link_expired", status_code=410)
        if link_request.consumed_at is not None or link_request.status == "consumed":
            raise DesktopAuthError("desktop_link_consumed", status_code=409)
        # A provider flow that failed verification reports a specific, stable
        # reason so the client can show translated copy instead of a generic
        # error.
        if link_request.status == "failed":
            raise DesktopAuthError(
                str(getattr(link_request, "link_failure_code", "") or "oauth_link_failed"),
                status_code=409,
            )
        if link_request.status == "pending":
            return {
                "ok": True,
                "status": "pending",
                "expires_in": max(
                    0,
                    int(((_as_utc(link_request.expires_at) or now) - now).total_seconds()),
                ),
            }
        if (
            link_request.status != "approved"
            or not link_request.approved_user_id
            or (link_request.flow == TELEGRAM_FLOW and not link_request.approved_telegram_id)
        ):
            raise DesktopAuthError("desktop_link_invalid", status_code=409)

        approved_user = await UserRepository(self.session).get_by_user_id(
            link_request.approved_user_id, lock=True)
        if not approved_user or approved_user.status == "blocked":
            raise DesktopAuthError("user_blocked", status_code=403)
        if link_request.flow == TELEGRAM_FLOW and approved_user.telegram_id != link_request.approved_telegram_id:
            raise DesktopAuthError("desktop_link_invalid", status_code=409)
        if link_request.flow in {"google", "apple"}:
            identity = (await self.session.execute(select(UserIdentity.id).where(
                UserIdentity.id == link_request.approved_identity_id,
                UserIdentity.user_id == approved_user.id,
                UserIdentity.provider == link_request.flow,
            ))).scalar_one_or_none()
            if identity is None:
                raise DesktopAuthError("oauth_identity_not_found", status_code=409)
            # Attaching Telegram after provider approval must not invalidate a
            # legitimate pending sign-in. Provider ownership is the immutable
            # approved identity; Telegram here is current transport metadata.
            link_request.approved_telegram_id = approved_user.telegram_id

        device_result = await self.session.execute(
            select(DesktopDevice)
            .where(
                DesktopDevice.installation_key_hash
                == link_request.installation_key_hash
            )
            .with_for_update()
        )
        device = device_result.scalar_one_or_none()
        if device and device.user_id != link_request.approved_user_id:
            if device.revoked_at is None:
                raise DesktopAuthError(
                    "desktop_device_bound_to_other_user", status_code=409
                )
            device.user_id = int(link_request.approved_user_id)
            device.telegram_id = link_request.approved_telegram_id
            device.revoked_at = None
            device.first_open_at = None
        elif not device:
            device = DesktopDevice(
                id=str(uuid4()),
                user_id=int(link_request.approved_user_id),
                telegram_id=link_request.approved_telegram_id,
                installation_key_hash=link_request.installation_key_hash,
                platform=link_request.platform,
                app_version=link_request.app_version,
            )
            self.session.add(device)
            await self.session.flush()
        else:
            device.platform = link_request.platform
            device.app_version = link_request.app_version
            device.telegram_id = link_request.approved_telegram_id
            device.revoked_at = None

        refresh_token = self._refresh_token()
        desktop_session = DesktopSession(
            id=str(uuid4()),
            device_id=device.id,
            refresh_token_hash=self._hash("refresh", refresh_token),
            expires_at=now + self._refresh_ttl(),
            last_seen_at=now,
        )
        self.session.add(desktop_session)
        await self.session.flush()
        access_token, access_expires_in = self._access_token(
            desktop_session=desktop_session,
            device=device,
        )
        link_request.status = "consumed"
        link_request.consumed_at = now
        linked_device_id = device.id
        linked_platform = device.platform
        linked_user_id = device.user_id
        # Persist the device/session/token state before optional analytics.
        # Course analytics is best-effort and must never roll back credentials
        # that have already been returned to the native client.
        await self.session.commit()
        prefix = analytics_prefix(linked_platform)
        try:
            await CourseMiniAppAnalyticsService(self.session).record_server_event(
                event_name=f"{prefix}_session_linked",
                telegram_id=device.telegram_id,
                user_id=device.user_id,
                source=f"{prefix}_auth",
                session_id=desktop_session.id,
                dedupe_key=f"{prefix}-link:{link_request.id}",
                payload={
                    "platform": device.platform,
                    "app_version": device.app_version,
                    "device_id": device.id,
                },
            )
            await self.session.commit()
        except Exception:
            logger.exception(
                "Desktop session linked but analytics failed for device=%s",
                device.id,
            )
            await self.session.rollback()
        if linked_platform == "android":
            try:
                from app.services.referral_service import ReferralService

                await ReferralService(self.session).qualify_android_discount_referral(
                    await UserRepository(self.session).get_by_user_id(linked_user_id)
                )
            except Exception:
                logger.exception(
                    "Android linked but referral qualification failed for device=%s",
                    linked_device_id,
                )
                await self.session.rollback()
        return {
            "ok": True,
            "status": "linked",
            "access_token": access_token,
            "access_expires_in": access_expires_in,
            "refresh_token": refresh_token,
            "refresh_expires_in": int(self._refresh_ttl().total_seconds()),
        }

    async def refresh(self, refresh_token: str) -> dict[str, Any]:
        if not 32 <= len(refresh_token) <= 512:
            raise DesktopAuthError("desktop_refresh_invalid", status_code=401)
        token_hash = self._hash("refresh", refresh_token)
        from app.services.smart_reminder_lifecycle import SmartReminderLifecycleService
        lifecycle = SmartReminderLifecycleService(self.session)
        # Observe only the owner first, then user -> session -> device. This
        # matches preference/deletion writers before any revocation mutation.
        candidate_user_id = await self.session.scalar(select(DesktopDevice.user_id)
            .join(DesktopSession, DesktopSession.device_id == DesktopDevice.id)
            .where(or_(DesktopSession.refresh_token_hash == token_hash,
                       DesktopSession.previous_refresh_token_hash == token_hash)))
        if candidate_user_id is not None:
            await lifecycle.lock_user(candidate_user_id)
        result = await self.session.execute(
            select(DesktopSession)
            .where(
                or_(
                    DesktopSession.refresh_token_hash == token_hash,
                    DesktopSession.previous_refresh_token_hash == token_hash,
                )
            )
            .with_for_update().execution_options(populate_existing=True)
        )
        desktop_session = result.scalar_one_or_none()
        if not desktop_session:
            raise DesktopAuthError("desktop_refresh_invalid", status_code=401)
        device_result = await self.session.execute(
            select(DesktopDevice)
            .where(DesktopDevice.id == desktop_session.device_id)
            .with_for_update().execution_options(populate_existing=True)
        )
        device = device_result.scalar_one_or_none()
        if device is None or candidate_user_id is None or device.user_id != candidate_user_id:
            raise DesktopAuthError("desktop_session_revoked", status_code=401)
        if hmac.compare_digest(
            str(desktop_session.previous_refresh_token_hash or ""),
            token_hash,
        ):
            if desktop_session.revoked_at is None:
                await lifecycle.invalidate(candidate_user_id, reason="refresh_reuse", device_id=device.id)
            desktop_session.revoked_at = _utcnow()
            await self.session.commit()
            raise DesktopAuthError(
                "desktop_refresh_reuse_detected", status_code=401
            )

        now = _utcnow()
        if (
            not device
            or device.revoked_at is not None
            or desktop_session.revoked_at is not None
            or (_as_utc(desktop_session.expires_at) or now) <= now
        ):
            raise DesktopAuthError("desktop_session_revoked", status_code=401)

        user = await self.session.scalar(select(User).where(User.id == device.user_id)
            .execution_options(populate_existing=True))
        if not user or user.status == "blocked":
            raise DesktopAuthError("user_blocked", status_code=403)
        new_refresh = self._refresh_token()
        desktop_session.previous_refresh_token_hash = (
            desktop_session.refresh_token_hash
        )
        desktop_session.refresh_token_hash = self._hash("refresh", new_refresh)
        desktop_session.rotated_at = now
        desktop_session.last_seen_at = now
        device.last_seen_at = now
        access_token, access_expires_in = self._access_token(
            desktop_session=desktop_session,
            device=device,
        )
        await self.session.commit()
        return {
            "ok": True,
            "access_token": access_token,
            "access_expires_in": access_expires_in,
            "refresh_token": new_refresh,
            "refresh_expires_in": max(
                0,
                int(((_as_utc(desktop_session.expires_at) or now) - now).total_seconds()),
            ),
        }

    async def authenticate(self, access_token: str) -> DesktopAuthContext:
        claims = self._access_claims(access_token)
        session_result = await self.session.execute(
            select(DesktopSession).where(DesktopSession.id == claims["sid"])
        )
        desktop_session = session_result.scalar_one_or_none()
        if (
            not desktop_session
            or desktop_session.revoked_at is not None
            or (_as_utc(desktop_session.expires_at) or _utcnow()) <= _utcnow()
        ):
            raise DesktopAuthError("desktop_session_revoked", status_code=401)

        device_result = await self.session.execute(
            select(DesktopDevice).where(DesktopDevice.id == claims["did"])
        )
        device = device_result.scalar_one_or_none()
        if (
            not device
            or device.revoked_at is not None
            or device.id != desktop_session.device_id
            or int(device.user_id) != int(claims["uid"])
        ):
            raise DesktopAuthError("desktop_session_revoked", status_code=401)
        user_result = await self.session.execute(
            select(User).where(User.id == device.user_id)
        )
        user = user_result.scalar_one_or_none()
        if not user:
            raise DesktopAuthError("desktop_user_not_found", status_code=401)
        return DesktopAuthContext(
            session=desktop_session,
            device=device,
            user=user,
            claims=claims,
        )

    async def revoke(
        self,
        access_token: str,
        *,
        revoke_device: bool,
    ) -> dict[str, Any]:
        context = await self.authenticate(access_token)
        from app.services.smart_reminder_lifecycle import SmartReminderLifecycleService
        lifecycle = SmartReminderLifecycleService(self.session)
        await lifecycle.lock_user(context.user.id)
        # Re-read after the account lock; the earlier ORM context can be stale.
        login = await self.session.scalar(select(DesktopSession).where(DesktopSession.id == context.session.id)
            .with_for_update().execution_options(populate_existing=True))
        device = await self.session.scalar(select(DesktopDevice).where(DesktopDevice.id == context.device.id)
            .with_for_update().execution_options(populate_existing=True))
        if (login is None or device is None or device.user_id != context.user.id
                or login.device_id != device.id or login.revoked_at is not None
                or device.revoked_at is not None or (_as_utc(login.expires_at) or _utcnow()) <= _utcnow()):
            raise DesktopAuthError("desktop_session_revoked", status_code=401)
        await lifecycle.invalidate(context.user.id, reason="device_revoked" if revoke_device else "session_logout",
                                   device_id=device.id)
        now = _utcnow()
        context.session.revoked_at = now
        if context.device.platform == "android":
            # A normal logout keeps the reusable installation row, but its
            # old account must stop receiving payment push immediately.
            from sqlalchemy import delete
            from app.db.models.android_push import AndroidPushToken

            await self.session.execute(
                delete(AndroidPushToken).where(AndroidPushToken.device_id == context.device.id)
            )
        if revoke_device:
            context.device.revoked_at = now
            result = await self.session.execute(
                select(DesktopSession)
                .where(DesktopSession.device_id == context.device.id)
                .with_for_update()
            )
            for desktop_session in result.scalars().all():
                desktop_session.revoked_at = now
        await self.session.commit()
        return {"ok": True, "device_revoked": revoke_device}

    async def bootstrap(
        self,
        access_token: str,
        *,
        app_version: str | None = None,
    ) -> dict[str, Any]:
        context = await self.authenticate(access_token)
        now = _utcnow()
        prefix = analytics_prefix(context.device.platform)
        was_opened = context.device.first_open_at is not None
        previous_version = str(context.device.app_version or "").strip()
        reported_version = str(app_version or "").strip()
        version_upgraded = False
        if reported_version and reported_version != previous_version:
            try:
                previous_semver = parse_desktop_semver(previous_version)
                reported_semver = parse_desktop_semver(reported_version)
            except ValueError:
                reported_version = ""
            else:
                version_upgraded = (
                    was_opened and reported_semver > previous_semver
                )
                context.device.app_version = reported_version
                if version_upgraded:
                    await CourseMiniAppAnalyticsService(
                        self.session
                    ).record_server_event(
                        event_name=f"{prefix}_update_installed",
                        telegram_id=context.user.telegram_id,
                        user_id=context.user.id,
                        source=f"{prefix}_app",
                        session_id=context.session.id,
                        dedupe_key=(
                            f"{prefix}-update:{context.device.id}:"
                            f"{reported_version}"
                        ),
                        payload={
                            "platform": context.device.platform,
                            "app_version": reported_version,
                            "from_version": previous_version,
                            "to_version": reported_version,
                            "device_id": context.device.id,
                        },
                    )
        first_open = context.device.first_open_at is None
        if first_open:
            context.device.first_open_at = now
            await CourseMiniAppAnalyticsService(self.session).record_server_event(
                event_name=f"{prefix}_first_open",
                telegram_id=context.user.telegram_id,
                user_id=context.user.id,
                source=f"{prefix}_app",
                session_id=context.session.id,
                dedupe_key=f"{prefix}-first-open:{context.device.id}",
                payload={
                    "platform": context.device.platform,
                    "app_version": context.device.app_version,
                    "device_id": context.device.id,
                },
            )
        context.device.last_seen_at = now
        context.session.last_seen_at = now
        await CourseMiniAppAnalyticsService(self.session).record_server_event(
            event_name=f"{prefix}_app_opened",
            telegram_id=context.user.telegram_id,
            user_id=context.user.id,
            source=f"{prefix}_app",
            session_id=context.session.id,
            dedupe_key=(
                f"{prefix}-open:{context.device.id}:{now.date().isoformat()}"
            ),
            payload={
                "platform": context.device.platform,
                "app_version": context.device.app_version,
                "device_id": context.device.id,
            },
        )
        await self.session.commit()
        display_name = str(
            context.user.full_name or context.user.username or "HSK Student"
        ).strip()[:60]
        language = str(context.user.language or "ru").lower()
        if language not in {"uz", "ru", "tj"}:
            language = "ru"
        level = str(context.user.level or "hsk1").lower()
        if level == "beginner":
            level = "hsk1"
        if level not in {"hsk1", "hsk2", "hsk3", "hsk4"}:
            level = "hsk1"
        return {
            "ok": True,
            "authenticated": True,
            "first_open": first_open,
            "version_upgraded": version_upgraded,
            "device": {
                "id": context.device.id,
                "platform": context.device.platform,
                "app_version": context.device.app_version,
            },
            "user": {
                "name": display_name,
                "language": language,
                "level": level,
                "access_state": UserAccessStateService.classify(context.user),
                "is_paid": UserAccessStateService.is_paid(context.user),
            },
        }

    async def shop_telegram_challenge(self, *, attempt_id, telegram_id, chat_id, private, forwarded=False, approve=False):
        """Shop purpose only. Bot approval never creates learners or a session."""
        from app.db.models.shop_customer_auth import CustomerLoginAttempt
        from app.services.pwa_auth_service import ShopCustomerIssuer,PwaAuthError,_aware
        import json
        from urllib.parse import urlencode
        svc = ShopCustomerIssuer(self.session,self.settings)
        svc.require_enabled()
        if not private or forwarded or not telegram_id or telegram_id <= 0 or int(chat_id) != int(telegram_id):
            raise PwaAuthError("browser_binding_mismatch",status_code=403)
        row = await self.session.scalar(select(CustomerLoginAttempt).where(
            CustomerLoginAttempt.id == attempt_id).with_for_update().execution_options(populate_existing=True))
        if not row or row.provider != "telegram" or row.consumed_at or _aware(row.expires_at) <= _utcnow():
            raise PwaAuthError("state_expired",status_code=400)
        svc.validate_authorization(json.loads(row.authorization_json))
        if row.telegram_id and row.telegram_id != str(telegram_id):
            raise PwaAuthError("owner_mismatch",status_code=409)
        if row.return_hash:
            raise PwaAuthError("state_replayed",status_code=400)
        if not approve:
            return None
        proof = secrets.token_urlsafe(32)
        row.telegram_id = str(telegram_id)
        row.return_hash = svc.digest("telegram-return",proof)
        await self.session.flush()
        # Fragment avoids logs and Referer. Only original browser cookie + this
        # proof can redeem it. Polling and a bot Start alone grant nothing.
        return svc.issuer+"/oauth/telegram/return#"+urlencode({"attempt":attempt_id,"proof":proof})
