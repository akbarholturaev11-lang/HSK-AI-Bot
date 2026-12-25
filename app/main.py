import asyncio
import contextlib
import logging
from pathlib import Path
import os
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from html import escape as html_escape

from aiogram import Bot
from aiogram.types import BufferedInputFile, FSInputFile
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import defer
from starlette.middleware.gzip import GZipMiddleware

from app.api.public_site import (
    create_public_site_router,
    legacy_public_site_redirect,
    record_attributed_source_visit,
    record_event,
)
from app.config import settings
from app.services.admin_payment_review_service import (
    PaymentReviewError, lock_pending_payment, review_locked_payment,
)
from app.admin_api.pwa_bootstrap import create_admin_pwa_bootstrap_router
from app.admin_api.pwa_google_transport import create_admin_pwa_google_router
from app.admin_api.pwa_enrollment_transport import create_admin_pwa_completion_router
from app.admin_api.pwa_webauthn_transport import create_admin_pwa_webauthn_router
from app.admin_api.pwa_passkey_management import create_admin_pwa_passkey_management_router
from app.admin_api.pwa_webauthn_login_transport import create_admin_pwa_passkey_login_router
from app.admin_api.pwa_step_up_transport import create_admin_pwa_step_up_router
from app.admin_api.pwa_shop_bridge import create_admin_pwa_shop_bridge_router
from app.admin_api.pwa_payment_review_transport import create_admin_pwa_payment_review_router
from app.admin_api.pwa_payment_outbox import dispatch_payment_review
from app.admin_api.pwa_analytics_cache import AdminPwaAnalyticsReader
from app.admin_api.pwa_read import create_admin_pwa_read_router
from app.admin_api.pwa_feedback_analytics import create_admin_pwa_feedback_analytics_router
from app.admin_api.pwa_feedback_cache import AdminPwaFeedbackReader
from app.admin_api.pwa_access_grants import create_admin_pwa_access_grant_router
from app.admin_api.pwa_inbox_triage import create_admin_pwa_inbox_triage_router
from app.admin_api.pwa_inbox_attachments import create_admin_pwa_inbox_attachment_router
from app.admin_api.pwa_push import create_admin_pwa_push_router
from app.services.admin_pwa_push_dispatch import dispatch_batch, sender_config
from app.services.learner_pwa_push import (
    dispatch_batch as dispatch_learner_pwa_push_batch,
    sender_config as learner_pwa_sender_config,
)
from app.admin_api.pwa_statistics_cache import AdminPwaStatisticsReader
from app.admin_api.pwa_manual_aggregate_refresh import create_manual_aggregate_refresh_router
from app.admin_api.pwa_mcp_http import create_admin_pwa_mcp_http_router
from app.admin_api.pwa_mcp_consent_transport import create_admin_pwa_mcp_consent_router
from app.admin_api.pwa_mcp_management import create_admin_pwa_mcp_management_router
from app.admin_api.pwa_course_access import create_admin_pwa_course_access_router
from app.admin_api.pwa_hsk30_settings import create_admin_pwa_hsk30_settings_router
from app.admin_api.pwa_limits import create_admin_pwa_limits_router
from app.admin_api.pwa_subscription_prices import create_admin_pwa_subscription_prices_router
from app.admin_api.pwa_payment_qr import create_admin_pwa_payment_qr_router
from app.admin_api.pwa_settings import create_admin_pwa_settings_router
from app.admin_api.pwa_marketing import create_admin_pwa_marketing_router
from app.admin_api.pwa_user_management import create_admin_pwa_user_management_router
from app.admin_api.pwa_channels import create_admin_pwa_channels_router
from app.admin_api.pwa_campaign_schedule import create_due_campaign_poller
from app.admin_api.pwa_outbound import create_admin_pwa_outbound_router, create_message_drainer
from app.admin_api.pwa_campaigns import create_admin_pwa_campaigns_router
from app.admin_api.pwa_campaign_assets import create_admin_pwa_campaign_assets_router
from app.admin_api.pwa_payout_completion import create_admin_pwa_payout_completion_router
from app.admin_api.pwa_payment_reconciliation import create_admin_pwa_payment_reconciliation_router
from app.admin_api.pwa_partner_payouts import create_admin_pwa_partner_payouts_router
from app.admin_api.pwa_partners import create_admin_pwa_partners_router
from app.admin_api.pwa_notifications import create_admin_pwa_notifications_router
from app.admin_api.pwa_portfolio import create_admin_pwa_portfolio_router
from app.admin_api.pwa_payment_receipts import create_admin_pwa_receipt_router, download_receipt_image
from app.api.android_auth import create_android_auth_router
from app.api.course_tracks import create_course_tracks_router
from app.api.android_course import create_android_course_router
from app.api.android_events import create_android_events_router
from app.api.android_features import create_android_features_router
from app.api.android_live_voice import create_android_live_voice_router
from app.services.android_live_voice_service import live_voice_available
from app.api.android_assistant import create_android_assistant_router
from app.api.desktop_auth import create_desktop_auth_router
from app.api.native_oauth import create_native_oauth_router
from app.api.account_deletion import create_account_deletion_router, notify_deletion_request
from app.services.account_deletion_service import AccountDeletionService
from app.api.desktop_course import create_desktop_course_router
from app.api.desktop_download import create_desktop_download_router
from app.api.desktop_subscription import create_desktop_subscription_router
from app.api.desktop_practice import create_desktop_practice_router
from app.api.admin_entitlements import create_admin_entitlements_router
from app.api.limit_restore import create_limit_restore_router
from app.api.miniapp_ads import create_miniapp_ads_router
from app.api.miniapp_entitlements import (
    COURSE_AD_GATE_FEATURES,
    COURSE_DAILY_GATE_FEATURES,
    create_miniapp_entitlements_router,
)
from app.services.ad_placement_service import (
    AdPlacementService,
    normalize_placements as normalize_ad_placements,
)
from app.services.entitlements.limits_config import LimitConfigService
from app.services.miniapp_hint_service import MiniAppHintService
from app.services.pro_trial_service import ProTrialService
from app.services.trial_reminder_service import TrialReminderService
from app.services.entitlements.shadow import EntitlementShadowService
from app.api.miniapp_practice import create_miniapp_practice_router
from app.api.course_adaptive import create_course_adaptive_router
from app.api.shop_learner import create_shop_learner_router
from app.api.course_exercise_receipts import create_course_exercise_receipts_router
from app.api.course_friends import create_course_friends_router
from app.api.course_quests import create_course_quests_router
from app.api.friend_link import create_friend_link_router
from app.services.course_friends_service import add_rating_refs, is_open as friends_open
from app.api.miniapp_preferences import create_miniapp_preferences_router
from app.api.desktop_rating import challenge_ref, create_desktop_rating_router, rows_without_ids, visible_row
from app.api.desktop_referral import create_desktop_referral_router
from app.api.desktop_update import create_desktop_update_router
from app.api.android_update import create_android_update_router
from app.api.android_push import create_android_push_router
from app.api.smart_reminder import create_smart_reminder_router
from app.services.smart_reminder_shadow_worker import SmartReminderShadowWorker
from app.services.monitoring.loop_watchdog import LoopWatchdog
from app.services.smart_reminder_followup import SmartReminderFollowupShadow
from app.services.smart_reminder_runtime import registered_runtime, android_delivery, build_rules_runtime
from app.services.smart_reminder_analysis import SmartReminderAnalysisObserver
from app.api.app_downloads import create_app_downloads_router
from app.public_site.app_downloads_render import (
    downloads_section,
    download_pwa_href,
    structured_data as app_downloads_structured_data,
)
from app.public_site.render import attribution, public_origin
from app.services.app_downloads_service import app_download_status
from app.api.desktop_voice import create_desktop_voice_router
from app.bot.create_bot import create_bot
from app.db.session import async_session_maker, engine, init_db
from app.db.models.user import User
from app.db.models.payment import Payment
from app.db.models.referral import Referral
from app.repositories.referral_repo import referral_owner_clause
from app.db.models.bot_feedback import BotFeedback
from app.db.models.release_feedback import ReleaseFeedbackDelivery
from app.db.models.ai_usage import AIUsageBudget
from app.db.models.course_lessons import CourseLesson
from app.db.models.notification_template import NotificationTemplate  # noqa: F401 (register table)
from app.db.models.course_ad import CourseAdCreative, CourseAdView  # noqa: F401 (register tables)
from app.db.models.conversion_funnel_event import ConversionFunnelEvent
from app.db.models.course_miniapp_event import CourseMiniAppEvent
from app.db.models.course_miniapp_profile import CourseMiniAppProfile
from app.db.models.course_track_state import CourseTrackState
from app.db.models.bot_reachability_event import BotReachabilityEvent
from app.services.course_seed_service import CourseSeedService
from app.services.notification_template_service import (
    MOTIVATION_KEYS,
    NotificationTemplateService,
)
from app.services.motivation_reminder_service import (
    MEDIA_ROOT as NOTIFICATION_MEDIA_ROOT,
    MotivationReminderService,
)
from app.services.access_service import AccessService
from app.services.bot_block_status_service import BotBlockStatusService
from app.services.bot_block_cause_service import BotBlockCauseService
from app.services.gemini_switch_announcement_service import announce_if_needed
from app.services.daily_reset_service import DailyResetService
from app.services.expiry_reminder_service import ExpiryReminderService
from app.services.course_reminder_service import CourseReminderService
from app.services.bot_feedback_service import BotFeedbackService
from app.services.subscription_churn_service import SubscriptionChurnService
from app.services.ad_campaign_service import AdCampaignService
from app.services.release_feedback_service import ReleaseFeedbackService
from app.services.discount_notification_service import DiscountNotificationService
from app.services.discount_translation_service import DiscountTranslationService
from app.services.partner_service import PartnerService
from app.services.app_error_context_service import AppErrorContextService
from app.services.course_miniapp_result_service import CourseMiniAppResultService
from app.services.course_miniapp_lesson_service import CourseMiniAppLessonService
from app.services.conversion_funnel_service import ConversionFunnelService
from app.services.onboarding_tip_service import OnboardingTipService
from app.services.study_miniapp_service import StudyMiniAppService
from app.services.course_miniapp_analytics_service import CourseMiniAppAnalyticsService
from app.services.app_promo_decision_service import AppPromoDecisionService
from app.services.user_device_inventory_service import UserDeviceInventoryService
from app.services.course_notification_service import CourseNotificationService
from app.services import pro_offer
from app.services.limit_restore import phone_place
from app.services.entitlements.lesson_access import LessonAccessService
from app.services.entitlements.state import EntitlementState, access_expires_at, resolve_state
from app.services.android_analytics_service import AndroidAnalyticsService
from app.services.android_release_service import AndroidReleaseService
from app.services.android_realtime_push_service import AndroidRealtimePushService
from app.services.notification_delivery_service import (
    DELIVERED as NOTICE_DELIVERED,
    NotificationDeliveryService,
    TelegramNotice,
)
from app.services.desktop_analytics_service import DesktopAnalyticsService
from app.services.desktop_auth_service import DesktopAuthService
from app.api.pwa_auth import create_pwa_auth_router, miniapp_course_response
from app.api.shop_customer_auth import create_shop_customer_router
from app.api.lava_checkout import attach_lava_block, create_lava_router
from app.admin_api.pwa_lava import create_admin_pwa_lava_router
from app.services.lava.events import LavaRuntime
from app.services.lava.notify import LavaNotifier
from app.services.lava.reconcile import LavaReconcileWorker
from app.services.desktop_release_manifest_service import (
    resolve_desktop_latest_versions,
)
from app.services.course_miniapp_lesson_flow_service import CourseMiniAppLessonFlowService
from app.services.course_miniapp_onboarding_service import CourseMiniAppOnboardingService
from app.services.course_track_service import CourseTrackService
from app.services.course_miniapp_practice_service import CourseMiniAppPracticeService
from app.services.course_mistake_service import CourseMistakeService
from app.services.course_lesson_mistake_material_service import (
    CourseLessonMistakeMaterialError,
    CourseLessonMistakeMaterialService,
)
from app.services.course_hsk_exam_service import CourseHskExamService
from app.services.course_lesson_completion_proof import verify_lesson_completion_proof
from app.services.course_lesson_start_grant import has_recent_authorized_lesson_start
from app.services.course_gamification_service import CourseGamificationService
from app.services.course_challenge_service import CourseChallengeService
from app.services.course_miniapp_access_service import (
    CourseMiniAppAccessService,
)
from app.services.course_access_policy_service import (
    CourseAccessPolicyService,
)
from app.services.course_sales_experiment_service import (
    SALES_EXPERIMENT_CLIENT_EVENTS,
    CourseSalesExperimentService,
)
from app.services.course_ad_translation_service import (
    CourseAdTranslationError,
    CourseAdTranslationService,
)
from app.services.course_ad_service import (
    COURSE_AD_MEDIA_ROOT,
    CourseAdService,
)
from app.services.course_ad_media import (
    COURSE_AD_MAX_UPLOAD_BYTES,
    CourseAdVideoError,
    prepare_course_ad_image_file,
    prepare_course_ad_video_file,
)
from app.services.referral_service import ReferralService, REFERRAL_TRIAL_REQUIRED_ACTIVE
from app.services.ai_usage_budget_service import REFERRAL_TRIAL_PLAN_TYPE
from app.services.payment_notify_service import PaymentNotifyService
from app.services.hsk30_unlock_service import (
    HSK30_UNLOCK_PLAN_TYPE,
    Hsk30UnlockService,
)
from app.services.hsk30_feature_service import Hsk30FeatureService
from app.services.admin_hsk30_analytics_service import AdminHsk30AnalyticsService
from app.services.portfolio_service import PortfolioService
from app.services.required_channel_service import RequiredChannelService
from app.services.subscription_service import (
    PLAN_DURATIONS,
    SubscriptionService,
    normalize_manual_subscription_days,
)
from app.services.payment_review_preview_service import PaymentReviewPreviewService
from app.services.account_identity import owner_clause
from app.services.subscription_price_service import PAYMENT_METHODS, PLANS, SubscriptionPriceService
from app.services.subscription_currency_service import format_subscription_price
from app.services.subscription_miniapp_service import SubscriptionMiniAppService
from app.services.subscription_miniapp_service import PAYMENT_DETAILS_ALIF_KEY, PAYMENT_DETAILS_KEY
from app.services.subscription_entry_analytics_service import SubscriptionEntryAnalyticsService
from app.services.public_site_analytics_service import PublicSiteAnalyticsService
from app.services.admin_miniapp_service import (
    HOT_LEAD_ACTIVITY_WINDOW,
    AdminMiniAppService,
    admin_miniapp_today_start,
    is_admin_active_today,
    is_admin_hot_lead,
)
from app.services.admin_finance_stats_service import AdminFinanceStatsService
from app.services.admin_broadcast_service import (
    AdminBroadcastService,
    parse_broadcast_filters,
    parse_button_config,
)
from app.services.payment_qr_code_service import (
    HSK30_UNLOCK_QR_SCOPE,
    PaymentQrCodeService,
    SUBSCRIPTION_DISCOUNT_20_QR_SCOPE,
    SUBSCRIPTION_QR_SCOPE,
)
from app.bot.keyboards.promo_button import encode_promo_button_config
from app.services.support_contact_service import (
    ADMIN_CONTACT_KEY,
    admin_contact_url,
    get_admin_contact_url,
    normalize_admin_contact,
)
from app.services.voice_practice_service import VoicePracticeError, VoicePracticeService
from app.services.telegram_webapp_auth import (
    extract_fresh_verified_webapp_user_id,
    extract_verified_webapp_user_id,
)
from app.services.blocked_user_guard import (
    BlockedUserApiMiddleware,
    invalidate as invalidate_block_cache,
)
from app.repositories.ad_campaign_repo import AdCampaignRepository, decode_languages as decode_ad_languages
from app.repositories.bot_setting_repo import BotSettingRepository
from app.services.desktop_app_promo_settings_service import (
    DESKTOP_APP_PROMO_ALLOWED_IMAGE_EXTENSIONS,
    DESKTOP_APP_PROMO_ALLOWED_VIDEO_EXTENSIONS,
    DESKTOP_APP_PROMO_MAX_UPLOAD_BYTES,
    DESKTOP_APP_PROMO_MEDIA_ROOT,
    desktop_app_promo_media_full_path,
    desktop_app_promo_public_filename_allowed,
    get_desktop_app_promo_settings,
    save_desktop_app_promo_settings,
)
from app.services.ai_provider import (
    ACTIVE_GEMINI_MODEL_KEY,
    GEMINI_MODEL_OPTIONS,
    get_active_gemini_model,
    set_active_gemini_model_cache,
)
from app.services.provider_sdk_preload import preload_provider_sdk
from app.repositories.course_audio_repo import CourseAudioRepository
from app.repositories.user_repo import UserRepository
from app.services.admin_user_target import parse_admin_user_target, resolve_admin_user_target
from app.repositories.payment_repo import PaymentRepository
from app.repositories.release_feedback_repo import ReleaseFeedbackRepository, decode_languages as decode_feedback_languages
from app.repositories.discount_campaign_repo import DiscountCampaignRepository
from app.repositories.course_lesson_repo import CourseLessonRepository
from app.repositories.course_progress_repo import CourseProgressRepository
from app.repositories.course_pilot_event_repo import CoursePilotEventRepository
from app.services.course_miniapp_profile_service import CourseMiniAppProfileService
from app.services import course_optin
from app.services.course_quests_service import CourseQuestsService
from app.services.course_today_service import CourseTodayService
from app.services.course_lesson_plan_service import card_shell_fields
from app.services.course_moments import run_view
from app.bot.keyboards.subscription_churn import subscription_expired_offer_keyboard
from app.bot.keyboards.course import homework_retry_keyboard
from app.bot.keyboards.subscription import subscription_miniapp_keyboard
from app.services import learner_zone
from app.bot.utils.i18n import t
from app.bot.utils.trial_value_flow import send_trial_quiz_value_teaser
from app.bot.utils.menu_bar import send_menu_bar
from app.bot.keyboards.course_miniapp import (
    course_homework_done_keyboard,
    course_miniapp_quiz_result_keyboard,
)
from app.bot.utils.course_miniapp import (
    format_miniapp_homework_result,
    format_miniapp_quiz_result,
    normalize_miniapp_lang,
)

logger = logging.getLogger(__name__)

bot, dp = create_bot(settings)


async def _lava_on_approved(session, result):
    # Same post-commit delivery/analytics as an admin-approved manual receipt.
    await _emit_admin_payment_review_effects(session, result, source_prefix="lava")


# lava.top second checkout path. Sales are gated by LAVA_ENABLED + Admin PWA
# mode; webhook/reconcile processing of existing contracts is independent.
lava_runtime = LavaRuntime(
    settings=settings,
    session_factory=async_session_maker,
    notifier=LavaNotifier(bot=bot, admin_ids=settings.admin_id_list),
    on_approved=_lava_on_approved,
)
_study_ai_tasks = set()


def _challenge_ref_secret() -> str:
    return settings.DESKTOP_AUTH_SIGNING_SECRET or settings.BOT_TOKEN


def _positive_int(value) -> int | None:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed > 0 else None


