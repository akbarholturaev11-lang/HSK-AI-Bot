from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


SMART_PRACTICE_SOURCE = "smart_practice_v2"
SMART_PRACTICE_STARTED = "smart_practice_attempt_started"
SMART_PRACTICE_SCORED = "smart_practice_attempt_scored"


COURSE_MINIAPP_EVENT_NAMES = (
    # Learning-loop allocation is server-only and passive, never study/XP.
    "learning_loop_assigned",
    "learning_loop_shadow_seen",
    "learning_loop_fallback",
    "learning_loop_receipt_issued", "learning_loop_receipt_started", "learning_loop_receipt_shown",
    "learning_loop_receipt_revealed", "learning_loop_receipt_answered", "learning_loop_receipt_key_exposed",
    "learning_loop_mission_demonstrated", "learning_loop_result_baseline",
    # 4.2 (D14): delivery observations, passive like the receipt facts.
    "learning_loop_plan_observed", "learning_loop_receipt_exit", "learning_loop_receipt_audio",
    "learning_loop_receipt_fallback",
    SMART_PRACTICE_STARTED,
    SMART_PRACTICE_SCORED,
    "section_attempt_scored",
    "practice_attempt_scored",
    "hint_dismissed",
    "miniapp_opened",
    "onboarding_started",
    "onboarding_completed",
    "level_selected",
    "course_track_switched",
    "hsk30_promo_shown",
    "hsk30_promo_cta_clicked",
    "hsk30_promo_dismissed",
    "hsk30_level_selected",
    "hsk30_checkout_failed",
    "goal_selected",
    "daily_time_selected",
    "start_point_selected",
    "foundation_started",
    "foundation_completed",
    "lesson_started",
    "section_started",
    "section_completed",
    "chapter_started",
    "chapter_completed",
    "book_lesson_completed",
    "level_completed",
    "lesson_jump_selected",
    "card_seen",
    "interaction_completed",
    "lesson_completed",
    "test_started",
    "test_completed",
    "training_started",
    "training_completed",
    "voice_started",
    "voice_completed",
    "practice_daily_used",
    "mistake_review_started",
    "mistake_review_answered",
    "mistake_review_completed",
    # UIUX-007 personal review inside ordinary lessons. Server-only facts;
    # never lesson score/completion events and never the review master state.
    "adaptive_assigned",
    "adaptive_answer_verified",
    "adaptive_shadow_planned",
    "course_ad_attempt_started",
    "course_ad_viewed",
    "paywall_seen",
    "checkout_opened",
    "subscription_approved",
    "xp_earned",
    "streak_updated",
    "league_points_earned",
    "motivation_lesson_unfinished_sent",
    "d1_recovery_assigned",
    "d1_recovery_sent",
    "d1_recovery_send_failed",
    "sales_offer_assigned",
    "sales_bridge_seen",
    "sales_bridge_cta",
    "sales_offer_seen",
    "sales_offer_dismissed",
    "desktop_promo_seen",
    "desktop_promo_dismissed",
    "desktop_download_entry_seen",
    "desktop_download_chooser_opened",
    "desktop_download_destination_selected",
    "desktop_download_requested",
    "desktop_download_started",
    # Historical compatibility only; the direct-download flow does not emit it.
    "desktop_download_message_sent",
    "desktop_download_link_clicked",
    "desktop_session_linked",
    "desktop_first_open",
    "desktop_app_opened",
    "desktop_active_day",
    "desktop_ai_pack_started",
    "desktop_ai_pack_completed",
    "desktop_offline_ai_used",
    "desktop_progress_sync_succeeded",
    "desktop_progress_sync_failed",
    "desktop_update_installed",
    # Native Android client. Kept deliberately separate from the desktop names
    # so admin statistics can distinguish Android from macOS/Windows instead of
    # silently merging two different products into one funnel.
    "android_link_started",
    "android_session_linked",
    "android_first_open",
    "android_app_opened",
    "android_active_day",
    "android_update_installed",
    "android_course_opened",
    "android_lesson_started",
    "android_lesson_completed",
    "android_practice_started",
    "android_practice_completed",
    "android_voice_started",
    "android_voice_completed",
    "android_widget_onboarding_viewed",
    "android_widget_pin_requested",
    "android_widget_pinned",
    "android_widget_opened",
    "android_widget_daily_prompt_viewed",
    "android_widget_removed",
    "android_notification_opened",
    "android_streak_countdown_shown",
    "android_streak_countdown_opened",
    "android_checkout_opened",
    "android_play_purchase_verified",
    # The APK is handed out from the bot chat, so these two are the only
    # measurement of that funnel: nothing of ours serves the file, and
    # Telegram reports nothing back about it.
    "android_apk_requested",
    "android_apk_sent",
    # Telegram Mini App routing (docs/TELEGRAM_PWA_ANDROID_HANDOFF_CONTEXT.md).
    # An opened Play listing is not an install, and an issued handoff is not a
    # sign-in: each fact is its own event and none is inferred from another.
    "android_play_opened",
    "pwa_handoff_issued",
    "pwa_handoff_completed",
    # ALR-15: a once-only moment reported shown / completed (server-recorded
    # from the preferences acknowledgement, so every platform counts alike).
    "moment_shown",
    "moment_completed",
    # ALR-31: the learner saved a study time (server-recorded on every client).
    "study_time_saved",
    # A Pro offer door (app/services/pro_offer.py) was seen / answered.
    "pro_offer_shown",
    "pro_offer_answered",
    # Reminder asks and widget offers (server-recorded from the preferences
    # call of the PWA and Android; `screen`, `reason`, `times` and `channel`).
    "optin_shown",
    "optin_answered",
    "optin_system_result",
    "reminder_state_changed",
    "widget_offer_shown",
    "widget_offer_answered",
    # Quests hub Stage 1: a Practice section was opened (never a start or result).
    "practice_section_opened",
)

