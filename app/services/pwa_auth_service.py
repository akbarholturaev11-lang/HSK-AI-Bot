"""Isolated browser-only PWA session using existing device/session tables.

No native access/refresh bearer is issued to a browser. Existing provider OAuth
verifies identities; a same-browser, state-bound proof is required before any
callback is permitted to approve a PWA sign-in. Feature is disabled by default.
"""

from __future__ import annotations

import base64
import hmac
import re
import secrets
from collections import Counter
from urllib.parse import parse_qsl, urlencode, urlsplit
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import func, select, text, update, or_

from app.db.models.desktop import DesktopDevice, DesktopLinkRequest, DesktopSession
from app.db.models.user import User
from app.db.models.user_identity import UserIdentity
from app.public_site.render import attribution, public_origin
from app.public_site.content import HOME_PATHS, PAGES, REFERENCE_PAGES
from app.services.desktop_app_promo_settings_service import get_desktop_app_promo_settings
from app.services.desktop_auth_service import (
    MINIAPP_HANDOFF_FLOW, ANDROID_WEBSITE_HANDOFF_FLOW, BROWSER_HANDOFF_FLOWS,
    DesktopAuthError, DesktopAuthService,
)
from app.services.native_oauth_service import NativeOAuthService, redirect_base_url
from app.services.user_access_state_service import UserAccessState, UserAccessStateService

PWA_PLATFORM = "pwa"
PWA_SESSION_COOKIE = "__Host-hskai-pwa"
PWA_OAUTH_COOKIE = "__Host-hskai-pwa-oauth"
PWA_TELEGRAM_COOKIE = "__Host-hskai-pwa-telegram"
PWA_SESSION_AGE_SECONDS = 7 * 24 * 3600
PWA_OAUTH_AGE_SECONDS = 600
# Telegram Mini App -> external browser. The secret is a bearer credential in
# a URL fragment, so it lives just long enough for the browser to open.
PWA_HANDOFF_TTL_SECONDS = 120
PWA_HANDOFF_INIT_DATA_MAX_AGE_SECONDS = 3600
PWA_HANDOFF_RATE_LIMIT_COUNT = 5
PWA_HANDOFF_RATE_LIMIT_WINDOW_SECONDS = 600
_PWA_HANDOFF_ISSUE_LOCK_NAMESPACE = 1_215_521_090


class PwaAuthError(RuntimeError):
    def __init__(self, code: str, *, status_code: int = 401):
        super().__init__(code)
        self.code = code
        self.status_code = status_code


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def pwa_origin(settings_obj) -> str:
    # The page's same-origin/CSRF boundary is the canonical public website.
    # OAuth providers may use a different registered callback host; keep that
    # redirect configuration isolated in NativeOAuthService.
    public_site_url = str(getattr(settings_obj, "PUBLIC_SITE_URL", "") or "").strip()
    if public_site_url:
        try:
            return public_origin(settings_obj)
        except ValueError:
            return ""
    return redirect_base_url(settings_obj)


def pwa_enabled(settings_obj) -> bool:
    return bool(getattr(settings_obj, "PWA_AUTH_ENABLED", False)) and bool(pwa_origin(settings_obj))


def require_pwa_enabled(settings_obj) -> None:
    if not pwa_enabled(settings_obj):
        raise PwaAuthError("pwa_auth_unavailable", status_code=503)


def pwa_allowed_origins(settings_obj) -> frozenset[str]:
    """Origins a learner PWA page may run on (public site and OAuth base)."""
    return frozenset(origin for origin in (
        pwa_origin(settings_obj),
        redirect_base_url(settings_obj),
    ) if origin)


def require_same_origin(request, settings_obj) -> None:
    allowed = pwa_allowed_origins(settings_obj)
    if not allowed or request.headers.get("Origin") not in allowed:
        raise PwaAuthError("pwa_origin_invalid", status_code=403)


