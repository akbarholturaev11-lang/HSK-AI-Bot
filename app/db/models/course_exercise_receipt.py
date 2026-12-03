"""Private, short-lived exercise evidence; never a lesson reservation/result."""
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class CourseExerciseReceipt(Base):
    __tablename__ = "course_exercise_receipts"
    __table_args__ = (
        UniqueConstraint("user_id", "request_id", name="uq_course_receipt_request"),
        Index("ix_course_receipt_expiry", "expires_at", "id"),
        Index("uq_course_receipt_open", "user_id", unique=True,
              postgresql_where=text("slot_open"), sqlite_where=text("slot_open")),
        CheckConstraint("purpose IN ('formative','mission','probe_immediate','probe_delayed')", name="ck_course_receipt_purpose"),
        CheckConstraint("start_by > created_at AND expires_at > start_by", name="ck_course_receipt_deadlines"),
        CheckConstraint("started_at IS NULL OR started_at < start_by", name="ck_course_receipt_start"),
        CheckConstraint("first_response_at IS NULL OR started_at IS NOT NULL", name="ck_course_receipt_response"),
        CheckConstraint("revealed_at IS NULL OR key_exposed OR started_at IS NOT NULL", name="ck_course_receipt_reveal"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    request_id: Mapped[str] = mapped_column(String(36), nullable=False)
    request_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    purpose: Mapped[str] = mapped_column(String(24), nullable=False)
    level: Mapped[str] = mapped_column(String(16), nullable=False)
    lesson_order: Mapped[int] = mapped_column(Integer, nullable=False)
    language: Mapped[str] = mapped_column(String(2), nullable=False)
    client: Mapped[str] = mapped_column(String(16), nullable=False)
    capability: Mapped[str] = mapped_column(String(32), nullable=False)
    # Entire server-resolved snapshot, including the key; never telemetry.
    snapshot_json: Mapped[str] = mapped_column(Text, nullable=False)
    snapshot_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    assignment_json: Mapped[str] = mapped_column(Text, nullable=False)
    slot_open: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    key_exposed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    start_by: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revealed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    first_response_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    response_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    verdict_json: Mapped[str | None] = mapped_column(Text, nullable=True)
