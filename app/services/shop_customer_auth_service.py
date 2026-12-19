"""Isolated P3 Shop customer OAuth issuer and Telegram challenge service.

Kept strictly separate from learner PWA/desktop auth and learner analytics.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qsl, urlencode, urlsplit
from uuid import uuid4

from sqlalchemy import select, update

from app.services.desktop_auth_service import DesktopAuthError, DesktopAuthService
from app.services.native_oauth_service import NativeOAuthService, redirect_base_url
from app.services.pwa_auth_service import PwaAuthError, PwaAuthService, _aware, _now
from app.services.user_access_state_service import UserAccessState, UserAccessStateService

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

    async def shop_telegram_challenge(self, *, attempt_id, telegram_id, chat_id, private, forwarded=False, approve=False):
        """Shop purpose only. Bot approval never creates learners or a session."""
        from app.db.models.shop_customer_auth import CustomerLoginAttempt
        import json
        from urllib.parse import urlencode
        svc = self
        svc.require_enabled()
        if not private or forwarded or not telegram_id or telegram_id <= 0 or int(chat_id) != int(telegram_id):
            raise PwaAuthError("browser_binding_mismatch",status_code=403)
        row = await self.session.scalar(select(CustomerLoginAttempt).where(
            CustomerLoginAttempt.id == attempt_id).with_for_update().execution_options(populate_existing=True))
        if not row or row.provider != "telegram" or row.consumed_at or _aware(row.expires_at) <= _now():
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