class PwaAuthService:
    def __init__(self, session, settings_obj):
        self.session = session
        self.settings = settings_obj
        self.native = NativeOAuthService(session, settings_obj)
        self.desktop = DesktopAuthService(session, settings_obj)

    async def start(
        self, *, provider: str, language: str | None = None,
        replace_cookie: str | None = None,
    ) -> tuple[str, str]:
        require_pwa_enabled(self.settings)
        if provider not in {"google", "apple"}:
            raise PwaAuthError("pwa_provider_invalid", status_code=422)
        # Apple returns via a cross-site POST. Safari omits SameSite=Lax
        # session cookies there, so record the already-verified prior session
        # server-side at OAuth *start*. The ID alone grants no authority: the
        # callback still needs the one-use state and same-browser OAuth proof.
        previous_session_id = None
        if replace_cookie:
            try:
                _, previous = await self.actor(replace_cookie)
                previous_session_id = previous.id
            except PwaAuthError:
                pass  # Stale/invalid session cannot bind a prior owner.
        proof = secrets.token_urlsafe(32)
        started = await self.native.start(
            provider=provider, mode="browser_redirect", platform=PWA_PLATFORM,
            app_version="1.0.0", installation_key=proof,
            language=language if language in {"uz", "ru", "tj"} else None,
            bind_session_id=previous_session_id,
        )
        if not started.authorize_url:
            raise PwaAuthError("pwa_auth_unavailable", status_code=503)
        # The native polling secret never leaves the server in the PWA flow.
        return started.authorize_url, proof

    async def start_telegram(self, *, language: str | None = None) -> tuple[str, str, str]:
        """Browser proof is HttpOnly; bot sees only a one-use UUID deep link."""
        require_pwa_enabled(self.settings)
        proof = secrets.token_urlsafe(32)
        started = await self.desktop.start_link(
            platform=PWA_PLATFORM, app_version="1.0.0",
            installation_key=proof, flow="telegram", intent="signin",
            language=language if language in {"uz", "ru", "tj"} else None,
        )
        url = str(started.get("bot_deep_link") or "")
        if not url.startswith("https://t.me/"):
            raise PwaAuthError("pwa_telegram_unavailable", status_code=503)
        return str(started["link_request_id"]), url, proof

    async def claim_telegram(
        self, *, request_id: str, proof: str | None,
        replace_cookie: str | None = None,
    ) -> tuple[str, str | None]:
        """Status polling never issues native tokens and accepts no URL-only proof.

        A DB row lock, browser-only cookie and confirmed Telegram owner are all
        required before a one-time PWA cookie is created.
        """
        require_pwa_enabled(self.settings)
        from uuid import UUID
        try:
            request_id = str(UUID(request_id))
        except (ValueError, TypeError, AttributeError):
            raise PwaAuthError("pwa_telegram_invalid", status_code=422)
        if not isinstance(proof, str) or not 32 <= len(proof) <= 200:
            raise PwaAuthError("pwa_telegram_proof_invalid")
        row = (await self.session.execute(
            select(DesktopLinkRequest).where(
                DesktopLinkRequest.id == request_id
            ).with_for_update().execution_options(populate_existing=True)
        )).scalar_one_or_none()
        if (
            row is None or row.platform != PWA_PLATFORM
            or row.intent != "signin" or row.flow != "telegram"
            or not hmac.compare_digest(
                str(row.installation_key_hash or ""),
                self.desktop._hash("installation", proof),
            )
        ):
            raise PwaAuthError("pwa_telegram_proof_invalid")
        if (_aware(row.expires_at) or _now()) <= _now():
            raise PwaAuthError("pwa_telegram_expired", status_code=410)
        if row.status == "pending" and row.consumed_at is None:
            return "pending", None
        if (
            row.status != "approved" or row.consumed_at is not None
            or not row.approved_user_id or not row.approved_telegram_id
        ):
            raise PwaAuthError("pwa_telegram_not_approved")
        user = (await self.session.execute(
            select(User).where(User.id == row.approved_user_id).with_for_update()
        )).scalar_one_or_none()
        if (
            user is None or UserAccessStateService.classify(user) == UserAccessState.BLOCKED
            or int(user.telegram_id or 0) != int(row.approved_telegram_id)
        ):
            raise PwaAuthError("pwa_telegram_owner_invalid", status_code=403)
        return "complete", await self._mint_session(user, row, replace_cookie=replace_cookie)

    def _handoff_hash(self, secret: str) -> str:
        # Own HMAC purpose: the native "polling" namespace can never match it.
        return self.desktop._hash("pwa-handoff", secret)

    async def _require_handoff_routing(self) -> None:
        """Admin iPhone switch. OFF stops new handoffs, never existing sessions."""
        promo = await get_desktop_app_promo_settings(self.session)
        if not promo.platforms.get("ios"):
            raise PwaAuthError("pwa_handoff_unavailable", status_code=403)

    async def issue_handoff(
        self, *, telegram_id: int, language: str | None = None, intent: str | None = None,
    ) -> tuple[str, str, User]:
        """Create a single-use transfer for an already verified Telegram learner.

        The caller must have verified fresh signed Mini App data; ``telegram_id``
        is never client-chosen. The row is born approved for exactly this
        canonical user, so no other approval path can attach an owner to it.
        Returns ``(link_request_id, secret, user)``; only a keyed hash of the
        secret is stored.
        """
        require_pwa_enabled(self.settings)
        try:
            self.desktop._signing_secret()
        except DesktopAuthError:
            raise PwaAuthError("pwa_auth_unavailable", status_code=503) from None
        await self._require_handoff_routing()
        from app.repositories.user_repo import UserRepository
        user = await UserRepository(self.session).get_by_telegram_id(int(telegram_id))
        if user is None or UserAccessStateService.classify(user) == UserAccessState.BLOCKED:
            raise PwaAuthError("pwa_handoff_user_unavailable", status_code=403)
        return await self._issue_browser_handoff(user, language=language, intent=intent)

    @staticmethod
    def website_destination(secret: str) -> str | None:
        if not secret.startswith("web."):
            return None
        match = re.fullmatch(r"web\.([A-Za-z0-9_-]+)\.[A-Za-z0-9_-]{43}", secret)
        try:
            path = base64.b64decode(match[1] + "=" * (-len(match[1]) % 4),
                                   altchars=b"-_", validate=True).decode("ascii") if match else ""
        except (ValueError, UnicodeError):
            path = ""
        if path not in PAGES and path not in REFERENCE_PAGES:
            raise PwaAuthError("pwa_handoff_invalid")
        return path

    async def issue_android_website_handoff(self, *, access_token: str, destination: str) -> str:
        """Native bearer authority, with a source-session proof rechecked at redemption."""
        require_pwa_enabled(self.settings)
        context = await self.desktop.authenticate(access_token)
        user = context.user
        if (context.device.platform != "android"
                or UserAccessStateService.classify(user) == UserAccessState.BLOCKED):
            raise PwaAuthError("pwa_handoff_user_unavailable", status_code=403)
        try:
            parsed = urlsplit(destination)
        except ValueError:
            raise PwaAuthError("pwa_handoff_destination_invalid", status_code=422) from None
        if any(ord(char) < 32 or ord(char) == 127 for char in destination):
            raise PwaAuthError("pwa_handoff_destination_invalid", status_code=422)
        if (parsed.scheme or parsed.netloc or parsed.fragment
                or (parsed.path not in PAGES and parsed.path not in REFERENCE_PAGES)):
            raise PwaAuthError("pwa_handoff_destination_invalid", status_code=422)
        language = user.language if user.language in {"uz", "ru", "tj"} else "ru"
        path = (HOME_PATHS["tg" if language == "tj" else language]
                if parsed.path == "/" else parsed.path)
        pairs = parse_qsl(parsed.query, keep_blank_values=True)
        counts = Counter(key for key, _ in pairs)
        tags = attribution({key: value for key, value in pairs
                            if counts[key] == 1})
        _, secret, _ = await self._issue_browser_handoff(
            user, language=language, source_session_id=context.session.id, destination=path,
        )
        return (f"{pwa_origin(self.settings)}/iphone-pwa/handoff"
                f"#t={secret}&lang={language}" + ("&" + urlencode(tags) if tags else ""))

    async def _issue_browser_handoff(self, user, *, language=None, intent=None,
                                     source_session_id=None, destination=None):
        # Serialize one learner's issuance without holding their user row:
        # redemption locks request -> user, so a user lock here could deadlock.
        if self.session.get_bind().dialect.name == "postgresql":
            await self.session.execute(
                text("SELECT pg_advisory_xact_lock(:namespace, :user_id)"),
                {"namespace": _PWA_HANDOFF_ISSUE_LOCK_NAMESPACE,
                 "user_id": int(user.id) % 2**31},
            )
        now = _now()
        own = (
            DesktopLinkRequest.platform == PWA_PLATFORM,
            DesktopLinkRequest.flow.in_(BROWSER_HANDOFF_FLOWS),
            DesktopLinkRequest.approved_user_id == user.id,
        )
        recent = await self.session.scalar(
            select(func.count()).select_from(DesktopLinkRequest).where(
                *own,
                DesktopLinkRequest.created_at >= now - timedelta(
                    seconds=PWA_HANDOFF_RATE_LIMIT_WINDOW_SECONDS),
            )
        )
        if int(recent or 0) >= PWA_HANDOFF_RATE_LIMIT_COUNT:
            raise PwaAuthError("pwa_handoff_rate_limited", status_code=429)
        # Newest wins: at most one live bearer link per learner.
        await self.session.execute(
            update(DesktopLinkRequest).where(
                *own,
                DesktopLinkRequest.status == "approved",
                DesktopLinkRequest.consumed_at.is_(None),
            ).values(status="cancelled")
        )
        secret = secrets.token_urlsafe(32)
        # Bind the optional navigation purpose inside the existing one-time
        # HMAC. Editing it invalidates redemption, including account switches.
        if destination is not None:
            encoded = base64.urlsafe_b64encode(destination.encode("ascii")).decode().rstrip("=")
            secret = f"web.{encoded}.{secret}"
            if len(secret) > 200:
                raise PwaAuthError("pwa_handoff_destination_invalid", status_code=422)
        elif intent in {"trial", "pro"}:
            secret = intent + "_" + secret
        row = DesktopLinkRequest(
            id=str(uuid4()),
            # Server-only random values: no display code or installation key
            # for this row ever exists outside this function.
            display_code_hash=self.desktop._hash("pwa-handoff-code", secrets.token_urlsafe(32)),
            polling_secret_hash=self._handoff_hash(secret),
            installation_key_hash=self.desktop._hash("installation", secrets.token_urlsafe(32)),
            platform=PWA_PLATFORM, app_version="1.0.0",
            language=language if language in {"uz", "ru", "tj"} else None,
            flow=ANDROID_WEBSITE_HANDOFF_FLOW if source_session_id else MINIAPP_HANDOFF_FLOW,
            bind_session_id=source_session_id, intent="signin", status="approved",
            approved_user_id=user.id, approved_telegram_id=user.telegram_id,
            approved_at=now,
            expires_at=now + timedelta(seconds=PWA_HANDOFF_TTL_SECONDS),
        )
        self.session.add(row)
        await self.session.commit()
        return row.id, secret, user

    async def redeem_handoff(
        self, *, secret: str | None, current_cookie: str | None = None,
        switch: bool = False,
    ) -> tuple[str | None, str, User]:
        """Exchange a handoff once. Returns ``(new_cookie, link_request_id, user)``.

        ``new_cookie`` is None when this browser already holds a valid session
        of the same learner (the handoff is still used up). A valid session of
        a DIFFERENT learner is never replaced unless ``switch`` is explicit;
        in that case the handoff stays unused so the person can decide.
        """
        require_pwa_enabled(self.settings)
        if (not isinstance(secret, str) or not secret.isascii()
                or not 32 <= len(secret) <= 200):
            raise PwaAuthError("pwa_handoff_invalid")
        row = (await self.session.execute(
            select(DesktopLinkRequest).where(
                DesktopLinkRequest.polling_secret_hash == self._handoff_hash(secret)
            ).with_for_update().execution_options(populate_existing=True)
        )).scalar_one_or_none()
        if (
            row is None or row.platform != PWA_PLATFORM
            or row.flow not in BROWSER_HANDOFF_FLOWS or row.intent != "signin"
            or row.status != "approved" or row.consumed_at is not None
            or not row.approved_user_id
            or (row.flow == MINIAPP_HANDOFF_FLOW and not row.approved_telegram_id)
        ):
            # Unknown, already used and superseded links are indistinguishable.
            raise PwaAuthError("pwa_handoff_invalid")
        if (_aware(row.expires_at) or _now()) <= _now():
            raise PwaAuthError("pwa_handoff_expired", status_code=410)
        native_destination = self.website_destination(secret)
        if (row.flow == ANDROID_WEBSITE_HANDOFF_FLOW) != (native_destination is not None):
            raise PwaAuthError("pwa_handoff_invalid")
        if row.flow == MINIAPP_HANDOFF_FLOW:
            await self._require_handoff_routing()
        user = (await self.session.execute(
            select(User).where(User.id == row.approved_user_id)
            .with_for_update().execution_options(populate_existing=True)
        )).scalar_one_or_none()
        if (
            user is None or UserAccessStateService.classify(user) == UserAccessState.BLOCKED
            or (row.flow == MINIAPP_HANDOFF_FLOW
                and int(user.telegram_id or 0) != int(row.approved_telegram_id))
        ):
            raise PwaAuthError("pwa_handoff_owner_invalid", status_code=403)
        if row.flow == ANDROID_WEBSITE_HANDOFF_FLOW:
            source = (await self.session.execute(
                select(DesktopSession, DesktopDevice)
                .join(DesktopDevice, DesktopDevice.id == DesktopSession.device_id)
                .where(DesktopSession.id == row.bind_session_id,
                       DesktopDevice.user_id == user.id, DesktopDevice.platform == "android")
                .with_for_update().execution_options(populate_existing=True)
            )).one_or_none()
            if (source is None or source[0].revoked_at is not None
                    or source[1].revoked_at is not None
                    or (_aware(source[0].expires_at) or _now()) <= _now()):
                raise PwaAuthError("pwa_handoff_source_unavailable", status_code=403)
        current_user = None
        if current_cookie:
            try:
                current_user, _ = await self.actor(current_cookie)
            except PwaAuthError:
                current_user = None  # Stale cookie: nobody is signed in here.
        if current_user is not None and current_user.id == user.id:
            row.status = "consumed"
            row.consumed_at = _now()
            await self.session.commit()
            return None, row.id, user
        if current_user is not None and not switch:
            raise PwaAuthError("pwa_handoff_account_mismatch", status_code=409)
        link_request_id = row.id
        cookie = await self._mint_session(user, row, replace_cookie=current_cookie)
        return cookie, link_request_id, user

    async def _mint_session(
        self, user: User, row: DesktopLinkRequest, *, replace_cookie: str | None = None,
    ) -> str:
        device = DesktopDevice(
            id=str(uuid4()), user_id=user.id,
            telegram_id=user.telegram_id,
            installation_key_hash=row.installation_key_hash,
            platform=PWA_PLATFORM, app_version="1.0.0",
        )
        self.session.add(device)
        await self.session.flush()
        session_cookie = secrets.token_urlsafe(32)
        self.session.add(DesktopSession(
            id=str(uuid4()), device_id=device.id,
            refresh_token_hash=self.desktop._hash("pwa-cookie", session_cookie),
            expires_at=_now() + timedelta(seconds=PWA_SESSION_AGE_SECONDS),
            last_seen_at=_now(),
        ))
        # Replace only this browser's previous PWA session. Never revoke other
        # installed/browser sessions, Telegram, Android, or Desktop sessions.
        # Do it in the same transaction as the newly minted session.
        previous_sessions = []
        if row.bind_session_id and row.flow != ANDROID_WEBSITE_HANDOFF_FLOW:
            previous_sessions.append(DesktopSession.id == row.bind_session_id)
        if isinstance(replace_cookie, str) and 32 <= len(replace_cookie) <= 200:
            previous_sessions.append(
                DesktopSession.refresh_token_hash
                == self.desktop._hash("pwa-cookie", replace_cookie)
            )
        if previous_sessions:
            previous_device_ids = (await self.session.scalars(
                select(DesktopSession.device_id)
                .join(DesktopDevice, DesktopSession.device_id == DesktopDevice.id)
                .where(or_(*previous_sessions), DesktopDevice.platform == PWA_PLATFORM)
                .distinct()
            )).all()
            if previous_device_ids:
                from app.services.learner_pwa_push import revoke_device_subscriptions
                for previous_device_id in previous_device_ids:
                    await revoke_device_subscriptions(self.session, previous_device_id)
            await self.session.execute(
                update(DesktopSession)
                .where(
                    or_(*previous_sessions),
                    DesktopSession.device_id.in_(
                        select(DesktopDevice.id).where(
                            DesktopDevice.platform == PWA_PLATFORM
                        )
                    ),
                    DesktopSession.revoked_at.is_(None),
                )
                .values(revoked_at=_now())
            )
        row.status = "consumed"
        row.consumed_at = _now()
        await self.session.commit()
        return session_cookie

    async def _verified_row(self, *, provider: str, state: str, proof: str, lock: bool = False):
        if not isinstance(proof, str) or not 32 <= len(proof) <= 200:
            raise PwaAuthError("pwa_oauth_proof_invalid")
        request_id = self.native.link_request_id_from_state(state)
        stmt = select(DesktopLinkRequest).where(DesktopLinkRequest.id == request_id)
        if lock:
            stmt = stmt.with_for_update().execution_options(populate_existing=True)
        row = (await self.session.execute(stmt)).scalar_one_or_none()
        if (
            row is None or row.platform != PWA_PLATFORM
            or row.flow != provider or row.intent != "signin"
            or not hmac.compare_digest(
                str(row.installation_key_hash or ""),
                self.desktop._hash("installation", proof),
            )
            or (_aware(row.expires_at) or _now()) <= _now()
        ):
            raise PwaAuthError("pwa_oauth_proof_invalid")
        return row

    async def before_callback(self, *, provider: str, state: str, proof: str | None) -> bool:
        """Reject a PWA callback before provider exchange if the browser proof is absent.

        A native callback has no PWA row and remains unchanged.
        """
        request_id = self.native.link_request_id_from_state(state)
        row = (await self.session.execute(
            select(DesktopLinkRequest).where(DesktopLinkRequest.id == request_id)
        )).scalar_one_or_none()
        if row is None:
            return False  # Native flow retains its existing rejection.
        if row.platform != PWA_PLATFORM:
            return False
        require_pwa_enabled(self.settings)
        checked = await self._verified_row(provider=provider, state=state, proof=proof or "")
        if checked.status != "pending" or checked.consumed_at is not None:
            raise PwaAuthError("pwa_oauth_proof_invalid")
        return True

    async def consume_callback(
        self, *, provider: str, state: str, proof: str | None,
        replace_cookie: str | None = None,
    ) -> str:
        require_pwa_enabled(self.settings)
        row = await self._verified_row(provider=provider, state=state, proof=proof or "", lock=True)
        if row.status != "approved" or row.consumed_at is not None or not row.approved_user_id:
            raise PwaAuthError("pwa_oauth_proof_invalid")
        user = (await self.session.execute(
            select(User).where(User.id == row.approved_user_id).with_for_update()
        )).scalar_one_or_none()
        if user is None or UserAccessStateService.classify(user) == UserAccessState.BLOCKED:
            raise PwaAuthError("pwa_user_unavailable", status_code=403)
        owner_identity = (await self.session.execute(
            select(UserIdentity.id).where(
                UserIdentity.id == row.approved_identity_id,
                UserIdentity.user_id == user.id,
                UserIdentity.provider == provider,
            )
        )).scalar_one_or_none()
        if owner_identity is None:
            raise PwaAuthError("pwa_identity_unavailable")

        return await self._mint_session(user, row, replace_cookie=replace_cookie)

    async def actor(self, cookie: str | None):
        require_pwa_enabled(self.settings)
        if not cookie or not isinstance(cookie, str) or not 32 <= len(cookie) <= 200:
            raise PwaAuthError("pwa_session_required")
        hashed = self.desktop._hash("pwa-cookie", cookie)
        result = await self.session.execute(
            select(DesktopSession, DesktopDevice, User)
            .join(DesktopDevice, DesktopSession.device_id == DesktopDevice.id)
            .join(User, DesktopDevice.user_id == User.id)
            .where(DesktopSession.refresh_token_hash == hashed, DesktopDevice.platform == PWA_PLATFORM)
        )
        row = result.one_or_none()
        if row is None:
            raise PwaAuthError("pwa_session_required")
        session, device, user = row
        if (
            session.revoked_at is not None or device.revoked_at is not None
            or (_aware(session.expires_at) or _now()) <= _now()
            or UserAccessStateService.classify(user) == UserAccessState.BLOCKED
        ):
            raise PwaAuthError("pwa_session_required")
        return user, session

    def csrf(self, cookie: str) -> str:
        return self.desktop._hash("pwa-csrf", cookie)

    async def mutation_actor(self, cookie: str | None, csrf: str | None):
        """Validate browser authority before any state-changing PWA route.

        Callers must additionally enforce the configured same-origin check.
        Telegram-signed and native bearer transports do not use this method.
        """
        user, session = await self.actor(cookie)
        if not isinstance(csrf, str) or not csrf.isascii() or not hmac.compare_digest(
            self.csrf(cookie), csrf
        ):
            raise PwaAuthError("pwa_csrf_invalid", status_code=403)
        return user, session

    async def logout(self, cookie: str, csrf: str):
        _, session = await self.mutation_actor(cookie, csrf)
        from app.services.learner_pwa_push import revoke_device_subscriptions
        await revoke_device_subscriptions(self.session, session.device_id)
        session.revoked_at = _now()
        await self.session.commit()

