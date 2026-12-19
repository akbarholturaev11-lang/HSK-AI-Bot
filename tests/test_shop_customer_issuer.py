import base64
import json
import unittest
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db import models
from app.db.base import Base
from app.db.models.user import User
from app.db.models.shared_principal import SharedPrincipal
from app.services.pwa_auth_service import PwaAuthError
from app.services.shop_customer_auth_service import ShopCustomerIssuer, SHOP_ACCOUNT_COOKIE, SHOP_LOGIN_COOKIE
from app.api.shop_customer_auth import create_shop_customer_router
from app.services.identity_link_service import IdentityLinkError, IdentityLinkService
from app.services.native_oauth_service import NativeOAuthService
from tests.test_native_oauth_api import _settings, _user, _verified


def issuer_settings(**overrides):
    key = Ed25519PrivateKey.generate().private_bytes(serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,serialization.NoEncryption()).decode()
    settings = vars(_settings()) | dict(SHOP_CUSTOMER_AUTH_ENABLED=False, SHOP_CUSTOMER_AUTH_LOCAL_DEV=True,
        SHOP_CUSTOMER_ISSUER="https://parent.example.test",SHOP_CUSTOMER_CLIENT_ID="hsk-ai-shop-worker-client",
        SHOP_CUSTOMER_AUDIENCE="hsk-ai-shop-customer",SHOP_CUSTOMER_REDIRECTS=["https://shop.example.test/api/v1/auth/callback"],
        SHOP_CUSTOMER_CLIENT_CREDENTIAL="synthetic-customer-client-"+"x"*40,
        SHOP_CUSTOMER_SIGNING_KEY=key,SHOP_CUSTOMER_SIGNING_KID="kid_hsk_2026_ed_02")
    return SimpleNamespace(**(settings|overrides))


def authorization(settings):
    return dict(response_type="code",client_id=settings.SHOP_CUSTOMER_CLIENT_ID,
        redirect_uri=settings.SHOP_CUSTOMER_REDIRECTS[0],scope="openid",state="state-"+"s"*32,
        nonce="nonce-"+"n"*32,code_challenge=NativeOAuthService.code_challenge("v"*43),
        code_challenge_method="S256",purpose="shop_customer_signin")


class CustomerIssuerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.settings = issuer_settings()
        self.engine = create_async_engine("sqlite+aiosqlite://")
        async with self.engine.begin() as db:
            await db.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine,expire_on_commit=False)
        app = FastAPI()
        app.include_router(create_shop_customer_router(session_factory=self.sessions,settings_obj=self.settings))
        self.client = AsyncClient(transport=ASGITransport(app=app),base_url=self.settings.SHOP_CUSTOMER_ISSUER)
        async with self.sessions() as db:
            svc = ShopCustomerIssuer(db,self.settings)
            principal = await svc.principals.resolve(_verified(subject="shop-only"),purpose="shop_customer_signin")
            self.pid = principal.id
            self.account = await svc.mint_account_session(self.pid,method="google")
            await db.commit()
        self.client.cookies.set(SHOP_ACCOUNT_COOKIE,self.account)

    async def asyncTearDown(self):
        await self.client.aclose()
        await self.engine.dispose()

    async def grant(self):
        values = authorization(self.settings)
        response = await self.client.get("/oauth/authorize",params=values)
        self.assertEqual(response.status_code,303,response.text)
        self.assertEqual(response.headers["cache-control"],"no-store")
        params = parse_qs(urlsplit(response.headers["location"]).query)
        return dict(grant_type="authorization_code",client_id=self.settings.SHOP_CUSTOMER_CLIENT_ID,
            code=params["code"][0],redirect_uri=values["redirect_uri"],code_verifier="v"*43,state=values["state"])

    async def token(self,values,credential=None):
        auth = base64.b64encode((self.settings.SHOP_CUSTOMER_CLIENT_ID+":"+(
            credential or self.settings.SHOP_CUSTOMER_CLIENT_CREDENTIAL)).encode()).decode()
        return await self.client.post("/oauth/token",data=values,headers={"Authorization":"Basic "+auth})

    async def test_learner_unlink_revokes_issuer_session_even_after_explicit_relink(self):
        proof = _verified(subject="shared-learner")
        async with self.sessions() as db:
            db.add_all([_user(1, 70001, "Owner"), _user(2, 70002, "Other learner")])
            await db.flush()
            service = IdentityLinkService(db, self.settings)
            identity = await service.link_to_user(proof, user_id=1)
            issuer = ShopCustomerIssuer(db, self.settings)
            principal = await service.resolve_shop_signin(proof)
            cookie = await issuer.mint_account_session(principal.id, method="google")
            await db.commit()

            await service.unlink(identity.id, user_id=1)
            await db.commit()
            with self.assertRaises(PwaAuthError) as revoked:
                await issuer.account_actor(cookie)
            self.assertEqual(revoked.exception.code, "revoked_epoch")

            # Only an explicit, freshly verified link to the retained owner
            # can reactivate this method. It cannot restore the old session.
            with self.assertRaises(IdentityLinkError) as foreign:
                await service.link_to_user(proof, user_id=2)
            self.assertEqual(foreign.exception.code, "oauth_identity_bound_to_other_user")
            await service.link_to_user(proof, user_id=1)
            await db.commit()
            self.assertEqual(await service.resolve_signin(
                proof, installation_key_hash="fresh", allow_create=True,
            ), 1)
            restored = await service.resolve_shop_signin(proof)
            self.assertEqual(restored.id, principal.id)
            with self.assertRaises(PwaAuthError) as still_revoked:
                await issuer.account_actor(cookie)
            self.assertEqual(still_revoked.exception.code, "revoked_epoch")

    async def test_signed_code_exchange_once_and_account_only_cookie(self):
        values = await self.grant()
        response = await self.token(values)
        self.assertEqual(response.status_code,200,response.text)
        key = (await self.client.get("/.well-known/jwks.json")).json()["keys"][0]
        claims = jwt.decode(response.json()["id_token"],jwt.PyJWK.from_dict(key).key,
            algorithms=["EdDSA"],audience=self.settings.SHOP_CUSTOMER_AUDIENCE,issuer=self.settings.SHOP_CUSTOMER_ISSUER)
        self.assertEqual(claims["purpose"],"shop_customer_signin")
        self.assertEqual(claims["nonce"],authorization(self.settings)["nonce"])
        self.assertFalse(claims["hasLearnerProfile"])
        self.assertNotIn(self.pid,response.text)
        from app.services.shop_auth_contract import FORBIDDEN_CLAIMS
        self.assertFalse(set(claims)&FORBIDDEN_CLAIMS)
        self.assertEqual((await self.token(values)).status_code,400)
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count(User.id))),0)
        self.assertEqual((await self.client.get("/oauth/authorize",params=authorization(self.settings)|{"prompt":"none"})).status_code,303)

    async def test_wrong_pkce_state_redirect_client_audience_purpose_do_not_consume_valid_code(self):
        values = await self.grant()
        for mutation in ({"code_verifier":"w"*43},{"state":"wrong"},{"redirect_uri":"https://evil.example/cb"},
            {"client_id":"admin"},{"audience":"admin"},{"purpose":"account_link"}):
            with self.subTest(mutation=mutation):
                self.assertIn((await self.token(values|mutation)).status_code,{400,401})
        for credential in ("admin-token","service-token","p7-token"):
            self.assertEqual((await self.token(values,credential)).status_code,401)
        self.assertEqual((await self.token(values)).status_code,200)

    async def test_redirect_pin_dev_gate_and_no_uri_session(self):
        values = authorization(self.settings)
        for mutation in ({"redirect_uri":"http://localhost:5173/cb"},{"redirect_uri":values["redirect_uri"]+"/"},
            {"code_challenge_method":"plain"},{"purpose":"admin_session"},{"scope":"openid profile"}):
            with self.subTest(mutation=mutation):
                self.assertEqual((await self.client.get("/oauth/authorize",params=values|mutation)).status_code,400)
        self.client.cookies.clear()
        self.assertEqual((await self.client.get("/oauth/authorize",params=values|{"prompt":"none"})).status_code,401)
        async with self.sessions() as db:
            svc = ShopCustomerIssuer(db,self.settings)
            self.settings.SHOP_CUSTOMER_LOCAL_URLS=["http://localhost:5173/cb"]
            self.settings.SHOP_CUSTOMER_REDIRECTS.append("http://localhost:5173/cb")
            self.assertTrue(svc.valid_url("http://localhost:5173/cb"))
            self.settings.SHOP_CUSTOMER_AUTH_LOCAL_DEV=False
            self.assertFalse(svc.valid_url("http://localhost:5173/cb"))
            with self.assertRaises(PwaAuthError):
                svc.validate_authorization(values)

    async def test_google_callback_requires_original_browser_and_creates_zero_learners(self):
        self.client.cookies.clear()
        response = await self.client.get("/oauth/authorize",params=authorization(self.settings)|{"method_hint":"google"})
        self.assertEqual(response.status_code,303,response.text)
        state = parse_qs(urlsplit(response.headers["location"]).query)["state"][0]
        browser = self.client.cookies.get(SHOP_LOGIN_COOKIE)
        self.client.cookies.clear()
        with patch("app.services.google_auth.exchange_code",return_value="synthetic-token"), patch(
            "app.services.google_auth.verify_desktop_id_token",return_value=_verified(subject="new-buyer")):
            rejected = await self.client.get("/oauth/google/callback",params={"state":state,"code":"test-code"})
            self.assertEqual(rejected.status_code,400)
            self.client.cookies.set(SHOP_LOGIN_COOKIE,browser)
            accepted = await self.client.get("/oauth/google/callback",params={"state":state,"code":"test-code"})
            self.assertEqual(accepted.status_code,303,accepted.text)
            self.assertIsNotNone(self.client.cookies.get(SHOP_ACCOUNT_COOKIE))
            self.client.cookies.set(SHOP_LOGIN_COOKIE,browser)
            self.assertEqual((await self.client.get("/oauth/google/callback",params={"state":state,"code":"test-code"})).status_code,400)
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count(User.id))),0)

    async def test_epoch_revocation_and_deleted_owner_stop_exchange(self):
        values = await self.grant()
        async with self.sessions() as db:
            principal = await db.get(SharedPrincipal,self.pid)
            principal.revocation_epoch += 1
            await db.commit()
        self.assertEqual((await self.token(values)).status_code,400)
        async with self.sessions() as db:
            principal = await db.get(SharedPrincipal,self.pid)
            principal.status="deleted"
            await db.commit()
        self.assertEqual((await self.client.get("/oauth/authorize",params=authorization(self.settings))).status_code,403)

    async def test_shop_customer_routes_isolated_from_learner_pwa_and_analytics(self):
        from fastapi import FastAPI
        from app.api.pwa_auth import create_pwa_auth_router
        from app.db.models.conversion_funnel_event import ConversionFunnelEvent
        from app.db.models.course_miniapp_event import CourseMiniAppEvent

        from copy import copy
        pwa_settings = copy(self.settings)
        pwa_settings.PWA_AUTH_ENABLED = True
        pwa_router = create_pwa_auth_router(session_factory=self.sessions, settings_obj=pwa_settings)
        shop_router = create_shop_customer_router(session_factory=self.sessions, settings_obj=self.settings)
        pwa_paths = {getattr(r, "path", None) for r in pwa_router.routes}
        shop_paths = {getattr(r, "path", None) for r in shop_router.routes}
        self.assertTrue(shop_paths.isdisjoint(pwa_paths), f"overlapping routes: {shop_paths & pwa_paths}")
        self.assertNotIn("/oauth/authorize", pwa_paths)
        self.assertNotIn("/oauth/token", pwa_paths)

        values = await self.grant()
        exchanged = await self.token(values)
        self.assertEqual(exchanged.status_code, 200, exchanged.text)

        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count(CourseMiniAppEvent.id))), 0)
            self.assertEqual(await db.scalar(select(func.count(ConversionFunnelEvent.id))), 0)

        combined = FastAPI()
        combined.include_router(pwa_router)
        combined.include_router(shop_router)
        async with AsyncClient(transport=ASGITransport(app=combined), base_url="https://api.hskai.test") as client:
            client.cookies.set(SHOP_ACCOUNT_COOKIE, self.account)
            learner_profile = await client.get("/api/v3/pwa/profile")
            self.assertEqual(learner_profile.status_code, 401)
