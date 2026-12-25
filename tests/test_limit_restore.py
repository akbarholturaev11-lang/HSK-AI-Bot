"""One lesson back for a watched video: who gets which video, and when the lesson is given."""
import json
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.api.limit_restore import create_limit_restore_router
from app.api.miniapp_entitlements import create_miniapp_entitlements_router
from app.db.models.course_ad import CourseAdCreative, CourseAdView
from app.db.models.course_mistake import CourseMistake
from app.db.models.user import User
from app.repositories.bot_setting_repo import BotSettingRepository
from app.services import course_daily_window, limit_restore, pro_offer
from app.services.ad_placement_service import AdPlacementService
from app.services.course_ad_service import CourseAdService
from app.services.course_miniapp_profile_service import CourseMiniAppProfileService
from app.services.entitlements import actions as A
from app.services.entitlements.decision import LEGACY_LIMIT_ERROR
from app.services.entitlements.engine import EntitlementEngine
from app.services.limit_restore import LimitRestoreSettings, RestoreError, fit
from app.services.shop_catalog_snapshot import SNAPSHOT_KEY
from tests import test_admin_pwa_shop_p7_bridge as bridge
from tests import test_pro_offer_doors as doors

ON = {"enabled": True, "daily_cap": 1, "clients": ["miniapp", "pwa", "android"], "source": "shop", "region": "TJ"}
FIRST = "laklak:brush"
BRUSH, CARDS = "https://shop.example.test/p/brush", "https://shop.example.test/p/cards"


def product(ref, url, tags, **change):
    return {"ref": ref, "source": "laklak", "available": True, "url": url, "tags": tags,
            "titles": {"uz": None, "ru": ref, "tj": ref}, "video": film(ref), **change}


def film(ref, **change):
    return {"url": f"{bridge.SHOP_ORIGIN}/v/{ref}.mp4", "duration_seconds": 15, "languages": ["uz", "ru", "tj"], **change}


class RuleTests(unittest.TestCase):
    def test_a_product_suits_by_level_or_by_a_skill_the_learner_gets_wrong(self):
        self.assertEqual(fit(("hsk1",), level="hsk1", weak=set()), 1)
        self.assertEqual(fit(("hsk1", "writing"), level="hsk1", weak={"writing"}), 2)
        self.assertEqual(fit(("writing",), level="hsk4", weak={"writing"}), 2)
        self.assertEqual(fit(("hsk3", "writing"), level="hsk1", weak={"writing"}), 0)
        self.assertEqual(fit(("grammar",), level="hsk1", weak={"writing"}), 0)
        self.assertEqual(fit((), level="hsk1", weak={"writing"}), 0)

    def test_broken_settings_are_off(self):
        for raw in (None, "", "{", "[]", json.dumps({**ON, "daily_cap": 0}), json.dumps({**ON, "daily_cap": True}),
                    json.dumps({**ON, "clients": ["desktop"]}), json.dumps({**ON, "source": "any"}),
                    json.dumps({**ON, "region": "UZ"}), json.dumps({"enabled": True})):
            self.assertEqual(LimitRestoreSettings.from_raw(raw), LimitRestoreSettings(), raw)
        self.assertFalse(LimitRestoreSettings().enabled)
        self.assertEqual(LimitRestoreSettings.from_raw(json.dumps(ON)).storage_payload(), {**ON, "saved_at": None})