def _checkout_attempt_id(value) -> str | None:
    attempt_id = str(value or "").strip()[:80]
    if not attempt_id or any(ch not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-:." for ch in attempt_id):
        return None
    return attempt_id


def _checkout_text(value, limit: int) -> str:
    return str(value or "").strip()[:limit]


async def _record_hsk30_checkout_failure(
    *,
    telegram_id: int,
    plan_type: str,
    payment_method: str,
    stage: str,
    error: str,
) -> None:
    if str(plan_type or "") != HSK30_UNLOCK_PLAN_TYPE:
        return
    try:
        async with async_session_maker() as analytics_session:
            user = await UserRepository(analytics_session).get_by_telegram_id(
                int(telegram_id)
            )
            recorded = await CourseMiniAppAnalyticsService(
                analytics_session
            ).record_server_event(
                event_name="hsk30_checkout_failed",
                user=user,
                telegram_id=int(telegram_id),
                source="subscription_miniapp",
                payload={
                    "stage": _checkout_text(stage, 24),
                    "error": _checkout_text(error, 80),
                    "payment_method": _checkout_text(payment_method, 16),
                },
            )
            if recorded.get("recorded"):
                await analytics_session.commit()
    except Exception:
        logger.exception("Failed to record HSK 3.0 checkout failure")


async def _support_url_for_error() -> str:
    """Admin kontakti — xato javobiga ham qo'shiladi.

    Mini App uni odatda `overview` dan oladi, lekin aynan nosozlik paytida
    `overview` ham yiqilgan bo'lishi mumkin. Kontaktsiz foydalanuvchi
    muammoni hech kimga ayta olmaydi, shuning uchun bu yerda qayta olinadi.
    """
    try:
        async with async_session_maker() as session:
            return await get_admin_contact_url(session)
    except Exception:  # noqa: BLE001
        return ""


async def _send_subscription_expired_offer(session, telegram_id) -> None:
    user = await UserRepository(session).get_by_actor(telegram_id)
    if not user:
        return
    if getattr(user, "subscription_expired_offer_sent_at", None):
        return

    lang = user.language if user.language else "ru"
    try:
        # Android ilova birinchi; telefon ko'rsata olmasa — Telegram.
        outcome = await NotificationDeliveryService(session).deliver(
            bot,
            user,
            key="subscription_offer",
            lang=lang,
            telegram=TelegramNotice(
                text=t("subscription_expired_soft_text", lang),
                reply_markup=subscription_expired_offer_keyboard(lang),
                parse_mode="HTML",
            ),
            reason="subscription_expired_offer",
        )
        if outcome not in NOTICE_DELIVERED:
            return
        await CourseNotificationService(session).record_from_text(
            user,
            key="subscription_offer",
            lang=lang,
            text=t("subscription_expired_soft_text", lang),
            action="subscription",
            source="subscription_churn",
            dedupe_key=f"subscription_expired_offer:{user.telegram_id}" if user.telegram_id else f"subscription_expired_offer:user:{user.id}",
            params={"template": "subscription_expired_soft_text"},
        )
        await SubscriptionChurnService(session).mark_expired_offer_sent(user)
        await session.commit()
    except Exception as error:
        logger.warning("Failed to notify expired subscription user %s: %s", telegram_id, error)


def _track_study_ai_task(task) -> None:
    _study_ai_tasks.add(task)

    def _done(completed_task):
        _study_ai_tasks.discard(completed_task)
        if completed_task.cancelled():
            return
        error = completed_task.exception()
        if error:
            logger.error(
                "Study Mini App QA discussion failed: %s",
                error,
                exc_info=(type(error), error, error.__traceback__),
            )

    task.add_done_callback(_done)


async def _send_study_quiz_ai_discussion(telegram_id: int, payload: dict) -> None:
    async with async_session_maker() as session:
        await StudyMiniAppService(session).send_quiz_ai_discussion(bot, telegram_id, payload)


async def _record_course_pilot_event(
    session,
    *,
    telegram_id: int,
    level: str,
    lesson_order: int,
    event_type: str,
    step_name: str,
    mode: str,
    block_no: int | None = None,
    payload: dict | None = None,
) -> None:
    user = await UserRepository(session).get_by_telegram_id(telegram_id)
    result = await session.execute(
        select(CourseLesson)
        .where(CourseLesson.level == (level or "").strip().lower())
        .where(CourseLesson.lesson_order == lesson_order)
        .limit(1)
    )
    lesson = result.scalar_one_or_none()
    await CoursePilotEventRepository(session).record(
        telegram_id=telegram_id,
        user_id=getattr(user, "id", None),
        lesson_id=getattr(lesson, "id", None),
        level=level,
        lesson_order=lesson_order,
        block_no=block_no,
        event_type=event_type,
        step_name=step_name,
        mode=mode,
        payload=payload,
    )


async def _seed_lessons() -> None:
    """Run all lesson seed scripts in the background after startup."""
    logger.info("=== SEEDING START: loading all lesson scripts ===")
    try:
        async with async_session_maker() as session:
            count = await CourseSeedService(session).sync_all_lessons()
        logger.info(f"=== SEEDING COMPLETE: {count} lessons in DB ===")
    except Exception as e:
        logger.error(f"=== SEEDING ERROR: {e} ===", exc_info=True)


async def _background_scheduler(bot: Bot) -> None:
    while True:
        await asyncio.sleep(60)
        try:
            await admin_pwa_due_campaigns()
            async with async_session_maker() as session:
                _, expired_paid_user_ids = await AccessService(session).downgrade_expired_active_users()
                for telegram_id in expired_paid_user_ids:
                    await _send_subscription_expired_offer(session, telegram_id)
            async with async_session_maker() as session:
                # Muddati o'tgan 7 kunlik Pro triallar. Tugash foydalanuvchini
                # bepul darajaga tushiradi — progressiga, tarixiga va so'zlariga
                # tegilmaydi.
                await ProTrialService(session).expire_due()
                await session.commit()
            async with async_session_maker() as session:
                # Trial tugashidan oldin: 2 kun qolganda va oxirgi kuni.
                # Jami ikki xabar — ko'proq emas, aks holda odam botni bloklaydi.
                await TrialReminderService(session).send_due_reminders(bot)
            async with async_session_maker() as session:
                await DailyResetService(session).send_daily_reset_notifications(bot)
            async with async_session_maker() as session:
                await ExpiryReminderService(session).send_expiry_reminders(bot)
            async with async_session_maker() as session:
                # D38: only the rating message is left here; every study
                # reminder (daily goal, streak, unfinished lesson, D1
                # recovery) is Smart's.
                await MotivationReminderService(session).send_due_reminders(bot)
            async with async_session_maker() as session:
                android_push = AndroidRealtimePushService(session, settings)
                await android_push.send_release_if_needed()
            async with async_session_maker() as session:
                # Telefon 10 daqiqada tasdiqlamagan bildirishnomalar Telegram'ga.
                await NotificationDeliveryService(session, settings).send_due_fallbacks(bot)
            async with async_session_maker() as session:
                # D38: the legacy daily course reminder is gone (Smart is the
                # only study reminder); the weekly progress report stays.
                await CourseReminderService(session).send_weekly_progress_reports(bot)
            async with async_session_maker() as session:
                await BotFeedbackService(session).send_due_price_discount_offers(bot)
            async with async_session_maker() as session:
                await DiscountNotificationService(session).send_due_notifications(bot)
            async with async_session_maker() as session:
                await PartnerService(session).send_due_payout_reminders(bot)
            async with async_session_maker() as session:
                await OnboardingTipService(session).send_due_tips(bot)
            async with async_session_maker() as session:
                await AdCampaignService(session).send_due_ads(bot)
            async with async_session_maker() as session:
                await ReleaseFeedbackService(session).send_due_campaigns(bot)
            async with async_session_maker() as session:
                await BotFeedbackService(session).send_due_feedback_requests(bot)
            async with async_session_maker() as session:
                await SubscriptionChurnService(session).send_due_followups(bot)
            # Gemini yoqilgan bo'lsa "limit o'zgardi" e'lonini bir marta yuboradi.
            await announce_if_needed(bot)
        except Exception as e:
            print("Scheduler error:", e)


async def _admin_pwa_apple_push_scheduler() -> None:
    """Run existing Admin and learner push outboxes without coupling delivery."""
    # Enrollment flags alone never initiate sending; each sender has its own
    # independently validated flag/configuration and identity boundary.
    admin_ready = sender_config(settings) is not None
    learner_ready = learner_pwa_sender_config(settings) is not None
    if not admin_ready and not learner_ready:
        return
    while True:
        if admin_ready:
            try:
                result = await dispatch_batch(async_session_maker, settings_obj=settings, limit=10)
                if result["claimed"]:
                    # Delivery status only: never log user, event, endpoint or content.
                    logger.info(
                        "Admin PWA Apple Push batch: claimed=%d accepted=%d retry=%d dead=%d",
                        result["claimed"], result["accepted"], result["retry"], result["dead"],
                    )
            except asyncio.CancelledError:
                raise
            except Exception:
                # Provider exceptions may contain endpoints or keys.
                logger.error("Admin PWA Apple Push worker batch unavailable")
        if learner_ready:
            try:
                result = await dispatch_learner_pwa_push_batch(
                    async_session_maker, settings_obj=settings, limit=10,
                )
                if result["claimed"]:
                    logger.info(
                        "Learner PWA push batch: claimed=%d accepted=%d retry=%d dead=%d",
                        result["claimed"], result["accepted"], result["retry"], result["dead"],
                    )
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.error("Learner PWA push worker batch unavailable")
        await asyncio.sleep(60)


async def _desktop_auth_retention_scheduler() -> None:
    """Remove expired native-auth rows without blocking the bot scheduler."""

    while True:
        try:
            async with async_session_maker() as session:
                result = await DesktopAuthService(
                    session,
                    settings,
                ).cleanup_expired_records()
            async with async_session_maker() as session:
                await AccountDeletionService(session, settings).cleanup()
            # Private exercise answers/snapshots have an independent 90-day
            # retention bound, including when the experiment is OFF.
            from app.services.course_exercise_receipt_service import cleanup_receipt_retention
            await cleanup_receipt_retention(async_session_maker)
            # SRS review evidence keeps 90 days; its own failure is reported
            # inside and never skips the cleanups below.
            from app.services.course_review_evidence import cleanup_review_evidence_retention
            await cleanup_review_evidence_retention(async_session_maker)
            # Old friend requests keep 30 days; same isolation as above.
            from app.services.course_friends_service import cleanup_friends_retention, protect_children
            await cleanup_friends_retention(async_session_maker)
            # The age rule of Friends; reads nothing while Friends is closed.
            await protect_children(async_session_maker, bot, settings)
            if getattr(settings, "ADMIN_PWA_ENABLED", False):
                # Required 30-day private screenshot deletion; bounded to at
                # most 1000 expired reports per hour, independent of Push.
                from app.services.admin_pwa_native_reports import purge_expired_native_reports
                async with async_session_maker() as session:
                    async with session.begin():
                        removed = await purge_expired_native_reports(
                            session, now=datetime.now(timezone.utc), limit=1000)
                if removed:
                    logger.info("Admin PWA expired native reports removed: %d", removed)
            if any(result.values()):
                logger.info("Desktop auth retention cleanup: %s", result)
        except Exception:
            # Authentication remains fail-closed even if housekeeping is
            # temporarily unavailable; retry independently on the next hour.
            logger.exception("Desktop auth retention cleanup failed")
        try:
            # Diagnostic receipts (30 days) and long-resolved incidents; its own
            # try so a failure here never skips the native-report purge above.
            from app.services.monitoring.retention import run_diagnostic_retention
            receipts, incidents = await run_diagnostic_retention(
                async_session_maker, settings, now=datetime.now(timezone.utc))
            await diagnostic_reporter.flush_self_dropped()
            if receipts or incidents:
                logger.info("Diagnostic retention removed %d receipts, %d incidents", receipts, incidents)
        except Exception:
            logger.exception("Diagnostic retention cleanup failed")
        await asyncio.sleep(60 * 60)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # NXT-017: stall evidence first, so startup work is observed too.
    loop_watchdog = (LoopWatchdog().start()
                     if getattr(settings, "EVENT_LOOP_WATCHDOG_ENABLED", False) is True else None)
    await init_db()                                          # faqat jadval yaratish (tez)
    # NXT-017: the first lazy `google.genai` import froze the loop for 1.2 s;
    # a worker thread loads it now, so the first voice request finds it ready.
    provider_preload_task = (asyncio.create_task(asyncio.to_thread(preload_provider_sdk))
                             if getattr(settings, "PROVIDER_SDK_PRELOAD_ENABLED", False) is True else None)
    seed_task = asyncio.create_task(_seed_lessons())        # background seeding
    polling_task = asyncio.create_task(dp.start_polling(bot))
    scheduler_task = asyncio.create_task(_background_scheduler(bot))
    # Reviewed ordinary rules; startup remains disabled unless explicitly set.
    smart_runtime = registered_runtime(app, settings, async_session_maker)
    if smart_runtime is None:
        smart_runtime = build_rules_runtime(settings, async_session_maker, bot)
        if smart_runtime is not None:
            app.state.smart_reminder_runtime = smart_runtime
    if smart_runtime is not None:
        smart_runtime.bind(app)
    smart_runtime_task = (asyncio.create_task(smart_runtime.run())
                          if smart_runtime is not None and smart_runtime.ready else None)
    # Do not compete with the runtime for its unselected shadow reservations.
    smart_shadow_task = (asyncio.create_task(SmartReminderShadowWorker(settings, async_session_maker).run())
                         if smart_runtime_task is None and getattr(settings, "SMART_REMINDER_SHADOW_ENABLED", False) else None)
    smart_analysis_observer = (SmartReminderAnalysisObserver(settings, async_session_maker)
                               if getattr(settings, "SMART_REMINDER_ANALYSIS_ENABLED", False) is True else None)
    smart_analysis_task = (asyncio.create_task(smart_analysis_observer.run_retention())
                           if smart_analysis_observer is not None else None)
    smart_analysis_reconcile_task = (asyncio.create_task(smart_analysis_observer.run_reconciliation())
                                     if smart_analysis_observer is not None else None)
    # D39 shadow: observes only, and only with analysis on.
    followup_shadow_task = (asyncio.create_task(SmartReminderFollowupShadow(settings, async_session_maker).run())
                            if smart_analysis_observer is not None and
                            getattr(settings, "SMART_REMINDER_FOLLOWUP_SHADOW_ENABLED", False) is True else None)
    desktop_auth_cleanup_task = asyncio.create_task(
        _desktop_auth_retention_scheduler()
    )
    admin_push_ready = sender_config(settings) is not None
    learner_push_ready = learner_pwa_sender_config(settings) is not None
    push_ready = admin_push_ready or learner_push_ready
    if admin_push_ready:
        logger.info("Admin PWA Apple Push sender started (provider delivery unverified)")
    elif settings.ADMIN_PWA_ENABLED and settings.ADMIN_PWA_PUSH_ENABLED:
        # Operator signal only. Never log key material or subscription endpoints.
        logger.warning("Admin PWA Apple Push unavailable: verify VAPID/storage/subject config")
    apple_push_task = (asyncio.create_task(_admin_pwa_apple_push_scheduler())
                       if push_ready else None)
    # Lost-webhook repair runs whenever an API key exists, even with sales off.
    lava_reconcile_task = (asyncio.create_task(LavaReconcileWorker(lava_runtime).run())
                           if getattr(settings, "LAVA_API_KEY", "") else None)
    try:
        yield                                                # /health darhol ishlaydi
    finally:
        if loop_watchdog is not None:
            await loop_watchdog.stop()
        if provider_preload_task is not None and not provider_preload_task.done():
            provider_preload_task.cancel()                # the thread finishes on its own
        seed_task.cancel()
        polling_task.cancel()
        scheduler_task.cancel()
        if smart_runtime_task is not None:
            smart_runtime_task.cancel()
        if smart_shadow_task is not None:
            smart_shadow_task.cancel()
        if smart_analysis_task is not None:
            smart_analysis_task.cancel()
        if smart_analysis_reconcile_task is not None:
            smart_analysis_reconcile_task.cancel()
        if followup_shadow_task is not None:
            followup_shadow_task.cancel()
        desktop_auth_cleanup_task.cancel()
        if apple_push_task is not None:
            apple_push_task.cancel()
        if lava_reconcile_task is not None:
            lava_reconcile_task.cancel()
        study_ai_tasks = tuple(_study_ai_tasks)
        for task in study_ai_tasks:
            task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await seed_task
        with contextlib.suppress(asyncio.CancelledError):
            await polling_task
        with contextlib.suppress(asyncio.CancelledError):
            await scheduler_task
        if smart_runtime_task is not None:
            with contextlib.suppress(asyncio.CancelledError):
                await smart_runtime_task
        if smart_shadow_task is not None:
            with contextlib.suppress(asyncio.CancelledError):
                await smart_shadow_task
        if smart_analysis_task is not None:
            with contextlib.suppress(asyncio.CancelledError):
                await smart_analysis_task
        if smart_analysis_reconcile_task is not None:
            with contextlib.suppress(asyncio.CancelledError):
                await smart_analysis_reconcile_task
        if followup_shadow_task is not None:
            with contextlib.suppress(asyncio.CancelledError):
                await followup_shadow_task
        with contextlib.suppress(asyncio.CancelledError):
            await desktop_auth_cleanup_task
        if apple_push_task is not None:
            with contextlib.suppress(asyncio.CancelledError):
                await apple_push_task
        for task in study_ai_tasks:
            with contextlib.suppress(asyncio.CancelledError):
                await task
        if lava_reconcile_task is not None:
            with contextlib.suppress(asyncio.CancelledError):
                await lava_reconcile_task
        await admin_pwa_due_campaigns.close()
        await admin_pwa_statistics_reader.aclose()
        await admin_pwa_analytics_reader.aclose()
        await admin_pwa_feedback_reader.aclose()
        from app.services.monitoring.backend import reporter as shutdown_reporter
        from app.services.monitoring.miniapp import drain_legacy
        try:
            async with asyncio.timeout(3):
                await drain_legacy()
                await shutdown_reporter.drain()
        except TimeoutError:
            logger.warning("Diagnostic shutdown drain timed out")
        await bot.session.close()
        await engine.dispose()


app = FastAPI(lifespan=lifespan)
# Isolated, fail-closed browser admin route. Does not affect Telegram /admin.html.
app.include_router(create_admin_pwa_bootstrap_router(settings_obj=settings, session_factory=async_session_maker))
app.include_router(create_admin_pwa_google_router(settings_obj=settings, session_factory=async_session_maker))
app.include_router(create_admin_pwa_completion_router(settings_obj=settings, session_factory=async_session_maker))
app.include_router(create_admin_pwa_webauthn_router(settings_obj=settings, session_factory=async_session_maker))
app.include_router(create_admin_pwa_passkey_management_router(settings_obj=settings, session_factory=async_session_maker))
app.include_router(create_admin_pwa_passkey_login_router(settings_obj=settings, session_factory=async_session_maker))
app.include_router(create_admin_pwa_step_up_router(settings_obj=settings, session_factory=async_session_maker))
app.include_router(create_admin_pwa_shop_bridge_router(settings_obj=settings, session_factory=async_session_maker))


async def _dispatch_admin_pwa_payment_review(review_id):
    return await dispatch_payment_review(
        review_id=review_id, session_factory=async_session_maker, settings_obj=settings,
        emit=lambda db, result: _emit_admin_payment_review_effects(db, result, source_prefix="admin_pwa"),
    )


async def _emit_admin_pwa_unblocked_notice(notice):
    await bot.send_message(chat_id=notice.telegram_id,
        text=t("admin_unblocked_notice",notice.language),parse_mode="HTML")
    return True  # Provider accepted the attempt; not device delivery evidence.


app.include_router(create_admin_pwa_payment_review_router(
    settings_obj=settings, session_factory=async_session_maker,
    dispatch=_dispatch_admin_pwa_payment_review,
))
admin_pwa_statistics_reader = AdminPwaStatisticsReader(settings_obj=settings, session_factory=async_session_maker)
admin_pwa_analytics_reader = AdminPwaAnalyticsReader(settings_obj=settings, session_factory=async_session_maker,
    refresh_mutex=admin_pwa_statistics_reader._mutex)
app.include_router(create_admin_pwa_access_grant_router(settings_obj=settings, session_factory=async_session_maker))
app.include_router(create_admin_pwa_course_access_router(settings_obj=settings, session_factory=async_session_maker))
app.include_router(create_admin_pwa_hsk30_settings_router(settings_obj=settings, session_factory=async_session_maker))
app.include_router(create_admin_pwa_limits_router(settings_obj=settings, session_factory=async_session_maker))
app.include_router(create_admin_pwa_subscription_prices_router(settings_obj=settings, session_factory=async_session_maker))
app.include_router(create_admin_pwa_lava_router(settings_obj=settings, session_factory=async_session_maker,
                                              runtime_getter=lambda: lava_runtime))
app.include_router(create_admin_pwa_payment_qr_router(
    settings_obj=settings, session_factory=async_session_maker, bot_client=bot,
))
app.include_router(create_admin_pwa_settings_router(settings_obj=settings, session_factory=async_session_maker))
app.include_router(create_admin_pwa_marketing_router(settings_obj=settings, session_factory=async_session_maker))
app.include_router(create_admin_pwa_user_management_router(settings_obj=settings, session_factory=async_session_maker,
    emit_unblocked=_emit_admin_pwa_unblocked_notice))
app.include_router(create_admin_pwa_channels_router(settings_obj=settings, session_factory=async_session_maker))
app.include_router(create_admin_pwa_portfolio_router(settings_obj=settings, session_factory=async_session_maker))
app.include_router(create_admin_pwa_notifications_router(settings_obj=settings, session_factory=async_session_maker))
app.include_router(create_admin_pwa_partner_payouts_router(settings_obj=settings, session_factory=async_session_maker))
app.include_router(create_admin_pwa_payment_reconciliation_router(settings_obj=settings, session_factory=async_session_maker))

async def _emit_admin_pwa_outbound(message):
    if message.notice_key == 'discount_offer':
        from app.admin_api.pwa_discount_notices import emit_discount_notice
        return await emit_discount_notice(message,session_factory=async_session_maker,settings_obj=settings,bot=bot)

    # Reuse the existing Bot sender. No DB connection is held during provider IO.
    failure=None
    provider_message_id=None
    try:
        from aiogram.types import InlineKeyboardMarkup
        sent=await AdminBroadcastService(bot,None)._send_one(message.telegram_id,text=message.text,
            content_type='video' if message.video_file_id else 'photo' if message.photo_file_id else 'text',
            media_file_id=message.video_file_id or message.photo_file_id,
            reply_markup=InlineKeyboardMarkup.model_validate(message.reply_markup) if message.reply_markup else None)
        provider_message_id=getattr(sent,'message_id',None)
    except Exception as exc:
        failure=exc
    try:
        async with async_session_maker() as db:
            async with db.begin():
                user=await db.scalar(select(User).where(User.id==message.user_id,
                    User.telegram_id==message.telegram_id).with_for_update())
                if user is not None:
                    blocks=BotBlockStatusService(db)
                    if failure is None:await blocks.handle_send_success(user,reason='admin_pwa_outbound')
                    else:await blocks.handle_send_exception(message.telegram_id,failure,reason='admin_pwa_outbound')
    except Exception:
        logger.warning('Admin PWA outbound reachability bookkeeping unavailable')
    if failure is not None:raise failure
    return provider_message_id

admin_pwa_message_drainer=create_message_drainer(settings_obj=settings,session_factory=async_session_maker,
    emit=_emit_admin_pwa_outbound)
app.include_router(create_admin_pwa_partners_router(settings_obj=settings, session_factory=async_session_maker,
    drainer=admin_pwa_message_drainer))
app.include_router(create_admin_pwa_outbound_router(settings_obj=settings,session_factory=async_session_maker,
    emit=_emit_admin_pwa_outbound,drainer=admin_pwa_message_drainer))
admin_pwa_due_campaigns=create_due_campaign_poller(settings_obj=settings,session_factory=async_session_maker,
    drainer=admin_pwa_message_drainer)
app.include_router(create_admin_pwa_campaigns_router(settings_obj=settings,session_factory=async_session_maker,
    drainer=admin_pwa_message_drainer))

async def _upload_admin_pwa_campaign_asset(media):
    file=FSInputFile(media.path,filename='campaign.mp4' if media.media_type=='video' else 'campaign'+Path(media.path).suffix)
    if media.media_type=='video':
        sent=await bot.send_video(chat_id=media.actor_telegram_id,video=file)
        return sent.video.file_id if sent.video else None
    sent=await bot.send_photo(chat_id=media.actor_telegram_id,photo=file)
    return sent.photo[-1].file_id if sent.photo else None

app.include_router(create_admin_pwa_campaign_assets_router(settings_obj=settings,session_factory=async_session_maker,
    upload=_upload_admin_pwa_campaign_asset))

async def _upload_admin_pwa_payout_proof(proof):
    # Private staging to the verified uploading admin; no partner notification
    # or financial state change until the exact later passkey command commits.
    suffix={'image/jpeg':'jpg','image/png':'png','image/webp':'webp'}[proof.media_type]
    sent=await bot.send_photo(chat_id=proof.actor_telegram_id,
        photo=BufferedInputFile(proof.raw,filename='payout-proof.'+suffix))
    return sent.photo[-1].file_id if sent.photo else None

async def _load_admin_pwa_payout_proof(file_id):
    raw,_=await download_receipt_image(bot,file_id)
    return raw

app.include_router(create_admin_pwa_payout_completion_router(settings_obj=settings,session_factory=async_session_maker,
    upload=_upload_admin_pwa_payout_proof,loader=_load_admin_pwa_payout_proof,drainer=admin_pwa_message_drainer))

admin_pwa_feedback_reader = AdminPwaFeedbackReader(settings_obj=settings, session_factory=async_session_maker)
app.include_router(create_admin_pwa_feedback_analytics_router(settings_obj=settings, session_factory=async_session_maker,
    reader=admin_pwa_feedback_reader))
app.include_router(create_admin_pwa_read_router(settings_obj=settings, session_factory=async_session_maker,
    statistics_reader=admin_pwa_statistics_reader,analytics_reader=admin_pwa_analytics_reader))
app.include_router(create_manual_aggregate_refresh_router(
    settings_obj=settings, analytics_reader=admin_pwa_analytics_reader,
    feedback_reader=admin_pwa_feedback_reader))
app.include_router(create_admin_pwa_inbox_triage_router(settings_obj=settings, session_factory=async_session_maker))
app.include_router(create_admin_pwa_inbox_attachment_router(
    settings_obj=settings, session_factory=async_session_maker,
    loader=lambda reference: download_receipt_image(bot, reference),
))
app.include_router(create_admin_pwa_push_router(settings_obj=settings, session_factory=async_session_maker))
app.include_router(create_admin_pwa_mcp_http_router(settings_obj=settings, session_factory=async_session_maker,
    statistics_reader=admin_pwa_statistics_reader))
app.include_router(create_admin_pwa_mcp_consent_router(settings_obj=settings, session_factory=async_session_maker))
app.include_router(create_admin_pwa_mcp_management_router(settings_obj=settings, session_factory=async_session_maker))
app.include_router(create_admin_pwa_receipt_router(
    settings_obj=settings, session_factory=async_session_maker,
    loader=lambda reference: download_receipt_image(bot, reference),
))
app.include_router(create_public_site_router(
    settings_obj=settings,
    session_factory=async_session_maker,
))
app.include_router(create_account_deletion_router(
    session_factory=async_session_maker, settings_obj=settings,
    notifier=lambda result: notify_deletion_request(bot, settings, result),
))
app.add_middleware(GZipMiddleware, minimum_size=1024)
# Bloklangan foydalanuvchi Mini App API'laridan foydalana olmasin.
# Admin panel API'lari o'z `_admin_auth_error()` tekshiruvi bilan ishlaydi.
app.add_middleware(
    BlockedUserApiMiddleware,
    session_maker=async_session_maker,
    bot_token=settings.BOT_TOKEN,
    admin_ids=settings.admin_id_list,
)
# Unified error monitoring (D4): records 5xx and unhandled exceptions on
# learner routes after the response; never reads bodies or changes responses.
from app.services.monitoring.backend import DiagnosticMiddleware, reporter as diagnostic_reporter
diagnostic_reporter.configure(session_factory=async_session_maker, settings_obj=settings)
app.add_middleware(DiagnosticMiddleware)
from app.api.monitoring_intake import create_monitoring_intake_router, read_bounded_json
app.include_router(create_monitoring_intake_router(session_factory=async_session_maker, settings_obj=settings))
app.include_router(
    create_desktop_auth_router(
        session_factory=async_session_maker,
        settings_obj=settings,
    )
)
app.include_router(
    create_course_tracks_router(
        session_factory=async_session_maker,
        settings_obj=settings,
    )
)
app.include_router(
    create_desktop_course_router(
        session_factory=async_session_maker,
        settings_obj=settings,
        bot=bot,
    )
)
app.include_router(
    create_desktop_download_router(
        session_factory=async_session_maker,
        settings_obj=settings,
    )
)
app.include_router(
    create_desktop_subscription_router(
        session_factory=async_session_maker,
        settings_obj=settings,
        bot=bot,
    )
)
app.include_router(
    create_desktop_voice_router(
        session_factory=async_session_maker,
        settings_obj=settings,
    )
)
app.include_router(
    create_desktop_rating_router(
        session_factory=async_session_maker,
        settings_obj=settings,
    )
)
app.include_router(
    create_desktop_practice_router(
        session_factory=async_session_maker,
        settings_obj=settings,
    )
)
# Mini App ayni mashq dvigatelidan foydalanadi; farqi — auth Telegram
# initData orqali va ruxsat allaqachon daily-gate/ad-gate da tekshirilgan
# (gate_checked=True). Qarang app/api/miniapp_practice.py.
app.include_router(
    create_miniapp_practice_router(
        session_factory=async_session_maker,
        settings_obj=settings,
        bot=bot,
    )
)
# Dars ichidagi shaxsiy takror (UIUX-007): Telegram, PWA va Android.
# COURSE_ADAPTIVE_ENABLED=false bo'lsa reja doim bo'sh qaytadi.
app.include_router(
    create_course_adaptive_router(
        session_factory=async_session_maker,
        settings_obj=settings,
    )
)
# P7 HSK AI ⇄ Shop learner bridge (§11.3/§11.4): OFF until SHOP_P7_* is valid.
app.include_router(create_shop_learner_router(
    session_factory=async_session_maker, settings_obj=settings,
))
# One lesson back for a watched video: OFF until the owner turns it on in the admin.
app.include_router(create_limit_restore_router(
    session_factory=async_session_maker, settings_obj=settings,
))
# Default-OFF neutral receipts, separate from official results and XP.
app.include_router(create_course_exercise_receipts_router(
    session_factory=async_session_maker, settings_obj=settings,
))
# Quests: closed until COURSE_QUESTS_ENABLED (or a tester's user id).
app.include_router(create_course_quests_router(
    session_factory=async_session_maker, settings_obj=settings, bot=bot,
))
# Course friends: closed until COURSE_FRIENDS_ENABLED (or a tester's user id).
app.include_router(create_course_friends_router(
    session_factory=async_session_maker, settings_obj=settings,
))
app.include_router(create_friend_link_router(
    session_factory=async_session_maker, settings_obj=settings,
))
# Bepul limit darvozalari. `app/main.py` dan ajratildi, chunki bu yerdagi
# hech narsa test bilan qoplanmagan edi — qarang app/api/miniapp_entitlements.py.
app.include_router(
    create_miniapp_entitlements_router(
        session_factory=async_session_maker,
        settings_obj=settings,
        bot=bot,
    )
)
# Admin: limitlar va ko'chirish holati. Alohida router — narx/limit yozadigan
# endpointlar test bilan qoplanishi kerak, `app/main.py` esa qoplanmaydi.
app.include_router(
    create_admin_entitlements_router(
        session_factory=async_session_maker,
        # Kech bog'lanish ATAYLAB: `_admin_miniapp_guard` va u tayanadigan
        # `_admin_miniapp_user_id` / `_admin_auth_error` shu faylda PASTROQDA
        # e'lon qilingan. Modul yuqoridan pastga bajariladi, ya'ni bu yerda
        # to'g'ridan-to'g'ri nom yozilsa `NameError` bo'ladi.
        admin_guard=lambda request: _admin_miniapp_guard(request),
    )
)
# Reklama: aynan ikkita joy. Kunlik chegara serverda, akkaunt bo'yicha.
app.include_router(
    create_miniapp_ads_router(
        session_factory=async_session_maker,
        settings_obj=settings,
        # Kech bog'lanish: bu yordamchi ham pastroqda e'lon qilingan.
    )
)
app.include_router(
    create_miniapp_preferences_router(
        session_factory=async_session_maker,
        settings_obj=settings,
    )
)
app.include_router(
    create_desktop_referral_router(
        session_factory=async_session_maker,
        settings_obj=settings,
    )
)
app.include_router(create_desktop_update_router(settings_obj=settings))
app.include_router(create_android_update_router(session_factory=async_session_maker))
app.include_router(
    create_android_push_router(session_factory=async_session_maker, settings_obj=settings)
)
app.include_router(create_smart_reminder_router(session_factory=async_session_maker, settings_obj=settings,
    android_delivery_factory=lambda session: android_delivery(app, session, settings, async_session_maker)))
app.include_router(
    create_app_downloads_router(
        session_factory=async_session_maker,
        settings_obj=settings,
    )
)
app.include_router(create_android_assistant_router(session_factory=async_session_maker, settings_obj=settings))
# Android reuses the same DesktopAuthService core; only the transport differs.
app.include_router(
    create_android_events_router(session_factory=async_session_maker, settings_obj=settings)
)
app.include_router(
    create_android_auth_router(
        session_factory=async_session_maker,
        settings_obj=settings,
    )
)
app.include_router(
    create_native_oauth_router(
        session_factory=async_session_maker,
        settings_obj=settings,
    )
)
# Separate, default-OFF learner browser sessions; no legacy Mini App cookie bypass.
app.include_router(create_pwa_auth_router(session_factory=async_session_maker, settings_obj=settings, bot=bot,
                                            lava_runtime_getter=lambda: lava_runtime))
app.include_router(create_shop_customer_router(session_factory=async_session_maker, settings_obj=settings))
app.include_router(create_lava_router(runtime_getter=lambda: lava_runtime,
                                     session_factory=async_session_maker, settings_obj=settings))
app.include_router(
    create_android_course_router(
        session_factory=async_session_maker,
        settings_obj=settings,
        bot=bot,
    )
)
app.include_router(
    create_android_features_router(
        session_factory=async_session_maker,
        settings_obj=settings,
        bot=bot,
    )
)
app.include_router(
    create_android_live_voice_router(
        session_factory=async_session_maker,
        settings_obj=settings,
    )
)

# `no-store` brauzerning bfcache'ini (back-forward cache) BUTUNLAY o'chiradi:
# obuna/lug'at sahifasidan orqaga qaytganda Mini App har safar noldan
# yuklanardi (~470 KB). `no-cache` bilan HTML baribir HAR SAFAR ETag orqali
# tekshiriladi — ya'ni eskirgan sahifa ko'rsatilmaydi — lekin o'zgarmagan
# bo'lsa 304 qaytadi va bfcache ishlaydi. course-v3.html'dagi `pageshow`
# handleri bfcache'dan tiklanganda map'ni qayta so'raydi, shuning uchun
# access/XP holati eskirib qolmaydi.
MINIAPP_HTML_HEADERS = {
    "Cache-Control": "no-cache, must-revalidate",
}
DESKTOP_DOWNLOAD_HTML_HEADERS = {
    **MINIAPP_HTML_HEADERS,
    # Browsers ignore frame-ancestors inside a meta CSP. It must be delivered
    # as an HTTP response header for the download page to resist framing.
    "Content-Security-Policy": "frame-ancestors 'none'",
    "X-Frame-Options": "DENY",
}
# Heavy, version-busted static assets (loaded as `file.js?v=YYYYMMDD`) can be cached
# long-term: a content change bumps the `?v=` query and busts the cache. Without this
# the 2.9 MB dictionary re-downloads on every page/iframe open, making the Mini App slow.
STATIC_ASSET_HEADERS = {
    "Cache-Control": "public, max-age=31536000, immutable",
}
COURSE_DATA_FILES = {
    "hsk1": "app/static/course_data/hsk1.json",
    "hsk2": "app/static/course_data/hsk2.json",
    "hsk3": "app/static/course_data/hsk3.json",
    "hsk4a": "app/static/course_data/hsk4a.json",
    "hsk4b": "app/static/course_data/hsk4b.json",
}
ADMIN_MINIAPP_SECTIONS = {
    "stats": ("📊 Statistika", "adm:stats"),
    "user_search": ("🔎 Foydalanuvchi qidirish", "adm:user_search_info"),
    "portfolio": ("💼 Portfel", "adm:portfolio"),
    "prices": ("💳 Obuna narxlari", "adm:prices"),
    "hsk30": ("🆕 HSK 3.0", "adm:hsk30"),
    "course_access": ("📚 Kurs access", "adm:course_access"),
    "channels": ("📣 Majburiy kanal obunasi", "adm:channels"),
    "delete_user": ("🗑 Foydalanuvchini o'chirish", "adm:deleteuser_info"),
    "broadcast": ("📢 Ommaviy xabar", "adm:broadcast_info"),
    "ads": ("📣 Reklama kampaniyasi", "adm:ads_panel"),
    "release_feedback": ("🆕 Yangilik fikri", "adm:release_feedback"),
    "discount": ("🎁 Chegirma boshqaruv", "adm:discount_panel"),
    "partners": ("🤝 Hamkorlar", "adm:partners"),
    "help": ("🆘 Yordam sozlamalari", "adm:help_settings"),
    "give_access": ("✅ Obuna berish", "adm:giveaccess_info"),
    "audio": ("🎵 Audio boshqaruv", "adm:audio_panel"),
}


def miniapp_file_response(path: str) -> FileResponse:
    return FileResponse(path, headers=MINIAPP_HTML_HEADERS)


def static_asset_response(path: str, media_type: str | None = None) -> FileResponse:
    return FileResponse(path, media_type=media_type, headers=STATIC_ASSET_HEADERS)


def static_json_response(path: str) -> FileResponse:
    return FileResponse(path, media_type="application/json")


def bot_username_value() -> str:
    """Kanonik bot username — yagona manba BOT_USERNAME env. Sozlanmagan bo'lsa
    joriy bot (@darsi_chini_bot) ga tushadi, eski @hsk_ai_bot ga emas."""
    return (settings.BOT_USERNAME or "darsi_chini_bot").strip().lstrip("@") or "darsi_chini_bot"


async def _desktop_latest_versions() -> dict[str, str]:
    return await resolve_desktop_latest_versions(settings)


async def _android_latest_release(session) -> dict[str, object] | None:
    """The build the bot hands out right now, or nothing if it cannot be read.

    A missing release must leave the version column empty rather than make
    every installed phone look up to date.
    """

    try:
        release = await AndroidReleaseService(session).serve()
    except Exception:
        logger.exception("Android release could not be read for admin statistics")
        return None
    if release is None:
        return None
    return {
        "version_name": release.version_name,
        "version_code": release.version_code,
    }


def _admin_miniapp_user_id(request: Request) -> int | None:
    init_data = request.headers.get("X-Telegram-Init-Data", "")
    return extract_fresh_verified_webapp_user_id(
        init_data,
        settings.BOT_TOKEN,
        max_age_seconds=settings.ADMIN_MINIAPP_AUTH_MAX_AGE_SECONDS,
    )


def _is_admin_id(telegram_id: int | None) -> bool:
    return bool(telegram_id and telegram_id in settings.admin_id_list)


def _admin_auth_error(telegram_id: int | None) -> JSONResponse | None:
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    if not _is_admin_id(telegram_id):
        return JSONResponse(status_code=403, content={"ok": False, "error": "admin_only"})
    return None


def _admin_miniapp_guard(request: Request):
    """Ajratilgan admin routerlari uchun yagona tekshiruv.

    Admin tekshiruvi mantiqi shu yerda qoladi; routerlar uni chaqiradi.
    """
    telegram_id = _admin_miniapp_user_id(request)
    return telegram_id, _admin_auth_error(telegram_id)


def _mini_label(value: str | None, labels: dict[str, str]) -> str:
    return labels.get(str(value or "").lower(), value or "—")


def _mini_plan_label(value: str | None) -> str:
    return _mini_label(value, {"10_days": "10 kun", "1_month": "1 oy", "3_months": "3 oy", "hsk30_unlock": "HSK 3.0 ochish"})


def _mini_method_label(value: str | None) -> str:
    return _mini_label(value, {"visa": "Visa/karta", "alipay": "Alipay", "wechat": "WeChat"})


def _mini_dt(value) -> str:
    if not value:
        return "—"
    try:
        return value.astimezone(timezone(timedelta(hours=8))).strftime("%d.%m.%Y %H:%M")
    except Exception:
        return str(value)


def _mini_usd(value) -> str:
    try:
        return f"${float(value or 0):.2f}"
    except (TypeError, ValueError):
        return "$0.00"




async def _admin_miniapp_management_payload(session) -> dict:
    setting_repo = BotSettingRepository(session)
    prices = await SubscriptionPriceService(session).all_prices()
    channels_service = RequiredChannelService(session)
    channel_rows = await channels_service.list_channels()
    portfolio = PortfolioService(session)
    portfolio_summary = await portfolio.get_summary()
    portfolio_history = await portfolio.list_history(limit=12)
    ad_repo = AdCampaignRepository(session)
    feedback_repo = ReleaseFeedbackRepository(session)
    discount_repo = DiscountCampaignRepository(session)
    partner_service = PartnerService(session)
    partner_stats = await partner_service.overall_stats()
    pending_partners = await partner_service.repo.list_by_status("pending", limit=12)
    active_partners = await partner_service.repo.list_by_status("active", limit=30)
    blocked_partners = await partner_service.repo.list_by_status("blocked", limit=20)
    open_payouts = await partner_service.repo.list_open_payouts(limit=12)
    course_access = await CourseAccessPolicyService(session).get_payload()
    sales_experiment = (
        await CourseSalesExperimentService(session).get_settings()
    ).public_payload()
    desktop_app_promo = await get_desktop_app_promo_settings(session)

    active_partner_rows = []
    for item in active_partners:
        balance = await partner_service.get_balance(item)
        active_partner_rows.append({
            "id": item.id,
            "telegram_id": item.user_telegram_id,
            "contact_username": item.contact_username,
            "promotion_channel": item.promotion_channel,
            "audience_size": item.audience_size,
            "referrals": int(balance.referrals),
            "paid_referrals": int(balance.paid_referrals),
            "balance_usd": _mini_usd(balance.balance_usd),
            "in_progress_usd": _mini_usd(balance.in_progress_usd),
            "withdrawn_usd": _mini_usd(balance.withdrawn_usd),
            "approved_at": _mini_dt(item.approved_at),
        })
    blocked_partner_rows = [
        {
            "id": item.id,
            "telegram_id": item.user_telegram_id,
            "contact_username": item.contact_username,
            "promotion_channel": item.promotion_channel,
            "blocked_at": _mini_dt(item.blocked_at),
        }
        for item in blocked_partners
    ]
    audio_repo = CourseAudioRepository(session)

    recent_ads = []
    for item in await ad_repo.list_recent(limit=8):
        recent_ads.append({
            "id": item.id,
            "title": item.title,
            "text": item.message_text or "",
            "active": bool(item.is_active),
            "rounds_sent": int(item.rounds_sent or 0),
            "send_count_total": int(item.send_count_total or 0),
            "languages": decode_ad_languages(item.target_languages),
            "track": getattr(item, "target_track", None) or "",
            "level": getattr(item, "target_level", None) or "",
            "starts_at": _mini_dt(item.starts_at),
            "ends_at": _mini_dt(item.ends_at),
        })

    recent_feedback = []
    for item in await feedback_repo.list_recent_campaigns(limit=8):
        recent_feedback.append({
            "id": item.id,
            "title": item.title,
            "text": item.message_text or "",
            "status": item.status,
            "sent": int(item.sent_count or 0),
            "failed": int(item.failed_count or 0),
            "languages": decode_feedback_languages(item.target_languages),
            "send_at": _mini_dt(item.send_at),
        })

    recent_discounts = []
    for item in await discount_repo.list_recent(limit=8):
        recent_discounts.append({
            "id": item.id,
            "title": item.title,
            "percent": int(item.percent or 0),
            "active": bool(item.is_active),
            "audience_status": item.audience_status or "barcha",
            "language": item.audience_language or "barcha",
            "payment_method": item.payment_method or "barcha",
            "plan_type": item.plan_type or "barcha",
            "starts_at": _mini_dt(item.starts_at),
            "ends_at": _mini_dt(item.ends_at),
            "used": await discount_repo.count_used(item.id),
        })

    audio_summary = []
    for level in ("hsk1", "hsk2", "hsk3", "hsk4"):
        audio_summary.append({
            "level": level.upper(),
            "lessons": int(await audio_repo.count_uploaded_lessons(level)),
        })

    qr_service = PaymentQrCodeService(session)
    hsk30_unlock_service = Hsk30UnlockService(session)
    hsk30_unlock_price = await hsk30_unlock_service.price_tjs()
    hsk30_unlock_qr = {}
    for method in ("alipay", "wechat"):
        hsk30_unlock_qr[method] = bool(
            await qr_service.get_file_id(
                scope=HSK30_UNLOCK_QR_SCOPE,
                payment_method=method,
                plan_type=HSK30_UNLOCK_PLAN_TYPE,
                amount=hsk30_unlock_price,
                currency="TJS",
            )
        )

    hsk30_active_users = int(
        (
            await session.execute(
                select(func.count(User.id)).where(
                    User.status != "blocked",
                    User.level.like("nhsk%"),
                )
            )
        ).scalar_one()
        or 0
    )
    hsk30_track_users = int(
        (
            await session.execute(
                select(func.count(func.distinct(CourseTrackState.user_id))).where(
                    CourseTrackState.track == "hsk30"
                )
            )
        ).scalar_one()
        or 0
    )
    hsk30_unlocked_users = int(
        (
            await session.execute(
                select(func.count(func.distinct(CourseTrackState.user_id))).where(
                    CourseTrackState.track == "hsk30",
                    CourseTrackState.unlocked_at.is_not(None),
                )
            )
        ).scalar_one()
        or 0
    )
    hsk30_promo_users = int(
        (
            await session.execute(
                select(func.count(CourseMiniAppProfile.id)).where(
                    CourseMiniAppProfile.hsk30_promo_shown_count > 0
                )
            )
        ).scalar_one()
        or 0
    )
    hsk30_promo_impressions = int(
        (
            await session.execute(
                select(
                    func.coalesce(
                        func.sum(CourseMiniAppProfile.hsk30_promo_shown_count),
                        0,
                    )
                )
            )
        ).scalar_one()
        or 0
    )

    price_items = []
    for price in prices:
        is_qr = PaymentQrCodeService.is_qr_method(price.payment_method)
        qr_set = False
        if is_qr:
            file_id = await qr_service.get_file_id(
                scope=SUBSCRIPTION_QR_SCOPE,
                payment_method=price.payment_method,
                plan_type=price.plan_type,
                amount=int(price.amount),
                currency=price.currency,
            )
            qr_set = bool(file_id)
        price_items.append({
            "method": price.payment_method,
            "method_label": _mini_method_label(price.payment_method),
            "plan": price.plan_type,
            "plan_label": _mini_plan_label(price.plan_type),
            "amount": int(price.amount),
            "currency": price.currency,
            "text": format_subscription_price(price.amount, price.currency),
            "qr_method": is_qr,
            "qr_set": qr_set,
        })

    return {
        "ok": True,
        "prices": price_items,
        "payment_details": (await setting_repo.get(PAYMENT_DETAILS_KEY) or settings.PAYMENT_DETAILS or "").strip(),
        "payment_details_alif": (await setting_repo.get(PAYMENT_DETAILS_ALIF_KEY) or "").strip(),
        "hsk30": {
            "enabled": await Hsk30FeatureService(session).is_enabled(),
            "live_levels": list(await Hsk30FeatureService(session).live_levels()),
            "new_badge": await Hsk30FeatureService(session).new_badge(),
            "unlock_payment_enabled": await hsk30_unlock_service.payment_enabled(),
            "unlock_price_tjs": hsk30_unlock_price,
            "unlock_plan_type": HSK30_UNLOCK_PLAN_TYPE,
            "qr": hsk30_unlock_qr,
            "stats": {
                "active_users": hsk30_active_users,
                "track_users": hsk30_track_users,
                "permanent_unlock_users": hsk30_unlocked_users,
                "promo_users": hsk30_promo_users,
                "promo_impressions": hsk30_promo_impressions,
            },
        },
        "gemini": {
            "configured": bool(settings.GEMINI_API_KEY),
            "active_model": await get_active_gemini_model(),
            "options": GEMINI_MODEL_OPTIONS,
        },
        "course_access": course_access,
        # Markaziy dvigatelning ko'chirish holati: qaysi harakat hali kuzatuvda,
        # qaysi biri allaqachon qaror qabul qilyapti.
        "entitlement_rollout": await EntitlementShadowService(session).get_rollout(),
        # Bepul/trial limitlari. Ilgari bular Python konstantasi edi va
        # o'zgartirish uchun deploy kerak bo'lardi.
        "limits_config": await LimitConfigService(session).get_payload(),
        # Reklama joylari: dars yakuni va ekran markazi, har biri alohida.
        "ad_placements": (await AdPlacementService(session).get_settings()).public_payload(),
        # NXT-019: last 7 days of views per placement and platform (totals only).
        "ad_view_stats": await AdPlacementService(session).view_stats(),
        "sales_experiment": sales_experiment,
        "desktop_app_promo": desktop_app_promo.payload(),
        "channels": {
            "enabled": await channels_service.is_enabled(),
            "items": [
                {
                    "id": item.id,
                    "title": item.title,
                    "chat_id": item.chat_id,
                    "invite_link": item.invite_link or "",
                    "active": bool(item.is_active),
                }
                for item in channel_rows
            ],
        },
        "help": {
            "admin_contact": admin_contact_url(await setting_repo.get(ADMIN_CONTACT_KEY)) or (await setting_repo.get(ADMIN_CONTACT_KEY) or ""),
            "links": [],  # Compatibility with cached legacy UI; tutorials retired.
        },
        "portfolio": {
            "summary": {
                "approved_payments": portfolio_summary.approved_payments,
                "gross_revenue_usd": _mini_usd(portfolio_summary.gross_revenue_usd),
                "subscription_profit_usd": _mini_usd(portfolio_summary.subscription_profit_usd),
                "manual_profit_usd": _mini_usd(portfolio_summary.manual_profit_usd),
                "manual_expense_usd": _mini_usd(portfolio_summary.manual_expense_usd),
                "net_usd": _mini_usd(portfolio_summary.net_usd),
            },
            "history": [
                {
                    "id": item.id,
                    "type": item.transaction_type,
                    "source": item.source,
                    "amount_usd": _mini_usd(item.amount_usd),
                    "original": (
                        f"{item.original_amount:g} {item.original_currency}"
                        if item.original_amount is not None and item.original_currency
                        else ""
                    ),
                    "note": item.note or "",
                    "created_at": _mini_dt(item.created_at),
                }
                for item in portfolio_history
            ],
        },
        "campaigns": {
            "ads": recent_ads,
            "release_feedback": recent_feedback,
            "discounts": recent_discounts,
        },
        "partners": {
            "stats": {key: str(value) for key, value in partner_stats.items()},
            "active": active_partner_rows,
            "blocked": blocked_partner_rows,
            "pending": [
                {
                    "id": item.id,
                    "telegram_id": item.user_telegram_id,
                    "promotion_channel": item.promotion_channel,
                    "audience_size": item.audience_size,
                    "contact_username": item.contact_username,
                    "created_at": _mini_dt(item.created_at),
                }
                for item in pending_partners
            ],
            "payouts": [
                {
                    "id": item.id,
                    "partner_id": item.partner_id,
                    "amount_usd": _mini_usd(item.amount_usd),
                    "local_amount": f"{item.local_amount:.2f} {item.local_currency}",
                    "status": item.status,
                    "method": item.payment_method,
                    "account": item.account_details,
                    "created_at": _mini_dt(item.created_at),
                }
                for item in open_payouts
            ],
        },
        "audio": audio_summary,
    }


def _admin_access_label(state: str) -> str:
    return {
        EntitlementState.PRO_ACTIVE: "Pullik obuna",
        EntitlementState.TRIAL_ACTIVE: "Pro trial",
        EntitlementState.TEMP_ACCESS: "Vaqtinchalik access",
        EntitlementState.EXPIRED: "Muddati tugagan",
        EntitlementState.BLOCKED: "Bloklangan",
        EntitlementState.FREE: "Bepul",
    }.get(state, "Bepul")


def _admin_aware_dt(value):
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _admin_dt_close(left, right, *, seconds: int = 10) -> bool:
    left = _admin_aware_dt(left)
    right = _admin_aware_dt(right)
    if not left or not right:
        return False
    return abs((left - right).total_seconds()) <= seconds


async def _admin_access_meta(session, user, payments: list) -> dict:
    """Admin UI uchun accessni billingdan ajratib, odam tushunadigan sabab bilan qaytaradi."""
    now = datetime.now(timezone.utc)
    state = resolve_state(user, now=now)
    starts_at = (
        getattr(user, "pro_trial_started_at", None)
        if state == EntitlementState.TRIAL_ACTIVE
        else getattr(user, "start_date", None)
    )
    ends_at = access_expires_at(user, state, now=now)
    source = ""
    source_label = "—"

    if state == EntitlementState.PRO_ACTIVE:
        approved = next(
            (
                item
                for item in payments
                if getattr(item, "payment_status", "") == "approved"
                and getattr(item, "plan_type", "") != HSK30_UNLOCK_PLAN_TYPE
            ),
            None,
        )
        approved_at = (
            getattr(approved, "reviewed_at", None) or getattr(approved, "submitted_at", None)
            if approved
            else None
        )
        paid_window_matches = approved and _admin_dt_close(starts_at, approved_at, seconds=600)
        if approved and not starts_at and approved_at and ends_at:
            duration_days = PLAN_DURATIONS.get(getattr(approved, "plan_type", ""))
            expected_end = _admin_aware_dt(approved_at)
            if duration_days and expected_end:
                expected_end = expected_end + timedelta(days=duration_days)
                paid_window_matches = _admin_dt_close(ends_at, expected_end, seconds=900)
        if paid_window_matches:
            source = "payment"
            source_label = "To'lov orqali"
            if not starts_at:
                starts_at = approved_at
        else:
            source = "manual_admin"
            source_label = "Admin qo'lda bergan"

    elif state == EntitlementState.TRIAL_ACTIVE:
        source = "pro_trial"
        trial_source = str(getattr(user, "pro_trial_source", "") or "").strip()
        source_label = {
            "miniapp_trial": "Mini App Pro trial",
            "android_trial": "Android Pro trial",
            "desktop_trial": "Desktop Pro trial",
        }.get(trial_source, "7 kunlik Pro trial")

    elif state == EntitlementState.TEMP_ACCESS:
        referral_budget = (
            await session.execute(
                select(AIUsageBudget)
                .where(
                    owner_clause(AIUsageBudget, user),
                    AIUsageBudget.plan_type == REFERRAL_TRIAL_PLAN_TYPE,
                )
                .order_by(AIUsageBudget.id.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if (
            referral_budget
            and _admin_dt_close(ends_at, referral_budget.ends_at, seconds=10)
            and (
                not starts_at
                or _admin_dt_close(starts_at, referral_budget.starts_at, seconds=10)
            )
        ):
            source = "referral_reward"
            source_label = "Referral mukofoti"
            if not starts_at:
                starts_at = referral_budget.starts_at
        else:
            release_delivery = (
                await session.execute(
                    select(ReleaseFeedbackDelivery)
                    .where(
                        (ReleaseFeedbackDelivery.user_telegram_id == user.telegram_id
                         if user.telegram_id else False),
                        ReleaseFeedbackDelivery.trial_granted_until.is_not(None),
                    )
                    .order_by(ReleaseFeedbackDelivery.try_clicked_at.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()
            if release_delivery and _admin_dt_close(
                ends_at, release_delivery.trial_granted_until, seconds=60
            ):
                source = "release_feedback"
                source_label = "Yangilikni sinash uchun access"
                if not starts_at:
                    starts_at = release_delivery.try_clicked_at
            else:
                feedback = (
                    await session.execute(
                        select(BotFeedback)
                        .where(
                            owner_clause(BotFeedback, user, telegram_column="telegram_id"),
                            BotFeedback.reward_granted_at.is_not(None),
                        )
                        .order_by(BotFeedback.reward_granted_at.desc())
                        .limit(1)
                    )
                ).scalar_one_or_none()
                if feedback:
                    reward_at = _admin_aware_dt(feedback.reward_granted_at)
                    end_at = _admin_aware_dt(ends_at)
                    if reward_at and end_at and reward_at <= end_at and end_at - reward_at <= timedelta(days=1):
                        source = "feedback_reward"
                        source_label = "Feedback uchun vaqtinchalik access"
                        if not starts_at:
                            starts_at = reward_at
        if not source:
            source = "temporary_access"
            source_label = "Vaqtinchalik access"

    return {
        "type": state,
        "label": _admin_access_label(state),
        "source": source,
        "source_label": source_label,
        "starts_at": _mini_dt(starts_at) if starts_at else "",
        "ends_at": _mini_dt(ends_at) if ends_at else "",
        "is_paid": state == EntitlementState.PRO_ACTIVE,
    }


async def _admin_referral_meta(session, user) -> dict:
    referrer = None
    if user.referrer_id or user.referred_by_telegram_id:
        repo = UserRepository(session)
        referrer_user = (await repo.get_by_user_id(user.referrer_id) if user.referrer_id
                         else await repo.get_by_telegram_id(user.referred_by_telegram_id))
        referrer = {
            "user_id": referrer_user.id if referrer_user else user.referrer_id,
            "telegram_id": referrer_user.telegram_id if referrer_user else user.referred_by_telegram_id,
            "name": (referrer_user.full_name or "Nomsiz") if referrer_user else "",
            "username": referrer_user.username if referrer_user else "",
        }

    total = (
        await session.execute(
            select(func.count())
            .select_from(Referral)
            .where(referral_owner_clause("referrer", user))
        )
    ).scalar() or 0
    active = (
        await session.execute(
            select(func.count())
            .select_from(Referral)
            .where(
                referral_owner_clause("referrer", user),
                Referral.status == "active",
            )
        )
    ).scalar() or 0
    return {
        "referred_by": referrer,
        "own_code": user.referral_code or "",
        "invited_total": int(total),
        "invited_active": int(active),
    }


async def _admin_course_streaks(session, user_ids, *, now: datetime) -> dict[int, int]:
    """ALR-06: the course streak each learner sees, read-only (no profile is created)."""
    return await CourseGamificationService.visible_streaks_for_users(
        session, user_ids, now=now,
    )


async def _admin_user_payload(session, user) -> dict:
    payments = await PaymentRepository(session).list_by_user(user, limit=10)
    access = await _admin_access_meta(session, user, payments)
    referral = await _admin_referral_meta(session, user)
    bonus_total = int(user.bonus_questions or 0)
    bonus_used = int(user.bonus_questions_used or 0)
    has_pending_payment = bool(
        (
            await session.execute(
                select(Payment.id)
                .where(
                    owner_clause(Payment, user),
                    Payment.payment_status == "pending",
                )
                .limit(1)
            )
        ).scalar()
    )
    reachability_rows = list(
        (
            await session.execute(
                select(BotReachabilityEvent)
                .where(owner_clause(BotReachabilityEvent, user, telegram_column="telegram_id"))
                .order_by(BotReachabilityEvent.created_at.desc(), BotReachabilityEvent.id.desc())
                .limit(12)
            )
        ).scalars().all()
    )

    client_activity_after_block = {
        "miniapp_opened_at": "",
        "android_opened_at": "",
        "desktop_opened_at": "",
    }
    if BotBlockStatusService.is_bot_blocked(user) and user.bot_blocked_at:
        activity_names = (
            "miniapp_opened",
            "android_app_opened",
            "desktop_app_opened",
        )
        activity_rows = (
            await session.execute(
                select(
                    CourseMiniAppEvent.event_name,
                    func.max(CourseMiniAppEvent.created_at).label("last_at"),
                )
                .where(
                    owner_clause(CourseMiniAppEvent, user, telegram_column="telegram_id"),
                    CourseMiniAppEvent.created_at >= user.bot_blocked_at,
                    CourseMiniAppEvent.event_name.in_(activity_names),
                )
                .group_by(CourseMiniAppEvent.event_name)
            )
        ).all()
        activity_by_name = {str(row.event_name): row.last_at for row in activity_rows}
        client_activity_after_block = {
            "miniapp_opened_at": _mini_dt(activity_by_name.get("miniapp_opened")),
            "android_opened_at": _mini_dt(activity_by_name.get("android_app_opened")),
            "desktop_opened_at": _mini_dt(activity_by_name.get("desktop_app_opened")),
        }
    block_cause = await BotBlockCauseService(session).analyze(user)
    devices = await UserDeviceInventoryService(session).snapshot(user)
    now = datetime.now(timezone.utc)
    today_start = admin_miniapp_today_start(now)
    hot_since = now - HOT_LEAD_ACTIVITY_WINDOW
    course_streak = (await _admin_course_streaks(session, [user.id], now=now)).get(user.id, 0)
    return {
        "ok": True,
        "user": {
            "id": user.telegram_id,
            "account_id": user.id,
            "name": user.full_name or "Nomsiz",
            "username": user.username,
            "language": user.language,
            "level": user.level,
            "learning_mode": user.learning_mode,
            "status": user.status,
            "status_label": user.status or "—",
            "bot_blocked": BotBlockStatusService.is_bot_blocked(user),
            "bot_blocked_at": _mini_dt(user.bot_blocked_at),
            "bot_unblocked_at": _mini_dt(user.bot_unblocked_at),
            "last_bot_block_check_at": _mini_dt(user.last_bot_block_check_at),
            "bot_block_reason": user.bot_block_reason or "",
            "payment_status": user.payment_status,
            "has_pending_payment": has_pending_payment,
            "payment_method": user.payment_method,
            "selected_plan_type": user.selected_plan_type,
            "start_date": _mini_dt(user.start_date),
            "end_date": _mini_dt(user.end_date),
            "questions": f"{user.questions_used}/{user.question_limit}",
            "bonus_left": max((user.bonus_questions or 0) - (user.bonus_questions_used or 0), 0),
            "streak": course_streak,
            "created_at": _mini_dt(user.created_at),
            "last_active_at": _mini_dt(user.last_active_at),
            "active_today": is_admin_active_today(user, today_start),
            "hot_lead": (
                is_admin_hot_lead(user, hot_since)
                and not has_pending_payment
            ),
            "referral_code": user.referral_code or "",
            "referred_by_telegram_id": user.referred_by_telegram_id,
            "access": access,
            "referral": referral,
            "bot_reachability_history": [
                {
                    "type": item.event_type,
                    "source": item.source,
                    "created_at": _mini_dt(item.created_at),
                }
                for item in reachability_rows
            ],
            "client_activity_after_bot_block": client_activity_after_block,
            "devices": devices,
            "bot_block_cause": block_cause,
            "bonus": {
                "total": bonus_total,
                "used": bonus_used,
                "left": max(bonus_total - bonus_used, 0),
            },
        },
        "payments": [
            {
                "id": payment.id,
                "status": payment.payment_status,
                "plan": _mini_plan_label(payment.plan_type),
                "method": _mini_method_label(payment.payment_method),
                "source": getattr(payment, "source", "telegram_bot"),
                "amount": format_subscription_price(payment.amount, payment.currency),
                "submitted_at": _mini_dt(payment.submitted_at),
                "reviewed_at": _mini_dt(payment.reviewed_at),
                "discount_source": payment.discount_source or "none",
                "comment": payment.admin_comment or "",
            }
            for payment in payments
        ],
    }


def _admin_user_card_payload(
    user,
    *,
    now: datetime | None = None,
    has_pending_payment: bool = False,
    course_streak: int = 0,
) -> dict:
    now = now or datetime.now(timezone.utc)
    today_start = admin_miniapp_today_start(now)
    hot_since = now - HOT_LEAD_ACTIVITY_WINDOW
    bonus_left = max((user.bonus_questions or 0) - (user.bonus_questions_used or 0), 0)
    access_state = resolve_state(user, now=now)
    access_end = access_expires_at(user, access_state, now=now)
    return {
        "id": user.telegram_id,
        "account_id": user.id,
        "name": user.full_name or "Nomsiz",
        "username": user.username,
        "language": user.language or "—",
        "level": user.level or "—",
        "mode": "Kurs" if user.learning_mode == "course" else "Savol-javob",
        "status": user.status,
        "status_label": user.status or "—",
        "bot_blocked": BotBlockStatusService.is_bot_blocked(user),
        "bot_blocked_at": _mini_dt(user.bot_blocked_at),
        "bot_unblocked_at": _mini_dt(user.bot_unblocked_at),
        "last_bot_block_check_at": _mini_dt(user.last_bot_block_check_at),
        "bot_block_reason": user.bot_block_reason or "",
        "payment_status": user.payment_status,
        "payment_label": user.payment_status or "—",
        "has_pending_payment": bool(has_pending_payment),
        "plan": _mini_plan_label(user.selected_plan_type),
        "method": _mini_method_label(user.payment_method),
        "end_date": _mini_dt(user.end_date) if user.end_date else "",
        "access_type": access_state,
        "access_label": _admin_access_label(access_state),
        "access_ends_at": _mini_dt(access_end) if access_end else "",
        "last_active": _mini_dt(user.last_active_at),
        "active_today": is_admin_active_today(user, today_start),
        "hot_lead": (
            is_admin_hot_lead(user, hot_since)
            and not has_pending_payment
        ),
        "questions": f"{user.questions_used}/{user.question_limit}",
        "bonus_left": bonus_left,
        "streak": int(course_streak or 0),
    }


async def _review_admin_payment(
    session,
    *,
    payment_id: int,
    action: str,
    reason: str | None,
) -> tuple[dict, int]:
    # Telegram authorization stays in its existing route. The shared decision
    # never commits; this adapter retains the legacy commit + delivery boundary.
    try:
        if not session.in_transaction():
            await session.begin()
        payment, user = await lock_pending_payment(session, payment_id)
        result = await review_locked_payment(
            session, payment=payment, user=user, decision=action,
            comment=("approved by admin mini app" if action == "approve"
                     else (reason or "rejected by admin mini app").strip()[:300]),
        )
        await session.commit()
    except PaymentReviewError as exc:
        if str(exc) in {"subscription_activation_failed", "hsk30_unlock_failed"}:
            await session.rollback()
        return {"ok": False, "error": str(exc)}, exc.status
    await _emit_admin_payment_review_effects(session, result)
    return result.response, 200


async def _emit_admin_payment_review_effects(session, result, *, source_prefix="admin_miniapp"):
    """Post-commit only; delivery is best effort, not financial execution."""
    payment, user, action = result.payment, result.user, result.decision
    partner, commission_usd, unlocked_bonus = result.partner, result.commission_usd, result.unlocked_bonus
    for event in result.deferred_events:
        await ConversionFunnelService().record(**event)
    if action == "approve":
        if payment.plan_type == HSK30_UNLOCK_PLAN_TYPE:
            await ConversionFunnelService().record(
                event_name="hsk30_unlock_approved",
                user=user,
                telegram_id=payment.user_telegram_id,
                source=f"{source_prefix}_payment_approve",
                payment_id=payment.id,
                payload={
                    "plan_type": payment.plan_type,
                    "payment_method": payment.payment_method,
                },
            )
            async with async_session_maker() as analytics_session:
                course_event = await CourseMiniAppAnalyticsService(
                    analytics_session
                ).record_server_event(
                    event_name="hsk30_unlock_approved",
                    telegram_id=payment.user_telegram_id,
                    user_id=getattr(user, "id", None),
                    source=f"{source_prefix}_payment_approve",
                    dedupe_key=f"hsk30-unlock-payment:{payment.id}",
                    payload={
                        "plan_type": payment.plan_type,
                        "payment_method": payment.payment_method,
                    },
                )
                if course_event.get("recorded"):
                    await analytics_session.commit()
            with contextlib.suppress(Exception):
                await PaymentNotifyService(session).notify_hsk30_unlock_approved(
                    bot=bot,
                    user=user,
                    payment=payment,
                )
            return {"ok": True, "status": "approved", "product": HSK30_UNLOCK_PLAN_TYPE}, 200

        await ConversionFunnelService().record(
            event_name="payment_approved",
            user=user,
            telegram_id=payment.user_telegram_id,
            source=f"{source_prefix}_payment_approve",
            payment_id=payment.id,
            payload={
                "plan_type": payment.plan_type,
                "payment_method": payment.payment_method,
            },
        )
        async with async_session_maker() as analytics_session:
            course_event = await CourseMiniAppAnalyticsService(
                analytics_session
            ).record_server_event(
                event_name="subscription_approved",
                telegram_id=payment.user_telegram_id,
                user_id=getattr(user, "id", None),
                source=f"{source_prefix}_payment_approve",
                dedupe_key=f"payment:{payment.id}",
                payload={
                    "plan_type": payment.plan_type,
                    "payment_method": payment.payment_method,
                },
            )
            if course_event.get("recorded"):
                await analytics_session.commit()
        with contextlib.suppress(Exception):
            await PaymentNotifyService(session).notify_payment_approved(
                bot=bot,
                user=user,
                payment=payment,
            )
        if partner:
            with contextlib.suppress(Exception):
                await PartnerService(session).notify_partner(
                    bot,
                    partner,
                    "partner_commission_notification",
                    commission=f"${commission_usd:.2f}",
                    include_bonus_line=unlocked_bonus,
                )
        return {"ok": True, "status": "approved"}, 200

    if action == "reject":
        await ConversionFunnelService().record(
            event_name=(
                "hsk30_unlock_rejected"
                if payment.plan_type == HSK30_UNLOCK_PLAN_TYPE
                else "payment_rejected"
            ),
            user=user,
            telegram_id=payment.user_telegram_id,
            source=f"{source_prefix}_payment_reject",
            payment_id=payment.id,
            payload={"plan_type": payment.plan_type, "payment_method": payment.payment_method, "reason": payment.admin_comment},
        )
        with contextlib.suppress(Exception):
            notifier = PaymentNotifyService(session)
            if payment.plan_type == HSK30_UNLOCK_PLAN_TYPE:
                await notifier.notify_hsk30_unlock_rejected(
                    bot=bot,
                    user=user,
                    payment=payment,
                )
            else:
                await notifier.notify_payment_rejected(
                    bot=bot,
                    user=user,
                    reason=None,
                    plan_type=payment.plan_type,
                    payment=payment,
                )
        return {"ok": True, "status": "rejected"}, 200


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/hsk-lugat.html")
async def hsk_lugat_miniapp():
    return miniapp_file_response("app/static/hsk-lugat.html")


@app.get("/hsk-gaplar.html")
async def hsk_gaplar_miniapp():
    return miniapp_file_response("app/static/hsk-gaplar.html")


# hsk-data.js ikkiga bo'lindi: mashq sahifalari (recognition/pronunciation) faqat
# WORDS'ga muhtoj, lekin ilgari 2.8 MB'lik to'liq faylni parse qilib turardi — bu
# har ochilishda sezilarli kechikish berardi. STROKES/EXAMPLES/HSK4_GRAMMAR endi
# alohida faylda va faqat hsk-lugat.html uni yuklaydi.
@app.get("/hsk-words.js")
async def hsk_words_script():
    return static_asset_response("app/static/hsk-words.js", "application/javascript")


@app.get("/hsk-extra.js")
async def hsk_extra_script():
    return static_asset_response("app/static/hsk-extra.js", "application/javascript")


@app.get("/hsk-data.js")
async def hsk_data_script():
    return static_asset_response("app/static/hsk-data.js", "application/javascript")


@app.get("/admin.html")
async def admin_control_miniapp():
    return miniapp_file_response("app/static/admin.html")


@app.get("/subscription.html")
async def subscription_miniapp():
    return miniapp_file_response("app/static/subscription.html")


@app.get("/course_data/{level}.json")
async def course_data_file(level: str):
    path = COURSE_DATA_FILES.get(str(level or "").strip().lower())
    if not path:
        return JSONResponse(status_code=404, content={"ok": False, "error": "course_data_not_found"})
    return static_json_response(path)


# ── Course v3 Mini App ──────────────────────────────────────────────────────

_COURSE_V3_PAGES = {"onboarding", "li_onboarding", "recognition", "pronunciation", "test", "mistakes", "voice", "memorize"}
_COURSE_V3_LEVELS = {"hsk1", "hsk2", "hsk3", "hsk4", "nhsk1", "nhsk2", "nhsk3"}


def _course_v3_level(value: str | None) -> str:
    normalized = str(value or "").strip().lower()
    return normalized if normalized in _COURSE_V3_LEVELS else "hsk1"


# Band tugaganda keyingi HSK bandiga avtomatik o'tish (user.level yangilanadi).
_COURSE_V3_NEXT_BAND = {"hsk1": "hsk2", "hsk2": "hsk3", "hsk3": "hsk4", "nhsk1": "nhsk2", "nhsk2": "nhsk3"}

# Darslar mini-qismlarga bo'lingandan keyin band chegarasi legacy
# course_lessons jadvalidan emas, parts_manifest.json dan aniqlanadi.
def _course_v3_total_parts(level: str) -> int:
    from app.services.course_v3_parts import total_parts

    return total_parts(_course_v3_level(level))


def _course_v3_user_level(user) -> str:
    return _course_v3_level(getattr(user, "level", None))


async def _course_v3_foundation_is_blocked(session, user, level: str) -> bool:
    if (level != "hsk1"
            or str(getattr(user, "level", "") or "").strip().lower() != "beginner"):
        return False
    foundation = await CourseMiniAppProfileService(session).foundation_status(user)
    return bool(foundation.get("required") and not foundation.get("completed"))


def _course_v3_user_lang(user) -> str:
    return normalize_miniapp_lang(getattr(user, "language", None))


async def _course_v3_next_level_release(session, level: str) -> tuple[str | None, str | None]:
    """Return (live_next_level, pending_next_level).

    HSK 2.0 keeps its established automatic band progression. HSK 3.0 is
    rollout-gated: checked-in N2/N3 runtime must not become public merely
    because N1 was completed.
    """

    next_band = _COURSE_V3_NEXT_BAND.get(_course_v3_level(level))
    if not next_band:
        return None, None
    if str(level or "").strip().lower().startswith("nhsk"):
        if not await Hsk30FeatureService(session).is_level_live(next_band):
            return None, next_band
    return next_band, None


def _apply_course_v3_progress_marks(data: dict, *, completed: int) -> None:
    """Yulduzchalar — tugatilgan qismning belgisi.

    Ruxsat bu yerda hal QILINMAYDI. Darhol keyin ishlaydigan
    `LessonAccessService.apply_map` har bir darsning holatini, tugatish
    huquqini va qulf sababini o'zi yozadi; shu sabab bu yerda faqat u
    tegmaydigan narsa qoladi. Ilgari bu funksiya "daraja uchun N ta bepul
    qism" qoidasini ham yozardi — o'sha qoida olib tashlangan, natijasi esa
    baribir ustidan yozilardi.
    """
    for unit in data.get("units", []):
        for lesson in unit.get("lessons", []):
            if int(lesson.get("n", 0) or 0) <= completed:
                lesson.setdefault("stars", 2)
            else:
                lesson.pop("stars", None)


@app.get("/course-v3.html")
@app.get("/course-v3")
async def course_v3_miniapp(request: Request):
    # NXT-019 (package 2): the course code loads apart from the HTML, as on the PWA.
    return miniapp_course_response(request, MINIAPP_HTML_HEADERS)


@app.get("/voice-live.js")
async def miniapp_voice_live_client():
    return static_asset_response("app/static/voice-live.js", media_type="application/javascript")


@app.get("/voice-live-worklet.js")
async def miniapp_voice_live_worklet():
    return static_asset_response("app/static/voice-live-worklet.js", media_type="application/javascript")


APP_DOWNLOADS_MARKER = "<!--APP-DOWNLOADS-->"


def _absolute_download_seo_urls(html: str, origin: str) -> str:
    """Make static download metadata canonical on the configured public origin."""

    return (
        html.replace(
            '<link rel="canonical" href="/download">',
            f'<link rel="canonical" href="{origin}/download">',
        )
        .replace(
            '<link rel="alternate" hreflang="ru" href="/download">',
            f'<link rel="alternate" hreflang="ru" href="{origin}/download">',
        )
        .replace(
            '<meta property="og:url" content="/download">',
            f'<meta property="og:url" content="{origin}/download">',
        )
        .replace(
            '<meta property="og:image" content="/assets/hsk-ai-cover.webp">',
            f'<meta property="og:image" content="{origin}/assets/hsk-ai-cover.webp">',
        )
        .replace(
            '<meta name="twitter:image" content="/assets/hsk-ai-cover.webp">',
            f'<meta name="twitter:image" content="{origin}/assets/hsk-ai-cover.webp">',
        )
    )


async def _rendered_downloads_page(query_params=None) -> Response:
    """The download page with the release facts already in the HTML.

    The page decides what to offer by fetching its status and rewriting the
    DOM. A search or AI crawler runs none of that, so it would read
    "Versiya tekshirilmoqda…" and learn nothing about what exists. The same
    facts are rendered here, in plain markup and in JSON-LD, before any script
    has a chance to run.

    Every failure falls back to the file exactly as it is: the page works
    without this, and a status lookup going wrong must not take the download
    page down with it.
    """

    path = "app/static/desktop-download.html"
    try:
        html = Path(path).read_text(encoding="utf-8")
        status = await app_download_status(
            session_factory=async_session_maker,
            settings_obj=settings,
        )
        origin = public_origin(settings)
        html = _absolute_download_seo_urls(html, origin)
        # Existing static footer and no-JS platform list share one safe PWA
        # handoff. Canonical and structured-data URLs remain query-free.
        pwa_href = html_escape(download_pwa_href(query_params), quote=True)
        html = html.replace('href="/iphone-pwa"', f'href="{pwa_href}"')
        section = downloads_section(status, origin=origin, language="ru",
                                    query_params=query_params)
        schema = app_downloads_structured_data(
            status, origin=origin, page_url="/download"
        )
        html = html.replace(APP_DOWNLOADS_MARKER, section, 1)
        if schema:
            html = html.replace("</head>", schema + "</head>", 1)
        return HTMLResponse(content=html, headers=DESKTOP_DOWNLOAD_HTML_HEADERS)
    except Exception:
        logger.exception("Download page could not be rendered; serving it plain")
        return FileResponse(path, headers=DESKTOP_DOWNLOAD_HTML_HEADERS)


@app.api_route("/download", methods=["GET", "HEAD"])
@app.api_route("/apps", methods=["GET", "HEAD"])
@app.api_route("/desktop-download.html", methods=["GET", "HEAD"])
@app.api_route("/desktop-download", methods=["GET", "HEAD"])
async def desktop_download_page(request: Request):
    redirect = legacy_public_site_redirect(request, public_origin(settings))
    if redirect is not None:
        return redirect
    if request.method == "GET":
        tags = attribution(request.query_params)
        record_event("landing_view", request.url.path, tags)
        await record_attributed_source_visit(request, async_session_maker)
    return await _rendered_downloads_page(request.query_params)


@app.get("/desktop-download-page.css")
async def desktop_download_page_styles():
    return static_asset_response(
        "app/static/desktop-download-page.css",
        "text/css",
    )


@app.get("/desktop-download-page.js")
async def desktop_download_page_script():
    return static_asset_response(
        "app/static/desktop-download-page.js",
        "application/javascript",
    )


@app.get("/assets/telegram-web-app.js")
async def telegram_web_app_script():
    return static_asset_response(
        "app/static/assets/telegram-web-app.js",
        "application/javascript",
    )


@app.get("/assets/hsk-ai-avatar.webp")
async def hsk_ai_avatar():
    return static_asset_response(
        "app/static/assets/hsk-ai-avatar.webp",
        "image/webp",
    )


@app.get("/assets/hsk-ai-logo-256.png")
async def hsk_ai_logo():
    return static_asset_response(
        "app/static/assets/hsk-ai-logo-256.png",
        "image/png",
    )


@app.get("/assets/hsk-ai-cover.webp")
async def hsk_ai_cover():
    return static_asset_response(
        "app/static/assets/hsk-ai-cover.webp",
        "image/webp",
    )


@app.get("/assets/hsk-ai-devices.jpg")
async def hsk_ai_devices():
    return static_asset_response(
        "app/static/assets/hsk-ai-devices.jpg",
        "image/jpeg",
    )


@app.get("/assets/hsk20-course-books.jpg")
async def hsk20_course_books():
    return static_asset_response(
        "app/static/assets/hsk20-course-books.jpg",
        "image/jpeg",
    )


@app.get("/assets/hsk30-course-books.jpg")
async def hsk30_course_books():
    return static_asset_response(
        "app/static/assets/hsk30-course-books.jpg",
        "image/jpeg",
    )


@app.get("/assets/hsk-profile-pagoda.svg")
async def hsk_profile_pagoda():
    # Explicit allowlisted profile asset: /assets is not a generic static mount.
    return static_asset_response(
        "app/static/assets/hsk-profile-pagoda.svg",
        "image/svg+xml",
    )


@app.get("/assets/hsk-profile-pro.svg")
async def hsk_profile_pro_artwork():
    return static_asset_response(
        "app/static/assets/hsk-profile-pro.svg",
        "image/svg+xml",
    )


@app.get("/assets/hsk-profile-apps.svg")
async def hsk_profile_apps_artwork():
    return static_asset_response(
        "app/static/assets/hsk-profile-apps.svg",
        "image/svg+xml",
    )


COURSE_CHARACTER_ASSETS = {
    "hsk-pro-panda.css": "text/css",
    "hsk-pro-panda.js": "application/javascript",
    "hsk-character-pack.css": "text/css",
    "hsk-character-motion.css": "text/css",
    "hsk-lesson-presentation.css": "text/css",
    "hsk-scene-background.css": "text/css",
    "hsk-scene-background.svg": "image/svg+xml",
    "hsk-practice-coach.css": "text/css",
    "hsk-character-pack.js": "application/javascript",
    "hsk-character-motion.js": "application/javascript",
    "hsk-lesson-presentation.js": "application/javascript",
    "hsk-practice-coach.js": "application/javascript",
    "hsk-study-preparing.js": "application/javascript",
    # Learning Loop scene backdrops (place only; loaded once, after the lesson).
    "hsk-scene-settings.js": "application/javascript",
    # The shared card shell; clients load it only when the map sends `card_shell`.
    "hsk-lesson-shell.css": "text/css",
    "hsk-lesson-shell.js": "application/javascript",
    "hsk-lesson-rhythm.js": "application/javascript",
    # A character drawn in a lesson; asked for only when a lesson brings one.
    "hsk-writing-card.css": "text/css",
    "hsk-writing-card.js": "application/javascript",
    "hsk-panda-scenes.js": "application/javascript",
    "hsk-panda-results.js": "application/javascript",
    "hsk-result.js": "application/javascript",
}


@app.get("/assets/characters/{filename}")
async def course_character_asset(filename: str):
    media_type = COURSE_CHARACTER_ASSETS.get(filename)
    if not media_type:
        return JSONResponse(status_code=404, content={"error": "not_found"})
    return static_asset_response(
        f"app/static/assets/characters/{filename}",
        media_type,
    )


@app.get("/assets/landscape/{filename}")
async def course_landscape_asset(filename: str):
    """The paintings and the title font of the wide course screen."""
    import re
    if re.fullmatch(r"(?:pagoda|lake|wall)-(?:day|ink|night|nightink)\.svg", filename):
        return static_asset_response(f"app/static/assets/landscape/{filename}", "image/svg+xml")
    if filename == "hsk-brush-titles.woff2":
        return static_asset_response(f"app/static/assets/landscape/{filename}", "font/woff2")
    return JSONResponse(status_code=404, content={"error": "not_found"})


@app.get("/assets/startup/{filename}")
async def pwa_startup_image(filename: str):
    """iOS Home Screen launch images (logo + HSK AI on paper)."""
    import re
    if not re.fullmatch(r"hsk-startup-[0-9]{3,4}x[0-9]{4}\.png", filename):
        return JSONResponse(status_code=404, content={"error": "not_found"})
    return static_asset_response(f"app/static/assets/startup/{filename}", "image/png")


@app.get("/assets/install/{filename}")
async def desktop_install_screenshot(filename: str):
    import re
    if not re.fullmatch(r"(?:mac|win)-[0-9]{2}-[a-z0-9]+\.webp", filename):
        return JSONResponse(status_code=404, content={"error": "not_found"})
    return static_asset_response(
        f"app/static/assets/install/{filename}",
        "image/webp",
    )


@app.get("/assets/voice-v8/{filename}")
async def pwa_voice_topic_photo(filename: str):
    import re
    if not re.fullmatch(r"(?:free|daily|shopping|food|travel|school|friends|work|hsk)\.jpg", filename):
        return JSONResponse(status_code=404, content={"error": "not_found"})
    return static_asset_response(f"app/static/assets/voice-v8/{filename}", "image/jpeg")


@app.get("/assets/onboarding/iphone-install-home-focus.jpg")
async def li_iphone_install_hero_image():
    """Fixed reviewed user-provided Home Screen image, no dynamic path."""
    return static_asset_response(
        "app/static/assets/onboarding/iphone-install-home-focus.jpg", "image/jpeg"
    )


@app.get("/assets/onboarding/iphone-home-screen.mp4")
async def li_iphone_install_guide_video():
    """Fixed, optional iPhone Safari tutorial asset for first PWA registration.

    The video is deliberately not synthesized or silently substituted with
    other user media. Missing approved MP4 returns 404; the Li guide displays
    the canonical three-step fallback and still allows course continuation.
    """
    path = Path("app/static/assets/onboarding/iphone-home-screen.mp4")
    if not path.is_file():
        return JSONResponse(status_code=404, content={"error": "guide_not_published"},
                            headers={"Cache-Control": "no-store"})
    # MP4 is already compressed. Global GZipMiddleware must not recompress
    # 206 byte ranges: their Content-Range offsets refer to the original
    # file bytes. The compressed approved MP4 can be cached briefly.
    return FileResponse(path, media_type="video/mp4",
                        headers={"X-Content-Type-Options": "nosniff",
                                 "Content-Encoding": "identity",
                                 "Cache-Control": "public, max-age=3600, no-transform"})


@app.get("/course_v3_{page}.html")
async def course_v3_sub_page(page: str):
    if page == "ai_voice":
        # NXT-019 package 4: the course's practice layer opens AI Voice V8 in
        # Telegram too; the page then uses Telegram's own signed voice routes.
        return miniapp_file_response("app/static/iphone-pwa-voice.html")
    if page not in _COURSE_V3_PAGES:
        return JSONResponse(status_code=404, content={"error": "not_found"})
    return miniapp_file_response(f"app/static/course_v3_{page}.html")


@app.get("/course_v3_data/memo.js")
async def course_v3_memo_script():
    return static_asset_response("app/static/course_v3_data/memo.js", "application/javascript")


@app.get("/course_v3_data/ads.js")
async def course_v3_ads_script():
    return static_asset_response("app/static/course_v3_data/ads.js", "application/javascript")


COURSE_V3_PUBLIC_MAP_FILES = frozenset({
    "hsk1.json", "hsk2.json", "hsk3.json", "hsk4.json",
    "nhsk1.json", "nhsk2.json", "nhsk3.json",
})


@app.get("/course_v3_data/{filename}")
async def course_v3_data_file(filename: str):
    public_assets = {
        "design-tokens.css": "text/css",
        # NXT-001 2.14: the learner PWA's Tabler icon subset.
        "hsk-pwa-icons.css": "text/css",
        "hsk-pwa-icons.woff2": "font/woff2",
        "iphone-pwa-glass.css": "text/css",
        "iphone-pwa-inline-pro.css": "text/css",
        **dict.fromkeys(("iphone-pwa-inline-pro.js", "iphone-pwa-inline-pro-bridge.js",
                         "iphone-pwa-notices.js", "iphone-pwa-feedback.js",
                         "iphone-pwa-shake-report.js"), "application/javascript"),
        "iphone-pwa-shake-report.css": "text/css",
        "iphone-pwa-practice-boot.js": "application/javascript",
        "iphone-pwa-practice-boot.css": "text/css",
        "iphone-pwa-fx.js": "application/javascript",
        # ALR-15: once-only full-screen moments shared by Telegram and the PWA.
        "course-moments.js": "application/javascript",
        # The sounds of the small moments, loaded on demand by course-v3.html.
        "hsk-cues.js": "application/javascript",
        # Course friends: loaded by course-v3.html only for learners who have it.
        "course-friends.js": "application/javascript",
        "course-friends.css": "text/css",
        "iphone-pwa-refresh.js": "application/javascript",
        "iphone-pwa-invite.js": "application/javascript",
        "iphone-pwa-progress.js": "application/javascript",
        "iphone-pwa-progress.css": "text/css",
        # Quests: loaded by course-v3.html only for learners who have it.
        "course-quests.js": "application/javascript",
        "course-quests.css": "text/css",
        # The wide course screen: loaded by course-v3.html only from 900px on.
        "course-landscape.js": "application/javascript",
        "course-landscape.css": "text/css",
        "course-wide-tabs.css": "text/css",
        "course-wide-practice.css": "text/css",
        "course-wide-voice.css": "text/css",
        "course-wide-lesson.js": "application/javascript",
        "course-wide-lesson.css": "text/css",
        # Sign-in and onboarding on a wide screen.
        "course-wide-entry.js": "application/javascript",
        "course-wide-entry.css": "text/css",
        # The Pro offer at a limit: loaded only when a refusal carries it.
        "hsk-pro-offer.js": "application/javascript",
        "hsk-pro-offer.css": "text/css",
        # The streak journey: loaded by course-v3.html only for learners who have it.
        "course-streak.js": "application/javascript",
        "course-streak.css": "text/css",
        "iphone-pwa-perf.js": "application/javascript",
        # Reminder asks: loaded by course-v3.html only in the installed iPhone app.
        "iphone-pwa-optin.js": "application/javascript",
        "iphone-pwa-optin.css": "text/css",
        "desktop-download.css": "text/css",
        "desktop-download.js": "application/javascript",
        "profile-carousel.css": "text/css",
        "rating-podium.css": "text/css",
        "profile-carousel.js": "application/javascript",
        "lesson_gate.js": "application/javascript",
        "lesson_gate_hsk30.js": "application/javascript",
        "hsk30-words.js": "application/javascript",
        "hsk30-dictionary-examples.js": "application/javascript",
        "hsk-common-i18n.js": "application/javascript",
        "hsk-diagnostics.js": "application/javascript",
        "hsk-miniapp-i18n.js": "application/javascript",
        "hsk-course-i18n.js": "application/javascript",
        "hsk-subscription-presentation.js": "application/javascript",
        "li-onboarding-runtime.js": "application/javascript",
        "li-onboarding-install.js": "application/javascript",
        "li-onboarding-install.css": "text/css",
        "hsk-li-onboarding-i18n.js": "application/javascript",
        "p3-grammar-reservation.js": "application/javascript",
        # Learning Loop 3.3: the in-memory receipt lease used by course-v3.html.
        "learning-loop-receipt-lease.js": "application/javascript",
        "ready-phrases-v1.json": "application/json",
    }
    if filename in public_assets:
        return static_asset_response(
            f"app/static/course_v3_data/{filename}",
            public_assets[filename],
        )
    if filename not in COURSE_V3_PUBLIC_MAP_FILES:
        return JSONResponse(status_code=404, content={"error": "not_found"})
    return static_json_response(f"app/static/course_v3_data/{filename}")


@app.get("/course_v3_data/vendor/html2canvas.min.js")
async def course_v3_html2canvas_vendor():
    """Serve the only audited, self-hosted DOM snapshot renderer."""
    return static_asset_response(
        "app/static/course_v3_data/vendor/html2canvas.min.js",
        "application/javascript",
    )


@app.get("/course_v3_data/exams/{filename}")
async def course_v3_exam_file(filename: str):
    # Answer keys are server-only. The Test Center receives a randomized public
    # projection from `/api/v3/exams/start` and submits blind answers for grading.
    return JSONResponse(status_code=404, content={"ok": False, "error": "exam_material_private"})


@app.get("/course_v3_data/{level}/{filename}")
async def course_v3_lesson_file(level: str, filename: str):
    # Old lesson-file URLs are retired. Mini App uses the signed, entitlement-
    # checked /api/v3/lesson/content endpoint; never serve answer-bearing JSON
    # from this public static route.
    import re
    if not re.fullmatch(r"(?:hsk[1-4]|nhsk[1-3])", level):
        return JSONResponse(status_code=404, content={"error": "not_found"})
    if not re.fullmatch(r"lesson_\d+\.json", filename):
        return JSONResponse(status_code=404, content={"error": "not_found"})
    return JSONResponse(
        status_code=404,
        content={"ok": False, "error": "lesson_content_not_found"},
        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
    )


@app.get("/audio/tour/{lang}/{filename}")
async def course_v3_tour_audio(lang: str, filename: str):
    # Source includes narration in WAV (f01..f10) and MP3.
    from app.services.tour_audio import resolve_tour_audio

    resolved = resolve_tour_audio(lang, filename)
    if resolved is None:
        return JSONResponse(status_code=404, content={"error": "not_found"})
    path, media_type = resolved
    return FileResponse(path, media_type=media_type)


# Public pre-rendered Mandarin MP3s. This is a static file read only:
# no Edge/Gemini synthesis, no database work, no authentication round-trip.
# Dynamic/new phrases still use the original /api/v3/tts endpoint.
OFFLINE_WORD_AUDIO_DIR = (
    Path(__file__).resolve().parents[1] / "offline_audio/words"
)
OFFLINE_WORD_INDEX = Path(__file__).resolve().parent / "static/audio/words-index.js"


@app.get("/audio/words/{filename}")
async def course_v3_offline_word_audio(filename: str):
    import re

    if filename == "client.js":
        helper = Path(__file__).resolve().parent / "static/audio/words-client.js"
        if not helper.is_file():
            return JSONResponse(status_code=404, content={"error": "not_found"})
        return FileResponse(helper, media_type="application/javascript", headers=STATIC_ASSET_HEADERS)
    if filename == "index.js":
        if not OFFLINE_WORD_INDEX.is_file():
            return JSONResponse(status_code=404, content={"error": "not_found"})
        return FileResponse(
            OFFLINE_WORD_INDEX,
            media_type="application/javascript",
            headers=STATIC_ASSET_HEADERS,
        )
    if not re.fullmatch(r"(?:\d+(?:_\d+)*|sha1_[0-9a-f]{40})\.mp3", filename):
        return JSONResponse(status_code=404, content={"error": "not_found"})
    path = OFFLINE_WORD_AUDIO_DIR / filename
    if not path.is_file() or path.stat().st_size < 128:
        return JSONResponse(status_code=404, content={"error": "not_found"})
    return FileResponse(path, media_type="audio/mpeg", headers=STATIC_ASSET_HEADERS)


# --- Shared server-side Mandarin audio for Course V3 and Android -----------
@app.get("/api/v3/tts")
async def v3_tts(text: str, rate: str = "-10%"):
    from app.services.tts_service import synthesize_chinese_mp3

    try:
        path = await synthesize_chinese_mp3(text, rate=rate)
    except ValueError:
        return JSONResponse(status_code=400, content={"error": "bad_text"})
    except Exception as exc:  # noqa: BLE001
        logging.warning("v3_tts providers unavailable: %s", type(exc).__name__)
        return JSONResponse(status_code=502, content={"error": "tts_failed"})
    media_type = "audio/wav" if path.suffix == ".wav" else "audio/mpeg"
    return FileResponse(path, media_type=media_type, headers=STATIC_ASSET_HEADERS)


# --- Yengil client-side diagnostika logi -----------------------------------
# Qurilma/OS/Telegram versiyasi va audio/mikrofon xatolarini serverга yozib
# boramiz, keyinchalik "kimда nima buzilyapti" ni taxmin emas, aniq ko'rish uchun.
# D14: recognised speech, answers, tokens and URLs never reach the log, also
# from cached clients that still send them.
CLIENTLOG_PRIVATE_KEYS = frozenset({"heard", "text", "transcript", "answer", "phrase", "url", "href",
                                    "token", "initdata", "init_data", "authorization"})


@app.post("/api/v3/clientlog")
async def v3_clientlog(request: Request):
    try:
        data = await request.json()
    except Exception:  # noqa: BLE001
        return JSONResponse(status_code=400, content={"ok": False})
    if not isinstance(data, dict):
        return JSONResponse(status_code=400, content={"ok": False})
    event = str(data.get("event") or "")[:64]
    msg = str(data.get("msg") or "")[:300]
    ctx = data.get("ctx")
    safe_ctx = {}
    if isinstance(ctx, dict):
        for k, v in list(ctx.items())[:14]:
            if str(k).strip().lower() in CLIENTLOG_PRIVATE_KEYS:
                continue
            safe_ctx[str(k)[:32]] = str(v)[:220]
    logging.warning("CLIENTLOG event=%s msg=%s ctx=%s", event, msg, safe_ctx)
    return JSONResponse(content={"ok": True})


async def _course_year_review_home_state(session, user_id, profile, local_date, current):
    """ALR-19/30: the map's moment (today's pending moment first, then the year
    in review or the month's recap once) and the recap badge for its window."""
    from datetime import date as _date

    from app.services import course_year_review

    if not local_date:
        return {"moment": current, "recap_badge": None}
    return await course_year_review.home_state(
        session, user_id, profile, _date.fromisoformat(local_date), current,
    )


async def _course_v3_map_for_user(
    request: Request, session, user, *, telegram_id: int | None,
    default_source: str = "course_v3",
):
    """One locked canonical learner map for Telegram and verified PWA callers.

    Both callers acquire the User row lock before this shared read/write. The
    existing map owns level restoration, HSK30 access, XP, policy and analytics.
    """
    from app.services.course_map_template_cache import load_course_map_template
    from app.services.smart_reminder_preferences import automatic_timezone_initialization_allowed

    dedupe_prefix = "course-v3" if default_source == "course_v3" else "pwa-course-v3"
    # Yagona manba: foydalanuvchi botda (QA / onboarding) tanlagan daraja va til.
    # Course Mini App doim user.level bandida va user.language tilida ochiladi —
    # shunday qilib QA rejim va Kurs rejim hech qachon bir-biridan farq qilmaydi.
    resolved_lang = _course_v3_user_lang(user)
    target_band = _course_v3_user_level(user)

    if target_band.startswith("nhsk"):
        hsk30_access = await CourseTrackService(session).hsk30_access(user)
        if not hsk30_access.allowed:
            # Keep all lesson material blocked. Natural Pro expiry is an
            # independent, read-only presentation hint for this verified owner.
            from app.services.subscription_expiry_notice import subscription_expiry_payload
            expiry = await subscription_expiry_payload(session, user, language=resolved_lang)
            return JSONResponse(
                status_code=403,
                content={
                    "ok": False,
                    "error": hsk30_access.reason,
                    "level": target_band,
                    "hsk30_access": hsk30_access.payload(),
                    **expiry,
                    **({"user": {"language": resolved_lang}} if expiry.get("pro_expiry_notice") else {}),
                },
                headers={"Cache-Control": "no-store"},
            )

    progress_repo = CourseProgressRepository(session)
    progress = await progress_repo.get_by_user_id(user.id, for_update=True)
    if not progress:
        progress = await progress_repo.create(
            user_id=user.id,
            level=target_band,
            current_lesson_id=None,
            current_step="intro",
            waiting_for="none",
        )
    elif _course_v3_level(progress.level) != target_band:
        # Foydalanuvchi HSK bandini o'zgartirdi (botda darajani almashtirdi yoki
        # avvalgi bandni tugatdi). Progress har bir band uchun alohida, shuning
        # uchun yangi bandni noldan boshlaymiz.
        progress.level = target_band
        progress.completed_lessons_count = 0
        progress.current_lesson_id = None
        progress.current_step = "intro"
        progress.waiting_for = "none"
        progress.homework_status = "none"
    elif progress.level != target_band:
        # Band bir xil, lekin kanonik bo'lmagan nom bilan saqlangan
        # (masalan "beginner") — kanonik bandga normallashtiramiz.
        progress.level = target_band

    profile_svc = CourseMiniAppProfileService(session)
    profile = await profile_svc.get_or_create(user.id)
    tz_raw = request.query_params.get("tz")
    phone_offset = None
    if tz_raw is not None:
        try:
            phone_offset = max(-720, min(840, int(tz_raw)))
        except (TypeError, ValueError):
            pass
        else:
            offset_minutes = learner_zone.learner_offset(request, phone_offset, settings)
            profile.timezone_offset_minutes = offset_minutes
            # Eslatmalar ham shu zonada yuborilsin — foydalanuvchidan
            # vaqt zonasini so'ramaymiz, telefon aytganini olamiz.
            progress.reminder_tz_offset = round(offset_minutes / 60)
    gamification = await CourseGamificationService(session).snapshot(user, profile=profile)
    # Dars gate'i uchun vaqtinchalik bonus ham (otziv 30 daqiqasi, release
    # feedback "Sinab ko'rish", referral triali) obunachi kabi hisoblanadi —
    # aks holda userga "limitsiz kirish ochildi" deyilib, darslar yopiq qolardi.
    is_paid = StudyMiniAppService.has_unlimited_course_access(user)

    resolved_level = target_band

    # Only public, versioned templates are cached. Every request gets its own
    # mutable deep copy before applying private progress and entitlement data.
    try:
        data = load_course_map_template(resolved_level)
    except Exception:
        return JSONResponse(status_code=500, content={"ok": False, "error": "map_load_failed"})

    completed = int(getattr(progress, "completed_lessons_count", 0) or 0)
    display_name = str(
        getattr(user, "full_name", None) or getattr(user, "username", None) or "HSK Student"
    ).strip()[:60]
    initials = "".join(p[:1].upper() for p in display_name.split()[:2]) or "阿"

    data["authenticated"] = True
    data.update(learner_zone.map_fields(request, phone_offset, settings))
    data["smart_preferences_available"] = await automatic_timezone_initialization_allowed(session, user.id, settings)
    data["bot_username"] = bot_username_value()
    data["level"] = resolved_level
    data["progress"] = {
        "xp": gamification["xp"],
        "streak": gamification["streak"],
        "longest_streak": gamification.get("longest_streak", 0),
        "weekly_xp": gamification["weekly_xp"],
        "league": gamification["league"],
        "completed": completed,
        "daily_xp": gamification.get("daily_xp", 0),
        "last_activity_date": gamification.get("last_activity_date"),
        "local_date": gamification.get("local_date"),
        "week_start": gamification.get("week_start"),
        "week_activity_dates": gamification.get("week_activity_dates", []),
        "reward_chest": gamification.get("reward_chest"),
        # ALR-05: the freeze reserve, covered days this week and the Pro repair.
        "streak_freezes": gamification.get("streak_freezes"),
        "streak_repair": gamification.get("streak_repair"),
        # ALR-33/34/35: winning a streak back, goals after 50 days, the return; None while closed.
        "streak_journey": gamification.get("streak_journey"),
        # ALR-15: a pending once-only moment (e.g. a streak started by voice or the bot).
        # ALR-19/30: otherwise the year in review or the month's recap, once;
        # ``recap_badge`` keeps it on the course map for the rest of its window.
        **(await _course_year_review_home_state(
            session, user.id, profile, gamification.get("local_date"),
            gamification.get("moment"),
        )),
    }
    # Holat markaziy dvigateldan: profil ekrani "sinov muddati" (trial),
    # "Pro faol" yoki "bepul" ni AYNI shu holatga qarab ko'rsatadi. Muddat
    # ham shu yerdan — klient sanani o'zi taxmin qilmaydi.
    access_state = resolve_state(user)
    access_ends = access_expires_at(user, access_state)
    data["user"] = {
        "name": display_name,
        "avatar": initials[:2],
        "language": resolved_lang,
        "is_paid": is_paid,
        "state": access_state,
        "plan": {
            "PRO_ACTIVE": "pro",
            "TRIAL_ACTIVE": "trial",
            "TEMP_ACCESS": "temp",
        }.get(access_state, "free"),
        "access_ends_at": access_ends.isoformat() if access_ends else None,
        "referral_code": getattr(user, "referral_code", None) or "",
        "learner_level": str(getattr(user, "level", "") or "").strip().lower(),
        "onboarding_completed": profile.onboarding_completed_at is not None,
        # Account-chosen app profile (Android/PWA editor); clients fall back to "name".
        "display_name": str(getattr(profile, "display_name", None) or "").strip()[:80],
        "avatar_key": str(getattr(profile, "avatar_key", None) or "").strip()[:32],
        "foundation": await profile_svc.foundation_status(user),
    }
    from app.services.subscription_expiry_notice import subscription_expiry_payload
    data.update(await subscription_expiry_payload(session, user, language=resolved_lang))
    # Kunlik reja sozlamalari: XP maqsadi endi serverda saqlanadi (ilgari
    # klientdagi `dailyGoal=50` o'zgaruvchi edi va har ochilganda
    # yo'qolardi). `pending` — kunlik vaqt/fokus savoli hali so'ralmagan.
    data["study_setup"] = CourseMiniAppProfileService.study_setup(
        profile,
        completed_parts=completed,
    )
    # Motivational reminders are ON by default until the user turns them off.
    data["notify"] = {
        "enabled": bool(getattr(profile, "notifications_enabled", True)),
    }
    data["notifications"] = await CourseNotificationService(session).list_for_user(user)
    if friends_open(settings, user):
        data["friends"] = True
    data["admin_contact"] = admin_contact_url(await BotSettingRepository(session).get(ADMIN_CONTACT_KEY))
    access_policy = await CourseAccessPolicyService(session).get_policy()
    data["access_policy"] = access_policy.public_payload()

    # Bugungi reja. Mantiq CourseTodayService da — bu yerda faqat chaqiruv,
    # shunda Desktop/Android map javobi ayni blokni kod o'zgartirmasdan
    # oladi. Reja qurilmasa (xato) blok umuman qo'shilmaydi va ekran
    # bugungidek qoladi.
    quests = CourseQuestsService(session, settings)
    await quests.keep_last_plan(user, profile=profile, progress=progress)
    today_service = CourseTodayService(session)
    today = await today_service.payload(
        user,
        profile=profile,
        progress=progress,
        level=resolved_level,
        is_paid=is_paid,
        access_policy=access_policy,
    )
    if today:
        data["today"] = today
        # Quests adds only chests to this same plan; absent = today's app.
        quests_view = await quests.payload(user, profile=profile, today=today)
        if quests_view:
            data["quests"] = quests_view
    if default_source != "course_v3":
        # Only the installed web app has a system permission; Telegram has none.
        optin = await course_optin.safely(session, course_optin.home(
            session, user, profile, settings, channel="pwa"), "v3_pwa_map")
        if optin is not None:
            data["optin"] = optin
    data.update(card_shell_fields(settings, user.id, run=run_view(profile, gamification.get("local_date"))))

    _apply_course_v3_progress_marks(data, completed=completed)
    await LessonAccessService(session).apply_map(
        data, user, level=resolved_level, completed=completed
    )
    await pro_offer.attach_lessons(
        session, settings, user, data["lesson_limit"],
        client=pro_offer.PWA if default_source == "pwa_course_v3" else pro_offer.TELEGRAM,
        practice_open=today_service.practice_open,
        country=phone_place(request, settings),
    )

    # Mayda tushuntirish blokchalari. Ro'yxat bo'sh bo'lishi — normal
    # holat; maslahat hech qachon oqimni to'xtatmaydi.
    data["hints"] = await MiniAppHintService(session).hints_for(user)

    # Browser source attribution is fixed until a verified Smart/deep-link
    # handoff exists. Do not let a caller spoof Smart study or payment funnels.
    # Preserve Telegram campaign sources except for the reserved PWA marker.
    entry_source = _checkout_text(
        (request.query_params.get("source") if default_source == "course_v3" else None)
        or default_source,
        40,
    )
    if default_source == "course_v3" and entry_source.casefold() == "pwa_course_v3":
        entry_source = default_source
    course_session_id = _checkout_text(request.query_params.get("sid"), 80) or None

    # Dars access oqimi admin policy orqali boshqariladi:
    # subscription (eski paywall), ads (reklama bilan davom), yoki free_until.

    await CourseMiniAppAnalyticsService(session).record_server_event(
        event_name="miniapp_opened",
        telegram_id=telegram_id,
        user_id=getattr(user, "id", None),
        source=entry_source,
        level=resolved_level,
        session_id=course_session_id,
        dedupe_key=(
            f"{dedupe_prefix}:miniapp-opened:{course_session_id}"
            if course_session_id
            else f"{dedupe_prefix}:miniapp-opened:{resolved_level}:{datetime.now(timezone.utc).date().isoformat()}"
        ),
    )
    # Assignment analytics yozuvidan keyin reserve qilinadi. Aks holda
    # umumiy analytics write rollback'i treatment contractini klientga
    # qaytarib, uning server assignmentini yo'qotishi mumkin.
    data["sales_offer"] = await CourseSalesExperimentService(session).resolve_offer(
        user=user,
        level=resolved_level,
        access_policy=access_policy,
        entry_source=entry_source,
        session_id=course_session_id,
    )
    from app.services.course_learning_loop_service import CAPABILITY_HEADER, CourseLearningLoopService
    loop = await CourseLearningLoopService(session).resolve_map(
        user, client="iphone_pwa" if default_source == "pwa_course_v3" else "telegram",
        capability=request.headers.get(CAPABILITY_HEADER),
    )
    # Assignment is durable before even allocation metadata reaches a client.
    await session.commit()
    if loop is not None:
        data["learning_loop"] = loop
    return JSONResponse(content=data)


@app.get("/api/v3/map")
async def v3_course_map(request: Request, lang: str = "uz", level: str | None = None):
    init_data = request.headers.get("X-Telegram-Init-Data", "")
    telegram_id = extract_verified_webapp_user_id(init_data, settings.BOT_TOKEN) if init_data else None
    async with async_session_maker() as session:
        # Keep the original signed-Telegram boundary and level-switch locking.
        user = await UserRepository(session).get_by_telegram_id_for_update(telegram_id) if telegram_id else None
        if not user:
            return JSONResponse(
                status_code=401,
                content={"ok": False, "authenticated": False, "error": "auth_required"},
            )
        return await _course_v3_map_for_user(
            request, session, user, telegram_id=telegram_id,
        )


@app.post("/api/v3/pwa/map")
async def pwa_course_map(request: Request):
    """POST only: loading a course map can write progress and timezone.

    A verified HttpOnly PWA cookie, same Origin and CSRF are mandatory.
    Telegram signed initData and native bearer auth are not accepted.
    """
    from app.services.pwa_auth_service import (
        PWA_SESSION_COOKIE, PwaAuthError, PwaAuthService, require_same_origin,
    )
    from app.services.user_access_state_service import UserAccessState, UserAccessStateService

    try:
        require_same_origin(request, settings)
        if request.headers.get("X-Telegram-Init-Data"):
            raise PwaAuthError("pwa_request_invalid", status_code=422)
        async with async_session_maker() as session:
            browser = PwaAuthService(session, settings)
            actor, _ = await browser.mutation_actor(
                request.cookies.get(PWA_SESSION_COOKIE),
                request.headers.get("X-HSK-PWA-CSRF"),
            )
            # Recheck current owner under lock after validating session.
            # Do not use Telegram ID lookup or infer identity from the body.
            user = await UserRepository(session).get_by_user_id(actor.id, lock=True)
            if user is None or UserAccessStateService.classify(user) == UserAccessState.BLOCKED:
                raise PwaAuthError("pwa_session_required")
            response = await _course_v3_map_for_user(
                request, session, user,
                telegram_id=int(user.telegram_id) if user.telegram_id else None,
                default_source="pwa_course_v3",
            )
            response.headers["Cache-Control"] = "no-store"
            # A browser may have had its HttpOnly session replaced in another
            # tab between session bootstrap and map retrieval. Explicitly
            # identify the verified response owner for client cache isolation.
            response.headers["X-HSK-PWA-User-ID"] = str(user.id)
            return response
    except PwaAuthError as exc:
        return JSONResponse(
            {"ok": False, "error": exc.code},
            status_code=exc.status_code,
            headers={"Cache-Control": "no-store"},
        )


@app.get("/api/v3/invite")
async def v3_invite_payload(request: Request, lang: str = "uz"):
    init_data = request.headers.get("X-Telegram-Init-Data", "")
    telegram_id = extract_verified_webapp_user_id(init_data, settings.BOT_TOKEN) if init_data else None
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})

    resolved_lang = normalize_miniapp_lang(lang)
    tz_raw = request.query_params.get("tz")
    tz_offset = None
    if tz_raw is not None:
        try:
            tz_offset = int(tz_raw)
        except (TypeError, ValueError):
            tz_offset = None
    async with async_session_maker() as session:
        user_repo = UserRepository(session)
        user = await user_repo.get_by_telegram_id(telegram_id)
        if not user:
            return JSONResponse(status_code=404, content={"ok": False, "error": "user_not_found"})

        service = ReferralService(session)
        await user_repo.ensure_referral_code(user)
        active_count = await service.get_trial_activation_progress(user)
        joined_count = await service.referral_repo.count_by_referrer(user)
        referrals = await service.list_miniapp_referrals(
            user, timezone_offset_minutes=learner_zone.learner_offset(request, tz_offset, settings))
        from app.services.referral_service import public_apps_url
        link = public_apps_url(settings, user.referral_code, trial=True)
        full_lang, full_text = await service.build_trial_progress_text(user)

        share = {
            "ru": "Привет! Я учу китайский в HSK AI. Заходи, тебе тоже будет полезно:",
            "uz": "Salom! Men HSK AI bilan xitoy tilini o'rganyapman. Kirib ko'r, senga ham foydali bo'ladi:",
            "tj": "Салом! Ман бо HSK AI чинӣ меомӯзам. Дароед, барои шумо ҳам муфид мешавад:",
        }.get(resolved_lang, "Salom! Men HSK AI bilan xitoy tilini o'rganyapman. Kirib ko'r:")

        await session.commit()
        return JSONResponse(content={
            "ok": True,
            "link": link,
            "share_text": share,
            "full_text": full_text,
            "language": full_lang,
            "joined_count": int(joined_count),
            "active_count": int(active_count),
            "required": REFERRAL_TRIAL_REQUIRED_ACTIVE,
            "referrals": rows_without_ids(referrals, secret=_challenge_ref_secret()),
        })


@app.post("/api/v3/profile")
async def v3_profile_update(request: Request):
    """Save the same account profile shown on the signed Telegram course map."""
    from app.api.pwa_auth import PwaProfileUpdate, _small_json
    from app.services.pwa_auth_service import PwaAuthError

    init_data = request.headers.get("X-Telegram-Init-Data", "")
    telegram_id = extract_verified_webapp_user_id(init_data, settings.BOT_TOKEN) if init_data else None
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False})
    try:
        payload = await _small_json(request, PwaProfileUpdate)
    except PwaAuthError as exc:
        return JSONResponse(status_code=exc.status_code, content={"ok": False})
    name = " ".join(payload.display_name.split())
    if not name:
        return JSONResponse(status_code=422, content={"ok": False})
    async with async_session_maker() as session:
        user = await UserRepository(session).get_by_telegram_id_for_update(telegram_id)
        if not user:
            return JSONResponse(status_code=404, content={"ok": False})
        profile = await CourseMiniAppProfileService(session).get_or_create(user.id)
        profile.display_name = name
        profile.avatar_key = payload.avatar_key
        await session.commit()
    return JSONResponse(
        {"ok": True, "display_name": name, "avatar_key": payload.avatar_key},
        headers={"Cache-Control": "no-store"},
    )


@app.post("/api/v3/notify")
async def v3_notify_toggle(request: Request):
    init_data = request.headers.get("X-Telegram-Init-Data", "")
    telegram_id = extract_verified_webapp_user_id(init_data, settings.BOT_TOKEN) if init_data else None
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False})
    payload = await request.json()
    enabled = bool(payload.get("enabled", True))

    async with async_session_maker() as session:
        user = await UserRepository(session).get_by_telegram_id(telegram_id)
        if not user:
            return JSONResponse(status_code=404, content={"ok": False})

        # The toggle is the master switch for the motivational reminders
        # (overtaken / daily goal / streak) sent by MotivationReminderService.
        profile = await CourseMiniAppProfileService(session).get_or_create(user.id)
        profile.notifications_enabled = enabled
        await session.commit()

        return JSONResponse(content={"ok": True, "notifications": enabled})


@app.post("/api/v3/exit")
async def v3_miniapp_exit(request: Request):
    """Mini App yopilayotganda chaqiriladi — chatdagi menyu barni tiklaydi.

    Kursga inline WebApp tugmasi orqali kirgan userga reply keyboard hech
    qachon yuborilmagan bo'ladi (bitta xabarda inline + reply birga ketmaydi).
    Telegram Mini App yopilishi haqida botga xabar bermaydi, shuning uchun
    signal Mini App tomondan keladi.

    Menyu bir marta o'rnatilsa chatda doimiy qoladi — `once=True` takrorni
    to'sadi. User Mini App ichida turganda reply keyboard ko'rinmaydi, chatga
    qaytganda joyida bo'ladi.
    """
    init_data = request.headers.get("X-Telegram-Init-Data", "")
    telegram_id = extract_verified_webapp_user_id(init_data, settings.BOT_TOKEN) if init_data else None
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False})

    async with async_session_maker() as session:
        user = await UserRepository(session).get_by_telegram_id(telegram_id)
        if not user:
            return JSONResponse(status_code=404, content={"ok": False})

        async def respond(text, **kwargs):
            await bot.send_message(chat_id=telegram_id, text=text, **kwargs)

        sent = await send_menu_bar(
            session=session,
            user=user,
            respond=respond,
            once=True,
        )
        return JSONResponse(content={"ok": True, "menu_sent": sent})


