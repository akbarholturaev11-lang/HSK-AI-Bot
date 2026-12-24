"""P7 HSK AI ⇄ Shop learner bridge: §11.3 Premium QR claim and §11.4 milestones.

The Shop side does not exist yet, so the Shop is played by a local Ed25519
key that signs exactly the tokens the parent contract documents. Everything
runs against real SQL (SQLite in memory) and the real learner HTTP router.
"""
import asyncio
import base64
import json
import logging
import os
import unittest
from uuid import uuid4
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch

import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi import FastAPI
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.api import shop_learner
from app.db.base import Base
from app.db.models.bot_setting import BotSetting
from app.db.models.course_lessons import CourseLesson
from app.db.models.course_miniapp_profile import CourseMiniAppProfile
from app.db.models.course_progress import CourseProgress
from app.db.models.discount_campaign import DiscountCampaign
from app.db.models.user import User
from app.services import shop_milestones, shop_p7, shop_premium_qr
from app.services.entitlements.state import EntitlementState
from app.services.shop_p7 import P7Error

# PyJWT checks ``iat`` against the wall clock, so tests run at the real time.
NOW = datetime.now(timezone.utc).replace(microsecond=0)
SHOP_ORIGIN = "https://shop.example.test"
PARENT_ORIGIN = "https://hskai.example.test"


def b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


SHOP_KEY = Ed25519PrivateKey.generate()
PARENT_KEY = Ed25519PrivateKey.generate()


def settings(**overrides):
    values = dict(
        SHOP_P7_ENABLED=True, SHOP_P7_SHOP_ORIGIN=SHOP_ORIGIN, SHOP_P7_PARENT_ORIGIN=PARENT_ORIGIN,
        SHOP_P7_SHOP_PUBLIC_KEY=b64(SHOP_KEY.public_key().public_bytes_raw()),
        SHOP_P7_SIGNING_KEY=b64(PARENT_KEY.private_bytes_raw()), SHOP_P7_COUNTRY_HEADER="X-Client-Country",
        SHOP_CUSTOMER_CLIENT_ID="shop-web", DESKTOP_AUTH_SIGNING_SECRET="s" * 40,
    )
    values.update(overrides)
    return SimpleNamespace(**values)


def shop_token(*, purpose="premium_qr_claim", jti="code-0000000000000001", typ="hskai-p7+jwt",
               key=SHOP_KEY, iss=SHOP_ORIGIN, aud=PARENT_ORIGIN, iat=None, exp=None, **extra):
    iat = int((NOW - timedelta(minutes=1)).timestamp()) if iat is None else iat
    exp = int((NOW + timedelta(days=30)).timestamp()) if exp is None else exp
    claims = {"iss": iss, "aud": aud, "purpose": purpose, "jti": jti, "iat": iat, "exp": exp, "cmp": "batch-1", **extra}
    return jwt.encode(claims, key, algorithm="EdDSA", headers={"typ": typ})


