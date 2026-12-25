"""The owner's settings for the video that gives a lesson back: strict, signed and off by default."""
import json
import unittest

from pydantic import ValidationError
from sqlalchemy import select

from app.admin_api import pwa_marketing as marketing
from app.db.models.admin_pwa_command import AdminPwaCommandAudit
from app.db.models.bot_setting import BotSetting
from app.services.limit_restore import LIMIT_RESTORE_KEY, LimitRestoreSettings
from tests import test_admin_pwa_marketing as marketing_tests
from tests import test_admin_pwa_payment_review as fixtures

CHANGE = {"kind": "limit_restore", "enabled": True, "daily_cap": 2, "clients": ["android", "pwa"],
          "source": "shop_then_ads", "region": "all"}


class LimitRestoreAdminTests(fixtures.PaymentFixtures, unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.AdminPwaPaymentReviewTests.asyncSetUp
    asyncTearDown = fixtures.AdminPwaPaymentReviewTests.asyncTearDown
    prepare_marketing = marketing_tests.AdminPwaMarketingTests.prepare_marketing
    proof_marketing = marketing_tests.AdminPwaMarketingTests.proof_marketing
    execute_marketing = marketing_tests.AdminPwaMarketingTests.execute_marketing

    async def read(self):
        async with self.sessions() as db:
            return (await marketing.read_marketing(db, session_cookie=fixtures.COOKIE,
                request=marketing.MarketingReadRequest(), settings_obj=self.settings))["limit_restore"]

    async def test_the_settings_are_off_until_a_signed_command_saves_them(self):
        value = await self.read()
        self.assertEqual({key: value[key] for key in ("enabled", "daily_cap", "clients", "source", "region")}, {
            "enabled": False, "daily_cap": 1, "clients": ["miniapp", "pwa", "android"], "source": "shop",
            "region": "TJ"})
        command = await self.prepare_marketing(CHANGE)
        result = await self.execute_marketing(command, await self.proof_marketing(command, signed=True))
        self.assertTrue(result["result"]["enabled"])
        value = await self.read()
        self.assertEqual((value["daily_cap"], value["clients"], value["region"]), (2, ["pwa", "android"], "all"))
        async with self.sessions() as db:
            stored = await db.scalar(select(BotSetting.value).where(BotSetting.key == LIMIT_RESTORE_KEY))
            audits = (await db.scalars(select(AdminPwaCommandAudit.target))).all()
        self.assertEqual(LimitRestoreSettings.from_raw(stored).source, "shop_then_ads")
        self.assertEqual(json.loads(stored)["saved_at"], value["saved_at"])
        self.assertEqual(audits, ["limit_restore"])

    def test_wrong_values_are_refused(self):
        for change in ({"daily_cap": 0}, {"daily_cap": 6}, {"daily_cap": "1"}, {"enabled": 1}, {"clients": []},
                       {"clients": ["pwa", "pwa"]}, {"clients": ["desktop"]}, {"source": "ads"}, {"region": "UZ"},
                       {"extra": 1}):
            with self.assertRaises(ValidationError, msg=change):
                marketing.PrepareMarketing.model_validate({"change": {**CHANGE, **change}})

    def test_the_limit_window_takes_a_video_and_the_shops_own_stay_in_the_shop(self):
        video = {"kind": "course_ad_create", "language": "uz", "copies": {
            "uz": {"title": "T", "button_text": "B"}, "ru": None, "tj": None}, "ad_type": "odiy",
            "placements": ["limit_restore", "screen_center"], "target_clients": None, "duration_seconds": 15,
            "link_url": None, "is_active": True, "media_type": "video", "media_sha256": "a" * 64, "media_size": 1000}
        marketing.PrepareMarketing.model_validate({"change": video})
        for change in ({"media_type": "photo"}, {"ad_type": "shop"}):
            with self.assertRaises(ValidationError, msg=change):
                marketing.PrepareMarketing.model_validate({"change": {**video, **change}})


if __name__ == "__main__":
    unittest.main()