@app.post("/api/v3/language")
async def v3_set_language(request: Request):
    init_data = request.headers.get("X-Telegram-Init-Data", "")
    telegram_id = extract_verified_webapp_user_id(init_data, settings.BOT_TOKEN) if init_data else None
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    try:
        payload = await request.json()
    except (ValueError, UnicodeError):
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_language_payload"})
    if not isinstance(payload, dict):
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_language_payload"})
    language = payload.get("language")
    # Display/URL fallbacks must never silently replace a saved preference.
    # Retain the Tajik aliases already accepted by the Mini App normalizer.
    if not isinstance(language, str) or language.strip().lower() not in {"uz", "ru", "tj", "tg", "tg-cyrl"}:
        return JSONResponse(status_code=422, content={"ok": False, "error": "invalid_language"})
    resolved_lang = normalize_miniapp_lang(language)

    async with async_session_maker() as session:
        user = await UserRepository(session).get_by_telegram_id(telegram_id)
        if not user:
            return JSONResponse(status_code=403, content={"ok": False, "error": "access_start_first"})
        # Til ham yagona manba: Mini Appda tanlangan til botga (user.language) yoziladi,
        # shunda QA rejim va Kurs rejim bir xil tilda ochiladi.
        user.language = resolved_lang
        await session.commit()
        return JSONResponse(content={"ok": True, "language": resolved_lang})


