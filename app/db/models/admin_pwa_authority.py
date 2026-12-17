"""Durable canonical Admin PWA owner authority, independent of browser credentials."""

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AdminPwaAuthority(Base):
    __tablename__ = "admin_pwa_authorities"
    __table_args__ = (
        CheckConstraint("role = 'owner'", name="owner_only"),
        CheckConstraint("revoked_at IS NULL OR revoked_at >= granted_at", name="revoked_after_grant"),
        CheckConstraint(
            "revoke_reason IS NULL OR (revoked_at IS NOT NULL AND length(revoke_reason) <= 200)",
            name="bounded_revocation_reason",
        ),
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True, autoincrement=False,
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    granted_by_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False,
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoke_reason: Mapped[str | None] = mapped_column(String(200), nullable=True)
