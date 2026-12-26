"""Bounded evidence of graded word spaced-repetition reviews (ALR-01).

`course_word_mastery` keeps only the current box and due date: every review
overwrites it. This table keeps how each review went — per learner, local
day and bucket — so recall at each interval can be measured. Only counts are
stored, never a word, answer or device. Rows per learner per day are bounded
by the bucket keys, not by how many reviews the learner makes.

The primary key leads with `review_day`: the 90-day retention purge and the
Admin reader both filter by day. Account deletion cascades through the
`user_id` foreign key (a rare single-account operation on a bounded table).
"""
from datetime import date

from sqlalchemy import CheckConstraint, Date, ForeignKey, Integer, SmallInteger, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.course_word_mastery import WORD_MASTERY_MAX_BOX, WORD_MASTERY_SKILLS


# Who graded the answer. `practice` drills are graded on the client; the
# others are graded by the server. `unspecified` is only for a writer that has
# not declared one (a guard test keeps production writers explicit).
REVIEW_SOURCES = ("practice", "voice", "mistake_review", "learning_loop", "story", "unspecified")
SERVER_GRADED_SOURCES = frozenset({"voice", "mistake_review", "learning_loop", "story"})

# When the review happened against the schedule, in the learner's local days:
# `new` — no schedule yet for this word and skill (first graded attempt);
# `early` — before the due day (a correct answer does not advance the box);
# `due` — 0-1 days overdue; `late` — 2-6 days; `break` — 7 or more days.
REVIEW_TIMINGS = ("new", "early", "due", "late", "break")
REVIEW_EVIDENCE_RETENTION_DAYS = 90


def _sql_list(values) -> str:
    return ", ".join(f"'{value}'" for value in values)


class CourseWordReviewDaily(Base):
    __tablename__ = "course_word_review_daily"
    __table_args__ = (
        # Short names: the metadata convention adds `ck_<table>_`.
        CheckConstraint(f"skill IN ({_sql_list(WORD_MASTERY_SKILLS)})", name="skill"),
        CheckConstraint(f"source IN ({_sql_list(REVIEW_SOURCES)})", name="source"),
        CheckConstraint(f"timing IN ({_sql_list(REVIEW_TIMINGS)})", name="timing"),
        CheckConstraint(f"box_before >= 0 AND box_before <= {WORD_MASTERY_MAX_BOX}", name="box_before"),
        CheckConstraint("correct_count >= 0 AND wrong_count >= 0", name="counts"),
    )

    review_day: Mapped[date] = mapped_column(Date, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, autoincrement=False
    )
    skill: Mapped[str] = mapped_column(String(16), primary_key=True)
    source: Mapped[str] = mapped_column(String(16), primary_key=True)
    box_before: Mapped[int] = mapped_column(SmallInteger, primary_key=True, autoincrement=False)
    timing: Mapped[str] = mapped_column(String(8), primary_key=True)
    correct_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    wrong_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
