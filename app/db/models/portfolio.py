from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import BigInteger, CheckConstraint, DateTime, Float, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PortfolioTransaction(Base):
    __tablename__ = "portfolio_transactions"
    # Same final names as migration 0179 (naming convention: ck_<table>_<name>).
    __table_args__ = (
        CheckConstraint("expense_category IS NULL OR expense_category IN ('fixed', 'variable', 'acquisition', 'investment')",
                        name="expense_category"),
        CheckConstraint("hours IS NULL OR (hours > 0 AND hours <= 168)", name="hours"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    transaction_type: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    source: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    amount_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    original_amount: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    original_currency: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    # §9.3 (owner 2026-12-21): optional category of a manual expense
    # (fixed / variable / acquisition / investment); NULL = not categorized.
    expense_category: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    # §9.3: owner hours of a non-cash `time` entry (transaction_type="time").
    hours: Mapped[Optional[float]] = mapped_column(Numeric(6, 2), nullable=True)

    payment_id: Mapped[Optional[int]] = mapped_column(Integer, index=True, nullable=True)
    user_telegram_id: Mapped[Optional[int]] = mapped_column(BigInteger, index=True, nullable=True)
    admin_telegram_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)

    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        index=True,
        nullable=False,
    )
