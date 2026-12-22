"""Mutual friendship of two learners (openspec/changes/course-friends).

One row per pair, lower user id first: the request, the friendship and either
side's block are states of the same row, so a pair can never be stored twice.
Never a referral and never a challenge.
"""
from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class CourseFriendship(Base):
    __tablename__ = "course_friendships"
    __table_args__ = (
        UniqueConstraint("user_low_id", "user_high_id", name="uq_course_friendships_pair"),
        Index("ix_course_friendships_user_high_id", "user_high_id"),
        # The naming convention adds the `ck_course_friendships_` prefix.
        CheckConstraint("user_low_id < user_high_id", name="pair_order"),
        CheckConstraint("status IN ('pending', 'friends', 'ended')", name="status"),
        CheckConstraint(
            "requested_by_id IS NULL OR requested_by_id = user_low_id OR requested_by_id = user_high_id",
            name="requester",
        ),
        CheckConstraint(
            "(status = 'ended') OR (requested_by_id IS NOT NULL AND requested_at IS NOT NULL)", name="request"),
        CheckConstraint("status <> 'friends' OR accepted_at IS NOT NULL", name="accepted"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_low_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    user_high_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    status: Mapped[str] = mapped_column(String(8), nullable=False)
    # Who asked last, when and from where. NULL only for a row that is just a block.
    requested_by_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    source: Mapped[str | None] = mapped_column(String(8), nullable=True)
    # The request is hidden from the other person; its sender still sees "sent".
    declined_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # When the lower / higher user blocked the other one.
    low_blocked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    high_blocked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)

    def other_id(self, user_id: int) -> int:
        return self.user_high_id if user_id == self.user_low_id else self.user_low_id

    def blocked_by(self, user_id: int) -> bool:
        return (self.low_blocked_at if user_id == self.user_low_id else self.high_blocked_at) is not None

    def set_blocked(self, user_id: int, value: datetime | None) -> None:
        if user_id == self.user_low_id:
            self.low_blocked_at = value
        else:
            self.high_blocked_at = value
