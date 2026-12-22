from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import BigInteger, String, Integer, DateTime, Boolean, Date
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import Column

from app.db.base import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Optional provider identity. The internal users.id owns all account data.
    telegram_id: Mapped[Optional[int]] = mapped_column(BigInteger, unique=True, index=True, nullable=True)
    full_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    username: Mapped[Optional[str]] = mapped_column(String(64), index=True, nullable=True)

    payment_method = Column(String, nullable=True)
    # User-selected subscription price display currency; independent of payment method.
    subscription_currency: Mapped[Optional[str]] = mapped_column(String(3), nullable=True)

    language: Mapped[str] = mapped_column(String(8), default="tj", nullable=False)
    level: Mapped[str] = mapped_column(String(32), default="beginner", nullable=False)
    learning_mode: Mapped[str] = mapped_column(String(16), default="qa", nullable=False)
    voice_mode: Mapped[str] = mapped_column(String(20), default="none", nullable=False)

    status: Mapped[str] = mapped_column(String(16), default="free", nullable=False)
    payment_status: Mapped[str] = mapped_column(String(16), default="none", nullable=False)
    # A single reversible trust slot for unreviewed subscription receipts.
    # Never combine this with paid subscription dates or the seven-day Pro trial.
    payment_preview_available: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true", nullable=False)
    payment_preview_payment_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    question_limit: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    questions_used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    bonus_questions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    bonus_questions_used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    referral_code: Mapped[Optional[str]] = mapped_column(String(64), unique=True, nullable=True)
    referred_by_telegram_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)

    start_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    end_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    discount_offer_started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    discount_referral_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    discount_eligible: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    discount_used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    referral_trial_count_started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    referral_trial_progress_chat_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    referral_trial_progress_message_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
      
    last_limit_reset_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    daily_limit_offer_sent_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    discount_progress_chat_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    discount_progress_message_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    selected_plan_type: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    pending_checkout_msg_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    expiry_reminder_sent_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    subscription_expired_offer_sent_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    subscription_churn_followup_sent_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    subscription_churn_responded_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    subscription_churn_reason: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    referrer_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    course_promo_sent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    trial_course_lesson_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    trial_course_started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    trial_course_completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    trial_quiz_explanation_used_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    trial_voice_used_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    force_sub_required_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    # 7 kunlik Pro trial. ATAYLAB alohida ustunlar: trial `status`,
    # `payment_status`, `start_date` va `end_date` ga tegmaydi, chunki
    # referral mukofotining AI byudjeti o'sha sanalarga ±5 soniya aniqlik
    # bilan bog'langan (`AccessService._is_same_active_window`).
    trial_used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    pro_trial_started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    pro_trial_ends_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=True,
    )
    pro_trial_source: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    pro_trial_revoked_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    bot_blocked_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    bot_unblocked_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    last_bot_block_check_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    bot_block_reason: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    daily_practice_started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    daily_practice_completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    daily_practice_streak: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    daily_practice_last_day: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    # Age rule (app/services/learner_age.py): when the Telegram birth date was
    # last looked for, and until when the learner is protected (1970-01-01: a grown-up,
    # NULL: unknown). Never the birth date or year itself.
    age_checked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    child_until: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    last_active_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