class P7ConfigAndTokenTests(unittest.TestCase):
    def test_config_is_fail_closed_until_every_value_is_valid(self):
        self.assertIsNotNone(shop_p7.p7_config(settings()))
        for override in ({"SHOP_P7_ENABLED": False}, {"SHOP_P7_SHOP_ORIGIN": "http://shop.example.test"},
                         {"SHOP_P7_SHOP_ORIGIN": "https://shop.example.test/path"},
                         {"SHOP_P7_PARENT_ORIGIN": ""}, {"SHOP_P7_PARENT_ORIGIN": SHOP_ORIGIN},
                         {"SHOP_P7_SHOP_PUBLIC_KEY": "short"}, {"SHOP_P7_SIGNING_KEY": ""},
                         {"SHOP_P7_SIGNING_KEY": b64(SHOP_KEY.private_bytes_raw())}):
            self.assertIsNone(shop_p7.p7_config(settings(**override)), override)

    def test_shop_token_needs_exact_purpose_type_issuer_audience_and_signature(self):
        config = shop_p7.p7_config(settings())
        claims = shop_p7.verify_shop_token(shop_token(), config, purpose="premium_qr_claim", now=NOW)
        self.assertEqual(claims["jti"], "code-0000000000000001")
        bad = [shop_token(purpose="catalog_snapshot"), shop_token(typ="JWT"), shop_token(iss="https://evil.test"),
               shop_token(aud=SHOP_ORIGIN), shop_token(key=PARENT_KEY), shop_token(jti="short"),
               shop_token(jti="x" * 129), shop_token(iat=int((NOW + timedelta(hours=1)).timestamp())),
               "a.b", "", None, "x" * (shop_p7.MAX_TOKEN_CHARS + 1),
               jwt.encode({"iss": SHOP_ORIGIN}, "secret", algorithm="HS256", headers={"typ": "hskai-p7+jwt"})]
        for token in bad:
            with self.assertRaises(P7Error) as raised:
                shop_p7.verify_shop_token(token, config, purpose="premium_qr_claim", now=NOW)
            self.assertEqual(raised.exception.code, "p7_token_invalid", token)
        with self.assertRaises(P7Error) as raised:
            shop_p7.verify_shop_token(shop_token(iat=int((NOW - timedelta(days=2)).timestamp()), exp=int((NOW - timedelta(minutes=5)).timestamp())), config,
                                      purpose="premium_qr_claim", now=NOW)
        self.assertEqual((raised.exception.code, raised.exception.status_code), ("p7_token_expired", 410))
        with self.assertRaises(P7Error):
            shop_p7.verify_shop_token(shop_token(), config, purpose="learner_milestone_proof", now=NOW)

    def test_country_comes_only_from_the_configured_trusted_header(self):
        self.assertEqual(shop_p7.request_country({"X-Client-Country": "tj"}, settings()), "TJ")
        self.assertIsNone(shop_p7.request_country({"X-Client-Country": "TJK"}, settings()))
        self.assertIsNone(shop_p7.request_country({"X-Client-Country": "TJ"}, settings(SHOP_P7_COUNTRY_HEADER="")))
        self.assertIsNone(shop_p7.request_country({}, settings()))


class P7DatabaseTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:", poolclass=StaticPool)
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.sessions() as db:
            db.add_all([User(id=1, telegram_id=1001, status="active"), User(id=2, telegram_id=1002, status="active")])
            await db.commit()

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def put(self, key, value):
        async with self.sessions() as db:
            db.add(BotSetting(key=key, value=json.dumps(value)))
            await db.commit()

    async def claim(self, user_id=1, token=None, state=EntitlementState.FREE, now=NOW, **overrides):
        with patch.object(shop_premium_qr, "resolve_state", return_value=state):
            async with self.sessions() as db:
                user = await db.get(User, user_id)
                result = await shop_premium_qr.claim_premium_qr(
                    db, user, token or shop_token(), settings(**overrides), now=now)
                await db.commit()
                return result

    async def refused(self, code, **kwargs):
        with self.assertRaises(P7Error) as raised:
            await self.claim(**kwargs)
        self.assertEqual(raised.exception.code, code)

    async def offers(self):
        async with self.sessions() as db:
            return (await db.scalars(select(DiscountCampaign).order_by(DiscountCampaign.id))).all()


