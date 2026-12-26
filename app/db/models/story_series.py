"""Lenta: how far a learner is in a series, and the words they opened or saved.

One row per learner and part, and one per learner and word. Both stay small: the
first is bounded by the published parts, the second by their words and by the
limit of saved words, so no clean-up job is needed. Plan:
``openspec/changes/story-series-training-hub``.
"""
from datetime import date, datetime, timezone

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, SmallInteger, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class StoryPartProgress(Base):
    __tablename__ = "story_part_progress"
    __table_args__ = (
        # The naming convention adds the `ck_story_part_progress_` prefix.
        CheckConstraint("platform IN ('telegram', 'iphone_pwa', 'android')", name="platform"),
        CheckConstraint("part > 0", name="part"),
        # The Admin numbers read a period; the learner's own rows use the primary key.
        Index("ix_story_part_progress_started_at", "started_at"),
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, autoincrement=False)
    series: Mapped[str] = mapped_column(String(32), primary_key=True)
    part: Mapped[int] = mapped_column(SmallInteger, primary_key=True, autoincrement=False)
    platform: Mapped[str] = mapped_column(String(16), nullable=False)
    # The learner's own day, as the daily limit counts it: "a new part on the next day".
    day: Mapped[date] = mapped_column(Date, nullable=False)
    # The word asked at the end, chosen at the start so that the answer has one question.
    check_word: Mapped[str] = mapped_column(String(16), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # The first answer only; NULL while the check is unanswered.
    correct: Mapped[bool | None] = mapped_column(nullable=True)


class UserWord(Base):
    __tablename__ = "user_words"
    __table_args__ = (CheckConstraint("lookups >= 0", name="lookups"),)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, autoincrement=False)
    word: Mapped[str] = mapped_column(String(16), primary_key=True)
    # Set while the word is under «Saved» in the dictionary.
    saved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # How often the word was opened since it was last answered right.
    lookups: Mapped[int] = mapped_column(SmallInteger, default=0, nullable=False)
    looked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
