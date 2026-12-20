from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class DiscountCampaign(Base):
    __tablename__ = "discount_campaigns"
    __table_args__ = (
        Index("uq_discount_campaigns_external_claim_ref", "external_claim_ref", unique=True),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    title_tj: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    title_ru: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    title_uz: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    reason_tj: Mapped[Optional[str]] = mapped_column(String(700), nullable=True)
    reason_ru: Mapped[Optional[str]] = mapped_column(String(700), nullable=True)
    reason_uz: Mapped[Optional[str]] = mapped_column(String(700), nullable=True)
    percent: Mapped[int] = mapped_column(Integer, nullable=False)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    audience_status: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    audience_language: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)
    audience_level: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    target_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=True,
    )
    target_telegram_id: Mapped[Optional[int]] = mapped_column(BigInteger, index=True, nullable=True)
    payment_method: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    plan_type: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)

    # §6.3: NULL = every client (legacy). A set value is a canonical subset of
    # telegram, pwa, android. Display = promotional offer block (Кўрсатиш);
    # checkout = where the price is quoted and accepted (Фойдаланиш); notice
    # = where the offer notice is delivered (Хабар бериш).
    display_clients: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    checkout_clients: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    notify_destinations: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    # §11.3: ``shopqr:`` + SHA-256 of a Shop Premium QR code id. Unique, so a
    # printed code becomes at most one personal offer (migration 0178).
    external_claim_ref: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)

    quota_total: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    repeat_interval_days: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    notify_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notify_media_type: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    notify_media_file_id: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    notification_sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notification_sent_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    notification_failed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    created_by_telegram_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