class PremiumQrClaimTests(P7DatabaseTests):
    POLICY = {"enabled": True, "discount_percent": 25, "offer_hours": 48, "free_enabled": True,
              "trial_enabled": True, "pro_enabled": False, "max_claims": 2}

    async def test_policy_off_and_p7_off_refuse_without_writing(self):
        await self.refused("offer_unavailable")
        await self.put(shop_premium_qr.PREMIUM_QR_POLICY_KEY, self.POLICY)
        await self.refused("shop_unavailable", SHOP_P7_ENABLED=False)
        self.assertEqual(await self.offers(), [])

    async def test_one_code_becomes_one_personal_offer_from_claim_time(self):
        await self.put(shop_premium_qr.PREMIUM_QR_POLICY_KEY, self.POLICY)
        first = await self.claim()
        self.assertEqual(first, {"status": "claimed", "offer": {
            "percent": 25, "ends_at": (NOW + timedelta(hours=48)).isoformat()}})
        # A rescan later, on any device, never extends or moves the window.
        again = await self.claim(now=NOW + timedelta(hours=5))
        self.assertEqual(again, {"status": "already_claimed", "offer": first["offer"]})
        await self.refused("code_used", user_id=2)
        (row,) = await self.offers()
        self.assertEqual((row.target_user_id, row.target_telegram_id, row.percent, row.quota_total), (1, 1001, 25, 1))
        self.assertTrue(row.external_claim_ref.startswith("shopqr:"))
        self.assertNotIn("code-0000000000000001", row.external_claim_ref)
        self.assertFalse(row.notify_enabled)
        self.assertEqual((row.title_uz, row.title_ru, row.title_tj),
                         (shop_premium_qr.OFFER_COPY["title_uz"], shop_premium_qr.OFFER_COPY["title_ru"],
                          shop_premium_qr.OFFER_COPY["title_tj"]))

    async def test_entitlement_state_stacking_budget_and_expiry_rules(self):
        await self.put(shop_premium_qr.PREMIUM_QR_POLICY_KEY, self.POLICY)
        await self.refused("offer_ineligible", state=EntitlementState.PRO_ACTIVE)
        await self.refused("offer_ineligible", state=EntitlementState.BLOCKED)
        self.assertEqual((await self.claim(state=EntitlementState.TRIAL_ACTIVE))["status"], "claimed")
        # No stacking: a second code while the first offer is still open.
        await self.refused("offer_already_active", token=shop_token(jti="code-0000000000000002"))
        self.assertEqual((await self.claim(user_id=2, token=shop_token(jti="code-0000000000000002")))["status"], "claimed")
        await self.refused("offer_budget_exhausted", token=shop_token(jti="code-0000000000000003"),
                           now=NOW + timedelta(days=3))
        await self.refused("p7_token_expired", token=shop_token(jti="code-0000000000000004",
                                                             iat=int((NOW - timedelta(days=2)).timestamp()),
                                                             exp=int((NOW - timedelta(hours=1)).timestamp())))
        self.assertEqual(len(await self.offers()), 2)

    def test_policy_storage_is_strict_and_defaults_off(self):
        self.assertFalse(shop_premium_qr.PremiumQrPolicy.from_raw(None).enabled)
        for bad in ({"discount_percent": 0}, {"discount_percent": 91}, {"offer_hours": "72"},
                    {"max_claims": True}, {"enabled": 1}):
            self.assertFalse(shop_premium_qr.PremiumQrPolicy.from_raw(json.dumps({**self.POLICY, **bad})).enabled, bad)


@unittest.skipUnless(os.environ.get("ADMIN_PWA_TEST_DATABASE_URL"), "PostgreSQL only")
class PremiumQrPostgresTests(PremiumQrClaimTests):
    """Same claim contract on PostgreSQL, plus genuinely concurrent claims."""

    async def asyncSetUp(self):
        self.schema = "shop_p7_" + uuid4().hex
        url = os.environ["ADMIN_PWA_TEST_DATABASE_URL"]
        self.admin_engine = create_async_engine(url)
        async with self.admin_engine.begin() as connection:
            await connection.execute(text(f"CREATE SCHEMA {self.schema}"))
        self.engine = create_async_engine(url, connect_args={"server_settings": {
            "search_path": self.schema, "statement_timeout": "15000", "lock_timeout": "10000"}})
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.sessions() as db:
            db.add_all([User(id=1, telegram_id=1001, status="active"), User(id=2, telegram_id=1002, status="active")])
            await db.commit()

    async def asyncTearDown(self):
        await self.engine.dispose()
        async with self.admin_engine.begin() as connection:
            await connection.execute(text(f"DROP SCHEMA {self.schema} CASCADE"))
        await self.admin_engine.dispose()

    async def test_concurrent_claims_of_one_code_yield_one_offer(self):
        await self.put(shop_premium_qr.PREMIUM_QR_POLICY_KEY, self.POLICY)
        results = await asyncio.gather(*(self.claim(user_id=user) for user in (1, 2, 1, 2)), return_exceptions=True)
        claimed = [item for item in results if isinstance(item, dict) and item["status"] == "claimed"]
        self.assertEqual(len(claimed), 1, results)
        self.assertTrue(all(isinstance(item, dict) or item.code == "code_used" for item in results), results)
        self.assertEqual(len(await self.offers()), 1)

    async def test_concurrent_different_codes_respect_the_claim_budget(self):
        await self.put(shop_premium_qr.PREMIUM_QR_POLICY_KEY, {**self.POLICY, "max_claims": 1})
        results = await asyncio.gather(
            self.claim(user_id=1, token=shop_token(jti="code-000000000000000a")),
            self.claim(user_id=2, token=shop_token(jti="code-000000000000000b")), return_exceptions=True)
        self.assertEqual(sum(isinstance(item, dict) for item in results), 1, results)
        self.assertEqual(len(await self.offers()), 1)