# Darvoza bo'limlari endi `app/api/miniapp_entitlements.py` da — reklama
# endpointlari ham shu yagona ro'yxatga tayanadi.
_COURSE_DAILY_GATE_FEATURES = COURSE_DAILY_GATE_FEATURES
_COURSE_AD_GATE_FEATURES = COURSE_AD_GATE_FEATURES


@app.post("/api/v3/exams/start")
async def v3_hsk_exam_start(request: Request):
    init_data = request.headers.get("X-Telegram-Init-Data", "")
    try:
        payload = await request.json()
    except ValueError:
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_hsk_exam_payload"})
    if not isinstance(payload, dict):
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_hsk_exam_payload"})
    if not init_data:
        init_data = str(payload.get("initData") or "")
    telegram_id = extract_verified_webapp_user_id(init_data, settings.BOT_TOKEN) if init_data else None
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    try:
        async with async_session_maker() as session:
            result = await CourseHskExamService(session).start(
                telegram_id,
                level=str(payload.get("level") or ""),
                lang=str(payload.get("lang") or ""),
                access_ref=str(payload.get("access_ref") or ""),
                ad_supported=bool(payload.get("ad_supported")),
                analytics_client="telegram",
            )
    except ValueError as error:
        return JSONResponse(
            status_code=400,
            content={"ok": False, "error": "invalid_hsk_exam_payload", "message": str(error)},
        )
    if result.get("ok"):
        status_code = 200
    elif result.get("error") in {
        "free_feature_limit_reached",
        "ad_authorization_required",
        "course_access_blocked",
    }:
        status_code = 403
    else:
        status_code = 400
    return JSONResponse(status_code=status_code, content=result)


@app.post("/api/v3/exams/complete")
async def v3_hsk_exam_complete(request: Request):
    init_data = request.headers.get("X-Telegram-Init-Data", "")
    telegram_id = extract_verified_webapp_user_id(init_data, settings.BOT_TOKEN) if init_data else None
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    try:
        payload = await request.json()
    except ValueError:
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_hsk_exam_payload"})
    if not isinstance(payload, dict):
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_hsk_exam_payload"})
    async with async_session_maker() as session:
        result = await CourseHskExamService(session).complete(
            telegram_id,
            session_id=str(payload.get("session_id") or ""),
            answers=payload.get("answers") if isinstance(payload.get("answers"), list) else [],
            analytics_client="telegram",
        )
    status_code = 200 if result.get("ok") else 409 if result.get("error") == "hsk_exam_material_changed" else 400
    return JSONResponse(status_code=status_code, content=result)


@app.post("/api/v3/lesson/unlock")
async def v3_course_lesson_unlock(request: Request):
    init_data = request.headers.get("X-Telegram-Init-Data", "")
    telegram_id = extract_verified_webapp_user_id(init_data, settings.BOT_TOKEN) if init_data else None
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})

    try:
        payload = await request.json()
        if not isinstance(payload, dict):
            raise ValueError("lesson payload must be an object")
        lesson_order = int(payload.get("lesson_id") or payload.get("lesson_order") or 0)
        score = int(payload.get("score") or 0)
    except (TypeError, ValueError):
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_lesson_payload"})
    if lesson_order <= 0:
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_lesson_payload"})

    async with async_session_maker() as session:
        user = await UserRepository(session).get_by_telegram_id_for_update(telegram_id)
        if not user:
            return JSONResponse(status_code=403, content={"ok": False, "error": "access_start_first"})

        return await _v3_unlock_lesson_for_user(
            session, user, payload, lesson_order=lesson_order, score=score,
            telegram_id=telegram_id,
        )


