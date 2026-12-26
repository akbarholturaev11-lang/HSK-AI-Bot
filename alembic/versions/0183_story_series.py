"""Lenta: progress in a series, the learner's words, and the review source ``story``.

Two new empty tables. The check on ``course_word_review_daily.source`` grows by one
value; the table keeps 90 days of counts, so checking it takes milliseconds, and
``lock_timeout`` makes the migration fail cleanly instead of queueing learners
behind a long transaction.

The feature stays closed until ``COURSE_STORIES_ENABLED`` or its list opens it.
"""
from alembic import op
import sqlalchemy as sa

revision = "0183_story_series"
down_revision = "0182_streak_goal_ladder"
branch_labels = None
depends_on = None

PARTS, WORDS, REVIEWS = "story_part_progress", "user_words", "course_word_review_daily"
SOURCE_CHECK = "ck_course_word_review_daily_source"
BEFORE = "('practice', 'voice', 'mistake_review', 'learning_loop', 'unspecified')"
AFTER = "('practice', 'voice', 'mistake_review', 'learning_loop', 'story', 'unspecified')"


def _postgresql() -> bool:
    return op.get_bind().dialect.name == "postgresql"


def _set_lock_timeout(value: str) -> None:
    if _postgresql():
        op.execute(sa.text(f"SET LOCAL lock_timeout = {value}"))


def _allow_sources(values: str) -> None:
    if not _postgresql():
        return
    # The constraint can carry another name on a database built from metadata.
    for check in sa.inspect(op.get_bind()).get_check_constraints(REVIEWS):
        if "source" in str(check.get("sqltext") or "").lower():
            op.drop_constraint(op.f(check["name"]), REVIEWS, type_="check")
    op.execute(sa.text(f"ALTER TABLE {REVIEWS} ADD CONSTRAINT {SOURCE_CHECK} CHECK (source IN {values})"))


def _learner() -> sa.Column:
    return sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"),
                     primary_key=True, autoincrement=False)


def upgrade():
    _set_lock_timeout("'5s'")
    op.create_table(
        PARTS,
        _learner(),
        sa.Column("series", sa.String(32), primary_key=True),
        sa.Column("part", sa.SmallInteger(), primary_key=True, autoincrement=False),
        sa.Column("platform", sa.String(16), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("check_word", sa.String(16), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("correct", sa.Boolean(), nullable=True),
        # op.f: the final name, not re-prefixed by the metadata naming convention.
        sa.CheckConstraint("platform IN ('telegram', 'iphone_pwa', 'android')",
                           name=op.f("ck_story_part_progress_platform")),
        sa.CheckConstraint("part > 0", name=op.f("ck_story_part_progress_part")),
    )
    op.create_index("ix_story_part_progress_started_at", PARTS, ["started_at"])
    op.create_table(
        WORDS,
        _learner(),
        sa.Column("word", sa.String(16), primary_key=True),
        sa.Column("saved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("lookups", sa.SmallInteger(), nullable=False),
        sa.Column("looked_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("lookups >= 0", name=op.f("ck_user_words_lookups")),
    )
    _allow_sources(AFTER)
    # Later migrations of the same transaction keep the server's own limit.
    _set_lock_timeout("DEFAULT")


def downgrade():
    """Drops what the learner watched and saved; the word schedule itself stays."""
    _set_lock_timeout("'5s'")
    if _postgresql():
        # Counts of a source the older code does not know.
        op.execute(sa.text(f"DELETE FROM {REVIEWS} WHERE source = 'story'"))
    _allow_sources(BEFORE)
    op.drop_table(WORDS)
    op.drop_table(PARTS)
    _set_lock_timeout("DEFAULT")