class MilestoneProofTests(P7DatabaseTests):
    POLICY = {"enabled": True, "streak_days": [7, 30], "xp_totals": [1000], "level_completion": True}

    async def progress(self, *, streak=0, longest=0, xp=0, done=0, lessons=3):
        async with self.sessions() as db:
            db.add(CourseMiniAppProfile(user_id=1, current_streak=streak, longest_streak=longest, xp_total=xp))
            for order in range(1, lessons + 1):
                db.add(CourseLesson(id=order, level="hsk1", lesson_order=order, lesson_code=f"hsk1-{order}", title=f"L{order}", is_active=True))
            db.add(CourseProgress(user_id=1, level="hsk1", completed_lessons_count=done))
            await db.commit()

    async def proofs(self, country="TJ", **overrides):
        async with self.sessions() as db:
            user = await db.get(User, 1)
            result = await shop_milestones.milestone_proofs(db, user, settings(**overrides), country=country, now=NOW)
            await db.commit()
            return result

    async def test_off_region_and_nothing_reached_return_no_proof(self):
        self.assertEqual(await self.proofs(), {"status": "off", "milestones": []})
        await self.put(shop_milestones.MILESTONE_POLICY_KEY, self.POLICY)
        for country in (None, "UZ"):
            self.assertEqual(await self.proofs(country=country), {"status": "region", "milestones": []})
        self.assertEqual(await self.proofs(), {"status": "none", "milestones": []})
        with self.assertRaises(P7Error):
            await self.proofs(SHOP_P7_ENABLED=False)

    async def test_reached_milestones_get_deterministic_scoped_signed_proofs(self):
        await self.put(shop_milestones.MILESTONE_POLICY_KEY, self.POLICY)
        await self.progress(streak=2, longest=12, xp=1500, done=3)
        first = await self.proofs()
        self.assertEqual([item["milestone"] for item in first["milestones"]], ["streak:7", "xp:1000", "level:hsk1"])
        public = PARENT_KEY.public_key()
        decoded = [jwt.decode(item["proof"], public, algorithms=["EdDSA"], audience=SHOP_ORIGIN, issuer=PARENT_ORIGIN,
                              options={"verify_exp": False}) for item in first["milestones"]]
        self.assertTrue(all(claims["purpose"] == "learner_milestone_proof" for claims in decoded))
        self.assertEqual({claims["sub"] for claims in decoded}.__len__(), 1)
        self.assertNotIn(decoded[0]["sub"], ("1", "1001"))
        self.assertEqual(decoded[0]["exp"] - decoded[0]["iat"], shop_milestones.PROOF_TTL_SECONDS)
        self.assertEqual(jwt.get_unverified_header(first["milestones"][0]["proof"])["typ"], "hskai-p7+jwt")
        # Every retry/device yields the same identity per milestone.
        again = await self.proofs()
        self.assertEqual([jwt.decode(item["proof"], options={"verify_signature": False})["jti"]
                          for item in again["milestones"]], [claims["jti"] for claims in decoded])
        # A milestone proof is never a Shop token the parent itself accepts.
        with self.assertRaises(P7Error):
            shop_p7.verify_shop_token(first["milestones"][0]["proof"], shop_p7.p7_config(settings()),
                                      purpose="premium_qr_claim", now=NOW)

    async def test_unfinished_level_and_missing_issuer_configuration(self):
        await self.put(shop_milestones.MILESTONE_POLICY_KEY, {**self.POLICY, "streak_days": [], "xp_totals": []})
        await self.progress(done=2)
        self.assertEqual(await self.proofs(), {"status": "none", "milestones": []})
        async with self.sessions() as db:
            row = await db.scalar(select(CourseProgress))
            row.completed_lessons_count = 3
            await db.commit()
        with self.assertRaises(P7Error) as raised:
            await self.proofs(SHOP_CUSTOMER_CLIENT_ID="")
        self.assertEqual(raised.exception.code, "shop_unavailable")
        with self.assertRaises(P7Error):
            await self.proofs(DESKTOP_AUTH_SIGNING_SECRET="short")

    def test_policy_accepts_only_known_milestones(self):
        for bad in ({"streak_days": [8]}, {"streak_days": [7, 7]}, {"xp_totals": [999]},
                    {"level_completion": "yes"}, {"streak_days": "7"}):
            with self.assertRaises(ValueError, msg=bad):
                shop_milestones.MilestonePolicy.from_payload({**self.POLICY, **bad})


