"""A week two friends study together (openspec/changes/course-friends, course-friend-quest).

One row per pair and week, lower user id first: the offer, the quest and its
answer are states of one row. The shared progress is never stored: it is a sum
over `course_xp_events` between `accepted_at` and `ends_at`.
"""
from datetime import date, datetime, timezone

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class CourseFriendQuest(Base):
    __tablename__ = "course_friend_quests"
    __table_args__ = (
        UniqueConstraint("user_low_id", "user_high_id", "ends_at", name="uq_course_friend_quests_week"),
        Index("ix_course_friend_quests_user_high_id", "user_high_id"),
        # The naming convention adds the `ck_course_friend_quests_` prefix.
        CheckConstraint("user_low_id < user_high_id", name="pair_order"),
        CheckConstraint("status IN ('offered', 'active', 'declined', 'ended')", name="status"),
        CheckConstraint("offered_by_id = user_low_id OR offered_by_id = user_high_id", name="sender"),
        CheckConstraint("status <> 'active' OR (accepted_at IS NOT NULL AND goal > 0)", name="started"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_low_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    user_high_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    status: Mapped[str] = mapped_column(String(8), nullable=False)
    offered_by_id: Mapped[int] = mapped_column(Integer, nullable=False)
    offered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # Hidden from the sender, who still sees an offer without an answer.
    declined_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # The quest counts from here to `ends_at`; both are the same for the two learners.
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    goal: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # The local day on which the lower / higher learner last got the friend's reminder.
    low_nudged_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    high_nudged_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)

    def other_id(self, user_id: int) -> int:
        return self.user_high_id if user_id == self.user_low_id else self.user_low_id

    def nudged_on(self, user_id: int) -> date | None:
        return self.low_nudged_on if user_id == self.user_low_id else self.high_nudged_on

    def set_nudged(self, user_id: int, day: date) -> None:
        if user_id == self.user_low_id:
            self.low_nudged_on = day
        else:
            self.high_nudged_on = day
