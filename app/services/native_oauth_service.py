"""Google / Apple sign-in and linking for the native clients.

This service only decides *who* a verified provider token belongs to and marks
the shared ``desktop_link_requests`` row accordingly. It never mints a token:
a sign-in row is finished by the existing, unchanged ``link/status`` endpoint,
so every bearer route in the app keeps working with no changes and there stays
exactly one token-minting path in the codebase.

``state``, ``nonce`` and the PKCE ``code_verifier`` are DERIVED from the link
request id with the server signing secret, never stored. That keeps the schema
free of three more secret columns and makes ``state`` self-authenticating: split
it, do one indexed primary-key lookup, then compare the MAC in constant time.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

from sqlalchemy import select

from app.db.models.desktop import DesktopLinkRequest, DesktopDevice, DesktopSession
from app.db.models.user import User
from app.public_site.render import public_origin
from app.repositories.user_repo import UserRepository
from app.services import apple_auth, google_auth
from app.services.desktop_auth_service import (
    LINK_INTENT,
    SIGNIN_INTENT,
    DesktopAuthError,
    DesktopAuthService,
)
from app.services.identity_link_service import IdentityLinkError, IdentityLinkService
from app.services.public_site_analytics_service import allowed_signup_source
from app.services.oidc_verifier import OidcVerificationError, VerifiedIdentity


logger = logging.getLogger(__name__)

PROVIDERS = ("google", "apple")
NATIVE_ID_TOKEN_MODE = "native_id_token"
BROWSER_REDIRECT_MODE = "browser_redirect"
MODES = (NATIVE_ID_TOKEN_MODE, BROWSER_REDIRECT_MODE)
# Terminal status for an intent="link" row. Deliberately not "approved":
# nothing downstream should ever mistake it for something poll_link may
# exchange for a session.
LINKED_STATUS = "linked"
FAILED_STATUS = "failed"
STATE_MAC_CHARS = 43


class NativeOAuthError(RuntimeError):
    def __init__(self, code: str, *, status_code: int, platform: str | None = None, language: str | None = None):
        super().__init__(code)
        self.code = code
        self.status_code = status_code
        self.platform = platform
        self.language = language


@dataclass(frozen=True)
class OAuthStart:
    link_request_id: str
    polling_secret: str
    expires_in: int
    nonce: str
    authorize_url: str | None


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def redirect_base_url(settings_obj: Any) -> str:
    """The https origin provider redirects come back to, or "" when unusable."""

    raw = str(getattr(settings_obj, "OAUTH_REDIRECT_BASE_URL", "") or "").strip()
    if not raw:
        return ""
    parsed = urlparse(raw)
    # Both Google and Apple refuse non-https redirect URIs, and a base carrying
    # a path or query would silently produce a URI we never registered.
    if parsed.scheme != "https" or not parsed.netloc:
        return ""
    if parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        return ""
    return f"https://{parsed.netloc}"


def available_providers(settings_obj: Any, *, platform: str | None = None) -> list[str]:
    providers = []
    if google_auth.is_configured(settings_obj, platform=platform):
        providers.append("google")
    if apple_auth.is_configured(settings_obj):
        providers.append("apple")
    return providers


class NativeOAuthService:
    def __init__(self, session, settings_obj):
        self.session = session
        self.settings = settings_obj
        self.auth = DesktopAuthService(session, settings_obj)
        self.identities = IdentityLinkService(session, settings_obj)

    # --- derived per-request secrets -------------------------------------
    def _derive(self, purpose: str, link_request_id: str) -> str:
        return self.auth._hash(purpose, link_request_id)

    def code_verifier(self, link_request_id: str) -> str:
        # 64 hex chars: inside PKCE's 43..128 unreserved-character range.
        return self._derive("oauth-pkce", link_request_id)

    @staticmethod
    def code_challenge(code_verifier: str) -> str:
        digest = hashlib.sha256(code_verifier.encode()).digest()
        return base64.urlsafe_b64encode(digest).decode().rstrip("=")

    def nonce(self, link_request_id: str, *, mode: str) -> str:
        # The selected flow discloses only its own nonce. A browser proof must
        # not be usable at the Android native-token endpoint (or vice versa).
        if mode not in MODES:
            raise NativeOAuthError("oauth_mode_unsupported", status_code=422)
        return self._derive("oauth-nonce-" + mode, link_request_id)

    def state(self, link_request_id: str) -> str:
        mac = self._derive("oauth-state", link_request_id)[:STATE_MAC_CHARS]
        return f"{link_request_id}.{mac}"

    def link_request_id_from_state(self, state: str) -> str:
        raw = str(state or "")
        if not raw or len(raw) > 256 or raw.count(".") != 1:
            raise NativeOAuthError("oauth_state_invalid", status_code=400)
        link_request_id, _, mac = raw.partition(".")
        expected = self._derive("oauth-state", link_request_id)[:STATE_MAC_CHARS]
        if not hmac.compare_digest(mac, expected):
            raise NativeOAuthError("oauth_state_invalid", status_code=400)
        return link_request_id

    def redirect_uri(self, provider: str, *, platform: str | None = None) -> str:
        # The PWA's SameSite=None, __Host- scoped OAuth proof is bound to
        # PUBLIC_SITE_URL. Redirecting it to Railway cannot send that cookie.
        # Preserve the existing redirect base for native/desktop and Apple;
        # only browser PWA Google uses its canonical public-site origin.
        if provider == "google" and platform == "pwa" and str(
            getattr(self.settings, "PUBLIC_SITE_URL", "") or ""
        ).strip():
            try:
                base = public_origin(self.settings)
            except ValueError:
                raise NativeOAuthError("oauth_provider_unconfigured", status_code=503) from None
        else:
            base = redirect_base_url(self.settings)
        if not base:
            raise NativeOAuthError("oauth_provider_unconfigured", status_code=503)
        return f"{base}/api/v3/native-auth/oauth/callback/{provider}"

    # --- start ------------------------------------------------------------
    async def start(
        self,
        *,
        provider: str,
        mode: str,
        platform: str,
        app_version: str,
        installation_key: str,
        intent: str = SIGNIN_INTENT,
        bind_user_id: int | None = None,
        language: str | None = None,
        bind_session_id: str | None = None,
        referral_code: str | None = None,
        signup_declared_source: str | None = None,
    ) -> OAuthStart:
        if provider not in PROVIDERS:
            raise NativeOAuthError("oauth_provider_unsupported", status_code=422)
        if mode not in MODES:
            raise NativeOAuthError("oauth_mode_unsupported", status_code=422)
        # Credential Manager is Android-only and Google-only. Accepting it
        # anywhere else would accept an audience the caller cannot prove.
        if mode == NATIVE_ID_TOKEN_MODE and (
            provider != "google" or platform != "android"
        ):
            raise NativeOAuthError("oauth_mode_unsupported", status_code=422)
        if mode == NATIVE_ID_TOKEN_MODE and not google_auth.android_client_id(self.settings):
            raise NativeOAuthError("oauth_provider_unconfigured", status_code=503)
        # An Android browser redirect uses the confidential *web* client,
        # exactly as desktop does. Check its credentials BEFORE reserving a
        # one-time link row; the native Credential Manager audience stays
        # Android-specific and is never accepted by this browser flow.
        configured_platform = (
            "macos" if provider == "google" and mode == BROWSER_REDIRECT_MODE
            else platform
        )
        if provider not in available_providers(
            self.settings, platform=configured_platform
        ):
            raise NativeOAuthError("oauth_provider_unconfigured", status_code=503)
        if intent == LINK_INTENT and platform != "miniapp":
            # Match Telegram attachment: admission lock -> owner -> origin.
            # A caller may not describe another installation/platform while
            # borrowing the same owner's bearer from a different device.
            await self.auth._acquire_link_start_rate_limit_lock()
            owner = await UserRepository(self.session).get_by_user_id(int(bind_user_id or 0), lock=True)
            if owner is None:
                raise IdentityLinkError("oauth_identity_not_found", status_code=404)
            self.identities._require_not_blocked(owner)
            await self.auth._telegram_link_origin(user_id=owner.id, session_id=bind_session_id,
                installation_hash=self.auth._hash("installation", installation_key), platform=platform)

        # Reuses the existing admission path, so the advisory-lock
        # serialisation and both rate limits apply unchanged.
        started = await self.auth.start_link(
            platform=platform,
            app_version=app_version,
            installation_key=installation_key,
            flow=provider,
            intent=intent,
            bind_user_id=bind_user_id,
            language=language,
            bind_session_id=bind_session_id,
            referral_code=referral_code,
            **({"signup_declared_source": signup_declared_source} if signup_declared_source else {}),
        )
        link_request_id = started["link_request_id"]
        nonce = self.nonce(link_request_id, mode=mode)

        authorize_url = None
        if mode == BROWSER_REDIRECT_MODE:
            redirect_uri = self.redirect_uri(provider, platform=platform)
            challenge = self.code_challenge(self.code_verifier(link_request_id))
            state = self.state(link_request_id)
            builder = (
                google_auth.authorize_url
                if provider == "google"
                else apple_auth.authorize_url
            )
            authorize_url = builder(
                settings_obj=self.settings,
                redirect_uri=redirect_uri,
                state=state,
                nonce=nonce,
                code_challenge=challenge,
            )

        return OAuthStart(
            link_request_id=link_request_id,
            polling_secret=started["polling_secret"],
            expires_in=int(started["expires_in"]),
            nonce=nonce,
            authorize_url=authorize_url,
        )

    # --- row lookup and terminal states ----------------------------------
    async def _row(self, link_request_id: str, *, lock: bool = True):
        query = select(DesktopLinkRequest).where(
            DesktopLinkRequest.id == str(link_request_id or "")
        )
        if lock:
            query = query.with_for_update().execution_options(populate_existing=True)
        result = await self.session.execute(query)
        row = result.scalar_one_or_none()
        if row is None:
            raise NativeOAuthError("oauth_state_invalid", status_code=400)
        # Symmetric to the bot-side guard: an OAuth callback must never be able
        # to approve a Telegram confirmation row.
        if str(row.flow or "telegram") not in PROVIDERS:
            raise NativeOAuthError("oauth_state_invalid", status_code=400)
        if row.status != "pending" or row.consumed_at is not None:
            raise NativeOAuthError("desktop_link_consumed", status_code=409)
        expires_at = row.expires_at
        if expires_at is not None:
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
            if expires_at <= _utcnow():
                row.status = "expired"
                row.signup_declared_source = None
                await self.session.commit()
                raise NativeOAuthError("desktop_link_expired", status_code=410)
        return row

    async def _fail(self, row, code: str) -> None:
        """Burn the row on any failure.

        Single-shot verification is what makes brute-forcing an ID token cost a
        whole link request, which the start rate limits already cap. No extra
        attempt counter is needed.
        """

        row.signup_declared_source = None
        row.status = FAILED_STATUS
        row.link_failure_code = code[:48]
        await self.session.commit()

    async def _finish(self, row, verified: VerifiedIdentity) -> dict[str, Any]:
        if row.intent == LINK_INTENT:
            user_id = int(row.bind_user_id or 0)
            if not user_id:
                await self._fail(row, "oauth_state_invalid")
                raise NativeOAuthError("oauth_state_invalid", status_code=400)
            # Wait for concurrent disconnect/revocation before accepting a
            # proof started under that native session. Mini App proof uses
            # fresh signed Telegram initData instead of a native session.
            await self._link_owner(row)
            await self.identities.link_to_user(verified, user_id=user_id)
            row.status = LINKED_STATUS
            row.approved_user_id = user_id
            row.approved_at = _utcnow()
            await self.session.commit()
            return {"ok": True, "status": LINKED_STATUS, "provider": verified.provider}

        source = (allowed_signup_source(self.settings, getattr(row, "signup_declared_source", None))
                  if row.platform == "pwa" else None)
        user_id = await self.identities.resolve_signin(
            verified, installation_key_hash=row.installation_key_hash,
            allow_create=True, language=row.language, referral_code=getattr(row, "referral_code", None),
            **({"signup_declared_source": source} if source else {}),
        )
        user = await self.session.get(User, user_id)
        if user is None:
            await self._fail(row, "oauth_telegram_account_required")
            raise NativeOAuthError(
                "oauth_telegram_account_required", status_code=409
            )
        row.signup_declared_source = None
        row.status = "approved"
        row.approved_user_id = user_id
        row.approved_telegram_id = user.telegram_id
        identity = await self.identities._by_subject(verified.provider, verified.subject)
        row.approved_identity_id = identity.id
        row.approved_at = _utcnow()
        await self.session.commit()
        return {"ok": True, "status": "approved", "provider": verified.provider}

    async def _verify_or_fail(self, row, coroutine):
        try:
            return await coroutine
        except (OidcVerificationError, IdentityLinkError, DesktopAuthError) as exc:
            code = getattr(exc, "code", "oauth_token_invalid")
            platform, language = row.platform, row.language
            await self._fail(row, code)
            status_code = getattr(exc, "status_code", None) or 401
            raise NativeOAuthError(code, status_code=status_code, platform=platform, language=language) from exc

    # --- Android: Credential Manager ID token ----------------------------
    async def assert_id_token(
        self,
        *,
        link_request_id: str,
        polling_secret: str,
        provider: str,
        id_token: str,
    ) -> dict[str, Any]:
        row = await self._row(link_request_id)
        if not hmac.compare_digest(
            str(row.polling_secret_hash or ""),
            self.auth._hash("polling", polling_secret),
        ):
            raise NativeOAuthError("oauth_state_invalid", status_code=401)
        if provider != row.flow or provider != "google":
            raise NativeOAuthError("oauth_provider_unsupported", status_code=422)
        if row.platform != "android":
            raise NativeOAuthError("oauth_mode_unsupported", status_code=422)

        verified = await self._verify_or_fail(
            row,
            google_auth.verify_android_id_token(
                id_token,
                settings_obj=self.settings,
                nonce=self.nonce(row.id, mode=NATIVE_ID_TOKEN_MODE),
                max_age_seconds=int(
                    getattr(self.settings, "OAUTH_ID_TOKEN_MAX_AGE_SECONDS", 300)
                ),
            ),
        )
        return await self._verify_or_fail(row, self._finish(row, verified))

    # --- Desktop / Apple: browser redirect -------------------------------
    async def cancel_callback(self, *, provider: str, state: str) -> None:
        """A verified provider-error state terminates just its pending proof."""
        if provider not in PROVIDERS:
            raise NativeOAuthError("oauth_provider_unsupported", status_code=422)
        row = await self._row(self.link_request_id_from_state(state))
        if row.flow != provider:
            raise NativeOAuthError("oauth_state_invalid", status_code=400)
        await self._fail(row, "oauth_cancelled")

    async def complete_callback(
        self,
        *,
        provider: str,
        state: str,
        code: str,
        apple_user: str | None = None,
    ) -> dict[str, Any]:
        if provider not in PROVIDERS:
            raise NativeOAuthError("oauth_provider_unsupported", status_code=422)
        row = await self._row(self.link_request_id_from_state(state))
        if row.flow != provider:
            raise NativeOAuthError("oauth_state_invalid", status_code=400)

        redirect_uri = self.redirect_uri(provider, platform=row.platform)
        verifier = self.code_verifier(row.id)
        if provider == "google":
            id_token = await self._verify_or_fail(
                row,
                google_auth.exchange_code(
                    code,
                    settings_obj=self.settings,
                    redirect_uri=redirect_uri,
                    code_verifier=verifier,
                    timeout_seconds=float(
                        getattr(self.settings, "OAUTH_HTTP_TIMEOUT_SECONDS", 8.0)
                    ),
                ),
            )
            verified = await self._verify_or_fail(
                row,
                google_auth.verify_desktop_id_token(
                    id_token,
                    settings_obj=self.settings,
                    nonce=self.nonce(row.id, mode=BROWSER_REDIRECT_MODE),
                    max_age_seconds=int(
                        getattr(self.settings, "OAUTH_ID_TOKEN_MAX_AGE_SECONDS", 300)
                    ),
                ),
            )
        else:
            id_token = await self._verify_or_fail(
                row,
                apple_auth.exchange_code(
                    code,
                    settings_obj=self.settings,
                    redirect_uri=redirect_uri,
                    code_verifier=verifier,
                    timeout_seconds=float(
                        getattr(self.settings, "OAUTH_HTTP_TIMEOUT_SECONDS", 8.0)
                    ),
                ),
            )
            verified = await self._verify_or_fail(
                row,
                apple_auth.verify_id_token_for_service(
                    id_token,
                    settings_obj=self.settings,
                    nonce=self.nonce(row.id, mode=BROWSER_REDIRECT_MODE),
                    max_age_seconds=int(
                        getattr(self.settings, "OAUTH_ID_TOKEN_MAX_AGE_SECONDS", 300)
                    ),
                ),
            )
            # Apple sends the display name only with the first authorization.
            verified = apple_auth.merge_first_authorization_name(verified, apple_user)

        completed = await self._verify_or_fail(row, self._finish(row, verified))
        # The callback page may bring ONLY its originating native app back to
        # foreground; this metadata never becomes a token or a redirect target.
        return {**completed, "platform": row.platform}

    # --- link-intent polling (never returns tokens) ----------------------
    async def _link_owner(self, row):
        user = await UserRepository(self.session).get_by_user_id(int(row.bind_user_id or 0), lock=True)
        if user is None:
            raise IdentityLinkError("oauth_identity_not_found", status_code=404)
        self.identities._require_not_blocked(user)
        if row.bind_session_id or row.platform != "miniapp":
            # Lock both proof rows: a concurrent logout must be observed before
            # linking or cancellation can commit under its stale session.
            origin = (await self.session.execute(select(DesktopSession.id)
                .join(DesktopDevice, DesktopDevice.id == DesktopSession.device_id)
                .where(DesktopSession.id == row.bind_session_id,
                       DesktopSession.revoked_at.is_(None),
                       DesktopSession.expires_at > _utcnow(),
                       DesktopDevice.user_id == user.id,
                       DesktopDevice.installation_key_hash == row.installation_key_hash,
                       DesktopDevice.platform == row.platform,
                       DesktopDevice.revoked_at.is_(None))
                .with_for_update(of=(DesktopSession, DesktopDevice)))).scalar_one_or_none()
            if origin is None:
                raise DesktopAuthError("desktop_session_revoked", status_code=401)
        return user

    async def cancel_link(self, *, link_request_id: str, polling_secret: str,
                          user_id: int, session_id: str | None):
        flow = (await self.session.execute(select(DesktopLinkRequest.flow)
            .where(DesktopLinkRequest.id == str(link_request_id or "")))).scalar_one_or_none()
        if flow == "telegram":
            # Preserve Telegram's existing consent/reservation and lock order.
            return await self.auth.cancel_telegram_identity_link(
                link_request_id=link_request_id, polling_secret=polling_secret,
                user_id=user_id, session_id=session_id)
        row = (await self.session.execute(select(DesktopLinkRequest)
            .where(DesktopLinkRequest.id == str(link_request_id or ""))
            .with_for_update().execution_options(populate_existing=True))).scalar_one_or_none()
        if (row is None or row.flow not in PROVIDERS or row.intent != LINK_INTENT
                or int(row.bind_user_id or 0) != int(user_id)
                or row.bind_session_id != session_id
                or not hmac.compare_digest(str(row.polling_secret_hash or ""),
                    self.auth._hash("polling", polling_secret))):
            raise NativeOAuthError("oauth_state_invalid", status_code=401)
        await self._link_owner(row)
        if row.status == "pending":
            expires_at = row.expires_at
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
            row.status = "expired" if expires_at <= _utcnow() else "denied"
        elif row.status not in {LINKED_STATUS, FAILED_STATUS, "denied", "expired"}:
            raise NativeOAuthError("desktop_link_consumed", status_code=409)
        await self.session.commit()
        return {"ok": True, "status": row.status, "provider": row.flow}

    async def link_status(
        self,
        *,
        link_request_id: str,
        polling_secret: str,
        user_id: int,
    ) -> dict[str, Any]:
        result = await self.session.execute(
            select(DesktopLinkRequest).where(
                DesktopLinkRequest.id == str(link_request_id or "")
            )
        )
        row = result.scalar_one_or_none()
        if row is not None and row.flow == "telegram":
            return await self.auth.telegram_identity_link_status(
                link_request_id=link_request_id, polling_secret=polling_secret, user_id=user_id)
        if (
            row is None
            or row.intent != LINK_INTENT
            or int(row.bind_user_id or 0) != int(user_id)
            or not hmac.compare_digest(
                str(row.polling_secret_hash or ""),
                self.auth._hash("polling", polling_secret),
            )
        ):
            raise NativeOAuthError("oauth_state_invalid", status_code=401)
        if row.status == LINKED_STATUS:
            return {"ok": True, "status": LINKED_STATUS, "provider": row.flow}
        if row.status == FAILED_STATUS:
            return {
                "ok": True,
                "status": FAILED_STATUS,
                "provider": row.flow,
                "error": row.link_failure_code or "oauth_link_failed",
            }
        if row.status in {"denied", "expired"}:
            return {"ok": True, "status": row.status, "provider": row.flow}
        expires_at = row.expires_at
        if expires_at is not None:
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
            if expires_at <= _utcnow():
                return {"ok": True, "status": "expired", "provider": row.flow}
        return {"ok": True, "status": "pending", "provider": row.flow}