# P3 Shop customer issuer. Its cookies, codes, client credentials and database
# rows are deliberately disjoint from learner PWA, desktop, admin and P7.
SHOP_ACCOUNT_COOKIE = "__Host-hskai-shop-account"
SHOP_LOGIN_COOKIE = "__Host-hskai-shop-login"
SHOP_ACCOUNT_TTL = 7 * 24 * 3600


class ShopCustomerIssuer:
    def __init__(self, session, settings_obj):
        from app.services.shared_principal_service import SharedPrincipalService
        self.session, self.settings = session, settings_obj
        self.desktop = DesktopAuthService(session, settings_obj)
        self.principals = SharedPrincipalService(session, settings_obj)

    def require_enabled(self):
        if not (getattr(self.settings, "SHOP_CUSTOMER_AUTH_ENABLED", False)
                or getattr(self.settings, "SHOP_CUSTOMER_AUTH_LOCAL_DEV", False)):
            raise PwaAuthError("shop_auth_unavailable", status_code=503)
        if not self.issuer or not self.client_id or not self.audience:
            raise PwaAuthError("shop_auth_unavailable", status_code=503)

    @property
    def issuer(self):
        return str(getattr(self.settings, "SHOP_CUSTOMER_ISSUER", "")).rstrip("/")

    @property
    def client_id(self):
        return str(getattr(self.settings, "SHOP_CUSTOMER_CLIENT_ID", ""))

    @property
    def audience(self):
        return str(getattr(self.settings, "SHOP_CUSTOMER_AUDIENCE", ""))

    def valid_url(self, value):
        try:
            url = urlsplit(value)
            if not url.netloc or url.username or url.password or url.fragment:
                return False
            if url.scheme == "https":
                return True
            return bool(getattr(self.settings, "SHOP_CUSTOMER_AUTH_LOCAL_DEV", False)
                and url.scheme == "http" and url.hostname in {"localhost", "127.0.0.1"}
                and value in getattr(self.settings, "SHOP_CUSTOMER_LOCAL_URLS", ()))
        except ValueError:
            return False

    def validate_authorization(self, values):
        self.require_enabled()
        if not self.valid_url(self.issuer):
            raise PwaAuthError("unsupported_issuer", status_code=503)
        if values.get("client_id") != self.client_id:
            raise PwaAuthError("invalid_audience", status_code=400)
        callback = values.get("redirect_uri", "")
        if callback not in getattr(self.settings, "SHOP_CUSTOMER_REDIRECTS", ()) or not self.valid_url(callback):
            raise PwaAuthError("invalid_callback", status_code=400)
        if values.get("purpose") != "shop_customer_signin":
            raise PwaAuthError("invalid_purpose", status_code=400)
        if values.get("scope") != "openid" or values.get("response_type") != "code":
            raise PwaAuthError("invalid_scope", status_code=400)
        if values.get("code_challenge_method") != "S256" or not re.fullmatch(r"[A-Za-z0-9_-]{43}", values.get("code_challenge", "")):
            raise PwaAuthError("pkce_mismatch", status_code=400)
        for key in ("nonce", "state"):
            if not re.fullmatch(r"[A-Za-z0-9_.~-]{16,256}", values.get(key, "")):
                raise PwaAuthError("nonce_mismatch" if key == "nonce" else "state_expired", status_code=400)
        if values.get("method_hint") not in (None, "google", "telegram") or values.get("prompt") not in (None, "none"):
            raise PwaAuthError("invalid_purpose", status_code=400)
        return {k: v for k, v in values.items() if k in {
            "client_id", "redirect_uri", "purpose", "scope", "response_type", "code_challenge",
            "code_challenge_method", "nonce", "state", "method_hint", "prompt"}}

    def digest(self, namespace, token):
        return self.desktop._hash("shop-customer-" + namespace, token)

    async def mint_account_session(self, principal_id, *, method):
        from app.db.models.shop_customer_auth import CustomerAccountSession
        principal = await self.principals.require_active(principal_id)
        if method not in {"google", "telegram", "existing_session"}:
            raise PwaAuthError("invalid_purpose", status_code=403)
        token = secrets.token_urlsafe(32)
        self.session.add(CustomerAccountSession(token_hash=self.digest("session", token),
            principal_id=principal.id, epoch=principal.revocation_epoch, method=method,
            auth_time=int(_now().timestamp()), expires_at=_now() + timedelta(seconds=SHOP_ACCOUNT_TTL)))
        await self.session.flush()
        return token

    async def account_actor(self, cookie):
        from app.db.models.shop_customer_auth import CustomerAccountSession
        if not isinstance(cookie, str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}", cookie):
            raise PwaAuthError("login_required")
        row = await self.session.get(CustomerAccountSession, self.digest("session", cookie))
        if row is None or row.revoked_at or _aware(row.expires_at) <= _now():
            raise PwaAuthError("login_required")
        principal = await self.principals.require_active(row.principal_id)
        if row.epoch != principal.revocation_epoch:
            raise PwaAuthError("revoked_epoch")
        return principal, row

    async def authorize(self, values, account_cookie):
        from app.db.models.shop_customer_auth import CustomerAuthorizationCode
        values = self.validate_authorization(values)
        principal, session = await self.account_actor(account_cookie)
        code = secrets.token_urlsafe(32)
        self.session.add(CustomerAuthorizationCode(code_hash=self.digest("code", code),
            principal_id=principal.id, session_hash=session.token_hash, client_id=self.client_id,
            redirect_uri=values["redirect_uri"], challenge=values["code_challenge"], state=values["state"],
            nonce=values["nonce"], epoch=principal.revocation_epoch, expires_at=_now() + timedelta(seconds=300)))
        await self.session.flush()
        separator = "&" if "?" in values["redirect_uri"] else "?"
        return values["redirect_uri"] + separator + urlencode({"code": code, "state": values["state"], "iss": self.issuer})

    def _signing_key(self):
        from cryptography.hazmat.primitives.serialization import load_pem_private_key
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        try:
            key = load_pem_private_key(str(getattr(self.settings, "SHOP_CUSTOMER_SIGNING_KEY", "")).encode(), password=None)
        except (ValueError, TypeError):
            raise PwaAuthError("unknown_signing_key", status_code=503) from None
        if not isinstance(key, Ed25519PrivateKey):
            raise PwaAuthError("unsupported_algorithm", status_code=503)
        return key

    def jwks(self):
        import json
        import jwt
        self.require_enabled()
        jwk = json.loads(jwt.algorithms.OKPAlgorithm.to_jwk(self._signing_key().public_key()))
        return {"keys": [{**jwk, "kid": getattr(self.settings, "SHOP_CUSTOMER_SIGNING_KID", ""),
                          "alg": "EdDSA", "use": "sig"}]}

    async def exchange(self, values, credential):
        import jwt
        from app.db.models.shop_customer_auth import CustomerAuthorizationCode, CustomerAccountSession
        self.require_enabled()
        expected = str(getattr(self.settings, "SHOP_CUSTOMER_CLIENT_CREDENTIAL", ""))
        if len(expected) < 32 or not isinstance(credential, str) or not hmac.compare_digest(expected, credential):
            raise PwaAuthError("invalid_client", status_code=401)
        if values.get("grant_type") != "authorization_code" or values.get("client_id") != self.client_id:
            raise PwaAuthError("invalid_audience", status_code=400)
        if values.get("audience") not in (None, self.audience):
            raise PwaAuthError("invalid_audience", status_code=400)
        if values.get("purpose") not in (None, "shop_customer_signin"):
            raise PwaAuthError("invalid_purpose", status_code=400)
        code = values.get("code", "")
        if not re.fullmatch(r"[A-Za-z0-9_-]{43}", code):
            raise PwaAuthError("invalid_grant", status_code=400)
        row = await self.session.scalar(select(CustomerAuthorizationCode).where(
            CustomerAuthorizationCode.code_hash == self.digest("code", code)).with_for_update()
            .execution_options(populate_existing=True))
        if row is None or row.consumed_at is not None or _aware(row.expires_at) <= _now():
            raise PwaAuthError("state_replayed" if row and row.consumed_at else "state_expired", status_code=400)
        verifier = values.get("code_verifier", "")
        if not re.fullmatch(r"[A-Za-z0-9._~-]{43,128}", verifier) or not hmac.compare_digest(
            row.challenge, NativeOAuthService.code_challenge(verifier)):
            raise PwaAuthError("pkce_mismatch", status_code=400)
        if values.get("redirect_uri") != row.redirect_uri or not self.valid_url(row.redirect_uri) or row.redirect_uri not in getattr(self.settings, "SHOP_CUSTOMER_REDIRECTS", ()):
            raise PwaAuthError("invalid_callback", status_code=400)
        if values.get("state") != row.state:
            raise PwaAuthError("state_expired", status_code=400)
        principal = await self.principals.require_active(row.principal_id, lock=True)
        account = await self.session.get(CustomerAccountSession, row.session_hash)
        if account is None or account.revoked_at or _aware(account.expires_at) <= _now() or row.epoch != principal.revocation_epoch or account.epoch != principal.revocation_epoch:
            raise PwaAuthError("revoked_epoch", status_code=400)
        now = int(_now().timestamp())
        # Subject is client-scoped; raw principal/users/provider IDs never leave.
        subject = self.digest("sub:" + self.client_id, principal.id)
        from app.db.models.shared_principal import PrincipalProvider
        telegram = await self.session.scalar(select(PrincipalProvider).where(
            PrincipalProvider.principal_id == principal.id, PrincipalProvider.provider == "telegram",
            PrincipalProvider.status == "active"))
        claims = {"iss": self.issuer, "sub": subject, "aud": self.audience, "azp": self.client_id,
            "purpose": "shop_customer_signin", "scope": "openid", "nonce": row.nonce,
            "iat": now, "exp": now+300, "authTime": account.auth_time,
            "revocationEpoch": principal.revocation_epoch, "accountStatus": "active",
            "hasLearnerProfile": principal.learner_user_id is not None,
            "verifiedMethod": account.method, "verifiedTelegramSub": telegram.subject_hash if telegram else None}
        token = jwt.encode(claims, self._signing_key(), algorithm="EdDSA", headers={
            "kid": getattr(self.settings, "SHOP_CUSTOMER_SIGNING_KID", ""), "typ": "JWT"})
        # CAS complements row locks (and enforces one use in SQLite too).
        changed = await self.session.execute(update(CustomerAuthorizationCode).where(
            CustomerAuthorizationCode.code_hash == row.code_hash,
            CustomerAuthorizationCode.consumed_at.is_(None)).values(consumed_at=_now()))
        if changed.rowcount != 1:
            raise PwaAuthError("state_replayed", status_code=400)
        return {"id_token": token, "token_type": "Bearer", "expires_in": 300}

    async def start_google(self, values, *, expected_principal_id=None):
        import json
        from app.db.models.shop_customer_auth import CustomerLoginAttempt
        from app.services import google_auth
        values = self.validate_authorization(values)
        if not google_auth.is_configured(self.settings, platform="macos"):
            raise PwaAuthError("shop_google_unavailable", status_code=503)
        attempt_id, browser = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        self.session.add(CustomerLoginAttempt(id=attempt_id, browser_hash=self.digest("browser", browser),
            provider="google", authorization_json=json.dumps(values), expected_principal_id=expected_principal_id,
            expires_at=_now()+timedelta(seconds=300)))
        url = google_auth.authorize_url(settings_obj=self.settings, redirect_uri=self.issuer+"/oauth/google/callback",
            state=attempt_id, nonce=self.digest("google-nonce", attempt_id),
            code_challenge=NativeOAuthService.code_challenge(self.digest("google-pkce", attempt_id)))
        return url, browser

    async def login_attempt(self, attempt_id, browser, provider):
        from app.db.models.shop_customer_auth import CustomerLoginAttempt
        row = await self.session.scalar(select(CustomerLoginAttempt).where(
            CustomerLoginAttempt.id == attempt_id).with_for_update().execution_options(populate_existing=True))
        if not row or row.provider != provider or row.consumed_at or _aware(row.expires_at) <= _now():
            raise PwaAuthError("state_replayed", status_code=400)
        if not isinstance(browser,str) or not hmac.compare_digest(row.browser_hash, self.digest("browser",browser)):
            raise PwaAuthError("browser_binding_mismatch", status_code=400)
        return row

    async def finish_google(self, state, code, browser):
        import json
        from app.services import google_auth
        self.require_enabled()
        row = await self.login_attempt(state, browser, "google")
        token = await google_auth.exchange_code(code, settings_obj=self.settings,
            redirect_uri=self.issuer+"/oauth/google/callback", code_verifier=self.digest("google-pkce", state))
        verified = await google_auth.verify_desktop_id_token(token, settings_obj=self.settings,
            nonce=self.digest("google-nonce",state))
        principal = await NativeOAuthService(self.session,self.settings).resolve_shop_signin(verified)
        if row.expected_principal_id and row.expected_principal_id != principal.id:
            raise PwaAuthError("owner_mismatch",status_code=409)
        row.consumed_at = _now()
        cookie = await self.mint_account_session(principal.id,method="google")
        destination = self.issuer+"/oauth/authorize?"+urlencode(json.loads(row.authorization_json))
        return destination, cookie

    async def start_telegram(self, values):
        import json
        from app.db.models.shop_customer_auth import CustomerLoginAttempt
        values = self.validate_authorization(values)
        username = str(getattr(self.settings,"BOT_USERNAME","")).lstrip("@")
        if not re.fullmatch(r"[A-Za-z0-9_]{5,32}",username):
            raise PwaAuthError("shop_telegram_unavailable",status_code=503)
        attempt_id,browser = secrets.token_urlsafe(32),secrets.token_urlsafe(32)
        self.session.add(CustomerLoginAttempt(id=attempt_id,browser_hash=self.digest("browser",browser),
            provider="telegram",authorization_json=json.dumps(values),expires_at=_now()+timedelta(seconds=300)))
        return f"https://t.me/{username}?start=shop_signin_{attempt_id}",browser

    async def finish_telegram(self,attempt_id,proof,browser,*,active_cookie=None):
        import json
        from app.services.oidc_verifier import VerifiedIdentity
        self.require_enabled()
        row = await self.login_attempt(attempt_id,browser,"telegram")
        if not row.telegram_id or not row.return_hash or not isinstance(proof,str) or not hmac.compare_digest(
            row.return_hash,self.digest("telegram-return",proof)):
            raise PwaAuthError("browser_binding_mismatch",status_code=400)
        verified = VerifiedIdentity(provider="telegram",subject=row.telegram_id,
            email=None,email_verified=False,display_name=None,audience=self.client_id)
        principal = await NativeOAuthService(self.session,self.settings).resolve_shop_signin(verified)
        if row.expected_principal_id and row.expected_principal_id != principal.id:
            raise PwaAuthError("owner_mismatch",status_code=409)
        if active_cookie:
            current,_ = await self.account_actor(active_cookie)
            if current.id != principal.id:
                raise PwaAuthError("owner_mismatch",status_code=409)
        row.consumed_at = _now()
        cookie = await self.mint_account_session(principal.id,method="telegram")
        return self.issuer+"/oauth/authorize?"+urlencode(json.loads(row.authorization_json)),cookie

    # H01.1 parent switch via verified continuity.
    # Preserves PwaAuthService website handoff allowlist and native wake-up
    # semantics unchanged; falls back to the standard browser route whenever
    # native or browser continuity is unproven.
    SHOP_SWITCH_HOSTS = frozenset({"android_direct", "android_play", "safari", "installed_pwa"})
    _SHOP_PUBLIC_PATH = re.compile(
        r"^/(?:(?:tj|ru)/)?(?:|catalog|cart|account|orders|(?:p|product|products)/[A-Za-z0-9_-]{1,80})/?$"
    )
    _SHOP_SAFE_QUERY = frozenset({"lang", "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content"})

    def _shop_origins(self) -> tuple[str, ...]:
        origins: list[str] = []
        configured = str(getattr(self.settings, "SHOP_PUBLIC_ORIGIN", "") or "").strip().rstrip("/")
        if configured and self.valid_url(configured):
            parsed = urlsplit(configured)
            origins.append(f"{parsed.scheme}://{parsed.netloc}")
        for redirect in getattr(self.settings, "SHOP_CUSTOMER_REDIRECTS", ()):
            if self.valid_url(redirect):
                parsed = urlsplit(redirect)
                origin = f"{parsed.scheme}://{parsed.netloc}"
                if origin not in origins:
                    origins.append(origin)
        return tuple(origins)

    def shop_destination(self, value: str | None) -> str:
        origins = self._shop_origins()
        if not origins:
            raise PwaAuthError("shop_auth_unavailable", status_code=503)
        raw = "/" if value is None or str(value).strip() == "" else str(value).strip()
        if any(ord(char) < 32 or ord(char) == 127 for char in raw):
            raise PwaAuthError("invalid_destination", status_code=422)
        try:
            parsed = urlsplit(raw)
        except ValueError:
            raise PwaAuthError("invalid_destination", status_code=422) from None
        if parsed.username or parsed.password or parsed.fragment:
            raise PwaAuthError("invalid_destination", status_code=422)
        if parsed.scheme or parsed.netloc:
            if not parsed.scheme:
                raise PwaAuthError("invalid_destination", status_code=422)
            if parsed.scheme not in {"https", "http"} or not parsed.netloc:
                raise PwaAuthError("custom_uri_not_auth", status_code=400)
            origin = f"{parsed.scheme}://{parsed.netloc}"
            if origin not in origins:
                raise PwaAuthError("invalid_destination", status_code=422)
            path = parsed.path or "/"
        else:
            if not raw.startswith("/") or raw.startswith("//"):
                raise PwaAuthError("invalid_destination", status_code=422)
            origin = origins[0]
            path = parsed.path or "/"
        if ".." in path or "//" in path or not self._SHOP_PUBLIC_PATH.fullmatch(path):
            raise PwaAuthError("invalid_destination", status_code=422)
        safe_params: list[tuple[str, str]] = []
        for key, param_val in parse_qsl(parsed.query, keep_blank_values=False):
            if key not in self._SHOP_SAFE_QUERY:
                continue
            if key == "lang":
                if param_val in {"tj", "ru"}:
                    safe_params.append((key, param_val))
            elif 0 < len(param_val) <= 100 and not any(ord(c) < 32 or ord(c) == 127 for c in param_val):
                safe_params.append((key, param_val))
        suffix = ("?" + urlencode(safe_params)) if safe_params else ""
        return f"{origin}{path}{suffix}"

    async def _resolve_switch_principal(
        self, *, host: str, account_cookie: str | None = None,
        pwa_cookie: str | None = None, access_token: str | None = None,
    ):
        if host in {"android_direct", "android_play"}:
            if not isinstance(access_token, str) or not access_token.strip():
                return None, None
            try:
                ctx = await self.desktop.authenticate(access_token.strip())
            except DesktopAuthError:
                return None, None
            if (ctx.device.platform != "android"
                    or UserAccessStateService.classify(ctx.user) == UserAccessState.BLOCKED):
                return None, None
            try:
                principal = await self.principals.for_learner(ctx.user.id)
                principal = await self.principals.require_active(principal.id)
            except Exception:
                return None, None
            return principal, ctx.session.id
        if account_cookie:
            try:
                principal, account_session = await self.account_actor(account_cookie)
                return principal, account_session.token_hash
            except PwaAuthError:
                pass
        if pwa_cookie:
            try:
                user, browser_session = await PwaAuthService(self.session, self.settings).actor(pwa_cookie)
                principal = await self.principals.for_learner(user.id)
                principal = await self.principals.require_active(principal.id)
                return principal, browser_session.id
            except Exception:
                pass
        return None, None

    async def plan_parent_switch(
        self, *, host: str, destination: str | None = None,
        native_continuity_verified: bool = False,
        account_cookie: str | None = None, pwa_cookie: str | None = None,
        access_token: str | None = None, custom_uri: str | None = None,
    ) -> dict:
        import json
        from app.db.models.shop_customer_auth import CustomerLoginAttempt
        self.require_enabled()
        if host not in self.SHOP_SWITCH_HOSTS:
            raise PwaAuthError("invalid_host", status_code=400)
        if custom_uri is not None:
            raise PwaAuthError("custom_uri_not_auth", status_code=400)
        target_url = self.shop_destination(destination)
        # Native Android (Direct/Play) and isolated installed PWA require
        # proven continuity; Safari requires an active verified session cookie.
        continuity_allowed = (
            bool(native_continuity_verified)
            if host in {"android_direct", "android_play", "installed_pwa"}
            else True
        )
        principal, source_session_id = (
            await self._resolve_switch_principal(
                host=host, account_cookie=account_cookie,
                pwa_cookie=pwa_cookie, access_token=access_token,
            )
            if continuity_allowed else (None, None)
        )
        if principal is None:
            return {
                "ok": True,
                "mode": "standard_browser",
                "host": host,
                "continuity_verified": False,
                "url": target_url,
            }
        switch_id = secrets.token_urlsafe(32)
        check_token = secrets.token_urlsafe(32)
        self.session.add(CustomerLoginAttempt(
            id=switch_id,
            browser_hash=self.digest("browser", check_token),
            provider="parent_switch",
            authorization_json=json.dumps({
                "host": host,
                "destination": target_url,
                "epoch": principal.revocation_epoch,
                "source_session_id": source_session_id,
            }),
            expected_principal_id=principal.id,
            expires_at=_now() + timedelta(seconds=300),
        ))
        await self.session.flush()
        return {
            "ok": True,
            "mode": "verified_continuity",
            "host": host,
            "continuity_verified": True,
            "url": target_url,
            "switch_id": switch_id,
            "check_token": check_token,
        }

    async def recheck_parent_switch_owner(
        self, *, switch_id: str, check_token: str, host: str,
        account_cookie: str | None = None, pwa_cookie: str | None = None,
        access_token: str | None = None, custom_uri: str | None = None,
    ) -> dict:
        import json
        self.require_enabled()
        if host not in self.SHOP_SWITCH_HOSTS:
            raise PwaAuthError("invalid_host", status_code=400)
        if custom_uri is not None:
            raise PwaAuthError("custom_uri_not_auth", status_code=400)
        row = await self.login_attempt(switch_id, check_token, "parent_switch")
        meta = json.loads(row.authorization_json)
        if meta.get("host") != host:
            raise PwaAuthError("host_mismatch", status_code=400)
        principal, current_session_id = await self._resolve_switch_principal(
            host=host, account_cookie=account_cookie,
            pwa_cookie=pwa_cookie, access_token=access_token,
        )
        if principal is None:
            raise PwaAuthError("login_required", status_code=401)
        if row.expected_principal_id != principal.id:
            raise PwaAuthError("owner_mismatch", status_code=409)
        if meta.get("epoch") != principal.revocation_epoch:
            raise PwaAuthError("revoked_epoch", status_code=401)
        expected_source = meta.get("source_session_id")
        if host in {"android_direct", "android_play"} and expected_source and current_session_id != expected_source:
            raise PwaAuthError("session_changed", status_code=401)
        row.consumed_at = _now()
        await self.session.flush()
        return {
            "ok": True,
            "host": host,
            "owner_verified": True,
            "destination": meta["destination"],
        }