@app.post("/api/v3/pwa/lesson/unlock")
async def pwa_v3_course_lesson_unlock(request: Request):
    """Verified browser mutation; the same progression and limit gate as Telegram."""
    from app.services.pwa_auth_service import (
        PWA_SESSION_COOKIE, PwaAuthError, PwaAuthService, require_same_origin,
    )
    from app.services.monitoring.intake import IntakeRejected

    headers = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}
    try:
        require_same_origin(request, settings)
        if request.headers.get("X-Telegram-Init-Data"):
            raise PwaAuthError("pwa_request_invalid", status_code=422)
        payload = await read_bounded_json(request, limit=4096)
        if not isinstance(payload, dict) or set(payload) - {"lesson_id", "level", "score", "source", "lang"}:
            raise ValueError("invalid fields")
        order = int(payload.get("lesson_id") or 0)
        score = int(payload.get("score") or 0)
        if not 1 <= order <= 500 or not isinstance(payload.get("level"), str) or len(payload["level"]) > 18:
            raise ValueError("invalid lesson payload")
        async with async_session_maker() as session:
            actor, _ = await PwaAuthService(session, settings).mutation_actor(
                request.cookies.get(PWA_SESSION_COOKIE),
                request.headers.get("X-HSK-PWA-CSRF"),
            )
            user = await UserRepository(session).get_by_user_id(actor.id, lock=True)
            if not user or str(user.status or "").strip().lower() == "blocked":
                raise PwaAuthError("pwa_session_required", status_code=401)
            response = await _v3_unlock_lesson_for_user(
                session, user, payload, lesson_order=order, score=score,
                telegram_id=int(user.telegram_id) if user.telegram_id else None,
                analytics_client="iphone_pwa",
            )
            response.headers.update(headers)
            return response
    except PwaAuthError as exc:
        return JSONResponse(status_code=exc.status_code,
                            content={"ok": False, "error": exc.code}, headers=headers)
    except IntakeRejected as exc:
        return JSONResponse(status_code=413 if exc.code == "too_large" else 400,
                            content={"ok": False, "error": "invalid_lesson_payload"}, headers=headers)
    except (TypeError, ValueError, UnicodeError):
        return JSONResponse(status_code=400,
                            content={"ok": False, "error": "invalid_lesson_payload"}, headers=headers)


async def _v3_unlock_lesson_for_user(
    session, user, payload: dict, *, lesson_order: int, score: int,
    telegram_id: int | None, analytics_client=None,
):
    from app.services.course_v3_parts import is_skip_test_part
    resolved_level = _course_v3_user_level(user)
    # The client identifies the course it opened; it cannot choose a new
    # course. Reject late requests after a level/track switch before writes.
    if payload.get("level") is not None and str(payload["level"]).strip().lower() != resolved_level:
        return JSONResponse(status_code=409, content={"ok": False, "error": "course_context_changed"},
                            headers={"Cache-Control": "no-store"})
    if await _course_v3_foundation_is_blocked(session, user, resolved_level):
        return JSONResponse(status_code=403, content={"ok": False, "error": "android_foundation_required"},
                            headers={"Cache-Control": "no-store"})
    if resolved_level.startswith("nhsk"):
        hsk30_access = await CourseTrackService(session).hsk30_access(user)
        if not hsk30_access.allowed:
            return JSONResponse(
                status_code=403,
                content={
                    "ok": False,
                    "error": hsk30_access.reason,
                    "hsk30_access": hsk30_access.payload(),
                },
            )
    total_parts = _course_v3_total_parts(resolved_level)
    if total_parts and lesson_order > total_parts:
        return JSONResponse(status_code=404, content={"ok": False, "error": "course_no_lesson_found"})
    limit_status = await LessonAccessService(session).status(
        user, level=resolved_level, lesson_order=lesson_order,
    )
    if not limit_status["allowed"]:
        return JSONResponse(status_code=403, content=limit_status)
    if not is_skip_test_part(resolved_level, lesson_order):
        return JSONResponse(status_code=403, content={"ok": False, "error": "course_lesson_not_unlocked"},
                            headers={"Cache-Control": "no-store"})

    # Legacy course_lessons qatori endi shart emas (qismlar flat raqamlanadi
    # va jadvaldagi eski tartibdan ko'p) — topilsa bookkeeping uchun olamiz.
    lesson_repo = CourseLessonRepository(session)
    lesson = await lesson_repo.get_by_level_and_order(resolved_level, lesson_order)

    progress_repo = CourseProgressRepository(session)
    progress = await progress_repo.get_by_user_id(user.id, for_update=True)
    if progress and _course_v3_level(progress.level) != resolved_level:
        return JSONResponse(status_code=409, content={"ok": False, "error": "course_context_changed"},
                            headers={"Cache-Control": "no-store"})
    if not progress:
        progress = await progress_repo.create(
            user_id=user.id,
            level=resolved_level,
            current_lesson_id=getattr(lesson, "id", None),
            current_step="intro",
            waiting_for="none",
        )
    progress.level = resolved_level
    progress.completed_lessons_count = max(
        int(getattr(progress, "completed_lessons_count", 0) or 0),
        lesson_order - 1,
    )
    await progress_repo.set_current_lesson_and_step(
        progress=progress,
        lesson_id=getattr(lesson, "id", None),
        step="intro",
        waiting_for="none",
    )
    await progress_repo.set_homework_status(progress, "none")
    await CourseMiniAppAnalyticsService(session).record_server_event(
        event_name="test_completed",
        telegram_id=telegram_id,
        user_id=getattr(user, "id", None),
        source="course_v3_skip_test",
        analytics_client=analytics_client,
        level=resolved_level,
        lesson_id=getattr(lesson, "id", None),
        lesson_order=lesson_order,
        dedupe_key=f"course-v3:skip-test:{resolved_level}:{lesson_order}",
        payload={
            "score": max(0, min(100, score)),
            "unlock_completed_lessons_count": int(progress.completed_lessons_count or 0),
        },
    )
    await session.commit()
    return JSONResponse(
        content={
            "ok": True,
            "lesson_order": lesson_order,
            "completed_lessons_count": int(progress.completed_lessons_count or 0),
        }
    )


async def _course_v3_optin_at_end(session, user, gamification, snapshot: dict, analytics_client: str) -> dict:
    """The reminder ask after a finished lesson, for the installed web app only."""
    if analytics_client != "iphone_pwa":
        return {}
    profile = await gamification.profiles.get_or_create(user.id)
    optin = await course_optin.safely(session, course_optin.lesson_end(
        session, user, profile, settings, channel="pwa", gamification=snapshot), "v3_pwa_lesson_complete")
    return {} if optin is None else {"optin": optin}


async def _v3_complete_lesson_for_canonical_actor(
    session, user, payload: dict, *, lesson_order: int,
    lesson_session_id: str | None, lesson_mistakes: list[dict],
    telegram_id: int | None, analytics_client: str,
    include_learning_result: bool = False,
    learning_loop_capability: str | None = None,
):
    """Single existing V3 completion, entitlement, proof and XP transaction.

    Telegram and browser PWA transports only differ in how they verify the
    actor; neither transport has its own progress or grading implementation.
    """
    # Band yagona manbadan — user.level. Klient yuborgan level emas, server
    # foydalanuvchining haqiqiy bandiga ishonadi (QA rejim bilan bir xil).
    resolved_level = _course_v3_user_level(user)
    if payload.get("level") is not None and str(payload["level"]).strip().lower() != resolved_level:
        return JSONResponse(status_code=409, content={"ok": False, "error": "course_context_changed"},
                            headers={"Cache-Control": "no-store"})
    if await _course_v3_foundation_is_blocked(session, user, resolved_level):
        return JSONResponse(status_code=403, content={"ok": False, "error": "android_foundation_required"},
                            headers={"Cache-Control": "no-store"})

    total_parts = _course_v3_total_parts(resolved_level)
    if total_parts and lesson_order > total_parts:
        return JSONResponse(status_code=404, content={"ok": False, "error": "course_no_lesson_found"})
    # Legacy course_lessons qatori endi shart emas (qismlar flat raqamlanadi
    # va jadvaldagi eski tartibdan ko'p) — topilsa bookkeeping uchun olamiz.
    lesson_repo = CourseLessonRepository(session)
    lesson = await lesson_repo.get_by_level_and_order(resolved_level, lesson_order)

    access = CourseMiniAppAccessService(session)
    # Analitika uchun kengroq course accessni saqlaymiz; darsga ruxsatni
    # esa yuqoridagi LessonAccessService yagona manbadan hal qiladi.
    is_paid = access.has_unlimited_course_access(user)
    progress_repo = CourseProgressRepository(session)
    progress = await progress_repo.get_by_user_id(user.id, for_update=True)
    if progress and _course_v3_level(progress.level) != resolved_level:
        return JSONResponse(status_code=409, content={"ok": False, "error": "course_context_changed"},
                            headers={"Cache-Control": "no-store"})
    if not progress:
        progress = await progress_repo.create(
            user_id=user.id,
            level=resolved_level,
            current_lesson_id=getattr(lesson, "id", None),
            current_step="intro",
            waiting_for="none",
        )
    progress.level = resolved_level

    completed = int(getattr(progress, "completed_lessons_count", 0) or 0)
    gamification = CourseGamificationService(session)
    if lesson_order <= completed:
        snapshot = await gamification.award_repeat(user, level=resolved_level, lesson_order=lesson_order)
        next_level = None
        next_level_pending = None
        if total_parts and lesson_order >= total_parts:
            next_level, next_level_pending = await _course_v3_next_level_release(
                session,
                resolved_level,
            )
        optin = await _course_v3_optin_at_end(session, user, gamification, snapshot, analytics_client)
        await session.commit()
        return JSONResponse(
            content={
                "ok": True,
                "duplicate": snapshot["duplicate"],
                **optin,
                "completed_lesson": lesson_order,
                "completed_lessons_count": completed,
                "next_level": next_level,
                "next_level_pending": next_level_pending,
                "gamification": snapshot,
            }
        )
    if lesson_order != completed + 1:
        return JSONResponse(status_code=403, content={"ok": False, "error": "course_lesson_not_unlocked"})

    # Signed proof is preferred for updated clients. Older cached Mini
    # Apps omit the proof entirely, so consult ONLY the server-issued,
    # recent authorized-start record (never client telemetry or a free
    # allowance alone). A supplied bad proof must NOT use this fallback.
    # Completed lessons remain idempotent even if proof/record expired.
    valid_proof = verify_lesson_completion_proof(
        payload.get("completion_proof"),
        user_id=user.id, level=resolved_level, lesson_order=lesson_order,
        secret=settings.BOT_TOKEN,
    )
    if not valid_proof and (
        "completion_proof" in payload or not await has_recent_authorized_lesson_start(
            session, user_id=user.id, level=resolved_level,
            lesson_order=lesson_order,
        )
    ):
        return JSONResponse(
            status_code=403,
            content={"ok": False, "error": "lesson_completion_proof_required"},
            headers={"Cache-Control": "no-store"},
        )

    limit_status = await LessonAccessService(session).status(
        user, level=resolved_level, lesson_order=lesson_order, completed=completed, consume=True,
    )
    if not limit_status["allowed"]:
        await session.commit()
        return JSONResponse(status_code=403, content=limit_status)

    # Verify weekly rank before and after XP is awarded. Missing rating
    # data must never prevent a successfully completed lesson. NXT-001 4.1:
    # each read returns at most three rows, not the whole league.
    rank_before = 0
    try:
        rank_before, _ = await gamification.rank_window(user)
    except Exception:
        logging.exception("Mini App rank_before lookup failed")

    await progress_repo.mark_lesson_completed(progress)
    snapshot = await gamification.award(
        user,
        activity_type="lesson",
        activity_ref=f"v3-part:{resolved_level}:{lesson_order}:complete",
        base_xp=20,
        level=resolved_level,
    )
    if payload.get("run") is not None:
        await gamification.record_run(user, snapshot, payload["run"])

    rank_after = 0
    rank_up_board = []
    if rank_before:
        try:
            rank_after, neighbours = await gamification.rank_window(user, neighbours=True)
            if 0 < rank_after < rank_before:
                # Include only the neighbouring leaderboard rows. The
                # Mini App can celebrate immediately, without a second
                # HTTP request or a stale local leaderboard.
                rank_up_board = neighbours
        except Exception:
            logging.exception("Mini App rank_after lookup failed")

    # Keyingi qism bormi — manifest chegarasidan (legacy jadvaldan emas).
    # Manifest o'qilmasa (total_parts=0) band avto-o'tishi o'chiq qoladi.
    has_next = bool(total_parts) and lesson_order < total_parts
    next_order = lesson_order + 1 if has_next else None
    next_level = None
    next_level_pending = None
    if total_parts and not has_next:
        # Joriy band to'liq tugadi. Legacy HSK odatdagidek keyingi bandga
        # o'tadi; HSK 3.0 esa faqat serverda live qilingan bandga o'tadi.
        next_level, next_level_pending = await _course_v3_next_level_release(
            session,
            resolved_level,
        )
        if next_level:
            user.level = next_level
    if has_next:
        await progress_repo.set_current_lesson_and_step(
            progress=progress,
            lesson_id=getattr(lesson, "id", None),
            step="intro",
            waiting_for="none",
        )
        await progress_repo.set_homework_status(progress, "none")
    else:
        await progress_repo.set_current_lesson_and_step(
            progress=progress,
            lesson_id=getattr(lesson, "id", None),
            step="completed",
            waiting_for="none",
        )

    completion_event = await CourseMiniAppAnalyticsService(session).record_server_event(
        event_name="lesson_completed",
        telegram_id=telegram_id,
        user_id=getattr(user, "id", None),
        source="course_v3",
        level=resolved_level,
        lesson_id=getattr(lesson, "id", None),
        lesson_order=lesson_order,
        session_id=lesson_session_id,
        dedupe_key=f"v3-part:{resolved_level}:{lesson_order}:completed",
        analytics_client=analytics_client,
        payload={
            "lesson_order": lesson_order,
            "is_paid": is_paid,
            "next_lesson": next_order,
            "next_level": next_level,
            "next_level_pending": next_level_pending,
        },
    )
    if lesson_mistakes:
        try:
            lesson_mistakes = CourseLessonMistakeMaterialService.canonicalize_items(
                level=resolved_level,
                lesson_order=lesson_order,
                lang=_course_v3_user_lang(user),
                items=lesson_mistakes,
            )
        except CourseLessonMistakeMaterialError:
            # Optional mistake telemetry must never block a valid lesson
            # completion when checked-in material is unavailable/corrupt.
            lesson_mistakes = []
    recorded_mistakes = 0
    if lesson_mistakes:
        recorded_mistakes = await CourseMistakeService(session).record_items(
            user,
            lesson_mistakes,
            source="lesson",
            level=resolved_level,
            lesson_id=getattr(lesson, "id", None),
            lesson_order=lesson_order,
        )
    optin = await _course_v3_optin_at_end(session, user, gamification, snapshot, analytics_client)
    await session.commit()
    result = {
        "ok": True,
        "completed_lesson": lesson_order,
        "next_lesson": next_order,
        "next_level": next_level,
        "next_level_pending": next_level_pending,
        "completed_lessons_count": int(getattr(progress, "completed_lessons_count", 0) or 0),
        "gamification": snapshot,
        "rank_before": rank_before,
        "rank_after": rank_after,
        "rank_up_board": rank_up_board,
        **optin,
    }
    if include_learning_result and lesson_order == 1:
        result["learning_result"] = CourseLessonMistakeMaterialService.learning_result(
            lesson_mistakes, recorded=recorded_mistakes,
        )
    if learning_loop_capability and isinstance(completion_event, dict) and completion_event.get("recorded"):
        from app.services.course_exercise_receipt_service import next_part_admission
        from app.services.course_learning_loop_result_service import attach_learning_loop_result
        # Optional and bounded: only an actually admitted next-part mission
        # supplies the continue question; otherwise the existing title stays.
        next_content, next_task_ids, next_teaching_refs = (await next_part_admission(
            session, user, settings, level=resolved_level, lesson_order=lesson_order,
            capability=learning_loop_capability) if has_next else (None, (), ()))
        result = await attach_learning_loop_result(session, user, result, level=resolved_level,
            lesson_order=lesson_order, session_id=lesson_session_id, client=analytics_client,
            capability=learning_loop_capability, next_content=next_content,
            next_task_ids=next_task_ids, next_teaching_refs=next_teaching_refs)
    return JSONResponse(content=result, headers={"Cache-Control": "private, no-store"}
                        if "learning_loop_result" in result else None)


@app.post("/api/v3/lesson/complete")
async def v3_course_lesson_complete(request: Request):
    init_data = request.headers.get("X-Telegram-Init-Data", "")
    telegram_id = extract_verified_webapp_user_id(init_data, settings.BOT_TOKEN) if init_data else None
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})

    try:
        payload = await request.json()
        if not isinstance(payload, dict):
            raise ValueError("lesson payload must be an object")
        lesson_order = int(payload.get("lesson_id") or payload.get("lesson_order") or 0)
        lesson_session_id = _checkout_text(payload.get("session_id"), 80) or None
        lesson_mistakes = payload.get("mistakes") if isinstance(payload.get("mistakes"), list) else []
        lesson_mistakes = [item for item in lesson_mistakes[:50] if isinstance(item, dict)]
    except (TypeError, ValueError):
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_lesson_payload"})
    if lesson_order <= 0:
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_lesson_payload"})

    async with async_session_maker() as session:
        user_repo = UserRepository(session)
        user = await user_repo.get_by_telegram_id_for_update(telegram_id)
        if not user:
            return JSONResponse(status_code=403, content={"ok": False, "error": "access_start_first"})

        return await _v3_complete_lesson_for_canonical_actor(
            session, user, payload, lesson_order=lesson_order,
            lesson_session_id=lesson_session_id,
            lesson_mistakes=lesson_mistakes, telegram_id=telegram_id, analytics_client="telegram",
            # NXT-019: the shared web lesson result is the same on both hosts.
            include_learning_result=True,
            learning_loop_capability=request.headers.get("X-HSK-Course-Capabilities"),
        )


@app.post("/api/v3/pwa/lesson/complete")
async def pwa_v3_course_lesson_complete(request: Request):
    """PWA browser session transport for the exact Mini App V3 completion."""
    from app.services.pwa_auth_service import (
        PWA_SESSION_COOKIE, PwaAuthError, PwaAuthService,
        require_same_origin,
    )

    headers = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}
    try:
        require_same_origin(request, settings)
        if request.headers.get("X-Telegram-Init-Data"):
            raise PwaAuthError("pwa_request_invalid", status_code=422)
        if request.headers.get("Content-Type", "").split(";", 1)[0].lower().strip() != "application/json":
            raise PwaAuthError("pwa_request_invalid", status_code=415)
        content = bytearray()
        async for chunk in request.stream():
            content.extend(chunk)
            if len(content) > 65536:
                raise PwaAuthError("pwa_request_invalid", status_code=413)
        import json
        payload = json.loads(bytes(content))
        if (not isinstance(payload, dict) or
                set(payload) - {
                    "lesson_id", "lesson_order", "level", "lang",
                    "session_id", "completion_proof", "mistakes", "run",
                }):
            raise ValueError("invalid_lesson_payload")
        lesson_order = int(payload.get("lesson_id") or payload.get("lesson_order") or 0)
        if not 1 <= lesson_order <= 500:
            raise ValueError("invalid_lesson_payload")
        if payload.get("level") is not None and (
                not isinstance(payload["level"], str)
                or len(payload["level"]) > 18):
            raise ValueError("invalid_lesson_payload")
        if payload.get("completion_proof") is not None and (
                not isinstance(payload["completion_proof"], str)
                or len(payload["completion_proof"]) > 2048):
            raise ValueError("invalid_lesson_payload")
        if payload.get("session_id") is not None and (
                not isinstance(payload["session_id"], str)
                or len(payload["session_id"]) > 80):
            raise ValueError("invalid_lesson_payload")
        lesson_mistakes = payload.get("mistakes", [])
        if (not isinstance(lesson_mistakes, list) or len(lesson_mistakes) > 50
                or any(not isinstance(item, dict) for item in lesson_mistakes)):
            raise ValueError("invalid_lesson_payload")
        lesson_session_id = _checkout_text(payload.get("session_id"), 80) or None
    except PwaAuthError as exc:
        return JSONResponse(
            status_code=exc.status_code,
            content={"ok": False, "error": exc.code}, headers=headers,
        )
    except (TypeError, ValueError, UnicodeError):
        return JSONResponse(
            status_code=422,
            content={"ok": False, "error": "invalid_lesson_payload"}, headers=headers,
        )

    try:
        async with async_session_maker() as session:
            actor, _ = await PwaAuthService(session, settings).mutation_actor(
                request.cookies.get(PWA_SESSION_COOKIE),
                request.headers.get("X-HSK-PWA-CSRF"),
            )
            user = await UserRepository(session).get_by_user_id(actor.id, lock=True)
            if not user or str(user.status or "").strip().lower() == "blocked":
                raise PwaAuthError("pwa_session_required", status_code=401)
            response = await _v3_complete_lesson_for_canonical_actor(
                session, user, payload, lesson_order=lesson_order,
                lesson_session_id=lesson_session_id,
                lesson_mistakes=lesson_mistakes,
                telegram_id=int(user.telegram_id) if user.telegram_id else None,
                analytics_client="iphone_pwa",
                include_learning_result=True,
                learning_loop_capability=request.headers.get("X-HSK-Course-Capabilities"),
            )
            response.headers["Cache-Control"] = "no-store"
            response.headers["Referrer-Policy"] = "no-referrer"
            return response
    except PwaAuthError as exc:
        return JSONResponse(
            status_code=exc.status_code,
            content={"ok": False, "error": exc.code}, headers=headers,
        )




def _voice_practice_user_id(init_data: str) -> int | None:
    return extract_verified_webapp_user_id(init_data, settings.BOT_TOKEN)


def _voice_practice_error(error: VoicePracticeError) -> JSONResponse:
    return JSONResponse(
        status_code=error.status_code,
        content={"ok": False, "code": error.code, "message": error.message},
    )


@app.get("/api/voice-practice/me")
async def voice_practice_me(request: Request):
    telegram_id = _voice_practice_user_id(request.query_params.get("initData", ""))
    if not telegram_id:
        return JSONResponse(
            status_code=401,
            content={"ok": False, "code": "INVALID_INIT_DATA", "message": "Invalid Telegram init data."},
        )
    try:
        async with async_session_maker() as session:
            return await VoicePracticeService(session).user_status(telegram_id)
    except VoicePracticeError as error:
        return _voice_practice_error(error)


@app.post("/api/voice-practice/session/start")
async def voice_practice_start(request: Request):
    payload = await request.json()
    telegram_id = _voice_practice_user_id(str(payload.get("initData") or ""))
    if not telegram_id:
        return JSONResponse(
            status_code=401,
            content={"ok": False, "code": "INVALID_INIT_DATA", "message": "Invalid Telegram init data."},
        )
    try:
        async with async_session_maker() as session:
            result = await VoicePracticeService(session).start_session(
                telegram_id,
                role=str(payload.get("role") or ""),
                level=str(payload.get("level") or ""),
                language=str(payload.get("language") or ""),
                voice=str(payload.get("voice") or ""),
            )
            result["live_available"] = live_voice_available(settings, telegram_id)
            user = await UserRepository(session).get_by_telegram_id(telegram_id)
            await CourseMiniAppAnalyticsService(session).record_server_event(
                event_name="voice_started",
                telegram_id=telegram_id,
                user_id=getattr(user, "id", None),
                source="course_voice",
                level=str(payload.get("level") or "") or None,
                session_id=str(result.get("session_id") or "") or None,
                dedupe_key=str(result.get("session_id") or "") or None,
                payload={
                    "role": str(payload.get("role") or ""),
                    "course_context": result.get("course_context"),
                    "scenario_id": (result.get("scenario") or {}).get("id"),
                },
            )
            await session.commit()
            return result
    except VoicePracticeError as error:
        return _voice_practice_error(error)


@app.post("/api/voice-practice/message")
async def voice_practice_message(request: Request):
    form = await request.form()
    telegram_id = _voice_practice_user_id(str(form.get("initData") or ""))
    if not telegram_id:
        return JSONResponse(
            status_code=401,
            content={"ok": False, "code": "INVALID_INIT_DATA", "message": "Invalid Telegram init data."},
        )
    # Mini App AI Voice ikki xil kirish beradi: mikrofon (audio) yoki klaviatura (text).
    # Ikkalasi ham bo'lmasa — eski xatolik kodi saqlanadi.
    audio = form.get("audio")
    typed_text = str(form.get("text") or "").strip()
    has_audio = audio is not None and hasattr(audio, "read")
    if not has_audio and not typed_text:
        return JSONResponse(
            status_code=400,
            content={"ok": False, "code": "EMPTY_AUDIO", "message": "Audio is required."},
        )
    audio_bytes = await audio.read(5 * 1024 * 1024 + 1) if has_audio else b""
    try:
        async with async_session_maker() as session:
            return await VoicePracticeService(session).process_message(
                telegram_id,
                session_id=str(form.get("session_id") or ""),
                audio_bytes=audio_bytes,
                filename=str(getattr(audio, "filename", None) or "voice.webm"),
                text=typed_text,
            )
    except VoicePracticeError as error:
        return _voice_practice_error(error)


@app.post("/api/voice-practice/pronounce")
async def voice_practice_pronounce(request: Request):
    form = await request.form()
    telegram_id = _voice_practice_user_id(str(form.get("initData") or ""))
    if not telegram_id:
        return JSONResponse(
            status_code=401,
            content={"ok": False, "code": "INVALID_INIT_DATA", "message": "Invalid Telegram init data."},
        )
    audio = form.get("audio")
    if audio is None or not hasattr(audio, "read"):
        return JSONResponse(
            status_code=400,
            content={"ok": False, "code": "EMPTY_AUDIO", "message": "Audio is required."},
        )
    audio_bytes = await audio.read(5 * 1024 * 1024 + 1)
    try:
        async with async_session_maker() as session:
            return await VoicePracticeService(session).score_pronunciation(
                telegram_id,
                target=str(form.get("target") or ""),
                target_pinyin=str(form.get("target_pinyin") or ""),
                audio_bytes=audio_bytes,
                filename=str(getattr(audio, "filename", None) or "voice.webm"),
                language=str(form.get("language") or ""),
                level=str(form.get("level") or ""),
            )
    except VoicePracticeError as error:
        return _voice_practice_error(error)


@app.post("/api/voice-practice/session/end")
async def voice_practice_end(request: Request):
    payload = await request.json()
    telegram_id = _voice_practice_user_id(str(payload.get("initData") or ""))
    if not telegram_id:
        return JSONResponse(
            status_code=401,
            content={"ok": False, "code": "INVALID_INIT_DATA", "message": "Invalid Telegram init data."},
        )
    try:
        async with async_session_maker() as session:
            session_id = str(payload.get("session_id") or "")
            result = await VoicePracticeService(session).end_session(
                telegram_id,
                session_id,
            )
            user = await UserRepository(session).get_by_telegram_id(telegram_id)
            await CourseMiniAppAnalyticsService(session).record_server_event(
                event_name="voice_completed",
                telegram_id=telegram_id,
                user_id=getattr(user, "id", None),
                source="course_voice",
                session_id=session_id or None,
                dedupe_key=session_id or None,
                payload={
                    "duration_seconds": result.get("duration_seconds", 0),
                    "message_count": result.get("message_count", 0),
                    "correction_count": len(result.get("corrections") or []),
                    "scenario_id": (result.get("scenario") or {}).get("id"),
                },
            )
            await session.commit()
            return result
    except VoicePracticeError as error:
        return _voice_practice_error(error)


