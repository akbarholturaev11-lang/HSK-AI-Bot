from sqlalchemy import inspect, text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from app.config import settings

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    pool_pre_ping=True,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    pool_timeout=settings.DB_POOL_TIMEOUT_SECONDS,
    # Railway may drop idle TCP connections before the application reuses
    # them.  Recycling before that window makes checkout predictable; the
    # pre-ping above still protects us from an already-closed connection.
    pool_recycle=settings.DB_POOL_RECYCLE_SECONDS,
    pool_use_lifo=True,
    connect_args={
        "timeout": settings.DB_CONNECT_TIMEOUT_SECONDS,
        "command_timeout": settings.DB_COMMAND_TIMEOUT_SECONDS,
        "server_settings": {"application_name": "hsk-ai-bot"},
    },
)

async_session_maker = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

# Backward-compatible alias for older middleware and seed scripts.
SessionLocal = async_session_maker

from app.db.base import Base

_BOOTSTRAP_COLUMNS: dict[str, dict[str, str]] = {
    "users": {
        # init_db() patches production PostgreSQL without running Alembic.
        "payment_preview_available": "BOOLEAN DEFAULT true NOT NULL",
        "payment_preview_payment_id": "INTEGER",
        "pending_checkout_msg_id": "INTEGER",
        "voice_mode": "VARCHAR(20) DEFAULT 'none' NOT NULL",
        "username": "VARCHAR(64)",
        "referral_trial_count_started_at": "TIMESTAMP WITH TIME ZONE",
        "trial_course_lesson_id": "INTEGER",
        "trial_course_started_at": "TIMESTAMP WITH TIME ZONE",
        "trial_course_completed_at": "TIMESTAMP WITH TIME ZONE",
        "trial_quiz_explanation_used_at": "TIMESTAMP WITH TIME ZONE",
        "trial_voice_used_at": "TIMESTAMP WITH TIME ZONE",
        "force_sub_required_at": "TIMESTAMP WITH TIME ZONE",
        "bot_blocked_at": "TIMESTAMP WITH TIME ZONE",
        "bot_unblocked_at": "TIMESTAMP WITH TIME ZONE",
        "last_bot_block_check_at": "TIMESTAMP WITH TIME ZONE",
        "bot_block_reason": "VARCHAR(120)",
        "subscription_expired_offer_sent_at": "TIMESTAMP WITH TIME ZONE",
        "subscription_churn_followup_sent_at": "TIMESTAMP WITH TIME ZONE",
        "subscription_churn_responded_at": "TIMESTAMP WITH TIME ZONE",
        "subscription_churn_reason": "VARCHAR(64)",
        "daily_practice_started_at": "TIMESTAMP WITH TIME ZONE",
        "daily_practice_completed_at": "TIMESTAMP WITH TIME ZONE",
        "daily_practice_streak": "INTEGER DEFAULT 0 NOT NULL",
        "daily_practice_last_day": "DATE",
    },
    "payments": {
        "checkout_msg_id": "INTEGER",
        "screenshot_msg_id": "INTEGER",
        "waiting_msg_id": "INTEGER",
        "payment_method": "VARCHAR(16)",
        "base_amount": "INTEGER",
        "discount_source": "VARCHAR(32) DEFAULT 'none' NOT NULL",
        "discount_percent": "INTEGER DEFAULT 0 NOT NULL",
        "discount_campaign_id": "INTEGER",
        "discount_title": "VARCHAR(120)",
        "discount_details": "TEXT",
        "card_country": "VARCHAR(16)",
        "local_amount": "VARCHAR(32)",
        "local_currency": "VARCHAR(16)",
        "exchange_rate": "VARCHAR(80)",
    },
    "discount_campaigns": {
        "title_tj": "VARCHAR(180)",
        "title_ru": "VARCHAR(180)",
        "title_uz": "VARCHAR(180)",
        "reason": "VARCHAR(500)",
        "reason_tj": "VARCHAR(700)",
        "reason_ru": "VARCHAR(700)",
        "reason_uz": "VARCHAR(700)",
        "target_telegram_id": "BIGINT",
        "notify_enabled": "BOOLEAN DEFAULT false NOT NULL",
        "notify_media_type": "VARCHAR(16)",
        "notify_media_file_id": "VARCHAR(512)",
        "notification_sent_at": "TIMESTAMP WITH TIME ZONE",
        "notification_sent_count": "INTEGER DEFAULT 0 NOT NULL",
        "notification_failed_count": "INTEGER DEFAULT 0 NOT NULL",
        "display_clients": "VARCHAR(32)",
        "checkout_clients": "VARCHAR(32)",
        "notify_destinations": "VARCHAR(32)",
        "external_claim_ref": "VARCHAR(80)",
    },
    "ad_campaigns": {
        "button_config": "TEXT",
    },
    "release_feedback_campaigns": {
        "feature_key": "VARCHAR(32) DEFAULT 'general' NOT NULL",
    },
    "bot_feedbacks": {
        "prompt_attempts": "INTEGER DEFAULT 0 NOT NULL",
        "price_offer_due_at": "TIMESTAMP WITH TIME ZONE",
        "price_offer_sent_at": "TIMESTAMP WITH TIME ZONE",
        "price_offer_used_at": "TIMESTAMP WITH TIME ZONE",
        "disliked_attachment_file_id": "VARCHAR(256)",
        "disliked_attachment_type": "VARCHAR(16)",
        "admin_reply_text": "TEXT",
        "admin_replied_by": "BIGINT",
        "admin_replied_at": "TIMESTAMP WITH TIME ZONE",
    },
    "ai_usage_budgets": {
        "payment_id": "INTEGER",
        "plan_type": "VARCHAR(32) DEFAULT '1_month' NOT NULL",
        "amount": "INTEGER DEFAULT 0 NOT NULL",
        "currency": "VARCHAR(16) DEFAULT 'somoni' NOT NULL",
        "total_budget_usd": "DOUBLE PRECISION DEFAULT 0 NOT NULL",
        "segment_1_budget_usd": "DOUBLE PRECISION DEFAULT 0 NOT NULL",
        "segment_2_budget_usd": "DOUBLE PRECISION DEFAULT 0 NOT NULL",
        "segment_1_spent_usd": "DOUBLE PRECISION DEFAULT 0 NOT NULL",
        "segment_2_spent_usd": "DOUBLE PRECISION DEFAULT 0 NOT NULL",
        "current_window_spent_usd": "DOUBLE PRECISION DEFAULT 0 NOT NULL",
        "window_started_at": "TIMESTAMP WITH TIME ZONE",
        "cooldown_until": "TIMESTAMP WITH TIME ZONE",
        "starts_at": "TIMESTAMP WITH TIME ZONE",
        "ends_at": "TIMESTAMP WITH TIME ZONE",
        "status": "VARCHAR(16) DEFAULT 'active' NOT NULL",
        "created_at": "TIMESTAMP WITH TIME ZONE",
        "updated_at": "TIMESTAMP WITH TIME ZONE",
    },
    "ai_usage_events": {
        "billing_tier": "VARCHAR(24) DEFAULT 'legacy_estimate' NOT NULL",
        "budget_id": "INTEGER",
        "user_telegram_id": "BIGINT DEFAULT 0 NOT NULL",
        "source": "VARCHAR(32) DEFAULT 'unknown' NOT NULL",
        "model": "VARCHAR(80) DEFAULT 'unknown' NOT NULL",
        "prompt_tokens": "INTEGER DEFAULT 0 NOT NULL",
        "completion_tokens": "INTEGER DEFAULT 0 NOT NULL",
        "total_tokens": "INTEGER DEFAULT 0 NOT NULL",
        "cost_usd": "DOUBLE PRECISION DEFAULT 0 NOT NULL",
        "created_at": "TIMESTAMP WITH TIME ZONE",
    },
    "portfolio_transactions": {
        "transaction_type": "VARCHAR(16) DEFAULT 'expense' NOT NULL",
        "source": "VARCHAR(40) DEFAULT 'manual_expense' NOT NULL",
        "amount_usd": "DOUBLE PRECISION DEFAULT 0 NOT NULL",
        "original_amount": "DOUBLE PRECISION",
        "original_currency": "VARCHAR(16)",
        "payment_id": "INTEGER",
        "user_telegram_id": "BIGINT",
        "admin_telegram_id": "BIGINT",
        "expense_category": "VARCHAR(16)",
        "hours": "NUMERIC(6, 2)",
        "note": "TEXT",
        "created_at": "TIMESTAMP WITH TIME ZONE",
    },
    "partners": {
        "signup_bonus_granted_at": "TIMESTAMP WITH TIME ZONE",
    },
    "partner_payouts": {
        "recipient_qr_code_file_id": "VARCHAR(512)",
        "local_currency": "VARCHAR(8) DEFAULT 'TJS' NOT NULL",
        "processing_by_telegram_id": "BIGINT",
        "processing_started_at": "TIMESTAMP WITH TIME ZONE",
    },
    "course_miniapp_profiles": {
        "last_known_rank": "INTEGER",
        "motivation_overtaken_date": "DATE",
        "motivation_goal_date": "DATE",
        "motivation_streak_date": "DATE",
    },
    "course_ad_creatives": {
        "link_url": "VARCHAR(512)",
        "language": "VARCHAR(8) DEFAULT 'all' NOT NULL",
        "media_blob": "BYTEA",
        "media_size": "INTEGER",
        "media_checksum": "VARCHAR(64)",
        "target_clients": "VARCHAR(32)",
    },
    "course_mistakes": {
        # V2 material is nullable so old mistake rows remain readable. New
        # records persist their canonical question snapshot here.
        "material_json": "TEXT",
    },
    "android_push_tokens": {
        # Railway production starts through init_db(), not Alembic upgrade.
        # Keep the formal migration too, but patch the existing table here.
        "updated_at": "TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL",
        "study_reminders_enabled": "BOOLEAN DEFAULT false NOT NULL",
        "timezone_name": "VARCHAR(64)",
        "last_study_push_day": "VARCHAR(10)",
        "notifications_allowed": "BOOLEAN",
    },
}


async def _ensure_bootstrap_columns(conn) -> None:
    # `create_all()` creates missing tables but does not add new columns to
    # existing tables, so we patch legacy Railway databases here.
    for table_name, columns in _BOOTSTRAP_COLUMNS.items():
        existing_columns = await conn.run_sync(
            lambda sync_conn, table_name=table_name: {
                column["name"]
                for column in inspect(sync_conn).get_columns(table_name)
            }
        )
        for column_name, column_type in columns.items():
            if column_name in existing_columns:
                continue
            try:
                await conn.execute(
                    text(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_type}")
                )
            except ProgrammingError as exc:
                if "already exists" not in str(exc).lower():
                    raise


async def _ensure_bootstrap_indexes(conn) -> None:
    await conn.execute(
        text(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS uq_partner_payouts_one_open_per_partner
            ON partner_payouts (partner_id)
            WHERE status IN ('pending', 'deadline_set', 'processing')
            """
        )
    )
    # §11.3: one Premium QR code becomes at most one personal offer.
    await conn.execute(
        text(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS uq_discount_campaigns_external_claim_ref
            ON discount_campaigns (external_claim_ref)
            """
        )
    )


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await _ensure_bootstrap_columns(conn)
        await _ensure_bootstrap_indexes(conn)