def offer(ref="notebook", **overrides):
    return {"ref": ref, "source": "laklak", "available": True, "url": f"https://laklak.tj/p/{ref}",
            "tags": ["writing", "hsk1"], "titles": {"uz": "Daftar", "ru": "Тетрадь", "tj": "Дафтар"}, **overrides}


VIDEO = {"url": f"{SHOP_ORIGIN}/v/a.mp4", "duration_seconds": 15, "languages": ["ru", "tj"]}


def snapshot_token(*, revision="r1", generated_at=None, offers=None, **overrides):
    generated_at = int((NOW - timedelta(minutes=10)).timestamp()) if generated_at is None else generated_at
    return shop_token(purpose="catalog_snapshot", jti="snap-" + revision.ljust(16, "0"), revision=revision,
                      generated_at=generated_at, offers=[offer()] if offers is None else offers, **overrides)


class CatalogSnapshotTests(P7DatabaseTests):
    async def accept(self, token, **overrides):
        from app.services.shop_catalog_snapshot import accept_snapshot
        async with self.sessions() as db:
            result = await accept_snapshot(db, token, settings(**overrides), now=NOW)
            await db.commit()
            return result

    async def test_only_newer_verified_revisions_are_stored_and_policy_reads_them(self):
        from app.services.shop_catalog_snapshot import load_snapshot
        from app.services.shop_recommendation_policy import ShopRecommendationPolicy, decide
        self.assertEqual(await self.accept(snapshot_token()), {"status": "stored", "revision": "r1", "offers": 1})
        self.assertEqual((await self.accept(snapshot_token()))["status"], "unchanged")
        with self.assertRaises(P7Error) as raised:
            await self.accept(snapshot_token(revision="r0", generated_at=int((NOW - timedelta(hours=2)).timestamp())))
        self.assertEqual(raised.exception.code, "snapshot_stale")
        newer = snapshot_token(revision="r2", generated_at=int((NOW - timedelta(minutes=1)).timestamp()),
                               offers=[offer(video=VIDEO, titles={"ru": "Тетрадь", "tj": "Дафтар"}), offer("board", source="china_preorder", available=False)])
        self.assertEqual((await self.accept(newer))["offers"], 2)
        async with self.sessions() as db:
            snapshot = await load_snapshot(db)
        self.assertEqual((snapshot.revision, len(snapshot.offers)), ("r2", 2))
        self.assertEqual([offer.video and (offer.video.url, offer.video.languages) for offer in snapshot.offers],
                         [(VIDEO["url"], ("ru", "tj")), None])
        decision = decide(ShopRecommendationPolicy(enabled=True), now=NOW, country="TJ", snapshot=snapshot,
                          candidate_refs=["board", "notebook"], account_created_at=NOW - timedelta(days=9),
                          last_account_shown_at=None, product_last_shown={})
        self.assertEqual(decision.offer.product_ref, "notebook")

    async def test_forged_wrong_purpose_invalid_offers_and_p7_off_are_refused(self):
        cases = [(shop_token(), "p7_token_invalid"),
                 (snapshot_token(key=PARENT_KEY), "p7_token_invalid"),
                 (snapshot_token(offers=[offer(url="http://laklak.tj/p")]), "snapshot_invalid"),
                 (snapshot_token(offers=[offer(source="amazon")]), "snapshot_invalid"),
                 (snapshot_token(offers=[offer(tags=["cooking"])]), "snapshot_invalid"),
                 (snapshot_token(offers=[offer(), offer()]), "snapshot_invalid"),
                 (snapshot_token(offers=[offer(extra=1)]), "snapshot_invalid"),
                 *((snapshot_token(offers=[offer(video={**VIDEO, **change})]), "snapshot_invalid") for change in (
                     {"url": "https://other.example.test/v/a.mp4"}, {"url": "http://shop.example.test/v/a.mp4"},
                     {"duration_seconds": 4}, {"duration_seconds": 121}, {"languages": []}, {"languages": ["en"]},
                     {"extra": 1})),
                 (snapshot_token(generated_at=int((NOW + timedelta(hours=1)).timestamp())), "snapshot_invalid"),
                 ("x" * 300_000, "p7_token_invalid")]
        for token, code in cases:
            with self.assertRaises(P7Error) as raised:
                await self.accept(token)
            self.assertEqual(raised.exception.code, code)
        with self.assertRaises(P7Error) as raised:
            await self.accept(snapshot_token(), SHOP_P7_ENABLED=False)
        self.assertEqual(raised.exception.code, "shop_unavailable")
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(BotSetting)), 0)