CLIENT_COURSE_MINIAPP_EVENT_NAMES = (
    # Maslahat blokchasini yopish. Klientdan keladi va faqat
    # "bu odam buni ko'rgan" faktini yozadi.
    "hint_dismissed",
    "onboarding_started",
    "level_selected",
    "goal_selected",
    "daily_time_selected",
    "start_point_selected",
    "foundation_started",
    "foundation_completed",
    "lesson_started",
    "section_started",
    "section_completed",
    "hsk30_promo_cta_clicked",
    "hsk30_promo_dismissed",
    "hsk30_level_selected",
    "card_seen",
    "interaction_completed",
    "test_started",
    "training_started",
    "mistake_review_started",
    "paywall_seen",
    "checkout_opened",
    "sales_bridge_seen",
    "sales_bridge_cta",
    "sales_offer_seen",
    "sales_offer_dismissed",
    "desktop_promo_seen",
    "desktop_promo_dismissed",
    "desktop_download_entry_seen",
    "desktop_download_chooser_opened",
    "desktop_download_destination_selected",
    "android_play_opened",
)


class CourseMiniAppEvent(Base):
    __tablename__ = "course_miniapp_events"
    __table_args__ = (
        UniqueConstraint(
            "telegram_id",
            "event_name",
            "dedupe_key",
            name="uq_course_miniapp_events_telegram_event_dedupe",
        ),
        UniqueConstraint("user_id", "event_name", "dedupe_key", name="uq_course_miniapp_events_user_event_dedupe"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    telegram_id: Mapped[Optional[int]] = mapped_column(BigInteger, index=True, nullable=True)
    event_name: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    source: Mapped[str] = mapped_column(String(40), default="course_miniapp", index=True, nullable=False)
    level: Mapped[Optional[str]] = mapped_column(String(32), index=True, nullable=True)
    lesson_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("course_lessons.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    lesson_order: Mapped[Optional[int]] = mapped_column(Integer, index=True, nullable=True)
    session_id: Mapped[Optional[str]] = mapped_column(String(80), index=True, nullable=True)
    dedupe_key: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    payload_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        index=True,
        nullable=False,
    )