class RestoreTests(unittest.IsolatedAsyncioTestCase):
    headers = doors.OfferTransportTests.headers

    async def asyncSetUp(self):
        await doors.OfferTransportTests.asyncSetUp(self)
        await self.client.aclose()
        for key, value in vars(bridge.settings(SHOP_P7_COUNTRY_HEADER="X-Country")).items():
            if key.startswith("SHOP_P7_"):
                setattr(self.settings, key, value)
        app = FastAPI()
        for create in (create_limit_restore_router, create_miniapp_entitlements_router):
            app.include_router(create(session_factory=self.sessions, settings_obj=self.settings))
        self.client = AsyncClient(transport=ASGITransport(app=app), base_url=doors.ORIGIN)
        media = patch.object(CourseAdService, "ensure_media_available", AsyncMock(return_value=(True, False)))
        media.start()
        self.addCleanup(media.stop)
        self.now = datetime.now(timezone.utc)
        await self.save(**ON)
        await self.shop(product("brush", BRUSH, ["hsk1"]))

    async def asyncTearDown(self):
        await doors.OfferTransportTests.asyncTearDown(self)

    async def put(self, key, value):
        async with self.sessions() as session:
            await BotSettingRepository(session).set(key, json.dumps(value))
            await session.commit()

    async def save(self, **change):
        await self.put(limit_restore.LIMIT_RESTORE_KEY, {**ON, **change})

    async def shop(self, *offers, age_hours=1):
        await self.put(SNAPSHOT_KEY, {"revision": "r1", "offers": list(offers),
                                      "generated_at": int((self.now - timedelta(hours=age_hours)).timestamp())})

    async def add(self, ad_id, **change):
        async with self.sessions() as session:
            session.add(CourseAdCreative(**{
                "id": ad_id, "title": f"Video {ad_id}", "media_path": f"{ad_id}.mp4", "media_type": "video",
                "language": "all", "ad_type": "odiy", "placements": "limit_restore", "duration_seconds": 15,
                "is_active": True, **change}))
            await session.commit()

    async def video(self, *, client="pwa", country="TJ"):
        async with self.sessions() as session:
            found = await limit_restore.offer(session, await session.get(User, 1), self.settings,
                                              client=client, country=country)
        return found and found["id"]

    async def lesson(self, spend=False, ref=None):
        async with self.sessions() as session:
            engine, learner = EntitlementEngine(session), await session.get(User, 1)
            answer = await (engine.consume(learner, A.LESSON_START, ref=ref) if spend
                            else engine.check(learner, A.LESSON_START))
            await session.commit()
        return answer.allowed, answer.limit, answer.used

    async def post(self, host="pwa", **body):
        path = {"telegram": "", "pwa": "/pwa"}.get(host, "/android")
        response = await self.client.post(f"/api/v3{path}/limits/restore", json=body,
                                          headers={**self.headers(host), "X-Country": "TJ"})
        return response.status_code, response.json()

    async def wait(self, seconds):
        async with self.sessions() as session:
            for view in (await session.scalars(select(CourseAdView))).all():
                view.created_at -= timedelta(seconds=seconds)
            await session.commit()

    async def test_the_video_belongs_to_a_product_on_sale_that_suits_the_learner(self):
        self.assertEqual(await self.video(), FIRST)
        self.assertEqual([await self.video(country=place) for place in ("UZ", None)], [None, None])
        await self.save(region="all")
        self.assertEqual(await self.video(country=None), FIRST)
        for change in ({"available": False}, {"tags": ["hsk3"]}, {"tags": []}, {"source": "china_preorder"},
                       {"video": None}, {"video": film("brush", languages=["ru", "tj"])},
                       {"video": film("brush", url="https://other.example.test/v/brush.mp4")}):
            await self.shop({**product("brush", BRUSH, ["hsk1"]), **change})
            self.assertIsNone(await self.video(), change)
        await self.shop(product("brush", BRUSH, ["hsk1"]), age_hours=30)
        self.assertIsNone(await self.video(), "an old catalogue proves nothing")
        await self.shop(product("brush", BRUSH, ["hsk1"]))
        self.settings.SHOP_P7_ENABLED = False
        self.assertIsNone(await self.video(), "a closed bridge closes its videos")

    def place(self, headers):
        return limit_restore.phone_place(SimpleNamespace(headers=headers), self.settings, now=self.now)

    async def test_a_foreign_zone_under_a_hand_set_clock_is_corrected_by_the_shared_rule(self):
        def moscow(hours):
            at = self.now + timedelta(hours=hours)
            return {"X-HSK-Time-Zone": "Europe/Moscow", "X-Phone-Clock": str(int(at.timestamp() * 1000))}

        self.assertIsNone(self.place(moscow(2)), "the rule is closed")
        self.settings.LEARNER_ZONE_FIX_ENABLED = True
        self.assertEqual(self.place(moscow(2)), limit_restore.UTC_5)
        self.assertIsNone(self.place(moscow(0)), "Moscow with the right clock is Moscow")
        self.assertIsNone(self.place(moscow(3)))
        # A right zone under a wrong clock: the learner's own zone is not UTC+5 then.
        self.assertIsNone(self.place({**moscow(2), "X-HSK-Time-Zone": "Asia/Dushanbe"}))

    async def test_the_phones_zone_names_the_country_only_when_no_header_does(self):
        cases = [({"X-HSK-Time-Zone": "Asia/Dushanbe"}, "TJ"), ({"X-HSK-Time-Zone": "Etc/GMT-5"}, limit_restore.UTC_5),
                 ({"X-HSK-Time-Zone": "Asia/Dushanbe", "X-Country": "RU"}, "RU"),
                 ({"X-HSK-Time-Zone": "Asia/Tashkent"}, None), ({"X-HSK-Time-Zone": "Europe/Moscow"}, None),
                 ({"X-HSK-Time-Zone": "TJ"}, None), ({"X-HSK-Time-Zone": "../etc/passwd"}, None),
                 ({"X-HSK-Time-Zone": "America"}, None), ({}, None)]
        for headers, place in cases:
            self.assertEqual(self.place(headers), place, headers)
        # A bare UTC+5 is Uzbekistan as well: only a learner who reads Tajik is taken for Tajikistan.
        for language, video in (("uz", None), ("ru", None), ("tj", FIRST)):
            async with self.sessions() as session:
                (await session.get(User, 1)).language = language
                await session.commit()
            self.assertEqual(await self.video(country=limit_restore.UTC_5), video, language)

    async def test_the_learners_mistakes_choose_between_two_products(self):
        await self.shop(product("brush", BRUSH, ["hsk1"]), product("cards", CARDS, ["hsk1", "vocabulary"]))
        self.assertEqual(await self.video(), FIRST)
        async with self.sessions() as session:
            session.add(CourseMistake(user_id=1, mistake_key="k", category="word", source="lesson", prompt="p",
                                      correct_answer="a", last_seen_at=self.now))
            await session.commit()
        self.assertEqual(await self.video(), "laklak:cards")

    async def test_an_ordinary_video_only_when_the_owner_allows_it(self):
        await self.add(5, link_url=None)
        await self.add(6, link_url=None, media_type="photo")
        await self.add(7, link_url=None, placements="screen_center")
        self.assertIsNone(await self.video(country="UZ"))
        await self.save(source="shop_then_ads")
        self.assertEqual((await self.video(country="UZ"), await self.video()), ("ad:5", FIRST))
        async with self.sessions() as session:
            service = AdPlacementService(session)
            shown = {place: [ad.id for ad in await service.list_for_placement(place, language="uz", client="pwa")]
                     for place in ("screen_center", "lesson_end")}
        self.assertEqual(shown, {"screen_center": [7], "lesson_end": []})

    async def test_an_ordinary_video_gives_the_lesson_by_its_own_length(self):
        await self.save(source="shop_then_ads")
        await self.shop()
        await self.add(5, link_url="https://ad.example.test/", button_text="Open", duration_seconds=40)
        for ref in "ab":
            await self.lesson(True, ref)
        view = (await self.post(video="ad:5"))[1]["view_id"]
        await self.wait(30)
        self.assertEqual((await self.post(view_id=view))[1]["error"], "restore_too_early")
        await self.wait(10)
        self.assertEqual((await self.post(view_id=view))[0], 200)
        self.assertEqual(await self.lesson(), (True, 3, 2))
        async with self.sessions() as session:
            seen = await session.scalar(select(CourseAdView))
        self.assertEqual((seen.ad_id, seen.watched_seconds, seen.completed), (5, 40, True))

    async def test_switches_clients_and_plans(self):
        await self.save(clients=["android"])
        self.assertEqual((await self.video(), await self.video(client="android")), (None, FIRST))
        await self.save(enabled=False)
        self.assertIsNone(await self.video())
        await self.save()
        # While the limit window is open to testers only, the address gives the others nothing.
        self.settings.PRO_OFFER_DOORS, self.settings.PRO_OFFER_ALLOWLIST = "", "77"
        self.assertEqual((await self.post(video=FIRST))[0], 409)
        self.settings.PRO_OFFER_ALLOWLIST = "77,1"
        self.assertEqual((await self.post(video=FIRST))[0], 200)
        async with self.sessions() as session:
            learner = await session.get(User, 1)
            learner.status, learner.payment_status = "active", "approved"
            learner.end_date = self.now + timedelta(days=3)
            await session.commit()
        self.assertIsNone(await self.video())

    async def test_the_lesson_comes_back_once_and_only_after_the_video(self):
        self.assertEqual([await self.lesson(True, "a"), await self.lesson(True, "b")], [(True, 2, 1), (True, 2, 2)])
        self.assertEqual(await self.lesson(), (False, 2, 2))
        status, body = await self.post(video=FIRST)
        self.assertEqual(status, 200, body)
        view = body["view_id"]
        self.assertEqual(await self.post(view_id=view), (409, {"ok": False, "error": "restore_too_early"}))
        self.assertEqual(await self.lesson(), (False, 2, 2))
        # A viewing that was left is started again: the clock too, and no second row.
        await self.wait(20)
        self.assertEqual((await self.post(video=FIRST))[1]["view_id"], view)
        self.assertEqual((await self.post(view_id=view))[0], 409)
        await self.wait(15)
        self.assertEqual(await self.post(view_id=view), (200, {"ok": True}))
        self.assertEqual(await self.post(view_id=view), (200, {"ok": True}))  # the answer was lost on the way
        self.assertEqual(await self.lesson(), (True, 3, 2))
        self.assertEqual(await self.post("telegram", video=FIRST), (409, {"ok": False, "error": "restore_not_available"}))
        self.assertIsNone(await self.video())
        self.assertEqual(await self.lesson(True, "c"), (True, 3, 3))
        self.assertEqual(await self.lesson(True, "d"), (False, 3, 3))
        async with self.sessions() as session:
            stats = (await AdPlacementService(session).view_stats())["placements"]["limit_restore"]
        self.assertEqual(stats["pwa"], {"views": 1, "completed": 1})

    async def test_every_host_and_the_daily_number(self):
        await self.save(daily_cap=3)
        for host in ("telegram", "pwa", "direct"):
            status, body = await self.post(host, video=FIRST)
            self.assertEqual(status, 200, (host, body))
            await self.wait(15)
            self.assertEqual((await self.post(host, view_id=body["view_id"]))[0], 200, host)
        self.assertEqual((await self.post(video=FIRST))[0], 409)
        async with self.sessions() as session:
            self.assertEqual([view.client for view in await session.scalars(select(CourseAdView))],
                             ["miniapp", "pwa", "android"])

    async def test_a_wrong_or_foreign_request_gives_nothing(self):
        for body in ({}, {"video": FIRST, "view_id": 1}, {"video": 1}, {"video": "brush"},
                     {"video": FIRST, "watched_seconds": 99}):
            self.assertEqual((await self.post(**body))[0], 422, body)
        self.assertEqual((await self.post(video="ad:99"))[0], 409)
        self.assertEqual((await self.post(view_id=99))[0], 404)
        view = (await self.post(video=FIRST))[1]["view_id"]
        await self.wait(60)
        async with self.sessions() as session:
            session.add(User(id=2, telegram_id=1002, full_name="Other", language="uz", level="hsk1"))
            await session.flush()
            with self.assertRaises(RestoreError):
                await limit_restore.finish(session, await session.get(User, 2), view_id=view)
        self.assertEqual((await self.client.post("/api/v3/limits/restore", json={"video": FIRST})).status_code, 401)

    async def test_the_ordinary_ad_report_cannot_name_this_place(self):
        await self.add(5, link_url=None, placements="screen_center,limit_restore")
        async with self.sessions() as session:
            learner = await session.get(User, 1)
            for client in ("miniapp", "pwa", "android"):
                await AdPlacementService(session).record_view(
                    learner, placement="limit_restore", ad_id=5, watched_seconds=999, client=client)
            await session.commit()
            views = (await session.scalars(select(CourseAdView))).all()
            self.assertNotIn("limit_restore", {view.placement for view in views})
            self.assertEqual(await limit_restore.restored_today(session, learner, offset_minutes=0), 0)

    async def test_the_day_is_the_learners_own(self):
        async with self.sessions() as session:
            profile = await CourseMiniAppProfileService(session).get_or_create(1)
            profile.timezone_offset_minutes = 300
            start = course_daily_window.day_start(300)
            for created, done in ((start - timedelta(minutes=1), True), (start, False)):
                session.add(CourseAdView(ad_id=1, user_id=1, level="hsk1", lesson_order=0, placement="limit_restore",
                                         completed=done, created_at=created))
            await session.commit()
        self.assertEqual(await self.video(), FIRST)  # yesterday's lesson does not count today
        for ref in "ab":
            await self.lesson(True, ref)
        self.assertEqual(await self.lesson(), (False, 2, 2))
        async with self.sessions() as session:
            late = await session.scalar(select(CourseAdView).where(CourseAdView.completed.is_(False)))
            with self.assertRaises(RestoreError):  # began before midnight, ended after it: a new day has its own lessons
                await limit_restore.finish(session, await session.get(User, 1), view_id=late.id,
                                           now=start + timedelta(days=1, seconds=30))

    async def test_the_refused_lesson_carries_the_video(self):
        async def refused(host, **headers):
            response = await self.client.post(
                f"/api/v3{'/pwa' if host == 'pwa' else ''}/lesson/start", json={"lesson_id": 1},
                headers={**self.headers(host), **headers})
            return response.status_code, response.json().get("offer")

        for ref in "ab":
            await self.lesson(True, ref)
        for host in ("telegram", "pwa"):
            status, offer = await refused(host, **{"X-Country": "TJ"})
            self.assertEqual((status, offer["door"]), (403, "lesson_limit"))
            self.assertEqual(offer["video"], {
                "id": FIRST, "media_url": film("brush")["url"], "duration_seconds": 15, "link_url": BRUSH,
                "button_text": None})
            self.assertNotIn("video", (await refused(host))[1])  # an unknown place has no Shop
            self.assertEqual((await refused(host, **{"X-HSK-Time-Zone": "Asia/Dushanbe"}))[1]["video"], offer["video"])
        left = {"allowed": True, "error": None, "state": "FREE", "limit": 2, "remaining": 1, "reset_at": None}
        self.settings.PRO_OFFER_DOORS = "lesson_icon"
        async with self.sessions() as session:
            await pro_offer.attach_lessons(session, self.settings, await session.get(User, 1), left,
                                           client=pro_offer.PWA, country="TJ")
        self.assertNotIn("video", left["offer"])
        self.assertEqual(LEGACY_LIMIT_ERROR, "free_feature_limit_reached")


if __name__ == "__main__":
    unittest.main()