class LearnerRouterTests(P7DatabaseTests):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        app = FastAPI()
        app.include_router(shop_learner.create_shop_learner_router(session_factory=self.sessions, settings_obj=settings()))
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=PARENT_ORIGIN)

    async def asyncTearDown(self):
        await self.client.aclose()
        await super().asyncTearDown()

    async def post(self, path, body, **headers):
        async def user(session, request, surface, settings_obj):
            self.surfaces.append(surface)
            return await session.get(User, 1)
        self.surfaces = []
        with patch.object(shop_learner, "authenticated_course_user", user), \
                patch.object(shop_premium_qr, "resolve_state", return_value=EntitlementState.FREE):
            return await self.client.post(path, content=json.dumps(body),
                                          headers={"Content-Type": "application/json", **headers})

    async def test_three_surfaces_share_one_claim_contract_and_never_log_the_token(self):
        await self.put(shop_premium_qr.PREMIUM_QR_POLICY_KEY, PremiumQrClaimTests.POLICY)
        token = shop_token()
        with self.assertNoLogs("app.api.shop_learner", level=logging.INFO):
            response = await self.post("/api/v3/android/shop/qr/claim", {"token": token})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["status"], "claimed")
        self.assertEqual(response.headers["cache-control"], "no-store")
        for path, surface in (("/api/v3/shop/qr/claim", "telegram"), ("/api/v3/pwa/shop/qr/claim", "iphone_pwa")):
            again = await self.post(path, {"token": token})
            self.assertEqual(again.json()["status"], "already_claimed")
            self.assertEqual(self.surfaces, [surface])
        bad = await self.post("/api/v3/pwa/shop/qr/claim", {"token": token, "extra": 1})
        self.assertEqual((bad.status_code, bad.json()["error"]), (422, "shop_request_invalid"))
        query = await self.post("/api/v3/pwa/shop/qr/claim?token=x", {"token": token})
        self.assertEqual(query.status_code, 422)
        forged = await self.post("/api/v3/shop/qr/claim", {"token": shop_token(key=PARENT_KEY)})
        self.assertEqual((forged.status_code, forged.json()), (400, {"ok": False, "error": "p7_token_invalid"}))
        self.assertNotIn(token, forged.text)

    async def test_catalog_snapshot_route_is_signature_authenticated(self):
        ok = await self.client.post("/api/shop/p7/catalog-snapshot", json={"snapshot": snapshot_token()})
        self.assertEqual((ok.status_code, ok.json()["status"]), (200, "stored"))
        forged = await self.client.post("/api/shop/p7/catalog-snapshot", json={"snapshot": snapshot_token(key=PARENT_KEY)})
        self.assertEqual((forged.status_code, forged.json()["error"]), (400, "p7_token_invalid"))
        wrong = await self.client.post("/api/shop/p7/catalog-snapshot", content="snapshot=x",
                                       headers={"Content-Type": "application/x-www-form-urlencoded"})
        self.assertEqual(wrong.status_code, 415)

    async def test_milestones_route_uses_the_trusted_country_header(self):
        await self.put(shop_milestones.MILESTONE_POLICY_KEY, MilestoneProofTests.POLICY)
        async with self.sessions() as db:
            db.add(CourseMiniAppProfile(user_id=1, current_streak=8, longest_streak=8, xp_total=0))
            await db.commit()
        outside = await self.post("/api/v3/pwa/shop/milestones", {}, **{"X-Client-Country": "UZ"})
        self.assertEqual(outside.json(), {"ok": True, "status": "region", "milestones": []})
        inside = await self.post("/api/v3/android/shop/milestones", {}, **{"X-Client-Country": "TJ"})
        self.assertEqual([item["milestone"] for item in inside.json()["milestones"]], ["streak:7"])


if __name__ == "__main__":
    unittest.main()
