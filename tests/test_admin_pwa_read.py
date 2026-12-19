"""Real-data bounded read projections and browser authorization (no demo rows)."""
import json
import unittest
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event

from app.admin_api.pwa_read import create_admin_pwa_read_router
from app.admin_api.pwa_sessions import ADMIN_PWA_COOKIE_NAME
from app.db.models.admin_pwa import AdminPwaSession
from app.db.models.admin_pwa_native_report import AdminPwaNativeReport
from app.db.models.ai_usage import AIUsageEvent
from app.db.models.bot_feedback import BotFeedback
from app.db.models.course_miniapp_event import CourseMiniAppEvent
from app.db.models.course_miniapp_profile import CourseMiniAppProfile
from app.db.models.course_progress import CourseProgress
from app.db.models.course_track_state import CourseTrackState
from app.db.models.desktop import DesktopDevice
from app.db.models.payment import Payment
from app.db.models.referral import Referral
from app.db.models.release_feedback import ReleaseFeedbackCampaign, ReleaseFeedbackResponse
from app.db.models.user import User
from app.db.models.user_client_presence import UserClientPresence
from tests import test_admin_pwa_payment_review as fixtures


class AdminPwaReadTests(fixtures.PaymentFixtures, unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.AdminPwaPaymentReviewTests.asyncSetUp
    asyncTearDown = fixtures.AdminPwaPaymentReviewTests.asyncTearDown

    async def post(self, path, body, *, cookie=fixtures.COOKIE, origin="https://hskai.app"):
        app=FastAPI()
        app.include_router(create_admin_pwa_read_router(settings_obj=self.settings, session_factory=self.sessions))
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://hskai.app",
                               headers={"origin":origin},
                               cookies={ADMIN_PWA_COOKIE_NAME:cookie} if cookie else {}) as client:
            return await client.post("/api/admin/v1/"+path, json=body)

    async def test_payment_list_owner_status_paging_and_no_file_reference(self):
        async with self.sessions() as db:
            payment=await db.get(Payment,self.payment_id)
            payment.user_telegram_id=2002
            db.add(Payment(user_id=2,amount=50,currency="TJS",plan_type="1_month",payment_status="approved"))
            db.add(Payment(user_id=2,amount=5,currency="USD",plan_type="10_days",payment_status="pending"))
            await db.commit()
        response=await self.post("payments/list",{"limit":1})
        self.assertEqual(response.status_code,200,response.text)
        data=response.json()
        self.assertEqual(len(data["items"]),1)
        self.assertEqual(data["items"][0]["currency"],"USD")
        self.assertNotIn("telegram_id",response.text)
        self.assertNotIn("screenshot_file_id",response.text)
        second=(await self.post("payments/list",{"before_id":data["next_before_id"]})).json()
        self.assertEqual(second["items"][0]["user_id"],1)
        self.assertTrue(second["items"][0]["has_receipt"])
        self.assertIsNone(second["next_before_id"])
        self.assertNotIn("synthetic-receipt",str(second))
        approved=(await self.post("payments/list",{"status":"approved"})).json()
        self.assertEqual(len(approved["items"]),1)
        self.assertEqual(approved["items"][0]["user_id"],2)
        for body in ({"status":"all"},{"limit":True},{"before_id":0},{"user_id":1}):
            self.assertEqual((await self.post("payments/list",body)).status_code,400)

    async def test_overall_canonical_population_dates_and_separate_currency_totals(self):
        now=datetime.now(timezone.utc)
        async with self.sessions() as db:
            db.add_all([
                Payment(user_id=1, amount=5, currency="USD", plan_type="1_month", payment_status="approved",
                        submitted_at=now-timedelta(days=40), reviewed_at=now),
                Payment(user_id=2, user_telegram_id=2002, amount=50, currency="TJS", plan_type="1_month",
                        payment_status="approved", reviewed_at=now),
                Payment(user_id=1, amount=99, currency="USD", plan_type="1_month", payment_status="approved",
                        submitted_at=now-timedelta(days=45), reviewed_at=now-timedelta(days=40)),
            ])
            await db.commit()
        response=await self.post("statistics", {"platform":"overall", "period":"weekly"})
        self.assertEqual(response.status_code, 200, response.text)
        data=response.json()
        self.assertEqual(data["metrics"]["users_total"], 3)
        self.assertEqual(data["metrics"]["payments_by_status"], {"approved":2,"rejected":0,"pending":1})
        self.assertEqual(data["metrics"]["approved_amounts_by_currency"],
                         [{"currency":"TJS","amount":50},{"currency":"USD","amount":5}])
        self.assertTrue(data["platform_counts_overlap"])
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertNotIn("set-cookie", response.headers)
        response=await self.post("statistics", {"period":"all_time"})
        self.assertEqual(response.json()["metrics"]["approved_amounts_by_currency"][1]["amount"], 104)
        self.assertIsNotNone(response.json()["scope"]["active_accounts_since"])

    async def test_user_pagination_and_numeric_query_are_canonical_only(self):
        ids=[]
        cursor=None
        while True:
            response=await self.post("users/search", {"limit":1,"before_id":cursor})
            self.assertEqual(response.status_code, 200, response.text)
            data=response.json()
            ids.extend(row["user_id"] for row in data["items"])
            cursor=data["next_before_id"]
            if cursor is None:
                break
        self.assertEqual(ids,[101,2,1])
        self.assertEqual((await self.post("users/search", {"query":"2002"})).json()["items"],[])
        data=(await self.post("users/search", {"query":"1"})).json()
        self.assertEqual(data["numeric_query_namespace"],"users.id")
        self.assertEqual(data["items"][0]["user_id"],1)
        self.assertIsNone(data["items"][0]["selected_plan_type"])
        self.assertTrue(data["items"][0]["has_pending_payment"])
        self.assertNotIn("telegram_id",data["items"][0])


    async def test_user_directory_exposes_registration_and_preferred_method_without_private_data(self):
        joined = datetime(2026, 5, 12, tzinfo=timezone.utc)
        async with self.sessions() as db:
            user = await db.get(User, 1)
            user.created_at = joined
            user.payment_method = "alipay"
            user.selected_plan_type = "1_month"
            await db.commit()
        response = await self.post("users/search", {"query": "1"})
        self.assertEqual(response.status_code, 200, response.text)
        row = response.json()["items"][0]
        self.assertEqual(row["created_at"], joined.isoformat())
        self.assertEqual(row["selected_payment_method"], "alipay")
        self.assertEqual(row["selected_plan_type"], "1_month")
        self.assertIsNone(row["last_approved_plan_type"])
        self.assertIn(row["access_state"], ("FREE", "TRIAL_ACTIVE", "PRO_ACTIVE", "EXPIRED", "TEMP_ACCESS", "BLOCKED"))
        self.assertNotIn("telegram_id", row)
        self.assertNotIn("screenshot_file_id", row)

    async def test_user_directory_falls_back_to_latest_approved_payment_only_for_active_pro(self):
        now = datetime.now(timezone.utc)
        async with self.sessions() as db:
            pro = await db.get(User, 2)
            pro.status = "active"
            pro.payment_status = "approved"
            pro.end_date = now + timedelta(days=25)
            pro.selected_plan_type = None
            pro.payment_method = None
            db.add_all([
                Payment(user_id=2, plan_type="10_days", payment_method="visa",
                        payment_status="approved", amount=29, currency="TJS"),
                Payment(user_id=2, plan_type="3_months", payment_method="alipay",
                        payment_status="approved", amount=179, currency="TJS"),
                Payment(user_id=2, plan_type="1_month", payment_method="wechat",
                        payment_status="rejected", amount=89, currency="TJS"),
                Payment(user_id=1, plan_type="1_month", payment_method="visa",
                        payment_status="approved", amount=89, currency="TJS"),
            ])
            await db.commit()
        response = await self.post("users/search", {"limit": 100})
        self.assertEqual(response.status_code, 200, response.text)
        by_id = {row["user_id"]: row for row in response.json()["items"]}
        self.assertEqual(by_id[2]["access_state"], "PRO_ACTIVE")
        self.assertIsNone(by_id[2]["selected_plan_type"])
        self.assertEqual(by_id[2]["last_approved_plan_type"], "3_months")
        self.assertEqual(by_id[2]["last_approved_payment_method"], "alipay")
        self.assertEqual(by_id[1]["access_state"], "FREE")
        self.assertIsNone(by_id[1]["last_approved_plan_type"])
        self.assertIsNone(by_id[1]["last_approved_payment_method"])
        self.assertNotIn("telegram_id", response.text)

    async def test_user_segments_use_server_filters_before_pagination(self):
        now = datetime.now(timezone.utc)
        async with self.sessions() as db:
            ordinary = await db.get(User, 1)
            ordinary.status = "free"
            ordinary.payment_status = "none"
            ordinary.last_active_at = now
            ordinary.payment_method = "alipay"
            ordinary.selected_plan_type = "10_days"
            paid = await db.get(User, 2)
            paid.status = "active"
            paid.payment_status = "approved"
            paid.end_date = now + timedelta(days=10)
            # ID 101 is the authenticated Admin PWA actor; blocking it here
            # would revoke the session and invalidate every subsequent read.
            db.add(User(id=105, full_name="Blocked", status="blocked",
                        bot_blocked_at=now - timedelta(hours=1)))
            db.add_all([
                User(id=102, full_name="Hot lead", status="free", payment_status="none",
                     last_active_at=now),
                User(id=103, full_name="Trial", status="trial", payment_status="none",
                     pro_trial_ends_at=now + timedelta(days=4)),
                User(id=104, full_name="Expired", status="expired", payment_status="approved",
                     end_date=now - timedelta(days=2)),
            ])
            await db.commit()

        async def matching(segment, **extra):
            response = await self.post("users/search", {"segment": segment, **extra})
            self.assertEqual(response.status_code, 200, response.text)
            return [row["user_id"] for row in response.json()["items"]]

        self.assertEqual(await matching("paid"), [2])
        self.assertEqual(await matching("trial"), [103])
        self.assertEqual(await matching("expired"), [104])
        self.assertEqual(await matching("blocked"), [105])
        self.assertEqual(await matching("bot_blocked"), [105])
        # The original Mini App hot-lead rule also includes trial-status users.
        self.assertEqual(await matching("wants_pay"), [103, 102])
        self.assertEqual(await matching("pending"), [1])
        self.assertEqual(await matching("free"), [102, 101, 1])
        self.assertEqual(await matching("free", limit=1), [102])
        self.assertEqual(await matching("free", limit=1, before_id=102), [101])
        self.assertEqual(await matching("free", limit=1, before_id=101), [1])
        self.assertEqual(await matching("free", query="102"), [102])
        self.assertIn(102, await matching("active_today"))
        self.assertEqual((await self.post("users/search", {"segment": "bogus"})).status_code, 400)

        profile = (await self.post("users/detail", {"user_id": 1})).json()
        self.assertEqual(profile["user"]["selected_plan_type"], "10_days")
        self.assertEqual(profile["user"]["selected_payment_method"], "alipay")

    async def test_filter_entitlements_match_canonical_access_matrix_and_real_pending_payments(self):
        """Regression: paid/trial/free/expired must agree with displayed access_state."""
        from app.services.entitlements import resolve_state

        now = datetime.now(timezone.utc)
        soon = now + timedelta(days=4)
        past = now - timedelta(days=4)
        users = [
            User(id=201, status="trial", payment_status="none"),  # Legacy trial = FREE
            User(id=202, status="free", payment_status="none",
                 pro_trial_ends_at=soon),  # Genuine Pro trial
            User(id=203, status="active", payment_status="approved", end_date=past),
            User(id=204, status="active", payment_status="approved", end_date=soon),
            User(id=205, status="active", payment_status="none", end_date=soon),  # Bonus
            User(id=206, status="expired", payment_status="approved", end_date=past,
                 pro_trial_ends_at=soon),  # Trial overrides legacy expiry
            User(id=207, status="blocked", payment_status="approved", end_date=soon,
                 pro_trial_ends_at=soon),  # Blocking overrides everything
            User(id=208, status="active", payment_status="approved", end_date=past,
                 pro_trial_ends_at=soon),
            User(id=209, status="free", payment_status="pending"),  # Stale account flag
            User(id=210, status="free", payment_status="none",
                 pro_trial_ends_at=soon, pro_trial_revoked_at=past),
            User(id=211, status="free", payment_status="none",
                 payment_preview_payment_id=87611, pro_trial_ends_at=soon),
            User(id=212, status="free", payment_status="none",
                 payment_preview_payment_id=87612),  # Temporary payment preview
            User(id=213, status=" active ", payment_status=" APPROVED ",
                 end_date=soon),  # Canonical classifier strips whitespace
            User(id=214, status="expired", payment_status="none", end_date=past,
                 payment_preview_payment_id=87614),  # Preview overrides expired
            User(id=215, status="active", payment_status="approved"),  # No end date
            User(id=216, status="free", payment_status="none",
                 last_active_at=now + timedelta(days=1)),  # Impossible future activity
        ]
        ids = {user.id for user in users}
        async with self.sessions() as db:
            db.add_all(users)
            db.add(Payment(user_id=210, payment_method="wechat", plan_type="10_days",
                           payment_status="pending", amount=5, currency="USD"))
            await db.commit()
            expected = {u.id: resolve_state(u, now=now) for u in users}

        # Server-side membership must agree with the canonical user access
        # classifier, including temporary access and legacy status values.
        for segment, access_state in (
            ("paid", "PRO_ACTIVE"), ("trial", "TRIAL_ACTIVE"),
            ("free", "FREE"), ("expired", "EXPIRED"), ("blocked", "BLOCKED"),
        ):
            response = await self.post("users/search", {"segment": segment, "limit": 100})
            self.assertEqual(response.status_code, 200, response.text)
            actual = {row["user_id"] for row in response.json()["items"] if row["user_id"] in ids}
            self.assertEqual(actual, {user_id for user_id, state in expected.items()
                                      if state == access_state}, segment)
            for row in response.json()["items"]:
                if row["user_id"] in ids:
                    self.assertEqual(row["access_state"], access_state, row)

        pending = (await self.post("users/search", {"segment": "pending", "limit": 100})).json()
        self.assertEqual({row["user_id"] for row in pending["items"] if row["user_id"] in ids},
                         {210}, "Only actual unreviewed receipts are pending")
        active = (await self.post("users/search", {"segment": "active_today", "limit": 100})).json()
        self.assertNotIn(216, {row["user_id"] for row in active["items"]},
                         "Future-dated activity must not be classified as today")
        hot = (await self.post("users/search", {"segment": "wants_pay", "limit": 100})).json()
        self.assertNotIn(216, {row["user_id"] for row in hot["items"]},
                         "Future-dated activity must not be a hot lead")
        all_rows = (await self.post("users/search", {"limit": 100})).json()["items"]
        by_id = {row["user_id"]: row for row in all_rows}
        self.assertFalse(by_id[209]["has_pending_payment"])
        self.assertTrue(by_id[210]["has_pending_payment"])
        self.assertEqual(by_id[205]["access_state"], "TEMP_ACCESS")
        self.assertEqual(by_id[205]["access_expires_at"], soon.isoformat())
        self.assertIsNone(by_id[212]["access_expires_at"],
                          "Receipt previews have no subscription end date")
        self.assertEqual(by_id[204]["access_expires_at"], soon.isoformat())
        self.assertIsNone(by_id[203]["access_expires_at"],
                          "Expired access must not claim an active entitlement")

    async def test_filter_search_limits_are_applied_before_pagination_and_no_stale_pending(self):
        now = datetime.now(timezone.utc)
        async with self.sessions() as db:
            db.add_all([User(id=301, full_name="Target 301", status="free",
                             last_active_at=now),
                        User(id=302, full_name="Target 302", status="free",
                             last_active_at=now),
                        User(id=303, full_name="Target 303", status="active",
                             payment_status="approved", end_date=now+timedelta(days=20)),
                        User(id=304, full_name="Target 304", status="free",
                             payment_status="pending")])
            await db.commit()
        first = (await self.post("users/search", {
            "segment": "free", "query": "Target", "limit": 1
        })).json()
        self.assertEqual([x["user_id"] for x in first["items"]], [304])
        self.assertEqual(first["next_before_id"], 304)
        second = (await self.post("users/search", {
            "segment": "free", "query": "Target", "limit": 1,
            "before_id": first["next_before_id"],
        })).json()
        self.assertEqual([x["user_id"] for x in second["items"]], [302])
        self.assertEqual([x["user_id"] for x in (await self.post("users/search", {
            "segment": "paid", "query": "Target"
        })).json()["items"]], [303])
        self.assertEqual((await self.post("users/search", {
            "segment": "pending", "query": "Target"
        })).json()["items"], [])

    async def test_activity_metrics_are_bounded_deduplicated_and_conversion_is_a_real_cohort(self):
        now = datetime.now(timezone.utc)
        old = now-timedelta(days=40)
        async with self.sessions() as db:
            (await db.get(User, 1)).created_at = now-timedelta(days=2)
            (await db.get(User, 1)).telegram_id = 1001
            for uid in (2, 101):
                (await db.get(User, uid)).created_at = old
            db.add(User(id=3, created_at=now-timedelta(days=1)))
            db.add(User(id=4, created_at=now+timedelta(days=1)))
            await db.flush()
            db.add_all([
                Payment(user_id=1, user_telegram_id=2002, amount=5, currency="USD", plan_type="1_month",
                        payment_status="approved", reviewed_at=now),
                Payment(user_id=None, user_telegram_id=1001, amount=5, currency="USD", plan_type="10_days",
                        payment_status="approved", submitted_at=now),
                Payment(user_id=2, amount=5, currency="USD", plan_type="1_month",
                        payment_status="approved", reviewed_at=now),
                Payment(user_id=3, amount=5, currency="USD", plan_type="hsk30_unlock",
                        payment_status="approved", reviewed_at=now),
                AIUsageEvent(source="qa", model="fixture", total_tokens=100, cost_usd=.01234567, created_at=now),
                AIUsageEvent(source="qa", model="fixture", total_tokens=20, cost_usd=0, created_at=now),
                AIUsageEvent(source="qa", model="fixture", total_tokens=999, cost_usd=9, created_at=old),
                AIUsageEvent(source="qa", model="fixture", cost_usd=999, created_at=now+timedelta(days=1)),
                CourseMiniAppEvent(user_id=1, telegram_id=2002, event_name="lesson_started", created_at=now),
                CourseMiniAppEvent(user_id=None, telegram_id=1001, event_name="book_lesson_completed", created_at=now),
                CourseMiniAppEvent(user_id=1, event_name="lesson_completed", created_at=now),
                CourseMiniAppEvent(user_id=1, event_name="android_lesson_completed", created_at=now),
                CourseMiniAppEvent(user_id=None, telegram_id=999, event_name="lesson_started", created_at=now),
                CourseMiniAppEvent(user_id=2, event_name="lesson_completed", created_at=old),
                CourseMiniAppEvent(user_id=2, event_name="lesson_started", created_at=now+timedelta(days=1)),
            ])
            await db.commit()
        data = (await self.post("statistics", {})).json()
        m = data["metrics"]
        self.assertEqual(m["new_accounts"], 2)
        self.assertEqual(m["ai_usage"], {"recorded_requests": 2, "tokens": 120, "estimated_cost_usd": .01234567})
        self.assertEqual(m["course_engagement"], {"engaged_accounts": 1, "started_accounts": 1,
                                                 "completed_accounts": 1, "unmatched_events": 1})
        self.assertEqual(m["registration_conversion"], {"registered_accounts": 2, "converted_accounts": 1, "percent": 50.0})
        self.assertIn("denominator", data["metric_definitions"]["registration_conversion"])
        self.assertNotIn("telegram_id", json.dumps(m))
        all_time = (await self.post("statistics", {"period": "all_time"})).json()["metrics"]
        self.assertAlmostEqual(all_time["ai_usage"]["estimated_cost_usd"], 9.01234567)
        self.assertEqual(all_time["course_engagement"]["completed_accounts"], 2)
        self.assertEqual(all_time["registration_conversion"]["registered_accounts"], 4)

    async def test_conversion_empty_registration_cohort_is_unknown_not_zero_percent(self):
        from sqlalchemy import update
        async with self.sessions() as db:
            await db.execute(update(User).values(created_at=datetime.now(timezone.utc)-timedelta(days=40)))
            await db.commit()
        result = (await self.post("statistics", {})).json()["metrics"]["registration_conversion"]
        self.assertEqual(result, {"registered_accounts": 0, "converted_accounts": 0, "percent": None})

    async def test_name_search_escapes_wildcards_and_pending_owner_precedence(self):
        async with self.sessions() as db:
            (await db.get(User,1)).full_name="100% match"
            (await db.get(User,2)).full_name="100X match"
            (await db.get(Payment,self.payment_id)).user_telegram_id=2002
            await db.commit()
        data=(await self.post("users/search", {"query":"%"})).json()
        self.assertEqual([row["user_id"] for row in data["items"]],[1])
        data=(await self.post("users/search", {"query":"2"})).json()
        self.assertFalse(data["items"][0]["has_pending_payment"])

    async def test_user_profile_ownership_progress_and_private_field_redaction(self):
        now = datetime.now(timezone.utc)
        async with self.sessions() as db:
            user = await db.get(User, 1)
            user.telegram_id = 1001
            user.status = "active"
            user.payment_status = "approved"
            user.end_date = now + timedelta(days=5)
            user.created_at = now - timedelta(days=2)
            # Stale transport metadata cannot steal canonical rows from user 1.
            (await db.get(Payment, self.payment_id)).user_telegram_id = 2002
            db.add_all([
                CourseProgress(user_id=1, level="HSK1", completed_lessons_count=7),
                CourseMiniAppProfile(user_id=1, current_streak=4, longest_streak=4,
                    timezone_offset_minutes=300, last_activity_date=(now + timedelta(hours=5)).date()),
                UserClientPresence(user_id=1, telegram_id=1001, surface="telegram_miniapp",
                    platform="ios", last_foreground_at=now - timedelta(minutes=1)),
                CourseTrackState(user_id=1, track="hsk30", level="HSK30_1",
                                 completed_lessons_count=3, unlocked_at=now),
                Referral(referrer_user_id=1, invited_user_id=2, referrer_telegram_id=2002,
                         status="active", counts_for_discount=True),
                DesktopDevice(id="private-device-id", user_id=1, telegram_id=2002, platform="android", app_version="qa",
                              installation_key_hash="private-installation-hash", last_seen_at=now),
                DesktopDevice(id="revoked-device", user_id=1, platform="android", app_version="qa",
                              installation_key_hash="private-revoked-hash", revoked_at=now),
                BotFeedback(user_id=1, telegram_id=2002, status="completed", disliked_text="private-text"),
            ])
            await db.commit()
        response = await self.post("users/detail", {"user_id": 1})
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        self.assertEqual(data["user"]["user_id"], 1)
        self.assertIsNotNone(data["user"]["access_expires_at"])
        self.assertEqual(data["user"]["lifecycle_state"], "new")
        self.assertEqual(data["user"]["course_streak"], 4)
        self.assertEqual(data["user"]["known_platforms"], ["android", "telegram_miniapp"])
        self.assertEqual(data["course"]["progress"]["completed_lessons"], 7)
        tracks = {row["track"]: row for row in data["course"]["tracks"]}
        self.assertEqual(tracks["hsk20"]["completed_lessons"], 7)
        self.assertTrue(tracks["hsk20"]["is_active"])
        self.assertEqual(tracks["hsk30"]["completed_lessons"], 3)
        self.assertEqual(data["referral"], {"invited_total": 1, "invited_active": 1, "discount_qualified": 1})
        self.assertEqual((data["devices"][0]["total"], data["devices"][0]["linked"]), (2, 1))
        self.assertEqual(data["feedback_counts"], {"bot": 1, "release": 0})
        self.assertEqual(data["payments"]["items"][0]["payment_id"], self.payment_id)
        for value in ("telegram_id", "installation_key_hash", "private-installation-hash",
                      "private-device-id", "private-text", "synthetic-receipt", "screenshot_file_id"):
            self.assertNotIn(value, response.text)
        other = (await self.post("users/detail", {"user_id": 2})).json()
        self.assertEqual(other["devices"], [])
        self.assertEqual(other["user"]["course_streak"], 0)
        self.assertEqual(other["user"]["known_platforms"], [])
        self.assertEqual(other["payments"]["items"], [])
        self.assertEqual(other["feedback_counts"]["bot"], 0)
        self.assertEqual(other["referral"]["invited_total"], 0)
        self.assertIsNone(other["course"]["progress"])
        self.assertEqual(response.headers["cache-control"], "no-store")

    async def test_profile_live_course_count_overrides_stale_active_track_snapshot(self):
        now = datetime.now(timezone.utc)
        async with self.sessions() as db:
            user = await db.get(User, 1)
            user.level = "nhsk1"
            db.add_all([
                CourseProgress(user_id=1, level="nhsk1", completed_lessons_count=2,
                               last_completed_at=now),
                CourseTrackState(user_id=1, track="hsk30", level="nhsk1",
                                 completed_lessons_count=0),
                CourseTrackState(user_id=1, track="hsk20", level="hsk2",
                                 completed_lessons_count=4),
            ])
            await db.commit()
        response = await self.post("users/detail", {"user_id": 1})
        self.assertEqual(response.status_code, 200, response.text)
        course = response.json()["course"]
        tracks = {row["track"]: row for row in course["tracks"]}
        self.assertEqual(course["progress"]["completed_lessons"], 2)
        self.assertEqual(tracks["hsk30"]["completed_lessons"], 2)
        self.assertTrue(tracks["hsk30"]["is_active"])
        self.assertEqual(tracks["hsk20"]["completed_lessons"], 4)
        self.assertFalse(tracks["hsk20"]["is_active"])

    async def test_profile_active_track_without_saved_row_is_not_hidden(self):
        async with self.sessions() as db:
            user = await db.get(User, 1)
            user.level = "nhsk1"
            db.add(CourseProgress(user_id=1, level="nhsk1", completed_lessons_count=2))
            await db.commit()
        course = (await self.post("users/detail", {"user_id": 1})).json()["course"]
        self.assertEqual(course["tracks"], [dict(track="hsk30", level="nhsk1",
                         completed_lessons=2, unlocked_at=None, is_active=True)])

    async def test_profile_pro_checkout_fallback_excludes_hsk30_and_flags_old_presence(self):
        now = datetime.now(timezone.utc)
        async with self.sessions() as db:
            user = await db.get(User, 1)
            # The canonical-only fixture has no Telegram identity by default;
            # Mini App presence requires a real linked Telegram account.
            user.telegram_id = 1001
            user.status, user.payment_status = "active", "approved"
            user.end_date, user.created_at = now + timedelta(days=10), now - timedelta(days=1)
            user.selected_plan_type, user.payment_method = None, None
            db.add_all([
                Payment(user_id=1, amount=90, currency="USD", plan_type="3_months",
                        payment_method="visa", payment_status="approved"),
                Payment(user_id=1, amount=10, currency="USD", plan_type="hsk30_unlock",
                        payment_method="alipay", payment_status="approved"),
                UserClientPresence(user_id=1, telegram_id=user.telegram_id,
                                   surface="telegram_miniapp", platform="android",
                                   first_seen_at=now-timedelta(days=5),
                                   last_foreground_at=now-timedelta(days=3)),
            ])
            await db.commit()
        response = await self.post("users/detail", {"user_id": 1})
        self.assertEqual(response.status_code, 200, response.text)
        profile = response.json()
        self.assertEqual(profile["user"]["selected_plan_type"], "3_months")
        self.assertEqual(profile["user"]["selected_payment_method"], "visa")
        self.assertEqual(profile["miniapp_presence"][0]["platform"], "android")
        self.assertTrue(profile["miniapp_presence"][0]["before_registration"])
        self.assertEqual(profile["user"]["known_platforms"], [])
        directory = (await self.post("users/search", {"query": "1"})).json()
        self.assertEqual(directory["items"][0]["last_approved_plan_type"], "3_months")
        self.assertEqual(directory["items"][0]["last_approved_payment_method"], "visa")

    async def test_user_payment_history_pages_and_legacy_identity_never_guesses_account_id(self):
        async with self.sessions() as db:
            db.add_all([
                Payment(user_id=None, user_telegram_id=2, amount=99, currency="USD", plan_type="1_month"),
                Payment(user_id=None, user_telegram_id=2002, amount=5, currency="USD", plan_type="1_month"),
                Payment(user_id=2, user_telegram_id=9001, amount=7, currency="TJS", plan_type="1_month"),
            ])
            await db.commit()
        first = (await self.post("users/payments", {"user_id": 2, "limit": 1})).json()
        self.assertEqual(first["items"][0]["amount"], 7)
        second = (await self.post("users/payments", {"user_id": 2, "limit": 1,
                                                   "before_id": first["next_before_id"]})).json()
        self.assertEqual(second["items"][0]["amount"], 5)
        self.assertIsNone(second["next_before_id"])
        for path in ("users/detail", "users/payments"):
            self.assertEqual((await self.post(path, {"user_id": 2002})).status_code, 404)
            for body in ({}, {"user_id": True}, {"user_id": "1"}, {"user_id": 0},
                         {"user_id": 1, "telegram_id": 2002}):
                self.assertEqual((await self.post(path, body)).status_code, 400)

    async def test_feedback_sources_keep_identity_campaign_and_attachment_boundaries(self):
        now=datetime.now(timezone.utc)
        async with self.sessions() as db:
            db.add(ReleaseFeedbackCampaign(id=1,title="synthetic QA campaign",send_at=now))
            await db.flush()
            db.add(ReleaseFeedbackResponse(campaign_id=1,user_telegram_id=2002,rating=4,
                comment_text="synthetic QA feedback",attachment_file_id="private-synthetic-file-reference"))
            db.add(BotFeedback(user_id=999,telegram_id=2002,status="completed",disliked_text="retained orphan",
                disliked_attachment_file_id="private-synthetic-file-reference"))
            db.add(BotFeedback(user_id=1,telegram_id=1001,status="completed",disliked_code="price"))
            await db.commit()
        release=await self.post("feedback/list", {"source":"release","user_id":2})
        self.assertEqual(release.status_code,200,release.text)
        item=release.json()["items"][0]
        self.assertEqual((item["campaign_id"],item["user_id"],item["rating"]),(1,2,4))
        self.assertTrue(item["has_attachment"])
        self.assertNotIn("private-synthetic-file-reference", release.text)
        bot=(await self.post("feedback/list", {"source":"bot","user_id":2})).json()
        self.assertEqual(bot["items"],[])
        bot=(await self.post("feedback/list", {"source":"bot","limit":1})).json()
        self.assertEqual(bot["items"][0]["user_id"],1)
        second=(await self.post("feedback/list", {"source":"bot","before_id":bot["next_before_id"]})).json()
        self.assertIsNone(second["items"][0]["user_id"])
        self.assertIn("android_bug_reports",second["unavailable_sources"])

    async def test_technical_error_events_are_separate_and_never_expose_diagnostics(self):
        from app.db.models.message import Message
        now = datetime.now(timezone.utc)
        private = "https://example.invalid/private?token=secret; stack=PASSWORD"
        async with self.sessions() as db:
            db.add_all([
                Message(user_id=1, role="assistant", content=private,
                        content_type="app_error_context", created_at=now),
                Message(user_id=1, role="user", content=private,
                        content_type="text", created_at=now),
                Message(user_id=2, role="assistant", content=private,
                        content_type="app_error_context", created_at=now-timedelta(days=31)),
            ])
            await db.commit()
        response=await self.post("inbox/list", {"source":"technical"})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(len(response.json()["items"]), 1)
        row=response.json()["items"][0]
        self.assertEqual((row["source"],row["user_id"],row["message"]),
                         ("technical",1,"Mini App technical error"))
        self.assertEqual(row["triage_priority"],"important")
        self.assertNotIn("PASSWORD",response.text)
        self.assertNotIn("example.invalid",response.text)
        count=await self.post("inbox/unread-count", {})
        self.assertEqual(count.status_code,200,count.text)
        self.assertGreaterEqual(count.json()["unread_count"],1)

    async def test_unified_inbox_canonical_identity_paging_privacy_and_history(self):
        now = datetime.now(timezone.utc).replace(microsecond=0)
        async with self.sessions() as db:
            db.add(ReleaseFeedbackCampaign(id=701, title="QA release", send_at=now))
            await db.flush()
            db.add_all([
                BotFeedback(user_id=1, telegram_id=1001, status="completed",
                            disliked_text="Bot issue", created_at=now, completed_at=now,
                            disliked_attachment_file_id="secret-file-id", disliked_attachment_type="photo"),
                BotFeedback(user_id=999, telegram_id=1001, status="completed",
                            disliked_text="Orphan bot", created_at=now-timedelta(seconds=1),
                            completed_at=now-timedelta(seconds=1),
                            disliked_attachment_file_id="secret-file-id", disliked_attachment_type="photo"),
                ReleaseFeedbackResponse(campaign_id=701, user_telegram_id=2002,
                    rating=3, comment_text="Release issue", completed_at=now,
                    attachment_file_id="secret-file-id", attachment_type="document"),
                AdminPwaNativeReport(user_id=2, deduplication_key="c"*64,
                    description="Native application crashed", app_version="4.2",
                    screen="practice", attachment_bytes=b"secret-JPEG-byte-sequence",
                    notification_state="failed", created_at=now, last_attempt_at=now,
                    expires_at=now+timedelta(days=30)),
                AdminPwaNativeReport(user_id=2, deduplication_key="d"*64,
                    description="Expired native data", app_version="4.1",
                    screen="home", attachment_bytes=None, notification_state="sent",
                    created_at=now-timedelta(days=31), last_attempt_at=now-timedelta(days=31),
                    expires_at=now-timedelta(days=1)),
            ])
            await db.commit()
        cursor = None
        items = []
        for _ in range(6):
            body = {"limit": 1}
            if cursor is not None:
                body["before"] = cursor
            response = await self.post("inbox/list", body)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.headers["cache-control"], "no-store")
            text_body = response.text
            self.assertNotIn("secret-JPEG-byte-sequence", text_body)
            self.assertNotIn("secret-file-id", text_body)
            self.assertNotIn("telegram_id", text_body)
            page = response.json()
            self.assertEqual(page["attachment_access"], "not_exposed")
            self.assertTrue(page["triage_available"])
            self.assertFalse(page["historical_android_reports_complete"])
            items += page["items"]
            cursor = page["next_before"]
            if cursor is None:
                break
        self.assertEqual(len(items), 5)
        self.assertEqual(sorted(row["source"] for row in items),
                         ["android", "bot", "bot", "payment", "release"])
        self.assertEqual(len({(row["source"],row["source_id"]) for row in items}), 5)
        groups = {name: [row for row in items if row["source"]==name]
                  for name in ("bot","release","android","payment")}
        self.assertEqual(sorted(row["user_id"] for row in groups["bot"] if row["user_id"] is not None), [1])
        self.assertEqual(groups["android"][0]["notification_delivery"], "failed")
        self.assertEqual(groups["android"][0]["screen"], "practice")
        self.assertEqual(groups["android"][0]["triage_priority"], "important")
        self.assertEqual(groups["payment"][0]["triage_priority"], "important")
        self.assertTrue(groups["payment"][0]["has_attachment"])
        self.assertIsNone(groups["payment"][0]["message"])
        self.assertTrue(groups["release"][0]["has_attachment"])
        self.assertTrue(groups["release"][0]["image_preview_available"])
        self.assertEqual({row["user_id"]: row["image_preview_available"] for row in groups["bot"]},
                         {1: True, None: False})
        self.assertNotIn("read_at", groups["bot"][0])
        user = (await self.post("inbox/list", {"user_id": 2})).json()["items"]
        self.assertEqual(sorted(row["source"] for row in user), ["android","release"])
        native = (await self.post("inbox/list", {"source": "android"})).json()["items"]
        self.assertEqual(len(native), 1)
        self.assertEqual(native[0]["message"], "Native application crashed")

    async def test_unified_inbox_search_is_recent_literal_and_never_exposes_payment_content(self):
        now = datetime.now(timezone.utc).replace(microsecond=0)
        async with self.sessions() as db:
            db.add_all([
                BotFeedback(user_id=1, telegram_id=1001, status="completed",
                            disliked_text="Practice 100%_failure observed", created_at=now, completed_at=now),
                BotFeedback(user_id=1, telegram_id=1001, status="completed",
                            disliked_text="Ancient 100%_failure", created_at=now-timedelta(days=45),
                            completed_at=now-timedelta(days=45)),
                AdminPwaNativeReport(user_id=2, deduplication_key="e"*64,
                    description="Practice 100%_failure screenshot", app_version="4.3",
                    screen="course", notification_state="sent", created_at=now,
                    last_attempt_at=now, expires_at=now+timedelta(days=30)),
            ])
            await db.commit()
        result = await self.post("inbox/list", {"search":"  100%_failure  ", "limit":1})
        self.assertEqual(result.status_code, 200, result.text)
        first = result.json()
        self.assertEqual(first["search_window_days"], 30)
        self.assertEqual(len(first["items"]), 1)
        self.assertIsNotNone(first["next_before"])
        second = (await self.post("inbox/list", {"search":"100%_failure",
                    "limit":1,"before":first["next_before"]})).json()
        self.assertEqual(len(second["items"]), 1)
        self.assertIsNone(second["next_before"])
        self.assertEqual({x["source"] for x in first["items"]+second["items"]},
                         {"bot", "android"})
        self.assertEqual((await self.post("inbox/list", {"search":"unrelated"})).json()["items"], [])
        self.assertEqual((await self.post("inbox/list", {"search":"100XXfailure"})).json()["items"], [])
        self.assertEqual((await self.post("inbox/list", {"source":"payment",
                    "search":str(self.payment_id).zfill(3)})).json()["items"][0]["source"], "payment")
        private = await self.post("inbox/list", {"search":"100%_failure"})
        self.assertNotIn("screenshot_file_id", private.text)
        self.assertNotIn("attachment_bytes", private.text)
        self.assertIsNone((await self.post("inbox/list", {})).json()["search_window_days"])

    async def test_unified_inbox_fails_closed_and_rejects_cursor_substitution(self):
        for body in ({"source": "unsafe"}, {"limit": 0}, {"limit": 51}, {"limit": True},
                     {"search": ""}, {"search":"  "}, {"search":"ab"}, {"search":"x"*81},
                     {"search":"bad\nvalue"}, {"search": 123},
                     {"user_id": "1"}, {"before": {"source": "bot", "source_id": 1}},
                     {"before": {"created_at": "2026-10-24T00:00:00",
                                 "source": "bot", "source_id": 1}},
                     {"before": {"created_at": "2026-10-24T00:00:00+00:00",
                                 "source": "outside", "source_id": 1}},
                     {"before": {"created_at": "2026-10-24T00:00:00+00:00",
                                 "source": "bot", "source_id": 1, "state": "hijacked"}},
                     {"sql": "SELECT * FROM users"}):
            result = await self.post("inbox/list", body)
            self.assertEqual(result.status_code, 400, (body, result.text))
        for cookie, origin, expected in ((None, "https://hskai.app", 401),
                                         ("T"*64, "https://hskai.app", 401),
                                         (fixtures.COOKIE, "https://evil.example", 403)):
            self.assertEqual((await self.post("inbox/list", {}, cookie=cookie,
                                              origin=origin)).status_code, expected)
        self.settings.ADMIN_PWA_ENABLED = False
        self.assertEqual((await self.post("inbox/list", {})).status_code, 404)
        self.settings.ADMIN_PWA_ENABLED = True
        await self.change(AdminPwaSession, revoked_at=datetime.now(timezone.utc))
        self.assertEqual((await self.post("inbox/list", {})).status_code, 401)

    async def test_native_platforms_reuse_real_services_without_summing_overlapping_users(self):
        now=datetime.now(timezone.utc)
        async with self.sessions() as db:
            db.add(DesktopDevice(id="qa-android-device",user_id=1,platform="android",
                installation_key_hash="f"*64,app_version="1.0.0",first_open_at=now))
            for platform in ("macos","windows"):
                db.add(CourseMiniAppEvent(user_id=1,event_name="desktop_app_opened",source="desktop",
                    payload_json=json.dumps({"platform":platform,"device_id":platform}),created_at=now))
            db.add(CourseMiniAppEvent(user_id=1,event_name="android_app_opened",source="android",
                payload_json=json.dumps({"device_id":"qa-android-device"}),created_at=now))
            await db.commit()
        for platform in ("macos","windows"):
            response=await self.post("statistics", {"platform":platform,"period":"weekly"})
            self.assertEqual(response.status_code,200,response.text)
            self.assertEqual(response.json()["metrics"]["active_users_30d"],1)
            self.assertFalse(response.json()["scope"]["period_filter_applied"])
        response=await self.post("statistics", {"platform":"android"})
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()["metrics"]["registry"]["installed_users"],1)
        self.assertEqual(response.json()["metrics"]["active"]["mau"],1)
        self.assertEqual((await self.post("statistics",{})).json()["metrics"]["users_total"],3)

    async def test_unmeasured_platforms_are_unavailable_instead_of_fake_zero(self):
        response=await self.post("statistics",{"platform":"telegram"})
        self.assertFalse(response.json()["available"])
        self.assertIsNone(response.json()["metrics"])

    async def test_iphone_pwa_reports_only_the_measured_telegram_handoff(self):
        from app.db.models.course_miniapp_event import CourseMiniAppEvent
        old=datetime.now(timezone.utc)-timedelta(days=40)
        async with self.sessions() as db:
            db.add_all([
                CourseMiniAppEvent(telegram_id=1001,user_id=1,event_name="pwa_handoff_issued",source="miniapp_profile",dedupe_key="i1"),
                CourseMiniAppEvent(telegram_id=1001,user_id=1,event_name="pwa_handoff_issued",source="miniapp_profile",dedupe_key="i2"),
                CourseMiniAppEvent(telegram_id=1001,user_id=1,event_name="pwa_handoff_completed",source="pwa_handoff",dedupe_key="c1"),
                CourseMiniAppEvent(telegram_id=1001,user_id=1,event_name="pwa_handoff_issued",source="miniapp_profile",dedupe_key="i0",created_at=old),
                CourseMiniAppEvent(telegram_id=1001,user_id=1,event_name="desktop_promo_seen",source="home_prompt",dedupe_key="s1")])
            await db.commit()
        data=(await self.post("statistics",{"platform":"iphone_pwa","period":"monthly"})).json()
        self.assertTrue(data["available"])
        self.assertEqual(data["scope"]["install_and_activity"],"not_instrumented")
        self.assertEqual(data["metrics"],{"telegram_handoff":{
            "issued":{"users":1,"events":2},"completed":{"users":1,"events":1}}})
        all_time=(await self.post("statistics",{"platform":"iphone_pwa","period":"all_time"})).json()
        self.assertEqual(all_time["metrics"]["telegram_handoff"]["issued"],{"users":1,"events":3})

    async def test_flag_csrf_cookie_revocation_and_strict_bounds(self):
        paths=(("payments/list",{}),("statistics",{}),("users/search",{}),("feedback/list",{"source":"bot"}),
               ("users/detail",{"user_id":1}),("users/payments",{"user_id":1}),("inbox/list",{}))
        for path,body in paths:
            self.assertEqual((await self.post(path,body,cookie=None)).status_code,401)
            self.assertEqual((await self.post(path,body,cookie="T"*64)).status_code,401)
            self.assertEqual((await self.post(path,body,origin="https://evil.example")).status_code,403)
            self.settings.ADMIN_PWA_ENABLED=False
            self.assertEqual((await self.post(path,body)).status_code,404)
            self.settings.ADMIN_PWA_ENABLED=True
        for path,body in (("users/search",{"limit":101}),("users/search",{"limit":True}),
                          ("users/search",{"query":"x"*81}),("users/search",{"before_id":"1"}),
                          ("statistics",{"period":"daily"}),("statistics",{"platform":"other"}),
                          ("feedback/list",{"source":"android"}),("feedback/list",{"source":"bot","sql":"select 1"})):
            self.assertEqual((await self.post(path,body)).status_code,400)
        await self.change(AdminPwaSession,revoked_at=datetime.now(timezone.utc))
        for path,body in paths:
            self.assertEqual((await self.post(path,body)).status_code,401)

    async def test_projection_sql_never_writes_and_routes_are_mounted(self):
        statements=[]
        def observe(conn,cursor,statement,parameters,context,many):
            statements.append(statement.lstrip().split()[0].upper())
        event.listen(self.engine.sync_engine,"before_cursor_execute",observe)
        try:
            for path,body in (("statistics",{}),("users/search",{}),("feedback/list",{"source":"bot"}),
                              ("users/detail",{"user_id":1}),("users/payments",{"user_id":1}),("inbox/list",{})):
                response=await self.post(path,body)
                self.assertEqual(response.status_code,200,response.text)
        finally:
            event.remove(self.engine.sync_engine,"before_cursor_execute",observe)
        self.assertTrue(statements)
        self.assertTrue(all(value=="SELECT" for value in statements),statements)
        from tests.test_main_imports import MainModuleImportTests
        main=MainModuleImportTests._import_main()
        paths=MainModuleImportTests._paths(main.app.routes)
        for path in ("statistics","users/search","feedback/list","inbox/list","users/detail","users/payments"):
            self.assertIn("/api/admin/v1/"+path,paths)