@app.post("/api/admin-miniapp/overview")
async def admin_miniapp_overview(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    if not telegram_id:
        return JSONResponse(
            status_code=401,
            content={"ok": False, "error": "invalid_telegram_init_data"},
        )
    if not _is_admin_id(telegram_id):
        return JSONResponse(
            status_code=403,
            content={"ok": False, "error": "admin_only"},
        )

    async with async_session_maker() as session:
        payload = await AdminMiniAppService(session).overview()
    return JSONResponse(content=payload)


@app.post("/api/admin-miniapp/finance-stats")
async def admin_miniapp_finance_stats(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    auth_error = _admin_auth_error(telegram_id)
    if auth_error:
        return auth_error
    async with async_session_maker() as session:
        payload = await AdminFinanceStatsService(session).build()
    return JSONResponse(content=payload)


@app.post("/api/admin-miniapp/sub-entry-stats")
async def admin_miniapp_sub_entry_stats(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    if not _is_admin_id(telegram_id):
        return JSONResponse(status_code=403, content={"ok": False, "error": "admin_only"})
    week_ago = datetime.now(timezone.utc) - timedelta(days=7)
    async with async_session_maker() as session:
        rows = await SubscriptionEntryAnalyticsService(session).source_stats(week_ago=week_ago, limit=12)
    return JSONResponse(content={
        "ok": True,
        "rows": [
            {
                "source": r.source,
                "label": r.label,
                "total_all": r.total_all,
                "unique_all": r.unique_all,
                "total_week": r.total_week,
                "unique_week": r.unique_week,
            }
            for r in rows
        ],
    })


@app.post("/api/admin-miniapp/public-site-traffic")
async def admin_miniapp_public_site_traffic(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    auth_error = _admin_auth_error(telegram_id)
    if auth_error:
        return auth_error
    async with async_session_maker() as session:
        rows = await PublicSiteAnalyticsService(session).source_stats()
    return JSONResponse(content={"ok": True, "rows": rows})


@app.post("/api/admin-miniapp/desktop-stats")
async def admin_miniapp_desktop_stats(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    auth_error = _admin_auth_error(telegram_id)
    if auth_error:
        return auth_error
    try:
        payload = await request.json()
    except ValueError:
        payload = {}
    period = str(payload.get("period") or "all_time").strip().lower()
    now = datetime.now(timezone.utc)
    since_by_period = {
        "all_time": None,
        "weekly": now - timedelta(days=7),
        "monthly": now - timedelta(days=30),
    }
    if period not in since_by_period:
        return JSONResponse(
            status_code=400,
            content={"ok": False, "error": "invalid_desktop_stats_period"},
        )
    async with async_session_maker() as session:
        snapshot = await DesktopAnalyticsService(session).snapshot(
            now=now,
            since=since_by_period[period],
            latest_versions=await _desktop_latest_versions(),
        )
    return JSONResponse(
        content={
            "ok": True,
            "period": period,
            "desktop": snapshot,
        }
    )


@app.post("/api/admin-miniapp/android-stats")
async def admin_miniapp_android_stats(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    auth_error = _admin_auth_error(telegram_id)
    if auth_error:
        return auth_error
    try:
        payload = await request.json()
    except ValueError:
        payload = {}
    period = str(payload.get("period") or "all_time").strip().lower()
    now = datetime.now(timezone.utc)
    since_by_period = {
        "all_time": None,
        "weekly": now - timedelta(days=7),
        "monthly": now - timedelta(days=30),
    }
    if period not in since_by_period:
        return JSONResponse(
            status_code=400,
            content={"ok": False, "error": "invalid_android_stats_period"},
        )
    async with async_session_maker() as session:
        snapshot = await AndroidAnalyticsService(session).snapshot(
            now=now,
            since=since_by_period[period],
            latest_release=await _android_latest_release(session),
        )
    return JSONResponse(
        content={
            "ok": True,
            "period": period,
            "android": snapshot,
        }
    )


@app.post("/api/admin-miniapp/management")
async def admin_miniapp_management(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    auth_error = _admin_auth_error(telegram_id)
    if auth_error:
        return auth_error
    async with async_session_maker() as session:
        payload = await _admin_miniapp_management_payload(session)
        await session.commit()
    return JSONResponse(content=payload)


@app.post("/api/admin-miniapp/course-access/save")
async def admin_miniapp_course_access_save(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    auth_error = _admin_auth_error(telegram_id)
    if auth_error:
        return auth_error
    try:
        payload = await request.json()
        mode = str(payload.get("mode") or "").strip().lower()
        duration_days_raw = payload.get("duration_days")
        duration_days = int(duration_days_raw or 0) if duration_days_raw not in (None, "") else None
        free_until_raw = str(payload.get("free_until") or "").strip()
        # Free rejim e'loni: admin sababni bitta tilda yozadi, mavjud broadcast
        # tarjimoni uni uz/ru/tj ga o'giradi. Bo'sh bo'lsa e'lon yuborilmaydi.
        announce_reason = str(payload.get("announce_reason") or "").strip()[:300]
        announce = bool(payload.get("announce")) and bool(announce_reason)
    except (AttributeError, TypeError, ValueError):
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_course_access_policy"})

    free_until = None
    if free_until_raw:
        try:
            free_until = datetime.fromisoformat(free_until_raw.replace("Z", "+00:00"))
            if free_until.tzinfo is None:
                free_until = free_until.replace(tzinfo=timezone.utc)
            else:
                free_until = free_until.astimezone(timezone.utc)
        except ValueError:
            return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_course_access_policy"})

    async with async_session_maker() as session:
        try:
            policy = await CourseAccessPolicyService(session).save_policy(
                mode=mode,
                duration_days=duration_days,
                free_until=free_until,
                updated_by_telegram_id=telegram_id,
            )
        except ValueError:
            await session.rollback()
            return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_course_access_policy"})
        await session.commit()
    logger.info(
        "admin_course_access_policy_saved admin_id=%s mode=%s effective_mode=%s free_until=%s",
        telegram_id,
        policy.mode,
        policy.active_mode,
        policy.free_until.isoformat() if policy.free_until else None,
    )

    announced = None
    if announce and policy.free_active:
        announced = await _announce_free_access_policy(policy, announce_reason)

    return JSONResponse(
        content={"ok": True, "course_access": policy.public_payload(), "announced": announced}
    )


async def _announce_free_access_policy(policy, reason: str) -> dict:
    """Vaqtincha free rejim yoqilganini userlarga e'lon qiladi.

    Matn: qancha kun ochiqligi + admin yozgan sabab. Admin bitta tilda yozadi,
    mavjud broadcast tarjimoni uz/ru/tj ga o'giradi — bitta tilda ko'rinadigan
    matn chiqib qolmasin. Yuborish mavjud `AdminBroadcastService.deliver`
    orqali (blok bo'lgan userlar va adminlar avtomatik chetlab o'tiladi).
    """
    remaining = policy.free_until - datetime.now(timezone.utc)
    days = max(1, -(-int(remaining.total_seconds()) // 86400))  # yuqoriga yaxlitlash
    header = {
        "uz": f"🎁 <b>{days} kun barcha darslar bepul</b>",
        "ru": f"🎁 <b>{days} дней все уроки бесплатно</b>",
        "tj": f"🎁 <b>{days} рӯз ҳамаи дарсҳо ройгон</b>",
    }
    body_prefix = {
        "uz": "Sabab: ",
        "ru": "Причина: ",
        "tj": "Сабаб: ",
    }
    async with async_session_maker() as session:
        service = AdminBroadcastService(bot, session)
        users = await service.target_users({})
        # Tayanch matn tojikcha quriladi — mavjud broadcast tarjimoni
        # `translate_from_tajik` shu tilni kutadi (admin panelida ham shunday).
        text = (
            f"{header['tj']}\n\n"
            f"<blockquote>{body_prefix['tj']}{html_escape(reason)}</blockquote>"
        )
        sent, failed, blocked = await service.deliver(
            users,
            admin_ids=set(settings.admin_id_list),
            text=text,
            content_type="text",
            media_file_id=None,
            button_config={"action": "course"},
            translate=True,
        )
    logger.info(
        "course_access_free_announced days=%s sent=%s failed=%s blocked=%s",
        days, sent, failed, blocked,
    )
    return {"days": days, "sent": sent, "failed": failed, "blocked": blocked}


@app.post("/api/admin-miniapp/course-sales-experiment/save")
async def admin_miniapp_course_sales_experiment_save(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    auth_error = _admin_auth_error(telegram_id)
    if auth_error:
        return auth_error
    try:
        payload = await request.json()
    except (AttributeError, TypeError, ValueError):
        return JSONResponse(
            status_code=400,
            content={"ok": False, "error": "invalid_course_sales_experiment"},
        )

    async with async_session_maker() as session:
        try:
            experiment = await CourseSalesExperimentService(session).save_settings(
                payload,
                updated_by_telegram_id=telegram_id,
            )
        except ValueError:
            await session.rollback()
            return JSONResponse(
                status_code=400,
                content={"ok": False, "error": "invalid_course_sales_experiment"},
            )
        await session.commit()
    logger.info(
        "admin_course_sales_experiment_saved admin_id=%s mode=%s treatment_percent=%s started_at=%s",
        telegram_id,
        experiment.mode,
        experiment.treatment_percent,
        experiment.started_at.isoformat() if experiment.started_at else None,
    )
    return JSONResponse(
        content={"ok": True, "sales_experiment": experiment.public_payload()}
    )


@app.post("/api/admin-miniapp/desktop-promo/save")
async def admin_miniapp_desktop_promo_save(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    auth_error = _admin_auth_error(telegram_id)
    if auth_error:
        return auth_error
    try:
        payload = await request.json()
    except ValueError:
        payload = {}
    async with async_session_maker() as session:
        promo = await save_desktop_app_promo_settings(session, payload)
        await session.commit()
    logger.info(
        "admin_desktop_app_promo_saved admin_id=%s enabled=%s daily_limit=%s",
        telegram_id,
        promo.enabled,
        promo.daily_limit,
    )
    return JSONResponse(content={"ok": True, "desktop_app_promo": promo.payload()})


@app.post("/api/admin-miniapp/desktop-promo/media")
async def admin_miniapp_desktop_promo_media_upload(request: Request):
    form = await request.form()
    telegram_id = extract_verified_webapp_user_id(
        str(form.get("initData") or ""), settings.BOT_TOKEN
    )
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    if not _is_admin_id(telegram_id):
        return JSONResponse(status_code=403, content={"ok": False, "error": "admin_only"})

    media = form.get("media")
    if media is None or not hasattr(media, "read"):
        return JSONResponse(status_code=400, content={"ok": False, "error": "empty_media"})

    raw_name = str(getattr(media, "filename", "") or "").lower()
    content_type = str(getattr(media, "content_type", "") or "").lower()
    _, raw_ext = os.path.splitext(raw_name)
    if content_type.startswith("video") or raw_ext in DESKTOP_APP_PROMO_ALLOWED_VIDEO_EXTENSIONS:
        media_type = "video"
        ext = raw_ext if raw_ext in DESKTOP_APP_PROMO_ALLOWED_VIDEO_EXTENSIONS else ".mp4"
    elif content_type.startswith("image") or raw_ext in DESKTOP_APP_PROMO_ALLOWED_IMAGE_EXTENSIONS:
        media_type = "photo"
        ext = raw_ext if raw_ext in DESKTOP_APP_PROMO_ALLOWED_IMAGE_EXTENSIONS else ".jpg"
    else:
        return JSONResponse(status_code=400, content={"ok": False, "error": "unsupported_media"})

    data = await media.read(DESKTOP_APP_PROMO_MAX_UPLOAD_BYTES + 1)
    if len(data) > DESKTOP_APP_PROMO_MAX_UPLOAD_BYTES:
        return JSONResponse(status_code=400, content={"ok": False, "error": "media_too_large"})

    os.makedirs(DESKTOP_APP_PROMO_MEDIA_ROOT, exist_ok=True)
    filename = f"desktop_app_promo_{telegram_id}_{int(time.time())}_{uuid.uuid4().hex[:10]}{ext}"
    file_path = os.path.join(DESKTOP_APP_PROMO_MEDIA_ROOT, filename)
    try:
        with open(file_path, "wb") as handle:
            handle.write(data)
    except OSError:
        return JSONResponse(status_code=400, content={"ok": False, "error": "media_upload_failed"})

    async with async_session_maker() as session:
        old = await get_desktop_app_promo_settings(session)
        old_path = desktop_app_promo_media_full_path(old.media_path)
        promo = await save_desktop_app_promo_settings(
            session,
            {"media_type": media_type, "media_path": filename},
        )
        await session.commit()
    if old_path and old_path != file_path:
        with contextlib.suppress(OSError):
            os.remove(old_path)
    promo_payload = promo.payload()
    return JSONResponse(
        content={
            "ok": True,
            "desktop_app_promo": promo_payload,
            "media_type": media_type,
            "media_url": promo_payload.get("media_url"),
        }
    )


@app.post("/api/admin-miniapp/desktop-promo/media/clear")
async def admin_miniapp_desktop_promo_media_clear(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    auth_error = _admin_auth_error(telegram_id)
    if auth_error:
        return auth_error
    async with async_session_maker() as session:
        old = await get_desktop_app_promo_settings(session)
        old_path = desktop_app_promo_media_full_path(old.media_path)
        promo = await save_desktop_app_promo_settings(
            session,
            {"media_type": None, "media_path": None},
        )
        await session.commit()
    if old_path:
        with contextlib.suppress(OSError):
            os.remove(old_path)
    return JSONResponse(content={"ok": True, "desktop_app_promo": promo.payload()})


@app.get("/uploads/app_promo/{filename}")
async def serve_desktop_app_promo_media(filename: str):
    if not desktop_app_promo_public_filename_allowed(filename):
        return JSONResponse(status_code=404, content={"ok": False, "error": "not_found"})
    safe = os.path.basename(filename)
    path = os.path.join(DESKTOP_APP_PROMO_MEDIA_ROOT, safe)
    if not safe or not os.path.exists(path):
        return JSONResponse(status_code=404, content={"ok": False, "error": "not_found"})
    ext = os.path.splitext(safe.lower())[1]
    media_type = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".mp4": "video/mp4",
        ".m4v": "video/mp4",
        ".mov": "video/quicktime",
        ".webm": "video/webm",
    }.get(ext, "application/octet-stream")
    headers = {"Accept-Ranges": "bytes"} if media_type.startswith("video/") else None
    return FileResponse(path, media_type=media_type, headers=headers)


@app.post("/api/admin-miniapp/users/search")
async def admin_miniapp_users_search(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    auth_error = _admin_auth_error(telegram_id)
    if auth_error:
        return auth_error
    try:
        payload = await request.json()
    except ValueError:
        payload = {}

    query_text = str(payload.get("query") or "").strip()
    segment = str(payload.get("segment") or "").strip().lower()
    try:
        limit = max(1, min(1000, int(payload.get("limit") or 60)))
    except (TypeError, ValueError):
        limit = 60

    async with async_session_maker() as session:
        stmt = select(User)

        if query_text:
            value = query_text[1:] if query_text.startswith("@") else query_text
            if value.isascii() and value.isdigit():
                number = int(value) if len(value) <= 19 else 0
                stmt = stmt.where(or_(
                    User.id == number if 0 < number <= 2**31 - 1 else False,
                    User.telegram_id == number if 0 < number <= 2**63 - 1 else False,
                ))
            else:
                pattern = f"%{value.lower()}%"
                stmt = stmt.where(
                    or_(
                        func.lower(User.username).like(pattern),
                        func.lower(User.full_name).like(pattern),
                    )
                )

        if segment == "bot_blocked":
            stmt = stmt.where(
                User.bot_blocked_at.is_not(None),
                or_(
                    User.bot_unblocked_at.is_(None),
                    User.bot_unblocked_at < User.bot_blocked_at,
                ),
            )

        total = int(
            (
                await session.execute(
                    select(func.count()).select_from(stmt.order_by(None).subquery())
                )
            ).scalar()
            or 0
        )

        order_column = (
            User.bot_blocked_at.desc()
            if segment == "bot_blocked"
            else User.last_active_at.desc()
        )
        users = list(
            (
                await session.execute(
                    stmt.order_by(order_column, User.id.desc()).limit(limit)
                )
            ).scalars().all()
        )

        user_ids = [user.id for user in users]
        pending_ids = {
            int(value)
            for value in (
                await session.execute(
                    select(func.distinct(User.id))
                    .join(Payment, or_(
                        Payment.user_id == User.id,
                        and_(Payment.user_id.is_(None), User.telegram_id > 0,
                             Payment.user_telegram_id == User.telegram_id),
                    ))
                    .where(Payment.payment_status == "pending", User.id.in_(user_ids))
                )
            ).scalars().all()
            if value
        } if user_ids else set()
        now = datetime.now(timezone.utc)
        course_streaks = await _admin_course_streaks(session, user_ids, now=now)

    return JSONResponse(content={
        "ok": True,
        "total": total,
        "users": [
            _admin_user_card_payload(
                user,
                now=now,
                has_pending_payment=user.id in pending_ids,
                course_streak=course_streaks.get(user.id, 0),
            )
            for user in users
        ],
    })

@app.post("/api/admin-miniapp/users/detail")
async def admin_miniapp_user_detail(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    auth_error = _admin_auth_error(telegram_id)
    if auth_error:
        return auth_error
    try:
        payload = await request.json()
        target = parse_admin_user_target(payload)
    except (TypeError, ValueError):
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_user_payload"})
    async with async_session_maker() as session:
        try:
            user = await resolve_admin_user_target(session, target)
        except ValueError as exc:
            return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})
        if not user:
            return JSONResponse(status_code=404, content={"ok": False, "error": "user_not_found"})
        data = await _admin_user_payload(session, user)
    return JSONResponse(content=data)


@app.post("/api/admin-miniapp/payments/review")
async def admin_miniapp_payment_review(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    auth_error = _admin_auth_error(telegram_id)
    if auth_error:
        return auth_error
    try:
        payload = await request.json()
        payment_id = int(payload.get("payment_id") or 0)
        action = str(payload.get("action") or "").strip().lower()
        reason = str(payload.get("reason") or "").strip()
    except (TypeError, ValueError):
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_payment_payload"})
    if payment_id <= 0:
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_payment_payload"})
    async with async_session_maker() as session:
        content, status = await _review_admin_payment(
            session,
            payment_id=payment_id,
            action=action,
            reason=reason,
        )
    return JSONResponse(status_code=status, content=content)


@app.post("/api/admin-miniapp/users/give-access")
async def admin_miniapp_user_give_access(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    auth_error = _admin_auth_error(telegram_id)
    if auth_error:
        return auth_error
    try:
        payload = await request.json()
        target = parse_admin_user_target(payload)
        plan = str(payload.get("plan") or "").strip()
    except (AttributeError, TypeError, ValueError):
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_access_payload"})

    if "duration_days" in payload:
        duration_days = normalize_manual_subscription_days(payload.get("duration_days"))
    else:
        duration_days = PLAN_DURATIONS.get(plan)
    if duration_days is None:
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_access_payload"})

    async with async_session_maker() as session:
        try:
            target_user = await resolve_admin_user_target(session, target, lock=True)
        except ValueError as exc:
            return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})
        grant = (await SubscriptionService(session).grant_manual_paid_access(target_user, duration_days)
                 if target_user else None)
        if not grant:
            await session.rollback()
            return JSONResponse(status_code=404, content={"ok": False, "error": "user_not_found"})
        user, extended = grant
        target_id = user.id
        await session.commit()
        # Qo'lda obuna berilganini user bilmasa, ochilgan narsadan
        # foydalanmaydi. Xabar yuborilmasa ham amal bajarilgan bo'ladi.
        try:
            if user.telegram_id:
                await bot.send_message(
                    chat_id=user.telegram_id,
                    text=t(
                        "admin_access_granted_notice",
                        user.language or "ru",
                        days=duration_days,
                        end_date=user.end_date.strftime("%d.%m.%Y") if user.end_date else "—",
                    ),
                    parse_mode="HTML",
                )
        except Exception:
            logger.exception("Manual subscription notice not delivered to %s", target_id)
    logger.info(
        "admin_manual_subscription_granted admin_id=%s target_id=%s duration_days=%s extended=%s end_date=%s",
        telegram_id,
        target_id,
        duration_days,
        extended,
        user.end_date.isoformat() if user.end_date else None,
    )
    return JSONResponse(content={
        "ok": True,
        "duration_days": duration_days,
        "extended": extended,
        "status": user.status,
        "payment_status": user.payment_status,
        "start_date": _mini_dt(user.start_date),
        "end_date": _mini_dt(user.end_date),
    })


@app.post("/api/admin-miniapp/users/delete")
async def admin_miniapp_user_delete(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    auth_error = _admin_auth_error(telegram_id)
    if auth_error:
        return auth_error
    try:
        payload = await request.json()
        target = parse_admin_user_target(payload)
        confirm = str(payload.get("confirm") or "").strip()
    except (TypeError, ValueError):
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_delete_payload"})
    if confirm != str(target[0] if target[0] is not None else target[1]):
        return JSONResponse(status_code=400, content={"ok": False, "error": "delete_confirmation_required"})
    target_id = None
    try:
        async with async_session_maker() as session:
            try:
                user = await resolve_admin_user_target(session, target, lock=True)
            except ValueError as exc:
                return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})
            if not user:
                return JSONResponse(status_code=404, content={"ok": False, "error": "user_not_found"})
            target_id, target_user_id = user.telegram_id, user.id
            if target_id and _is_admin_id(target_id):
                return JSONResponse(status_code=400, content={"ok": False, "error": "cannot_delete_admin"})
            deleted = await UserRepository(session).delete_by_user_id(target_user_id)
            if not deleted:
                return JSONResponse(
                    status_code=404,
                    content={"ok": False, "error": "user_not_found"},
                )
            await session.commit()
    except Exception:
        logger.exception(
            "admin_user_delete_failed admin_id=%s target_id=%s",
            telegram_id,
            target_id,
        )
        return JSONResponse(
            status_code=500,
            content={"ok": False, "error": "delete_failed"},
        )

    # Commitdan keyingina process-local guard cache tozalanadi. Commit yiqilsa
    # old account holati cache bilan birga o'zgarishsiz qoladi.
    if target_id:
        invalidate_block_cache(target_id)
    logger.info(
        "admin_user_deleted admin_id=%s target_id=%s",
        telegram_id,
        target_id,
    )
    return JSONResponse(content={"ok": True, "user_id": target_user_id, "telegram_id": target_id})


@app.post("/api/admin-miniapp/users/block")
async def admin_miniapp_user_block(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    auth_error = _admin_auth_error(telegram_id)
    if auth_error:
        return auth_error
    try:
        payload = await request.json()
        target = parse_admin_user_target(payload)
        blocked = payload.get("blocked")
    except (TypeError, ValueError):
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_block_payload"})
    if not isinstance(blocked, bool):
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_block_payload"})
    async with async_session_maker() as session:
        try:
            user = await resolve_admin_user_target(session, target, lock=True)
        except ValueError as exc:
            return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})
        if not user:
            await session.rollback()
            return JSONResponse(status_code=404, content={"ok": False, "error": "user_not_found"})
        target_id = user.telegram_id
        if target_id and _is_admin_id(target_id):
            return JSONResponse(status_code=400, content={"ok": False, "error": "cannot_block_admin"})
        was_blocked = user.status == "blocked"
        user = await UserRepository(session).set_blocked(user, blocked)
        if blocked and not was_blocked:
            from app.services.learner_pwa_push import enqueue_account_restriction
            await enqueue_account_restriction(session, user=user, settings_obj=settings)
        await session.commit()
        status = user.status
        # Bloklashda Telegram xabari yuborilmaydi: blok odatda suiiste'mol uchun qo'yiladi
        # va ogohlantirish bahs hamda yangi akkaunt ochishga turtki beradi.
        # Blokdan chiqarish esa yaxshi xabar — user qaytib kelishi kerak.
        if not blocked and target_id:
            try:
                await bot.send_message(
                    chat_id=target_id,
                    text=t("admin_unblocked_notice", user.language or "ru"),
                    parse_mode="HTML",
                )
            except Exception:
                logger.exception("Unblock notice not delivered to %s", target_id)
    # Mini App guard cache'i eskirmasin: blok/blokdan chiqarish darhol ishlasin.
    if target_id:
        invalidate_block_cache(target_id)
    return JSONResponse(content={"ok": True, "status": status, "blocked": status == "blocked"})


@app.post("/api/admin-miniapp/users/message")
async def admin_miniapp_user_message(request: Request):
    """Bitta foydalanuvchiga shaxsiy xabar yuboradi.

    Yangi yuborish servisi yaratilmaydi — mavjud `AdminBroadcastService.deliver()`
    bitta elementli ro'yxat bilan qayta ishlatiladi, shuning uchun tarjima,
    knopka va bot-blok hisobi ommaviy xabar bilan bir xil ishlaydi.
    """
    telegram_id = _admin_miniapp_user_id(request)
    auth_error = _admin_auth_error(telegram_id)
    if auth_error:
        return auth_error
    try:
        payload = await request.json()
    except ValueError:
        payload = {}
    try:
        target = parse_admin_user_target(payload)
    except (TypeError, ValueError):
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_user_payload"})
    checked = _broadcast_validate_message(payload)
    if isinstance(checked, JSONResponse):
        return checked
    text, content_type, media_file_id = checked
    button_config = parse_button_config(payload.get("button"))
    translate = bool(payload.get("translate"))
    async with async_session_maker() as session:
        try:
            user = await resolve_admin_user_target(session, target)
        except ValueError as exc:
            return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})
        if not user:
            return JSONResponse(status_code=404, content={"ok": False, "error": "user_not_found"})
        if user.status == "blocked":
            return JSONResponse(status_code=400, content={"ok": False, "error": "user_is_blocked"})
        if not user.telegram_id:
            return JSONResponse(status_code=409, content={"ok": False, "error": "telegram_not_linked"})
        service = AdminBroadcastService(bot, session)
        sent, failed, blocked = await service.deliver(
            [user],
            admin_ids=set(),
            text=text,
            content_type=content_type,
            media_file_id=media_file_id,
            button_config=button_config,
            translate=translate,
        )
    if not sent:
        return JSONResponse(
            status_code=502,
            content={"ok": False, "error": "bot_blocked_by_user" if blocked else "send_failed"},
        )
    return JSONResponse(content={"ok": True, "sent": sent, "failed": failed, "blocked": blocked})


@app.post("/api/admin-miniapp/prices/save")
async def admin_miniapp_prices_save(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    auth_error = _admin_auth_error(telegram_id)
    if auth_error:
        return auth_error
    try:
        payload = await request.json()
        method = str(payload.get("method") or "").strip()
        plan = str(payload.get("plan") or "").strip()
        amount = int(payload.get("amount") or 0)
    except (TypeError, ValueError):
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_price_payload"})
    if method not in PAYMENT_METHODS or plan not in PLANS or amount <= 0 or amount > 1_000_000:
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_price_payload"})
    async with async_session_maker() as session:
        price = await SubscriptionPriceService(session).set_price(
            payment_method=method,
            plan_type=plan,
            amount=amount,
            updated_by_telegram_id=telegram_id,
        )
        await session.commit()
    return JSONResponse(content={
        "ok": True,
        "price": {
            "method": price.payment_method,
            "plan": price.plan_type,
            "amount": price.amount,
            "currency": price.currency,
            "text": format_subscription_price(price.amount, price.currency),
        },
    })


@app.post("/api/admin-miniapp/prices/qr-upload")
async def admin_miniapp_prices_qr_upload(request: Request):
    form = await request.form()
    telegram_id = extract_verified_webapp_user_id(
        str(form.get("initData") or ""), settings.BOT_TOKEN
    )
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    if not _is_admin_id(telegram_id):
        return JSONResponse(status_code=403, content={"ok": False, "error": "admin_only"})
    method = str(form.get("method") or "").strip()
    plan = str(form.get("plan") or "").strip()
    scope_kind = str(form.get("scope") or "main").strip()
    valid_plan = plan in PLANS or plan == HSK30_UNLOCK_PLAN_TYPE
    if not PaymentQrCodeService.is_qr_method(method) or not valid_plan:
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_qr_target"})
    media = form.get("media")
    if media is None or not hasattr(media, "read"):
        return JSONResponse(status_code=400, content={"ok": False, "error": "empty_media"})
    content_type = str(getattr(media, "content_type", "") or "").lower()
    raw_name = str(getattr(media, "filename", "") or "").lower()
    if not (content_type.startswith("image") or raw_name.endswith((".jpg", ".jpeg", ".png", ".webp"))):
        return JSONResponse(status_code=400, content={"ok": False, "error": "unsupported_media"})
    data = await media.read(25 * 1024 * 1024 + 1)
    if len(data) > 25 * 1024 * 1024:
        return JSONResponse(status_code=400, content={"ok": False, "error": "media_too_large"})
    async with async_session_maker() as session:
        if plan == HSK30_UNLOCK_PLAN_TYPE:
            amount = await Hsk30UnlockService(session).price_tjs()
            currency = "TJS"
            scope = HSK30_UNLOCK_QR_SCOPE
            scope_kind = "hsk30_unlock"
        else:
            price = await SubscriptionPriceService(session).get_price(
                payment_method=method,
                plan_type=plan,
            )
            amount = int(price.amount) if price else 0
            currency = price.currency if price else "¥"
            if amount <= 0:
                return JSONResponse(status_code=400, content={"ok": False, "error": "price_not_set"})
            if scope_kind == "discount20":
                scope = SUBSCRIPTION_DISCOUNT_20_QR_SCOPE
                amount = int(round(amount * 0.8))
            else:
                scope = SUBSCRIPTION_QR_SCOPE
        try:
            sent = await bot.send_photo(
                telegram_id,
                BufferedInputFile(data, "qr.jpg"),
                caption=f"📱 QR yuklandi · {PaymentQrCodeService.method_label(method)} · {plan} · {scope_kind}",
            )
            file_id = sent.photo[-1].file_id
        except Exception:
            return JSONResponse(status_code=400, content={"ok": False, "error": "qr_upload_failed"})
        await PaymentQrCodeService(session).save_qr_codes(
            [{
                "scope": scope,
                "payment_method": method,
                "plan_type": plan,
                "amount": amount,
                "currency": currency,
                "file_id": file_id,
            }],
            created_by_telegram_id=telegram_id,
        )
        await session.commit()
    return JSONResponse(content={"ok": True})


@app.post("/api/admin-miniapp/hsk30/settings")
async def admin_miniapp_hsk30_settings(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    auth_error = _admin_auth_error(telegram_id)
    if auth_error:
        return auth_error
    try:
        payload = await request.json()
    except ValueError:
        return JSONResponse(
            status_code=400,
            content={"ok": False, "error": "invalid_hsk30_settings"},
        )
    if not isinstance(payload, dict):
        return JSONResponse(
            status_code=400,
            content={"ok": False, "error": "invalid_hsk30_settings"},
        )
    if (
        "enabled" not in payload
        and "unlock_payment_enabled" not in payload
        and "unlock_price_tjs" not in payload
        and "live_levels" not in payload
    ):
        return JSONResponse(
            status_code=400,
            content={"ok": False, "error": "invalid_hsk30_settings"},
        )

    async with async_session_maker() as session:
        # Match signed PWA writers' deterministic lock order, including keys
        # not stored yet. Partial Telegram updates keep their original scope.
        hsk30_setting_keys = {
            "enabled": "hsk30_enabled",
            "live_levels": "hsk30_live_levels",
            "unlock_payment_enabled": "hsk30_unlock_payment_enabled",
            "unlock_price_tjs": "hsk30_unlock_price_tjs",
        }
        setting_repo = BotSettingRepository(session)
        for setting_key in sorted(hsk30_setting_keys[key] for key in payload if key in hsk30_setting_keys):
            await setting_repo.lock_key(setting_key)
        feature = Hsk30FeatureService(session)
        unlock = Hsk30UnlockService(session)
        if "enabled" in payload:
            if not isinstance(payload["enabled"], bool):
                return JSONResponse(
                    status_code=400,
                    content={"ok": False, "error": "invalid_hsk30_enabled"},
                )
            await feature.set_enabled(payload["enabled"])
        if "unlock_payment_enabled" in payload:
            if not isinstance(payload["unlock_payment_enabled"], bool):
                return JSONResponse(
                    status_code=400,
                    content={"ok": False, "error": "invalid_hsk30_unlock_payment_enabled"},
                )
            await unlock.set_payment_enabled(payload["unlock_payment_enabled"])
        if "unlock_price_tjs" in payload:
            try:
                await unlock.set_price_tjs(int(payload["unlock_price_tjs"]))
            except (TypeError, ValueError):
                return JSONResponse(
                    status_code=400,
                    content={"ok": False, "error": "invalid_hsk30_unlock_price"},
                )
        if "live_levels" in payload:
            live_levels = payload["live_levels"]
            if not isinstance(live_levels, list) or any(
                not isinstance(item, str) for item in live_levels
            ):
                return JSONResponse(
                    status_code=400,
                    content={"ok": False, "error": "invalid_hsk30_live_levels"},
                )
            await feature.set_live_levels(live_levels)
        await session.commit()
        enabled = await feature.is_enabled()
        live_levels = await feature.live_levels()
        unlock_payment_enabled = await unlock.payment_enabled()
        price = await unlock.price_tjs()
        new_badge = await feature.new_badge()

    return JSONResponse(
        content={
            "ok": True,
            "hsk30": {
                "enabled": enabled,
                "live_levels": list(live_levels),
                "new_badge": new_badge,
                "unlock_payment_enabled": unlock_payment_enabled,
                "unlock_price_tjs": price,
                "unlock_plan_type": HSK30_UNLOCK_PLAN_TYPE,
            },
        }
    )


@app.post("/api/admin-miniapp/hsk30/stats")
async def admin_miniapp_hsk30_stats(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    auth_error = _admin_auth_error(telegram_id)
    if auth_error:
        return auth_error
    try:
        payload = await request.json()
        days = int(payload.get("days", 30)) if isinstance(payload, dict) else 30
    except (TypeError, ValueError):
        return JSONResponse(
            status_code=400,
            content={"ok": False, "error": "invalid_hsk30_stats_period"},
        )
    if days not in {0, 7, 30, 90}:
        return JSONResponse(
            status_code=400,
            content={"ok": False, "error": "invalid_hsk30_stats_period"},
        )
    async with async_session_maker() as session:
        snapshot = await AdminHsk30AnalyticsService(session).snapshot(days=days)
    return JSONResponse(content=snapshot, headers={"Cache-Control": "no-store"})


@app.post("/api/admin-miniapp/payment-details/save")
async def admin_miniapp_payment_details_save(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    auth_error = _admin_auth_error(telegram_id)
    if auth_error:
        return auth_error
    try:
        payload = await request.json()
    except ValueError:
        payload = {}
    text_value = str(payload.get("payment_details") or "").strip()
    if not text_value or len(text_value) > 1500:
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_payment_details"})
    # Dushanbe City — eski yagona kalit; Alif alohida saqlanadi.
    key = PAYMENT_DETAILS_ALIF_KEY if payload.get("bank") == "alif" else PAYMENT_DETAILS_KEY
    async with async_session_maker() as session:
        await BotSettingRepository(session).set(key, text_value)
        await session.commit()
    return JSONResponse(content={"ok": True})


@app.post("/api/admin-miniapp/ai-model/save")
async def admin_miniapp_ai_model_save(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    auth_error = _admin_auth_error(telegram_id)
    if auth_error:
        return auth_error
    try:
        payload = await request.json()
    except ValueError:
        payload = {}
    model = str(payload.get("gemini_model") or "").strip()
    if model not in GEMINI_MODEL_OPTIONS:
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_model"})
    async with async_session_maker() as session:
        await BotSettingRepository(session).set(ACTIVE_GEMINI_MODEL_KEY, model)
        await session.commit()
    set_active_gemini_model_cache(model)
    return JSONResponse(content={"ok": True})


@app.post("/api/admin-miniapp/channels/save")
async def admin_miniapp_channels_save(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    auth_error = _admin_auth_error(telegram_id)
    if auth_error:
        return auth_error
    try:
        payload = await request.json()
    except ValueError:
        payload = {}
    action = str(payload.get("action") or "").strip()
    async with async_session_maker() as session:
        service = RequiredChannelService(session)
        if action == "mode":
            await service.set_enabled(bool(payload.get("enabled")))
        elif action == "add":
            raw_chat = str(payload.get("chat_id") or "").strip()
            title = str(payload.get("title") or "").strip()[:180]
            invite_link = str(payload.get("invite_link") or "").strip() or None
            if not raw_chat or not title:
                return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_channel_payload"})
            if raw_chat.startswith("-"):
                chat_id = raw_chat
            else:
                clean_chat = raw_chat.lstrip("@").strip("/")
                for prefix in ("https://t.me/", "http://t.me/", "t.me/"):
                    if clean_chat.startswith(prefix):
                        clean_chat = clean_chat[len(prefix):]
                        break
                clean_chat = clean_chat.strip("/").split("/")[0]
                if not clean_chat:
                    return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_channel_payload"})
                chat_id = f"@{clean_chat}"
            await service.add_channel(
                chat_id=chat_id,
                title=title,
                invite_link=invite_link,
                created_by_telegram_id=telegram_id,
            )
        elif action == "toggle":
            channel_id = int(payload.get("channel_id") or 0)
            if channel_id <= 0 or not await service.set_channel_active(channel_id, bool(payload.get("active"))):
                return JSONResponse(status_code=404, content={"ok": False, "error": "channel_not_found"})
        elif action == "delete":
            channel_id = int(payload.get("channel_id") or 0)
            if channel_id <= 0 or not await service.delete_channel(channel_id):
                return JSONResponse(status_code=404, content={"ok": False, "error": "channel_not_found"})
        else:
            return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_channel_action"})
        await session.commit()
    return JSONResponse(content={"ok": True})


@app.post("/api/admin-miniapp/help/save")
async def admin_miniapp_help_save(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    auth_error = _admin_auth_error(telegram_id)
    if auth_error:
        return auth_error
    try:
        payload = await request.json()
    except ValueError:
        payload = {}
    target = str(payload.get("target") or "").strip()
    if target != "admin_contact":
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_help_payload"})
    value = str(payload.get("value") or "").strip()
    normalized = normalize_admin_contact(value)
    if normalized and not admin_contact_url(normalized):
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_contact"})
    async with async_session_maker() as session:
        await BotSettingRepository(session).set(ADMIN_CONTACT_KEY, normalized)
        await session.commit()
    return JSONResponse(content={"ok": True})


@app.post("/api/admin-miniapp/portfolio/transaction")
async def admin_miniapp_portfolio_transaction(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    auth_error = _admin_auth_error(telegram_id)
    if auth_error:
        return auth_error
    try:
        payload = await request.json()
        transaction_type = str(payload.get("type") or "").strip()
        amount = float(payload.get("amount") or 0)
        currency = str(payload.get("currency") or "usd").strip()
        note = str(payload.get("note") or "").strip()
    except (TypeError, ValueError):
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_portfolio_payload"})
    if transaction_type not in {"profit", "expense"} or amount <= 0 or len(note) < 2:
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_portfolio_payload"})
    async with async_session_maker() as session:
        transaction = await PortfolioService(session).add_manual_transaction(
            transaction_type=transaction_type,
            admin_telegram_id=telegram_id,
            amount=amount,
            currency=currency,
            note=note,
        )
        if not transaction:
            return JSONResponse(status_code=400, content={"ok": False, "error": "portfolio_save_failed"})
        await session.commit()
    return JSONResponse(content={"ok": True})


def _broadcast_validate_message(payload: dict) -> tuple[str, str, str | None] | JSONResponse:
    """(text, content_type, media_file_id) ni tekshiradi yoki xato qaytaradi."""
    text = str(payload.get("text") or "").strip()
    content_type = str(payload.get("content_type") or "text").strip()
    if content_type not in {"text", "photo", "video"}:
        content_type = "text"
    media_file_id = str(payload.get("media_file_id") or "").strip() or None
    if content_type in {"photo", "video"} and not media_file_id:
        content_type, media_file_id = "text", None
    has_media = bool(media_file_id)
    if not has_media and len(text) < 2:
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_broadcast_text"})
    max_len = 1024 if has_media else 3500
    if len(text) > max_len:
        return JSONResponse(status_code=400, content={"ok": False, "error": "broadcast_text_too_long"})
    return text, content_type, media_file_id


@app.post("/api/admin-miniapp/broadcast/upload-media")
async def admin_miniapp_broadcast_upload_media(request: Request):
    form = await request.form()
    telegram_id = extract_verified_webapp_user_id(
        str(form.get("initData") or ""), settings.BOT_TOKEN
    )
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    if not _is_admin_id(telegram_id):
        return JSONResponse(status_code=403, content={"ok": False, "error": "admin_only"})
    media = form.get("media")
    if media is None or not hasattr(media, "read"):
        return JSONResponse(status_code=400, content={"ok": False, "error": "empty_media"})
    raw_name = str(getattr(media, "filename", "") or "").lower()
    content_type = str(getattr(media, "content_type", "") or "").lower()
    if content_type.startswith("video") or raw_name.endswith((".mp4", ".mov", ".webm")):
        kind, fname = "video", "broadcast.mp4"
    elif content_type.startswith("image") or raw_name.endswith((".jpg", ".jpeg", ".png", ".webp")):
        kind, fname = "photo", "broadcast.jpg"
    else:
        return JSONResponse(status_code=400, content={"ok": False, "error": "unsupported_media"})
    data = await media.read(25 * 1024 * 1024 + 1)
    if len(data) > 25 * 1024 * 1024:
        return JSONResponse(status_code=400, content={"ok": False, "error": "media_too_large"})
    try:
        sent = (
            await bot.send_video(telegram_id, BufferedInputFile(data, fname), caption="📤 Broadcast media tayyor (preview)")
            if kind == "video"
            else await bot.send_photo(telegram_id, BufferedInputFile(data, fname), caption="📤 Broadcast media tayyor (preview)")
        )
        file_id = sent.video.file_id if kind == "video" else sent.photo[-1].file_id
    except Exception:
        return JSONResponse(status_code=400, content={"ok": False, "error": "media_upload_failed"})
    return JSONResponse(content={"ok": True, "content_type": kind, "media_file_id": file_id})


@app.post("/api/admin-miniapp/broadcast/count")
async def admin_miniapp_broadcast_count(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    auth_error = _admin_auth_error(telegram_id)
    if auth_error:
        return auth_error
    try:
        payload = await request.json()
    except ValueError:
        payload = {}
    filters = parse_broadcast_filters(payload)
    admin_ids = set(settings.admin_id_list)
    async with async_session_maker() as session:
        service = AdminBroadcastService(bot, session)
        users = await service.target_users(filters)
        count = service.deliverable_count(users, admin_ids)
    return JSONResponse(content={"ok": True, "count": count, "total": len(users)})


@app.post("/api/admin-miniapp/broadcast/test")
async def admin_miniapp_broadcast_test(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    auth_error = _admin_auth_error(telegram_id)
    if auth_error:
        return auth_error
    try:
        payload = await request.json()
    except ValueError:
        payload = {}
    checked = _broadcast_validate_message(payload)
    if isinstance(checked, JSONResponse):
        return checked
    text, content_type, media_file_id = checked
    filters = parse_broadcast_filters(payload)
    button_config = parse_button_config(payload.get("button"))
    translate = bool(payload.get("translate"))
    async with async_session_maker() as session:
        service = AdminBroadcastService(bot, session)
        try:
            await service.send_test(
                telegram_id,
                text=text,
                content_type=content_type,
                media_file_id=media_file_id,
                button_config=button_config,
                translate=translate,
                languages=filters.get("languages"),
            )
        except Exception as exc:
            return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)[:120]})
    return JSONResponse(content={"ok": True})


@app.post("/api/admin-miniapp/broadcast/send")
async def admin_miniapp_broadcast_send(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    auth_error = _admin_auth_error(telegram_id)
    if auth_error:
        return auth_error
    try:
        payload = await request.json()
    except ValueError:
        payload = {}
    checked = _broadcast_validate_message(payload)
    if isinstance(checked, JSONResponse):
        return checked
    text, content_type, media_file_id = checked
    filters = parse_broadcast_filters(payload)
    button_config = parse_button_config(payload.get("button"))
    translate = bool(payload.get("translate"))
    admin_ids = set(settings.admin_id_list)
    async with async_session_maker() as session:
        service = AdminBroadcastService(bot, session)
        users = await service.target_users(filters)
        sent, failed, blocked = await service.deliver(
            users,
            admin_ids=admin_ids,
            text=text,
            content_type=content_type,
            media_file_id=media_file_id,
            button_config=button_config,
            translate=translate,
        )
    return JSONResponse(content={"ok": True, "sent": sent, "failed": failed, "blocked": blocked})


@app.post("/api/admin-miniapp/campaigns/create")
async def admin_miniapp_campaign_create(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    auth_error = _admin_auth_error(telegram_id)
    if auth_error:
        return auth_error
    try:
        payload = await request.json()
    except ValueError:
        payload = {}
    if not isinstance(payload, dict):
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_campaign_payload"})
    kind = str(payload.get("kind") or "").strip()
    title = str(payload.get("title") or "").strip()[:120]
    text = str(payload.get("text") or "").strip()
    hours = max(1, min(int(payload.get("hours") or 24), 24 * 30))
    filters = parse_broadcast_filters(payload)
    content_type = str(payload.get("content_type") or "text").strip()
    if content_type not in {"text", "photo", "video"}:
        content_type = "text"
    media_file_id = str(payload.get("media_file_id") or "").strip() or None
    if content_type in {"photo", "video"} and not media_file_id:
        content_type, media_file_id = "text", None
    has_media = bool(media_file_id)
    max_text = 1024 if has_media else 3500
    if not title or len(text) > max_text or (len(text) < 2 and not has_media):
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_campaign_payload"})
    now = datetime.now(timezone.utc)
    async with async_session_maker() as session:
        if kind == "ad":
            button_config = encode_promo_button_config(parse_button_config(payload.get("button")))
            rounds = max(1, min(int(payload.get("rounds") or 1), 10))
            await AdCampaignRepository(session).create(
                title=title,
                message_text=text or None,
                content_type=content_type,
                media_file_id=media_file_id,
                starts_at=now,
                ends_at=now + timedelta(hours=hours),
                send_count_total=rounds,
                target_languages=filters.get("languages"),
                target_track=filters.get("track"),
                target_level=filters.get("level"),
                include_active_subscribers=bool(payload.get("include_active_subscribers")),
                button_config=button_config,
                created_by_telegram_id=telegram_id,
            )
        elif kind == "release_feedback":
            await ReleaseFeedbackRepository(session).create_campaign(
                title=title,
                message_text=text,
                content_type=content_type,
                media_file_id=media_file_id,
                send_at=now,
                feature_key=str(payload.get("feature_key") or "general").strip()[:32] or "general",
                created_by_telegram_id=telegram_id,
            )
        elif kind == "discount":
            percent = max(1, min(int(payload.get("percent") or 20), 90))
            languages = filters.get("languages") or []
            quota_raw = int(payload.get("quota_total") or 0)
            target_user = None
            if "target_user_id" in payload or "target_telegram_id" in payload:
                try:
                    target = parse_admin_user_target({key.removeprefix("target_"): payload[key]
                        for key in ("target_user_id", "target_telegram_id") if key in payload})
                    target_user = await resolve_admin_user_target(session, target, lock=True)
                except ValueError as exc:
                    return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})
                if not target_user:
                    return JSONResponse(
                        status_code=404,
                        content={"ok": False, "error": "target_user_not_found"},
                    )
            target_id = target_user.id if target_user else None
            # Sarlavha va sabab uch tilga o'giriladi — aks holda tojik/rus
            # foydalanuvchiga admin yozgan xom matn borardi. Bot admin oqimi
            # ham shunday qiladi (`admin_discount.py:161`). AI o'chiq bo'lsa
            # servisning o'zi asl matnni qaytaradi.
            reason_text = text[:500]
            try:
                i18n = await DiscountTranslationService().translate_campaign_texts(
                    title, reason_text
                )
            except Exception:
                logger.exception("Discount campaign translation failed; keeping raw text")
                i18n = {}
            # Bitta foydalanuvchiga chegirmada segment filtrlari tozalanadi —
            # `admin_discount.py` dagi bot admin oqimi ham shunday qiladi.
            await DiscountCampaignRepository(session).create(
                title=title,
                title_tj=i18n.get("title_tj") or title,
                title_ru=i18n.get("title_ru") or title,
                title_uz=i18n.get("title_uz") or title,
                reason=reason_text,
                reason_tj=i18n.get("reason_tj") or reason_text,
                reason_ru=i18n.get("reason_ru") or reason_text,
                reason_uz=i18n.get("reason_uz") or reason_text,
                percent=percent,
                starts_at=now,
                ends_at=now + timedelta(hours=hours),
                audience_status=None if target_id else filters.get("status"),
                audience_language=None if target_id else (languages[0] if languages else None),
                audience_level=None if target_id else filters.get("level"),
                target_user_id=target_id,
                target_telegram_id=target_user.telegram_id if target_user else None,
                payment_method=None if target_id else filters.get("payment_method"),
                plan_type=None if target_id else filters.get("plan"),
                quota_total=None if target_id else (quota_raw if quota_raw > 0 else None),
                # Segment kampaniyasida ham xabar yuborish mumkin. Ilgari bu
                # yerda qat'iy `False` turardi, shuning uchun admin Mini App'da
                # yaratilgan segment chegirmasi haqida userlar HECH QACHON
                # xabar olmasdi (`list_due_notifications` `notify_enabled`
                # bo'yicha filtrlaydi). Telegram bot admin oqimida esa xabar
                # yuborilardi — ikki oqim orasidagi farq shu edi.
                notify_enabled=bool(payload.get("notify_enabled")),
                created_by_telegram_id=telegram_id,
            )
        else:
            return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_campaign_kind"})
        await session.commit()
    return JSONResponse(content={"ok": True})


@app.post("/api/admin-miniapp/partners/action")
async def admin_miniapp_partners_action(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    auth_error = _admin_auth_error(telegram_id)
    if auth_error:
        return auth_error
    try:
        payload = await request.json()
        partner_id = int(payload.get("partner_id") or 0)
        action = str(payload.get("action") or "").strip()
    except (TypeError, ValueError):
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_partner_payload"})
    async with async_session_maker() as session:
        service = PartnerService(session)
        partner = await service.repo.get_by_id(partner_id)
        if not partner:
            return JSONResponse(status_code=404, content={"ok": False, "error": "partner_not_found"})
        if action == "approve":
            await service.approve(partner, telegram_id)
            with contextlib.suppress(Exception):
                await service.notify_partner(bot, partner, "partner_approved_notification")
        elif action == "reject":
            await service.repo.set_status(partner, "rejected", telegram_id)
        elif action == "block":
            await service.block(partner, telegram_id)
        elif action == "unblock":
            await service.unblock(partner, telegram_id)
        else:
            return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_partner_action"})
        await session.commit()
    return JSONResponse(content={"ok": True})


@app.post("/api/admin-miniapp/audio/list")
async def admin_miniapp_audio_list(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    auth_error = _admin_auth_error(telegram_id)
    if auth_error:
        return auth_error
    try:
        payload = await request.json()
        level = str(payload.get("level") or "hsk1").strip().lower()
        lesson_order = int(payload.get("lesson_order") or 0)
    except (TypeError, ValueError):
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_audio_payload"})
    if level not in {"hsk1", "hsk2", "hsk3", "hsk4"} or lesson_order <= 0:
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_audio_payload"})
    async with async_session_maker() as session:
        rows = await CourseAudioRepository(session).list_for_lesson(level, lesson_order)
    return JSONResponse(content={
        "ok": True,
        "items": [
            {"audio_type": item.audio_type, "file_id": item.file_id}
            for item in rows
        ],
    })


@app.post("/api/admin-miniapp/open-section")
async def admin_miniapp_open_section(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    if not telegram_id:
        return JSONResponse(
            status_code=401,
            content={"ok": False, "error": "invalid_telegram_init_data"},
        )
    if not _is_admin_id(telegram_id):
        return JSONResponse(
            status_code=403,
            content={"ok": False, "error": "admin_only"},
        )

    try:
        payload = await request.json()
    except ValueError:
        payload = {}
    section = str(payload.get("section") or "stats").strip()
    title, _ = ADMIN_MINIAPP_SECTIONS.get(section, ADMIN_MINIAPP_SECTIONS["stats"])
    return {"ok": True, "section": section, "title": title, "deprecated": True}


@app.post("/api/admin-miniapp/notifications")
async def admin_miniapp_notifications(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    if not _is_admin_id(telegram_id):
        return JSONResponse(status_code=403, content={"ok": False, "error": "admin_only"})
    async with async_session_maker() as session:
        items = await NotificationTemplateService(session).list_for_admin()
    return JSONResponse(content={"ok": True, "items": items})


@app.post("/api/admin-miniapp/notifications/save")
async def admin_miniapp_notifications_save(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    if not _is_admin_id(telegram_id):
        return JSONResponse(status_code=403, content={"ok": False, "error": "admin_only"})
    try:
        payload = await request.json()
    except ValueError:
        payload = {}
    key = str(payload.get("key") or "").strip()
    if key not in MOTIVATION_KEYS:
        return JSONResponse(status_code=400, content={"ok": False, "error": "unknown_key"})
    async with async_session_maker() as session:
        await NotificationTemplateService(session).update_text(
            key,
            text_uz=str(payload.get("text_uz") or ""),
            text_ru=str(payload.get("text_ru") or ""),
            text_tj=str(payload.get("text_tj") or ""),
            enabled=bool(payload.get("enabled", True)),
            updated_by=telegram_id,
        )
        await session.commit()
    return JSONResponse(content={"ok": True})


@app.post("/api/admin-miniapp/notifications/media")
async def admin_miniapp_notifications_media(request: Request):
    form = await request.form()
    telegram_id = extract_verified_webapp_user_id(
        str(form.get("initData") or ""), settings.BOT_TOKEN
    )
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    if not _is_admin_id(telegram_id):
        return JSONResponse(status_code=403, content={"ok": False, "error": "admin_only"})
    key = str(form.get("key") or "").strip()
    if key not in MOTIVATION_KEYS:
        return JSONResponse(status_code=400, content={"ok": False, "error": "unknown_key"})
    media = form.get("media")
    if media is None or not hasattr(media, "read"):
        return JSONResponse(status_code=400, content={"ok": False, "error": "empty_media"})
    raw_name = str(getattr(media, "filename", "") or "").lower()
    content_type = str(getattr(media, "content_type", "") or "").lower()
    if content_type.startswith("video") or raw_name.endswith((".mp4", ".mov", ".webm")):
        media_type, ext = "video", ".mp4"
    elif content_type.startswith("image") or raw_name.endswith((".jpg", ".jpeg", ".png", ".webp")):
        media_type, ext = "photo", ".jpg"
    else:
        return JSONResponse(status_code=400, content={"ok": False, "error": "unsupported_media"})
    data = await media.read(25 * 1024 * 1024 + 1)
    if len(data) > 25 * 1024 * 1024:
        return JSONResponse(status_code=400, content={"ok": False, "error": "media_too_large"})
    os.makedirs(NOTIFICATION_MEDIA_ROOT, exist_ok=True)
    filename = f"{key}_{int(time.time())}{ext}"
    with open(os.path.join(NOTIFICATION_MEDIA_ROOT, filename), "wb") as handle:
        handle.write(data)
    async with async_session_maker() as session:
        service = NotificationTemplateService(session)
        old = await service._get_row(key)
        old_path = old.media_path if old else None
        await service.set_media(key, media_type=media_type, media_path=filename)
        await session.commit()
    if old_path and old_path != filename:
        with contextlib.suppress(OSError):
            os.remove(os.path.join(NOTIFICATION_MEDIA_ROOT, old_path))
    return JSONResponse(content={"ok": True, "media_type": media_type, "media_url": f"/uploads/notifications/{filename}"})


@app.post("/api/admin-miniapp/notifications/media/clear")
async def admin_miniapp_notifications_media_clear(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    if not _is_admin_id(telegram_id):
        return JSONResponse(status_code=403, content={"ok": False, "error": "admin_only"})
    try:
        payload = await request.json()
    except ValueError:
        payload = {}
    key = str(payload.get("key") or "").strip()
    if key not in MOTIVATION_KEYS:
        return JSONResponse(status_code=400, content={"ok": False, "error": "unknown_key"})
    async with async_session_maker() as session:
        service = NotificationTemplateService(session)
        old = await service._get_row(key)
        old_path = old.media_path if old else None
        await service.clear_media(key)
        await session.commit()
    if old_path:
        with contextlib.suppress(OSError):
            os.remove(os.path.join(NOTIFICATION_MEDIA_ROOT, old_path))
    return JSONResponse(content={"ok": True})


@app.get("/uploads/notifications/{filename}")
async def serve_notification_media(filename: str):
    safe = os.path.basename(filename)
    path = os.path.join(NOTIFICATION_MEDIA_ROOT, safe)
    if not os.path.exists(path):
        return JSONResponse(status_code=404, content={"ok": False, "error": "not_found"})
    return FileResponse(path)


@app.post("/api/admin-miniapp/course-ads")
async def admin_miniapp_course_ads(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    if not _is_admin_id(telegram_id):
        return JSONResponse(status_code=403, content={"ok": False, "error": "admin_only"})
    async with async_session_maker() as session:
        service = CourseAdService(session)
        items = await service.list_for_admin()
        if service.media_backup_changed:
            await session.commit()
    return JSONResponse(content={"ok": True, "items": items})


@app.post("/api/admin-miniapp/course-ads/upload")
async def admin_miniapp_course_ads_upload(request: Request):
    form = await request.form()
    telegram_id = extract_verified_webapp_user_id(
        str(form.get("initData") or ""), settings.BOT_TOKEN
    )
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    if not _is_admin_id(telegram_id):
        return JSONResponse(status_code=403, content={"ok": False, "error": "admin_only"})

    media = form.get("media")
    if media is None or not hasattr(media, "read"):
        return JSONResponse(status_code=400, content={"ok": False, "error": "empty_media"})

    # Media turi fayl turidan aniqlanadi: surat ham, video ham qabul qilinadi.
    classified = CourseAdService.classify_upload_media(
        getattr(media, "filename", ""), getattr(media, "content_type", "")
    )
    if not classified:
        return JSONResponse(status_code=400, content={"ok": False, "error": "unsupported_media"})
    media_type, raw_ext = classified

    data = await media.read(COURSE_AD_MAX_UPLOAD_BYTES + 1)
    if len(data) > COURSE_AD_MAX_UPLOAD_BYTES:
        return JSONResponse(status_code=400, content={"ok": False, "error": "media_too_large"})

    language = CourseAdService.normalize_language(form.get("language"))
    raw_title = str(form.get("title") or "").strip()
    title = (raw_title or "Course ad")[:120]
    button_text = CourseAdService.normalize_button_text(form.get("button_text"))
    localized_copy = None
    if language == "all":
        # Admin tanlagan "Barcha tillar": asli TJ, qolgan ikkisi AI.
        # Ikkala tarjima tayyor bo'lmasa, reklama yaratilmaydi: eskicha TJ
        # matnini yangi RU/UZ tarjimasi deb ko'rsatish noto'g'ri bo'lar edi.
        if not raw_title or len(raw_title) > 120:
            return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_ad_copy"})
        try:
            localized_copy = await CourseAdTranslationService().translate_from_tajik(
                title=title, button_text=button_text
            )
        except CourseAdTranslationError:
            return JSONResponse(status_code=503, content={"ok": False, "error": "ad_translation_unavailable"})

    try:
        # Surat qayta kodlanmaydi (ffmpeg kerak emas), video esa WebView uchun
        # xavfsiz MP4 ga o'giriladi — eski xatti-harakat o'zgarmaydi.
        prepare = (
            prepare_course_ad_image_file if media_type == "photo" else prepare_course_ad_video_file
        )
        filename = await asyncio.to_thread(
            prepare,
            data,
            raw_ext=raw_ext,
            telegram_id=telegram_id,
            media_root=COURSE_AD_MEDIA_ROOT,
        )
        media_backup = (
            data if CourseAdService.should_backup_media(media_type, data) else None
        )
    except CourseAdVideoError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})
    except OSError:
        return JSONResponse(status_code=400, content={"ok": False, "error": "media_upload_failed"})

    duration_seconds = CourseAdService.normalize_duration(form.get("duration_seconds"))
    link_url = CourseAdService.normalize_link(form.get("link_url"))
    ad_type = CourseAdService.normalize_ad_type(form.get("ad_type"))
    # Yopish tugmasi vaqti va kunlik chegara bu yerdan OLIB TASHLANDI. Forma
    # ularni so'rardi, baza saqlardi, lekin ikkalasi ham hech qachon
    # ishlamasdi: reklama berilishidan oldin server `skip_after_seconds` ni
    # joy qoidasidan qayta yozadi, rolik bo'yicha kunlik chegarani esa na
    # server, na Mini App, na Android tekshirardi. Yagona manba —
    # `ad_placements_v1` sozlamasi.
    # Reklama QAYERDA chiqishi. Ilgari bu forma umuman so'ramasdi va har bir
    # yangi reklama bazadagi standart qiymatga — ekran markaziga — tushardi,
    # ya'ni dars yakuniga reklama qo'yishning ILOJI YO'Q edi. Turni ("dars
    # yakuni reklamasi") joy deb o'ylash oson, lekin u faqat reklamaning
    # ko'rinishini belgilaydi.
    placements = normalize_ad_placements(form.get("placements"))
    # Platforma havolalari ham OLIB TASHLANDI: ilovani endi faqat `App
    # reklamasi` promosi reklama qiladi, kurs roliklari emas.
    async with async_session_maker() as session:
        ad = await CourseAdService(session).create_video(
            title=title,
            media_path=filename,
            duration_seconds=duration_seconds,
            link_url=link_url,
            language=language,
            ad_type=ad_type,
            button_text=button_text,
            localized_copy=localized_copy,
            media_type=media_type,
            media_blob=media_backup,
            created_by_telegram_id=telegram_id,
            placements=placements,
        )
        await session.commit()
        payload = CourseAdService.payload(ad)
    return JSONResponse(content={"ok": True, "ad": payload, "translation_status": "completed" if localized_copy else "not_required"})


@app.post("/api/admin-miniapp/course-ads/toggle")
async def admin_miniapp_course_ads_toggle(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    if not _is_admin_id(telegram_id):
        return JSONResponse(status_code=403, content={"ok": False, "error": "admin_only"})
    try:
        payload = await request.json()
        ad_id = int(payload.get("ad_id") or 0)
    except (TypeError, ValueError):
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_course_ad_payload"})
    if ad_id <= 0:
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_course_ad_payload"})

    async with async_session_maker() as session:
        ad = await CourseAdService(session).set_active(ad_id, bool(payload.get("is_active", True)))
        if not ad:
            return JSONResponse(status_code=404, content={"ok": False, "error": "course_ad_not_found"})
        await session.commit()
        item = CourseAdService.payload(ad)
    return JSONResponse(content={"ok": True, "ad": item})


@app.post("/api/admin-miniapp/course-ads/delete")
async def admin_miniapp_course_ads_delete(request: Request):
    telegram_id = _admin_miniapp_user_id(request)
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    if not _is_admin_id(telegram_id):
        return JSONResponse(status_code=403, content={"ok": False, "error": "admin_only"})
    try:
        payload = await request.json()
        ad_id = int(payload.get("ad_id") or 0)
    except (TypeError, ValueError):
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_course_ad_payload"})
    if ad_id <= 0:
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_course_ad_payload"})

    async with async_session_maker() as session:
        media_path = await CourseAdService(session).delete(ad_id)
        if media_path is None:
            return JSONResponse(status_code=404, content={"ok": False, "error": "course_ad_not_found"})
        await session.commit()

    # Diskdan media faylni ham o'chiramiz (DB o'chgandan keyin, xatoga chidamli).
    try:
        safe = os.path.basename(media_path)
        file_path = os.path.join(COURSE_AD_MEDIA_ROOT, safe)
        if safe and os.path.exists(file_path):
            os.remove(file_path)
    except OSError:
        pass

    return JSONResponse(content={"ok": True, "deleted_id": ad_id})


@app.get("/uploads/course_ads/{filename}")
async def serve_course_ad_media(filename: str):
    safe = os.path.basename(filename)
    path = os.path.join(COURSE_AD_MEDIA_ROOT, safe)
    if not os.path.exists(path):
        async with async_session_maker() as session:
            result = await session.execute(
                select(CourseAdCreative)
                .options(defer(CourseAdCreative.media_blob))
                .where(CourseAdCreative.media_path == safe)
            )
            ad = result.scalar_one_or_none()
            if not ad or not (
                await CourseAdService(session).ensure_media_available(ad)
            )[0]:
                return JSONResponse(status_code=404, content={"ok": False, "error": "not_found"})
    ext = os.path.splitext(safe.lower())[1]
    media_type = {
        ".mp4": "video/mp4",
        ".m4v": "video/mp4",
        ".mov": "video/quicktime",
        ".webm": "video/webm",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
    }.get(ext, "application/octet-stream")
    return FileResponse(path, media_type=media_type, headers={"Accept-Ranges": "bytes"})


@app.post("/api/miniapp/access")
async def miniapp_access(request: Request):
    telegram_id = extract_verified_webapp_user_id(
        request.headers.get("X-Telegram-Init-Data", ""),
        settings.BOT_TOKEN,
    )
    if not telegram_id:
        return {"ok": False, "error": "invalid_telegram_init_data"}

    try:
        payload = await request.json()
    except Exception:
        payload = {}

    async with async_session_maker() as session:
        access_payload = await StudyMiniAppService(session).get_access_payload(telegram_id)
        if access_payload.get("error"):
            return access_payload

        user = await UserRepository(session).get_by_telegram_id(telegram_id)
        opened_at = str(payload.get("opened_at") or "").strip()[:80]
        await CourseMiniAppAnalyticsService(session).record_server_event(
            event_name="miniapp_opened",
            telegram_id=telegram_id,
            user_id=getattr(user, "id", None),
            source="course_miniapp",
            level=str(access_payload.get("level") or "") or None,
            dedupe_key=f"open:{opened_at}" if opened_at else None,
        )
        await session.commit()
        return access_payload


@app.post("/api/miniapp/onboarding")
async def miniapp_onboarding(request: Request):
    telegram_id = extract_verified_webapp_user_id(
        request.headers.get("X-Telegram-Init-Data", ""),
        settings.BOT_TOKEN,
    )
    if not telegram_id:
        return JSONResponse(
            status_code=401,
            content={"ok": False, "error": "invalid_telegram_init_data"},
        )

    payload = await request.json()
    try:
        timezone_offset = learner_zone.learner_offset(
            request, int(payload.get("timezone_offset_minutes") or 0), settings)
        async with async_session_maker() as session:
            result = await CourseMiniAppOnboardingService(session).complete(
                telegram_id,
                level=str(payload.get("level") or ""),
                goal=str(payload.get("goal") or ""),
                daily_minutes=int(payload.get("daily_minutes") or 0),
                start_mode=str(payload.get("start_mode") or ""),
                language=str(payload.get("language") or ""),
                timezone_offset_minutes=timezone_offset,
                activation_variant=_checkout_text(payload.get("activation_variant"), 32),
                goals=payload.get("goals"),
                streak_target_days=payload.get("streak_target_days"),
                preferred_focus=payload.get("preferred_focus"),
                analytics_client="telegram",
            )
    except (TypeError, ValueError) as error:
        return JSONResponse(
            status_code=400,
            content={"ok": False, "error": "invalid_onboarding_payload", "message": str(error)},
        )

    if result.get("ok"):
        return result
    status_code = 409 if result.get("error") == "course_level_change_requires_placement" else 400
    return JSONResponse(status_code=status_code, content=result)


@app.get("/api/miniapp/onboarding/status")
async def miniapp_onboarding_status(request: Request):
    """Read-only confirmation of a previously saved Mini App onboarding choice.

    Used only after a lost/invalid POST response. Do not repeat onboarding
    mutations to determine whether the first request was committed.
    """
    telegram_id = extract_verified_webapp_user_id(
        request.headers.get("X-Telegram-Init-Data", ""),
        settings.BOT_TOKEN,
    )
    if not telegram_id:
        return JSONResponse(
            status_code=401,
            content={"ok": False, "error": "invalid_telegram_init_data"},
            headers={"Cache-Control": "no-store"},
        )

    async with async_session_maker() as session:
        user = await UserRepository(session).get_by_telegram_id(telegram_id)
        if not user:
            return JSONResponse(
                status_code=403,
                content={"ok": False, "error": "access_start_first"},
                headers={"Cache-Control": "no-store"},
            )
        result = await session.execute(
            select(CourseMiniAppProfile).where(CourseMiniAppProfile.user_id == user.id)
        )
        profile = result.scalar_one_or_none()
        completed = bool(profile and profile.onboarding_completed_at is not None)
        foundation_required = False
        if completed and str(user.level or "").strip().lower() == "beginner":
            foundation = await CourseMiniAppProfileService(session).foundation_status(user)
            foundation_required = bool(foundation["required"] and not foundation["completed"])

        from app.services.onboarding_goal_selection import read_onboarding_goals
        return JSONResponse(
            content={
                "ok": True,
                "saved": completed,
                "level": str(user.level or "").strip().lower(),
                "profile": {
                    "goal": profile.goal,
                    "goals": read_onboarding_goals(getattr(profile, "goals_json", None), primary_goal=profile.goal),
                    "streak_target_days": getattr(profile, "streak_target_days", None),
                    "preferred_focus": getattr(profile, "preferred_focus", None),
                    "daily_minutes": profile.daily_minutes,
                    "start_mode": profile.start_mode,
                } if completed else None,
                "foundation_required": foundation_required,
            },
            headers={"Cache-Control": "no-store"},
        )


@app.get("/api/miniapp/lesson")
async def miniapp_lesson(
    request: Request,
    lesson: int,
    lang: str = "uz",
    level: str = "hsk3",
    block: int | None = None,
    mode: str = "course",
):
    resolved_lang = normalize_miniapp_lang(lang)

    async with async_session_maker() as session:
        payload = await CourseMiniAppLessonService(session).get_payload(lesson, resolved_lang, level=level, block_no=block)
        if not payload:
            return {"ok": False, "error": "lesson_not_found"}
        telegram_id = extract_verified_webapp_user_id(
            request.headers.get("X-Telegram-Init-Data", ""),
            settings.BOT_TOKEN,
        )
        if telegram_id:
            await _record_course_pilot_event(
                session,
                telegram_id=telegram_id,
                level=str(payload.get("level") or level),
                lesson_order=int(payload.get("lesson_id") or lesson),
                event_type="opened",
                step_name=f"{mode}_opened",
                mode=mode,
                block_no=payload.get("block_no"),
                payload={"has_experience": bool(payload.get("experience"))},
            )
            await session.commit()
        return {"ok": True, "lesson": payload}


@app.get("/api/miniapp/course-lesson")
async def miniapp_course_lesson(
    request: Request,
    lesson: int,
    level: str,
    lang: str = "ru",
    section: str | None = None,
    completed_sections: str | None = None,
):
    telegram_id = extract_verified_webapp_user_id(
        request.headers.get("X-Telegram-Init-Data", ""),
        settings.BOT_TOKEN,
    )
    if not telegram_id:
        return JSONResponse(
            status_code=401,
            content={"ok": False, "error": "invalid_telegram_init_data"},
        )
    async with async_session_maker() as session:
        result = await CourseMiniAppLessonFlowService(session).get_flow(
            telegram_id,
            level=level,
            lesson_order=lesson,
            lang=normalize_miniapp_lang(lang),
            section_key=section,
            client_completed_sections=completed_sections,
        )
    status_code = 200 if result.get("ok") else 403
    return JSONResponse(status_code=status_code, content=result)


@app.get("/api/miniapp/course-section-plan")
async def miniapp_course_section_plan(
    request: Request,
    level: str,
    lang: str = "ru",
):
    telegram_id = extract_verified_webapp_user_id(
        request.headers.get("X-Telegram-Init-Data", ""),
        settings.BOT_TOKEN,
    )
    if not telegram_id:
        return JSONResponse(
            status_code=401,
            content={"ok": False, "error": "invalid_telegram_init_data"},
        )
    async with async_session_maker() as session:
        result = await CourseMiniAppLessonFlowService(session).get_section_plan(
            telegram_id,
            level=level,
            lang=normalize_miniapp_lang(lang),
        )
    status_code = 200 if result.get("ok") else 403
    return JSONResponse(status_code=status_code, content=result)


@app.post("/api/miniapp/course-lesson/complete")
async def miniapp_course_lesson_complete(request: Request):
    telegram_id = extract_verified_webapp_user_id(
        request.headers.get("X-Telegram-Init-Data", ""),
        settings.BOT_TOKEN,
    )
    if not telegram_id:
        return JSONResponse(
            status_code=401,
            content={"ok": False, "error": "invalid_telegram_init_data"},
        )
    try:
        payload = await request.json()
        lesson_order = int(payload.get("lesson_id") or 0)
    except (TypeError, ValueError):
        return JSONResponse(
            status_code=400,
            content={"ok": False, "error": "invalid_lesson_payload"},
        )
    async with async_session_maker() as session:
        result = await CourseMiniAppLessonFlowService(session).complete_flow(
            telegram_id,
            level=str(payload.get("level") or ""),
            lesson_order=lesson_order,
            lang=normalize_miniapp_lang(str(payload.get("lang") or "ru")),
            responses=payload.get("responses") if isinstance(payload.get("responses"), list) else [],
            section_key=payload.get("section_key") or payload.get("section"),
            client_completed_sections=payload.get("client_completed_sections") or payload.get("completed_sections"),
        )
    status_code = 200 if result.get("ok") else 400
    return JSONResponse(status_code=status_code, content=result)


@app.post("/api/miniapp/course-lesson/jump")
async def miniapp_course_lesson_jump(request: Request):
    telegram_id = extract_verified_webapp_user_id(
        request.headers.get("X-Telegram-Init-Data", ""),
        settings.BOT_TOKEN,
    )
    if not telegram_id:
        return JSONResponse(
            status_code=401,
            content={"ok": False, "error": "invalid_telegram_init_data"},
        )
    try:
        payload = await request.json()
        lesson_order = int(payload.get("lesson_id") or payload.get("lesson") or 0)
        percent = int(payload.get("percent") or 0)
        score = int(payload.get("score") or 0)
        total = int(payload.get("total") or 0)
    except (TypeError, ValueError):
        return JSONResponse(
            status_code=400,
            content={"ok": False, "error": "invalid_lesson_jump_payload"},
        )
    async with async_session_maker() as session:
        result = await CourseMiniAppLessonFlowService(session).jump_to_lesson(
            telegram_id,
            level=str(payload.get("level") or ""),
            lesson_order=lesson_order,
            section_key=payload.get("section_key") or payload.get("section"),
            percent=percent,
            score=score,
            total=total,
            passed=bool(payload.get("passed")),
        )
    status_code = 200 if result.get("ok") else 400
    return JSONResponse(status_code=status_code, content=result)


@app.post("/api/miniapp/practice/start")
async def miniapp_practice_start(request: Request):
    telegram_id = extract_verified_webapp_user_id(
        request.headers.get("X-Telegram-Init-Data", ""),
        settings.BOT_TOKEN,
    )
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    try:
        payload = await request.json()
        async with async_session_maker() as session:
            user = await UserRepository(session).get_by_telegram_id(telegram_id)
            if not user:
                return JSONResponse(status_code=403, content={"ok": False, "error": "access_start_first"})
            result = await CourseMiniAppPracticeService(session).start(
                telegram_id,
                mode=str(payload.get("mode") or ""),
                level=_course_v3_user_level(user),
                lang=_course_v3_user_lang(user),
                skill=str(payload.get("skill") or ""),
                analytics_client="telegram",
            )
    except ValueError as error:
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_practice_payload", "message": str(error)})
    return JSONResponse(status_code=200 if result.get("ok") else 403, content=result)


@app.post("/api/miniapp/practice/complete")
async def miniapp_practice_complete(request: Request):
    telegram_id = extract_verified_webapp_user_id(
        request.headers.get("X-Telegram-Init-Data", ""),
        settings.BOT_TOKEN,
    )
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    try:
        payload = await request.json()
        async with async_session_maker() as session:
            user = await UserRepository(session).get_by_telegram_id(telegram_id)
            if not user:
                return JSONResponse(status_code=403, content={"ok": False, "error": "access_start_first"})
            result = await CourseMiniAppPracticeService(session).complete(
                telegram_id,
                session_id=str(payload.get("session_id") or ""),
                mode=str(payload.get("mode") or ""),
                level=_course_v3_user_level(user),
                lang=_course_v3_user_lang(user),
                skill=str(payload.get("skill") or ""),
                answers=payload.get("answers") if isinstance(payload.get("answers"), list) else [],
                analytics_client="telegram",
            )
    except ValueError as error:
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_practice_payload", "message": str(error)})
    return JSONResponse(status_code=200 if result.get("ok") else 400, content=result)


@app.get("/api/miniapp/mistakes")
async def miniapp_mistakes(request: Request):
    telegram_id = extract_verified_webapp_user_id(
        request.headers.get("X-Telegram-Init-Data", ""),
        settings.BOT_TOKEN,
    )
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    category = str(request.query_params.get("category") or "").strip().lower() or None
    if category == "all":
        category = None
    async with async_session_maker() as session:
        result = await CourseMistakeService(session).overview(
            telegram_id,
            category=category,
            limit=request.query_params.get("limit", "30"),
            offset=request.query_params.get("offset", "0"),
            view=request.query_params.get("view"),
            language=request.query_params.get("lang"),
        )
    if result.get("ok"):
        status_code = 200
    elif result.get("error") == "access_start_first":
        status_code = 404
    else:
        status_code = 400
    return JSONResponse(status_code=status_code, content=result)


@app.get("/api/miniapp/gamification")
async def miniapp_gamification(request: Request):
    telegram_id = extract_verified_webapp_user_id(
        request.headers.get("X-Telegram-Init-Data", ""),
        settings.BOT_TOKEN,
    )
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    async with async_session_maker() as session:
        user = await UserRepository(session).get_by_telegram_id(telegram_id)
        if not user:
            return JSONResponse(status_code=404, content={"ok": False, "error": "access_start_first"})
        tz_raw = request.query_params.get("tz")
        tz_offset = None
        if tz_raw is not None:
            try:
                tz_offset = int(tz_raw)
            except (TypeError, ValueError):
                tz_offset = None
        result = await CourseGamificationService(session).leaderboard(
            user, timezone_offset_minutes=learner_zone.learner_offset(request, tz_offset, settings)
        )
        await session.commit()
        add_rating_refs(result, user, settings)
    result["leaderboard"] = rows_without_ids(result["leaderboard"], secret=_challenge_ref_secret())
    return {"ok": True, **result}


@app.post("/api/miniapp/reward-chest/open")
async def miniapp_reward_chest_open(request: Request):
    telegram_id = extract_verified_webapp_user_id(
        request.headers.get("X-Telegram-Init-Data", ""),
        settings.BOT_TOKEN,
    )
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    async with async_session_maker() as session:
        user = await UserRepository(session).get_by_telegram_id(telegram_id)
        if not user:
            return JSONResponse(status_code=404, content={"ok": False, "error": "access_start_first"})
        result = await CourseGamificationService(session).open_reward_chest(user)
        await session.commit()
    return JSONResponse(status_code=200 if result.get("ok") else 400, content=result)


@app.get("/api/miniapp/profile")
async def miniapp_profile(request: Request):
    telegram_id = extract_verified_webapp_user_id(
        request.headers.get("X-Telegram-Init-Data", ""),
        settings.BOT_TOKEN,
    )
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    async with async_session_maker() as session:
        result = await StudyMiniAppService(session).get_profile_payload(
            telegram_id, include_accuracy=request.headers.get("X-HSK-Profile") != "compact",
        )
        await session.commit()
    return JSONResponse(status_code=200 if result.get("ok") else 404, content=result)


@app.get("/api/miniapp/challenges")
async def miniapp_challenges(request: Request):
    telegram_id = extract_verified_webapp_user_id(
        request.headers.get("X-Telegram-Init-Data", ""),
        settings.BOT_TOKEN,
    )
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    async with async_session_maker() as session:
        result = await CourseChallengeService(session).list_for_user(telegram_id)
    return JSONResponse(status_code=200 if result.get("ok") else 404, content=result)


@app.post("/api/miniapp/challenges")
async def miniapp_challenge_create(request: Request):
    telegram_id = extract_verified_webapp_user_id(
        request.headers.get("X-Telegram-Init-Data", ""),
        settings.BOT_TOKEN,
    )
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    try:
        payload = await request.json()
    except ValueError:
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_challenge_payload"})
    if not isinstance(payload, dict):
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_challenge_payload"})
    # The page names a learner by the signed reference of a row it was shown.
    # `opponent_telegram_id` stays for pages opened before that change. Either
    # way the opponent must be in the caller's own league or invited friends.
    secret = _challenge_ref_secret()
    reference = str(payload.get("opponent_ref") or "")[:64]
    if not reference:
        reference = challenge_ref(_positive_int(payload.get("opponent_telegram_id")), secret)
    if not reference:
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_challenge_opponent"})
    async with async_session_maker() as session:
        user_repo = UserRepository(session)
        user = await user_repo.get_by_telegram_id(telegram_id)
        if not user:
            return JSONResponse(status_code=404, content={"ok": False, "error": "access_start_first"})
        board = await CourseGamificationService(session).leaderboard(user)
        row = visible_row(board["leaderboard"], reference, secret=secret) or visible_row(
            await ReferralService(session).list_miniapp_referrals(user), reference, secret=secret,
        )
        if not row:
            return JSONResponse(status_code=400, content={"ok": False, "error": "challenge_user_not_found"})
        opponent = _positive_int(row.get("telegram_id")) or await user_repo.get_by_user_id(int(row["user_id"]))
        result = await CourseChallengeService(session).create(
            telegram_id,
            opponent_telegram_id=opponent,
            level=str(payload.get("level") or ""),
            lang=str(payload.get("lang") or ""),
            bot=bot,
        )
        await session.commit()
    return JSONResponse(status_code=200 if result.get("ok") else 400, content=result)


@app.post("/api/miniapp/challenges/{challenge_id}/respond")
async def miniapp_challenge_respond(challenge_id: int, request: Request):
    telegram_id = extract_verified_webapp_user_id(
        request.headers.get("X-Telegram-Init-Data", ""),
        settings.BOT_TOKEN,
    )
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    try:
        payload = await request.json()
    except ValueError:
        payload = {}
    async with async_session_maker() as session:
        result = await CourseChallengeService(session).respond(
            telegram_id,
            int(challenge_id),
            str(payload.get("action") or ""),
            bot=bot,
        )
        await session.commit()
    return JSONResponse(status_code=200 if result.get("ok") else 400, content=result)


@app.post("/api/miniapp/challenges/{challenge_id}/start")
async def miniapp_challenge_start(challenge_id: int, request: Request):
    telegram_id = extract_verified_webapp_user_id(
        request.headers.get("X-Telegram-Init-Data", ""),
        settings.BOT_TOKEN,
    )
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    async with async_session_maker() as session:
        result = await CourseChallengeService(session).start(telegram_id, int(challenge_id))
        await session.commit()
    return JSONResponse(status_code=200 if result.get("ok") else 400, content=result)


@app.post("/api/miniapp/challenges/{challenge_id}/submit")
async def miniapp_challenge_submit(challenge_id: int, request: Request):
    telegram_id = extract_verified_webapp_user_id(
        request.headers.get("X-Telegram-Init-Data", ""),
        settings.BOT_TOKEN,
    )
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    try:
        payload = await request.json()
    except ValueError:
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_challenge_payload"})
    async with async_session_maker() as session:
        result = await CourseChallengeService(session).submit(
            telegram_id,
            int(challenge_id),
            payload.get("answers") if isinstance(payload.get("answers"), list) else [],
            duration_seconds=_positive_int(payload.get("duration_seconds")) or 0,
            bot=bot,
        )
        await session.commit()
    return JSONResponse(status_code=200 if result.get("ok") else 400, content=result)


@app.post("/api/miniapp/mistakes/review/start")
async def miniapp_mistake_review_start(request: Request):
    telegram_id = extract_verified_webapp_user_id(
        request.headers.get("X-Telegram-Init-Data", ""),
        settings.BOT_TOKEN,
    )
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    try:
        payload = await request.json()
    except Exception:
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    ad_supported = bool(payload.get("ad_supported"))
    access_ref = str(payload.get("access_ref") or "")
    async with async_session_maker() as session:
        result = await CourseMistakeService(session).start_review(
            telegram_id,
            ad_supported=ad_supported,
            access_ref=access_ref,
            category=str(payload.get("category") or "") or None,
            formats=payload.get("formats") if isinstance(payload.get("formats"), list) else None,
            language=str(payload.get("language") or "") or None,
            analytics_client="telegram",
            # NXT-019: the shared mistakes page grades on the device on both hosts.
            local_grading=payload.get("local_grading") is True,
        )
    status_code = (
        200
        if result.get("ok")
        else 403
        if result.get("error") in {
            "free_feature_limit_reached",
            "ad_authorization_required",
            "course_access_blocked",
        }
        else 400
    )
    return JSONResponse(status_code=status_code, content=result)


@app.post("/api/miniapp/mistakes/review/answer")
async def miniapp_mistake_review_answer(request: Request):
    telegram_id = extract_verified_webapp_user_id(
        request.headers.get("X-Telegram-Init-Data", ""),
        settings.BOT_TOKEN,
    )
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    try:
        payload = await request.json()
    except ValueError:
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_mistake_review_payload"})
    if not isinstance(payload, dict):
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_mistake_review_payload"})
    async with async_session_maker() as session:
        result = await CourseMistakeService(session).answer_review_question(
            telegram_id,
            session_id=str(payload.get("session_id") or ""),
            question_id=str(payload.get("question_id") or ""),
            selected_index=payload.get("selected_index"),
            analytics_client="telegram",
        )
    local_correct = payload.get("local_correct")
    if isinstance(local_correct, bool):
        from app.services import mistake_drill_factory as drills
        drills.log_local_grading_mismatch(
            "telegram", "mistakes", str(payload.get("question_id") or ""), local_correct, result,
        )
    return JSONResponse(status_code=200 if result.get("ok") else 400, content=result)


@app.post("/api/miniapp/mistakes/review/complete")
async def miniapp_mistake_review_complete(request: Request):
    telegram_id = extract_verified_webapp_user_id(
        request.headers.get("X-Telegram-Init-Data", ""),
        settings.BOT_TOKEN,
    )
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    try:
        payload = await request.json()
    except ValueError:
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_mistake_review_payload"})
    async with async_session_maker() as session:
        result = await CourseMistakeService(session).complete_review(
            telegram_id,
            session_id=str(payload.get("session_id") or ""),
            answers=payload.get("answers") if isinstance(payload.get("answers"), list) else [],
            analytics_client="telegram",
        )
    return JSONResponse(status_code=200 if result.get("ok") else 400, content=result)


@app.post("/api/subscription-miniapp/overview")
async def subscription_miniapp_overview(request: Request):
    telegram_id = extract_verified_webapp_user_id(
        request.headers.get("X-Telegram-Init-Data", ""),
        settings.BOT_TOKEN,
    )
    if not telegram_id:
        return {"ok": False, "error": "invalid_telegram_init_data"}

    payload = await request.json()
    async with async_session_maker() as session:
        result = await SubscriptionMiniAppService(session, client="telegram").overview(
            telegram_id,
            bot=bot,
            mode=str(payload.get("mode") or ""),
            campaign_id=_positive_int(payload.get("campaign_id")),
            feedback_id=_positive_int(payload.get("feedback_id")),
        )
        inline_preview = payload.get("inline_preview") is True
        if result.get("ok") and inline_preview:
            # NXT-019: the shared inline Pro sheet only asks for prices here;
            # its real opening is recorded by /inline-opened below.
            user = await UserRepository(session).get_by_telegram_id(telegram_id)
            if (
                user is not None
                and str(payload.get("mode") or "") == "subscription"
                and payload.get("source") in {"v3_locked_lesson", "v3_mistake_review"}
            ):
                from app.services.entitlements.state import EntitlementState, resolve_state
                result["learning_pro_eligible"] = (
                    not result.get("pending_payment")
                    and resolve_state(user) in {EntitlementState.FREE, EntitlementState.EXPIRED}
                )
        elif result.get("ok"):
            user = await UserRepository(session).get_by_telegram_id(telegram_id)
            source = _checkout_text(payload.get("source") or payload.get("mode") or "subscription_miniapp", 80)
            attempt_id = _checkout_attempt_id(payload.get("attempt_id"))
            await SubscriptionEntryAnalyticsService(session).record_entry(
                telegram_id=telegram_id,
                user=user,
                source=source,
                mode=str(payload.get("mode") or ""),
                plan_type=str(payload.get("plan") or "") or None,
                payment_method=str(payload.get("method") or "") or None,
                campaign_id=_positive_int(payload.get("campaign_id")),
                feedback_id=_positive_int(payload.get("feedback_id")),
                # R3: the signed Telegram route, whatever `source` the caller sent.
                client="telegram",
            )
            await SubscriptionChurnService(session).mark_subscription_miniapp_opened(telegram_id, source)
            if not result.get("pending_payment"):
                # Checked, retried once, never doubled; never changes this response.
                await ConversionFunnelService().record_checkout_opened(
                    user=user,
                    telegram_id=telegram_id,
                    source=source,
                    payload={
                        "attempt_id": attempt_id,
                        "mode": str(payload.get("mode") or ""),
                        "campaign_id": _positive_int(payload.get("campaign_id")),
                        "feedback_id": _positive_int(payload.get("feedback_id")),
                        # Route-owned platform marker; source and attempt ID are caller text.
                        "transport": "telegram",
                    },
                )
        elif (
            str(payload.get("mode") or "") == HSK30_UNLOCK_PLAN_TYPE
            or str(payload.get("plan") or "") == HSK30_UNLOCK_PLAN_TYPE
        ):
            await _record_hsk30_checkout_failure(
                telegram_id=telegram_id,
                plan_type=HSK30_UNLOCK_PLAN_TYPE,
                payment_method=str(payload.get("method") or ""),
                stage="overview",
                error=str(result.get("error") or "checkout_unavailable"),
            )
    if result.get("ok"):
        result = await attach_lava_block(
            async_session_maker, lava_runtime, user, result,
            mode=str(payload.get("mode") or ""), supports_lava=payload.get("supports_lava") is True,
            campaign_id=_positive_int(payload.get("campaign_id")),
            feedback_id=_positive_int(payload.get("feedback_id")),
        )
    return result


_MINIAPP_INLINE_PRO_SOURCES = frozenset({
    "v3_locked_lesson", "v3_pronunciation_limit", "v3_recognition_limit",
    "v3_memorize_limit", "v3_test_limit", "v3_mistake_review",
    "v3_voice_limit", "v3_qa_limit", "v3_lesson_icon",
})


@app.post("/api/subscription-miniapp/inline-opened")
async def subscription_miniapp_inline_opened(request: Request):
    """NXT-019: the shared inline Pro sheet opened inside the Telegram Mini App.

    It records exactly what opening /subscription.html records for Telegram
    (the entry and one ``checkout_opened`` per attempt), so limit screens that
    now open inline keep the Telegram funnel whole. No new event names.
    """
    telegram_id = extract_verified_webapp_user_id(
        request.headers.get("X-Telegram-Init-Data", ""),
        settings.BOT_TOKEN,
    )
    if not telegram_id:
        return JSONResponse(status_code=401, content={"ok": False, "error": "invalid_telegram_init_data"})
    try:
        payload = await request.json()
    except ValueError:
        payload = None
    if not isinstance(payload, dict):
        return JSONResponse(status_code=422, content={"ok": False, "error": "invalid_request"})
    source = payload.get("source")
    attempt_id = _checkout_attempt_id(payload.get("attempt_id"))
    if source not in _MINIAPP_INLINE_PRO_SOURCES or not attempt_id or len(attempt_id) < 5:
        return JSONResponse(status_code=422, content={"ok": False, "error": "invalid_request"})
    opening = {"attempt_id": attempt_id, "mode": "subscription",
               "campaign_id": None, "feedback_id": None, "transport": "telegram"}
    funnel = ConversionFunnelService()
    recorded = False
    async with async_session_maker() as session:
        user = await UserRepository(session).get_by_telegram_id(telegram_id)
        if user is None:
            return JSONResponse(status_code=404, content={"ok": False, "error": "access_start_first"})
        # Same attempt, same payload: a retried tap stays one opening.
        if await funnel._checkout_opening_stored(user, telegram_id, opening) is not False:
            return JSONResponse({"ok": True, "recorded": False}, headers={"Cache-Control": "no-store"})
        pending = await PaymentRepository(session).get_latest_pending_by_user(user)
        await SubscriptionEntryAnalyticsService(session).record_entry(
            telegram_id=telegram_id, user=user, source=source, mode="subscription",
            client="telegram",
        )
    if pending is None:
        recorded = await funnel.record_checkout_opened(
            user=user, telegram_id=telegram_id, source=source, payload=opening,
        )
    return JSONResponse({"ok": True, "recorded": bool(recorded)}, headers={"Cache-Control": "no-store"})


@app.post("/api/subscription-miniapp/payment-status")
async def subscription_miniapp_payment_status(request: Request):
    telegram_id = extract_verified_webapp_user_id(
        request.headers.get("X-Telegram-Init-Data", ""),
        settings.BOT_TOKEN,
    )
    if not telegram_id:
        return JSONResponse(
            status_code=401,
            content={"ok": False, "error": "invalid_telegram_init_data"},
        )
    try:
        payload = await request.json()
        payment_id = _positive_int(payload.get("payment_id")) if isinstance(payload, dict) else None
    except Exception:
        payment_id = None
    if not payment_id:
        return JSONResponse(
            status_code=422,
            content={"ok": False, "error": "invalid_payment_id"},
        )

    async with async_session_maker() as session:
        payment = await PaymentRepository(session).get_by_id(payment_id, actor=telegram_id)
        if payment is None:
            return JSONResponse(
                status_code=404,
                content={"ok": False, "error": "payment_not_found"},
            )
        return JSONResponse(
            content={
                "ok": True,
                "payment_id": int(payment.id),
                "status": str(payment.payment_status or ""),
                "plan_type": str(payment.plan_type or ""),
            },
            headers={"Cache-Control": "no-store"},
        )


@app.post("/api/subscription-miniapp/discount-start")
async def subscription_miniapp_discount_start(request: Request):
    telegram_id = extract_verified_webapp_user_id(
        request.headers.get("X-Telegram-Init-Data", ""),
        settings.BOT_TOKEN,
    )
    if not telegram_id:
        return {"ok": False, "error": "invalid_telegram_init_data"}

    async with async_session_maker() as session:
        return await SubscriptionMiniAppService(session, client="telegram").start_discount(telegram_id, bot=bot)


@app.post("/api/subscription-miniapp/quote")
async def subscription_miniapp_quote(request: Request):
    telegram_id = extract_verified_webapp_user_id(
        request.headers.get("X-Telegram-Init-Data", ""),
        settings.BOT_TOKEN,
    )
    if not telegram_id:
        return {"ok": False, "error": "invalid_telegram_init_data"}

    payload = await request.json()
    async with async_session_maker() as session:
        result = await SubscriptionMiniAppService(session, client="telegram").quote(
            telegram_id=telegram_id,
            plan_type=str(payload.get("plan_type") or ""),
            payment_method=str(payload.get("payment_method") or ""),
            card_country=payload.get("card_country"),
            card_bank=payload.get("card_bank"),
            bot=bot,
            mode=str(payload.get("mode") or ""),
            campaign_id=_positive_int(payload.get("campaign_id")),
            feedback_id=_positive_int(payload.get("feedback_id")),
        )
    if not result.get("ok"):
        await _record_hsk30_checkout_failure(
            telegram_id=telegram_id,
            plan_type=str(payload.get("plan_type") or ""),
            payment_method=str(payload.get("payment_method") or ""),
            stage="quote",
            error=str(result.get("error") or "quote_failed"),
        )
    return result


@app.post("/api/subscription-miniapp/event")
async def subscription_miniapp_event(request: Request):
    telegram_id = extract_verified_webapp_user_id(
        request.headers.get("X-Telegram-Init-Data", ""),
        settings.BOT_TOKEN,
    )
    if not telegram_id:
        return {"ok": False, "error": "invalid_telegram_init_data"}

    payload = await request.json()
    stage = str(payload.get("stage") or "").strip().lower()
    if stage not in {"payment_instructions_viewed", "payment_receipt_selected"}:
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_subscription_stage"})

    attempt_id = _checkout_attempt_id(payload.get("attempt_id"))
    if not attempt_id:
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid_checkout_attempt"})

    async with async_session_maker() as session:
        base_event = (
            await session.execute(
                select(ConversionFunnelEvent.id).where(
                    ConversionFunnelEvent.telegram_id == int(telegram_id),
                    ConversionFunnelEvent.event_name == "checkout_opened",
                    ConversionFunnelEvent.payload_json.like(f'%"attempt_id": "{attempt_id}"%'),
                    ConversionFunnelEvent.payload_json.not_like('%"stage":%'),
                ).limit(1)
            )
        ).scalar_one_or_none()
        if not base_event:
            return JSONResponse(status_code=409, content={"ok": False, "error": "checkout_attempt_not_opened"})
        user = await UserRepository(session).get_by_telegram_id(telegram_id)
        recorded = await ConversionFunnelService().record(
            event_name="checkout_opened",
            user=user,
            telegram_id=telegram_id,
            source=_checkout_text(payload.get("source") or payload.get("mode") or "subscription_miniapp", 80),
            payload={
                "attempt_id": attempt_id,
                "stage": stage,
                "plan_type": _checkout_text(payload.get("plan_type"), 32),
                "payment_method": _checkout_text(payload.get("payment_method"), 32),
                "mode": _checkout_text(payload.get("mode"), 32),
                "transport": "telegram",
            },
        )
    # A failed best-effort analytics write is not a successful delivery.
    # Preserve checkout flow; let the client retry telemetry on HTTP 503.
    return JSONResponse(
        status_code=200 if recorded else 503,
        content={"ok": bool(recorded)},
        headers={"Cache-Control": "no-store"},
    )


@app.post("/api/subscription-miniapp/submit")
async def subscription_miniapp_submit(request: Request):
    telegram_id = extract_verified_webapp_user_id(
        request.headers.get("X-Telegram-Init-Data", ""),
        settings.BOT_TOKEN,
    )
    if not telegram_id:
        return {"ok": False, "error": "invalid_telegram_init_data"}

    try:
        payload = await request.json()
    except Exception:
        # Sekin mobil internetda yuklash yarmida uzilsa body to'liq kelmaydi.
        # Ilgari bu 500 HTML sahifa bo'lib qaytardi, Mini App esa uni faqat
        # "Xatolik yuz berdi" deb ko'rsata olardi.
        logger.warning(
            "subscription_miniapp_submit body unreadable telegram_id=%s", telegram_id
        )
        return JSONResponse(
            status_code=400,
            content={
                "ok": False,
                "error": "payment_submit_failed",
                "support_url": await _support_url_for_error(),
            },
        )

    if not isinstance(payload, dict):
        logger.warning(
            "subscription_miniapp_submit body is not an object telegram_id=%s", telegram_id
        )
        return JSONResponse(
            status_code=400,
            content={
                "ok": False,
                "error": "payment_submit_failed",
                "support_url": await _support_url_for_error(),
            },
        )

    attempt_id = _checkout_attempt_id(payload.get("attempt_id"))
    async with async_session_maker() as session:
        try:
            result = await SubscriptionMiniAppService(session, client="telegram").submit(
                telegram_id=telegram_id,
                plan_type=str(payload.get("plan_type") or ""),
                payment_method=str(payload.get("payment_method") or ""),
                card_country=payload.get("card_country"),
                card_bank=payload.get("card_bank"),
                screenshot_data_url=str(payload.get("screenshot_data_url") or ""),
                bot=bot,
                mode=str(payload.get("mode") or ""),
                campaign_id=_positive_int(payload.get("campaign_id")),
                feedback_id=_positive_int(payload.get("feedback_id")),
            )
        except Exception:
            # To'lov yo'li jim yiqilmasin: sabab logda qoladi, Mini App esa
            # JSON kod oladi va foydalanuvchiga o'z tilida sabab ko'rsatadi.
            logger.exception(
                "subscription_miniapp_submit failed telegram_id=%s plan=%s method=%s",
                telegram_id,
                _checkout_text(payload.get("plan_type"), 32),
                _checkout_text(payload.get("payment_method"), 32),
            )
            with contextlib.suppress(Exception):
                await session.rollback()
            await _record_hsk30_checkout_failure(
                telegram_id=telegram_id,
                plan_type=str(payload.get("plan_type") or ""),
                payment_method=str(payload.get("payment_method") or ""),
                stage="submit",
                error="payment_submit_failed",
            )
            return JSONResponse(
                status_code=500,
                content={
                    "ok": False,
                    "error": "payment_submit_failed",
                    "support_url": await _support_url_for_error(),
                },
            )
        if not result.get("ok"):
            failure_code = str(result.get("error") or "payment_submit_failed")
            if (
                failure_code == "invalid_screenshot"
                and str(result.get("reason") or "") in {"format", "too_big"}
            ):
                failure_code = f"invalid_screenshot_{result['reason']}"
            logger.warning(
                "subscription_miniapp_submit rejected telegram_id=%s plan=%s method=%s reason=%s",
                telegram_id,
                _checkout_text(payload.get("plan_type"), 32),
                _checkout_text(payload.get("payment_method"), 32),
                result.get("error"),
            )
            await _record_hsk30_checkout_failure(
                telegram_id=telegram_id,
                plan_type=str(payload.get("plan_type") or ""),
                payment_method=str(payload.get("payment_method") or ""),
                stage="submit",
                error=failure_code,
            )
            result.setdefault("support_url", await _support_url_for_error())
        if result.get("ok") and result.get("payment_id") and not result.get("already_pending"):
            user = await UserRepository(session).get_by_telegram_id(telegram_id)
            await ConversionFunnelService().record(
                event_name="payment_screenshot_submitted",
                user=user,
                telegram_id=telegram_id,
                source=_checkout_text(payload.get("source") or payload.get("mode") or "subscription_miniapp", 80),
                payment_id=_positive_int(result.get("payment_id")),
                payload={
                    "attempt_id": attempt_id,
                    "plan_type": _checkout_text(payload.get("plan_type"), 32),
                    "payment_method": _checkout_text(payload.get("payment_method"), 32),
                    "mode": _checkout_text(payload.get("mode"), 32),
                },
            )
        return result


@app.post("/api/miniapp/event")
async def miniapp_event(request: Request):
    from app.services.course_miniapp_analytics_service import ATTRIBUTED_CLIENT_EVENTS
    from app.services.practice_section_opens import EVENT_NAME as PRACTICE_OPEN_EVENT, record_practice_open

    if request.headers.get("X-HSK-Diagnostic") == "diag.v1":
        from app.services.monitoring import catalog, miniapp as diagnostics
        from app.services.monitoring.intake import IntakeBusy, IntakeRejected, bound_write, diagnostic_slot

        def reply(body, status_code=200):
            return JSONResponse(body, status_code=status_code, headers={"Cache-Control": "no-store"})

        if not diagnostics.enabled(settings):
            return reply(diagnostics.PAUSED)
        try:
            payload = await read_bounded_json(request)
        except IntakeRejected as exc:
            return reply({"ok": False, "error": exc.code}, 413 if exc.code == "too_large" else 422)
        if not isinstance(payload, dict) or payload.get("event") != "app_error" or payload.get("schema") != catalog.SCHEMA:
            return reply({"ok": False, "error": "invalid_diagnostic_schema"}, 422)
        proof = request.headers.get("X-Telegram-Init-Data", "")
        telegram_id = None
        if len(proof) <= 8192:
            try:
                telegram_id = extract_fresh_verified_webapp_user_id(proof, settings.BOT_TOKEN, max_age_seconds=86400)
            except (TypeError, ValueError):
                pass  # Malformed signed data is an auth failure.
        if not telegram_id:
            return reply({"ok": False, "error": "invalid_telegram_init_data"}, 401)
        try:
            with diagnostic_slot(settings):
                async with async_session_maker() as session:
                    await bound_write(session)
                    result = await diagnostics.record_client_batch(session, telegram_id=telegram_id,
                                                                   payload=payload, settings=settings)
            return reply(result, 403 if result.get("error") == "diagnostic_session_required" else 200)
        except IntakeBusy:
            return reply({"ok": False, "error": "diagnostics_unavailable"}, 503)
        except Exception:
            logger.warning("Mini App diagnostic intake failed")
            return reply({"ok": False, "error": "diagnostics_unavailable"}, 503)

    payload = await request.json()
    if not isinstance(payload, dict):
        return {"ok": False, "error": "invalid_event"}
    event = str(payload.get("event") or "").strip()
    if event == "app_error" and payload.get("schema") == "diag.v1":
        # A diagnostic envelope must never fall through to the legacy Message path.
        return JSONResponse(status_code=422, content={"ok": False, "error": "diagnostic_transport_required"})

    telegram_id = extract_verified_webapp_user_id(
        request.headers.get("X-Telegram-Init-Data", ""),
        settings.BOT_TOKEN,
    )
    if not telegram_id:
        return {"ok": False, "error": "invalid_telegram_init_data"}

    # Never persist browser/native attribution from signed Telegram input.
    # Telegram signatures identify the learner, not the source of an event.
    payload.pop("transport", None)
    payload.pop("client", None)
    if _checkout_text(payload.get("source"), 40).casefold() == "pwa_course_v3":
        payload.pop("source", None)

    async with async_session_maker() as session:
        if event == "bot_return_clicked":
            await _record_course_pilot_event(
                session,
                telegram_id=telegram_id,
                level=str(payload.get("level") or ""),
                lesson_order=_positive_int(payload.get("lesson_id")) or 0,
                event_type="returned",
                step_name=str(payload.get("mode") or "course"),
                mode=str(payload.get("mode") or "course"),
                block_no=_positive_int(payload.get("block_no") or payload.get("block")),
                payload=payload,
            )
            await session.commit()
            return {"ok": True}

        study_service = StudyMiniAppService(session)
        analytics_service = CourseMiniAppAnalyticsService(session)

        if event == "subscribe_clicked":
            sent = await study_service.send_subscription_menu(bot, telegram_id)
            return {"ok": bool(sent)}

        if event == "android_apk_to_chat":
            # The APK is handed over in the chat and nowhere else, so the Mini
            # App cannot deliver it itself — it asks the bot to, and closes.
            # `send_android_app` writes its own reason into the chat when it
            # returns False; the Mini App is told too, so it can stay open
            # rather than close over a message that never arrived.
            from app.bot.handlers.android_app import send_android_app

            requested_source = str(
                payload.get("source") or "miniapp_profile"
            ).strip()[:40]
            sent = await send_android_app(
                bot,
                telegram_id,
                telegram_id,
                session,
                source=requested_source,
            )
            if sent:
                return {"ok": True}
            return {"ok": False, "error": "android_apk_send_failed"}

        if event == "quiz_ai_discuss_clicked":
            _track_study_ai_task(
                asyncio.create_task(_send_study_quiz_ai_discussion(telegram_id, payload))
            )
            return {"ok": True}

        if event == "v2_lesson_completed":
            return {"ok": False, "error": "course_lesson_flow_required"}

        if event == PRACTICE_OPEN_EVENT:
            result = await record_practice_open(
                session, user=await UserRepository(session).get_by_telegram_id(telegram_id),
                client="telegram", section=payload.get("section"), entry=payload.get("entry"),
                opening_id=payload.get("event_id"),
            )
            if result.get("ok"):
                await session.commit()
            return result

        if event == "foundation_completed":
            user = await UserRepository(session).get_by_telegram_id(telegram_id)
            if user is None:
                return {"ok": False, "error": "access_start_first"}
            result = await CourseMiniAppProfileService(session).complete_foundation(
                user, foundation_id=payload.get("foundation_id") or "starter0_hsk1",
                foundation_version=payload.get("foundation_version"),
                speaking_bonus=payload.get("speaking_bonus", False),
                event_id=str(payload.get("event_id") or payload.get("dedupe_key") or "foundation:starter0_hsk1:v1"),
                source="course_v3", session_id=str(payload.get("session_id") or "")[:80] or None,
            )
            if result.get("ok"):
                await session.commit()
            return result

        if event in analytics_service.CLIENT_EVENT_NAMES:
            user = await UserRepository(session).get_by_telegram_id(telegram_id)
            if event in SALES_EXPERIMENT_CLIENT_EVENTS:
                context = await CourseSalesExperimentService(
                    session
                ).trusted_event_context(
                    user=user,
                    event_name=event,
                    payload=payload,
                )
                if not context.get("ok"):
                    return context
                trusted_payload = context["payload"]
                source = context["source"]
                level = context["level"]
                lesson_order = context["lesson_order"]
                dedupe_key = context["dedupe_key"]
            else:
                trusted_payload = analytics_service.trusted_client_payload(payload, user)
                source = str(payload.get("source") or "course_miniapp")
                level = str(payload.get("level") or "") or None
                lesson_order = _positive_int(
                    payload.get("lesson_order") or payload.get("lesson_id")
                )
                dedupe_key = (
                    str(payload.get("event_id") or payload.get("dedupe_key") or "")
                    or None
                )
            result = await analytics_service.record_client_event(
                event_name=event,
                telegram_id=telegram_id,
                user_id=getattr(user, "id", None),
                source=source,
                level=level,
                lesson_order=lesson_order,
                session_id=str(payload.get("session_id") or "") or None,
                dedupe_key=dedupe_key,
                payload=trusted_payload,
                analytics_client="telegram" if event in ATTRIBUTED_CLIENT_EVENTS else None,
            )
            if result.get("ok"):
                if event in {"desktop_promo_seen", "desktop_promo_dismissed"}:
                    action = (
                        "seen"
                        if event == "desktop_promo_seen"
                        else "dismissed"
                    )
                    await AppPromoDecisionService(session).mark(
                        telegram_id=telegram_id,
                        target_platform=str(
                            trusted_payload.get("target_platform") or ""
                        ),
                        action=action,
                    )
                elif event == "android_play_opened":
                    # Opening the Play listing is the Android offer accepted:
                    # the same cooldown the Direct APK request starts.
                    await AppPromoDecisionService(session).mark(
                        telegram_id=telegram_id,
                        target_platform="android",
                        action="download_requested",
                    )
                await session.commit()
            return result

        if event in {
            "study_quiz_completed",
            "starred_changed",
            "audio_played",
            "language_changed",
            "level_changed",
            "v2_screen_opened",
        }:
            return {"ok": True}

        if event == "app_error":
            owner_user_id = await AppErrorContextService(session).record_miniapp_error_owner(
                telegram_id=telegram_id,
                payload=payload,
            )
            if owner_user_id and getattr(settings, "MONITORING_MINIAPP_ADAPTER_ENABLED", False):
                from app.services.monitoring.miniapp import queue_legacy_onboarding
                queue_legacy_onboarding(async_session_maker, owner_user_id=owner_user_id,
                                        payload=payload, settings=settings)
            return {"ok": bool(owner_user_id)}

        service = CourseMiniAppResultService(session)

        if event == "quiz_completed":
            result = await service.save_quiz_result(telegram_id, payload)
            if result.get("error_key"):
                if result["error_key"] == "course_only_active_users":
                    await _send_subscription_expired_offer(session, telegram_id)
                return {"ok": False, "error": result["error_key"]}

            user = result["user"]
            lang = user.language if user and user.language else "ru"
            reply_markup = course_miniapp_quiz_result_keyboard(
                lang,
                block_no=bool(result.get("block_no")),
                low_score=int(result.get("percent") or 0) < 60,
            )
            await bot.send_message(
                chat_id=telegram_id,
                text=format_miniapp_quiz_result(lang, result),
                reply_markup=reply_markup,
                parse_mode="HTML",
            )
            async def respond(text, **kwargs):
                await bot.send_message(chat_id=telegram_id, text=text, **kwargs)

            await send_trial_quiz_value_teaser(
                session=session,
                telegram_id=telegram_id,
                result=result,
                respond=respond,
            )
            # Zaxira ilgak: `/api/v3/exit` beaconi Telegram WebView'da (ayniqsa
            # iOS) yetib bormasligi mumkin. Limit/quiz natijasi Mini App'dan
            # botga keladigan tabiiy nuqta — menyu shu yerda ham tiklanadi.
            await send_menu_bar(
                session=session,
                user=user,
                respond=respond,
                lang=lang,
                once=True,
            )
            return {"ok": True}

        if event == "homework_submitted":
            pre_user = await UserRepository(session).get_by_telegram_id(telegram_id)
            lang = pre_user.language if pre_user and pre_user.language else "ru"
            processing_message = None
            try:
                processing_message = await bot.send_message(
                    chat_id=telegram_id,
                    text=t("course_miniapp_homework_processing", lang),
                    parse_mode="HTML",
                )
            except Exception as error:
                logger.warning("Failed to send homework processing message to %s: %s", telegram_id, error)

            result = await service.save_homework_result(telegram_id, payload)
            if result.get("error_key"):
                if result["error_key"] == "course_only_active_users":
                    if processing_message:
                        try:
                            await processing_message.edit_text(
                                text=t(result["error_key"], lang),
                                parse_mode="HTML",
                            )
                        except Exception as error:
                            logger.warning("Failed to edit homework processing error for %s: %s", telegram_id, error)
                        await bot.send_message(
                            chat_id=telegram_id,
                            text=t("subscription_miniapp_entry_text", lang),
                            reply_markup=subscription_miniapp_keyboard(
                                lang,
                                source="course_expired",
                                mode="subscription",
                                include_free_mode=True,
                            ),
                            parse_mode="HTML",
                        )
                    else:
                        await _send_subscription_expired_offer(session, telegram_id)
                elif processing_message:
                    try:
                        await processing_message.edit_text(
                            text=t(result["error_key"], lang),
                            parse_mode="HTML",
                        )
                    except Exception as error:
                        logger.warning("Failed to edit homework processing error for %s: %s", telegram_id, error)
                        await bot.send_message(
                            chat_id=telegram_id,
                            text=t(result["error_key"], lang),
                            parse_mode="HTML",
                        )
                else:
                    await bot.send_message(
                        chat_id=telegram_id,
                        text=t(result["error_key"], lang),
                        parse_mode="HTML",
                    )
                return {"ok": False, "error": result["error_key"]}

            user = result["user"]
            lang = user.language if user and user.language else "ru"
            result_text = format_miniapp_homework_result(lang, result)
            result_markup = (
                course_homework_done_keyboard(lang)
                if result.get("passed")
                else homework_retry_keyboard(lang)
            )
            if processing_message:
                try:
                    await processing_message.edit_text(
                        text=result_text,
                        reply_markup=result_markup,
                        parse_mode="HTML",
                    )
                except Exception as error:
                    logger.warning("Failed to edit homework processing result for %s: %s", telegram_id, error)
                    await bot.send_message(
                        chat_id=telegram_id,
                        text=result_text,
                        reply_markup=result_markup,
                        parse_mode="HTML",
                    )
            else:
                await bot.send_message(
                    chat_id=telegram_id,
                    text=result_text,
                    reply_markup=result_markup,
                    parse_mode="HTML",
                )
            return {"ok": True}

    return {"ok": False, "error": "unknown_event"}
