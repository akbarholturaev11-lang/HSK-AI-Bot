import base64
import unittest
from datetime import timedelta
from uuid import uuid4

from app.db.models.desktop import DesktopDevice, DesktopSession
from app.db.models.shared_principal import SharedPrincipal
from app.db.models.user import User
from app.services.desktop_auth_service import DesktopAuthService
from app.services.shop_customer_auth_service import SHOP_ACCOUNT_COOKIE, ShopCustomerIssuer
from app.services.pwa_auth_service import (
    PwaAuthError,
    PwaAuthService,
    _now,
)
from tests.test_shop_customer_issuer import CustomerIssuerTests as _IssuerBase


class ShopParentSwitchTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = _IssuerBase.asyncSetUp
    asyncTearDown = _IssuerBase.asyncTearDown

    async def _make_android_session(self, *, telegram_id: int, platform: str = "android"):
        async with self.sessions() as db:
            user = User(telegram_id=telegram_id, language="ru", level="hsk1")
            db.add(user)
            await db.flush()
            desktop = DesktopAuthService(db, self.settings)
            device = DesktopDevice(
                id=str(uuid4()),
                user_id=user.id,
                telegram_id=user.telegram_id,
                installation_key_hash=desktop._hash("installation", f"install-{telegram_id}"),
                platform=platform,
                app_version="1.0.0",
            )
            db.add(device)
            await db.flush()
            session_row = DesktopSession(
                id=str(uuid4()),
                device_id=device.id,
                refresh_token_hash=desktop._hash("refresh", f"refresh-{telegram_id}"),
                expires_at=_now() + timedelta(days=7),
                last_seen_at=_now(),
            )
            db.add(session_row)
            await db.flush()
            token, _ = desktop._access_token(
                desktop_session=session_row,
                device=device,
            )
            principal = await ShopCustomerIssuer(db, self.settings).principals.for_learner(user.id)
            await db.commit()
            return token, principal.id, session_row.id

    async def _make_second_account_cookie(self):
        async with self.sessions() as db:
            p2 = SharedPrincipal(id=str(uuid4()), status="active", revocation_epoch=1)
            db.add(p2)
            await db.flush()
            cookie = await ShopCustomerIssuer(db, self.settings).mint_account_session(
                p2.id, method="google",
            )
            await db.commit()
            return cookie, p2.id

    async def test_android_direct_and_play_exercise_continuity_and_standard_browser_fallback(self):
        token_a, principal_a, _ = await self._make_android_session(telegram_id=71001)
        token_b, _, _ = await self._make_android_session(telegram_id=71002)

        for host in ("android_direct", "android_play"):
            # Unproven native continuity -> standard browser route with clean URL.
            unproven = await self.client.post(
                "/oauth/parent-switch",
                json={
                    "host": host,
                    "destination": "/tj/catalog?lang=tj&token=leak&code=secret",
                    "native_continuity_verified": False,
                },
                headers={"Authorization": f"Bearer {token_a}"},
            )
            self.assertEqual(unproven.status_code, 200, unproven.text)
            body = unproven.json()
            self.assertEqual(body["mode"], "standard_browser")
            self.assertFalse(body["continuity_verified"])
            self.assertEqual(body["host"], host)
            self.assertEqual(body["url"], "https://shop.example.test/tj/catalog?lang=tj")
            self.assertNotIn("switch_id", body)

            # Proven native continuity -> verified_continuity + single-use owner check.
            proven = await self.client.post(
                "/oauth/parent-switch",
                json={
                    "host": host,
                    "destination": "/product/hsk1-book?lang=ru&secret=drop",
                    "native_continuity_verified": True,
                },
                headers={"Authorization": f"Bearer {token_a}"},
            )
            self.assertEqual(proven.status_code, 200, proven.text)
            pbody = proven.json()
            self.assertEqual(pbody["mode"], "verified_continuity")
            self.assertTrue(pbody["continuity_verified"])
            self.assertEqual(pbody["url"], "https://shop.example.test/product/hsk1-book?lang=ru")

            # Swapped owner on return -> 409 owner_mismatch.
            swapped = await self.client.post(
                "/oauth/parent-switch/return",
                json={"switch_id": pbody["switch_id"], "check_token": pbody["check_token"], "host": host},
                headers={"Authorization": f"Bearer {token_b}"},
            )
            self.assertEqual(swapped.status_code, 409, swapped.text)
            self.assertEqual(swapped.json()["error"], "owner_mismatch")

            # Initiating owner returns -> verified once, then replay rejected.
            returned = await self.client.post(
                "/oauth/parent-switch/return",
                json={"switch_id": pbody["switch_id"], "check_token": pbody["check_token"], "host": host},
                headers={"Authorization": f"Bearer {token_a}"},
            )
            self.assertEqual(returned.status_code, 200, returned.text)
            self.assertTrue(returned.json()["owner_verified"])

            replayed = await self.client.post(
                "/oauth/parent-switch/return",
                json={"switch_id": pbody["switch_id"], "check_token": pbody["check_token"], "host": host},
                headers={"Authorization": f"Bearer {token_a}"},
            )
            self.assertEqual(replayed.status_code, 400, replayed.text)
            self.assertEqual(replayed.json()["error"], "state_replayed")

        # Non-android native token cannot prove android_direct continuity.
        desktop_token, _, _ = await self._make_android_session(telegram_id=71003, platform="macos")
        fallback = await self.client.post(
            "/oauth/parent-switch",
            json={"host": "android_direct", "destination": "/catalog", "native_continuity_verified": True},
            headers={"Authorization": f"Bearer {desktop_token}"},
        )
        self.assertEqual(fallback.status_code, 200)
        self.assertEqual(fallback.json()["mode"], "standard_browser")
        self.assertIsNotNone(principal_a)

    async def test_safari_and_installed_pwa_exercised_separately(self):
        # Safari without session -> standard_browser.
        self.client.cookies.clear()
        safari_guest = await self.client.post(
            "/oauth/parent-switch",
            json={"host": "safari", "destination": "/catalog"},
        )
        self.assertEqual(safari_guest.status_code, 200)
        self.assertEqual(safari_guest.json()["mode"], "standard_browser")

        # Safari with verified Shop account cookie -> verified_continuity + owner recheck.
        self.client.cookies.set(SHOP_ACCOUNT_COOKIE, self.account)
        safari_signed = await self.client.post(
            "/oauth/parent-switch",
            json={"host": "safari", "destination": "/orders"},
        )
        self.assertEqual(safari_signed.status_code, 200, safari_signed.text)
        sbody = safari_signed.json()
        self.assertEqual(sbody["mode"], "verified_continuity")
        self.assertEqual(sbody["url"], "https://shop.example.test/orders")

        # Another owner cookie on return fails with 409 owner_mismatch.
        other_cookie, _ = await self._make_second_account_cookie()
        self.client.cookies.set(SHOP_ACCOUNT_COOKIE, other_cookie)
        mismatch = await self.client.post(
            "/oauth/parent-switch/return",
            json={"switch_id": sbody["switch_id"], "check_token": sbody["check_token"], "host": "safari"},
        )
        self.assertEqual(mismatch.status_code, 409)
        self.assertEqual(mismatch.json()["error"], "owner_mismatch")

        # Original owner succeeds on Safari return.
        self.client.cookies.set(SHOP_ACCOUNT_COOKIE, self.account)
        ok_return = await self.client.post(
            "/oauth/parent-switch/return",
            json={"switch_id": sbody["switch_id"], "check_token": sbody["check_token"], "host": "safari"},
        )
        self.assertEqual(ok_return.status_code, 200)
        self.assertTrue(ok_return.json()["owner_verified"])

        # Installed PWA is isolated by default: even with a cookie, unproven continuity -> standard_browser.
        pwa_unproven = await self.client.post(
            "/oauth/parent-switch",
            json={"host": "installed_pwa", "destination": "/cart", "native_continuity_verified": False},
        )
        self.assertEqual(pwa_unproven.status_code, 200)
        self.assertEqual(pwa_unproven.json()["mode"], "standard_browser")

        # Installed PWA with proven continuity -> verified_continuity + epoch recheck on return.
        pwa_proven = await self.client.post(
            "/oauth/parent-switch",
            json={"host": "installed_pwa", "destination": "/cart", "native_continuity_verified": True},
        )
        self.assertEqual(pwa_proven.status_code, 200)
        pbody = pwa_proven.json()
        self.assertEqual(pbody["mode"], "verified_continuity")

        # Cross-host return is rejected.
        wrong_host = await self.client.post(
            "/oauth/parent-switch/return",
            json={"switch_id": pbody["switch_id"], "check_token": pbody["check_token"], "host": "safari"},
        )
        self.assertEqual(wrong_host.status_code, 400)
        self.assertEqual(wrong_host.json()["error"], "host_mismatch")

        # Revoking the principal's epoch before return invalidates the return check.
        async with self.sessions() as db:
            principal = await db.get(SharedPrincipal, self.pid)
            principal.revocation_epoch += 1
            await db.commit()
        revoked = await self.client.post(
            "/oauth/parent-switch/return",
            json={"switch_id": pbody["switch_id"], "check_token": pbody["check_token"], "host": "installed_pwa"},
        )
        self.assertEqual(revoked.status_code, 401)
        self.assertEqual(revoked.json()["error"], "login_required")

    async def test_custom_uri_cannot_sign_in_and_existing_handoff_allowlist_preserved(self):
        self.client.cookies.set(SHOP_ACCOUNT_COOKIE, self.account)
        # Custom URI in destination or custom_uri field is rejected.
        bad_dest = await self.client.post(
            "/oauth/parent-switch",
            json={"host": "android_direct", "destination": "pomp-hsk-ai://shop-return?token=abc"},
        )
        self.assertEqual(bad_dest.status_code, 400)
        self.assertEqual(bad_dest.json()["error"], "custom_uri_not_auth")

        bad_custom = await self.client.post(
            "/oauth/parent-switch",
            json={"host": "safari", "destination": "/catalog", "custom_uri": "pomp-hsk-ai://oauth-return"},
        )
        self.assertEqual(bad_custom.status_code, 400)
        self.assertEqual(bad_custom.json()["error"], "custom_uri_not_auth")

        # Non-pinned origin and private/callback paths are rejected.
        for bad_target in (
            self.settings.SHOP_CUSTOMER_ISSUER + "/catalog",
            "/api/auth/callback",
            "/catalog#t=secret",
            "//shop.example.test/catalog",
        ):
            res = await self.client.post(
                "/oauth/parent-switch",
                json={"host": "safari", "destination": bad_target},
            )
            self.assertEqual(res.status_code, 422, bad_target)

        # Existing PwaAuthService website handoff allowlist remains intact.
        encoded = base64.urlsafe_b64encode(b"/knowledge/").decode().rstrip("=")
        self.assertEqual(
            PwaAuthService.website_destination(f"web.{encoded}.{'a' * 43}"),
            "/knowledge/",
        )
        with self.assertRaises(PwaAuthError):
            bad_encoded = base64.urlsafe_b64encode(b"/shop/unknown").decode().rstrip("=")
            PwaAuthService.website_destination(f"web.{bad_encoded}.{'a' * 43}")
