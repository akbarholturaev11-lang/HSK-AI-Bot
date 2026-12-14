"""Bounded daily evidence of graded word SRS reviews (ALR-01).

Creates one table and modifies no existing row. No backfill: past reviews
were never recorded. Rows expire after 90 days (application retention loop).
"""
from alembic import op
import sqlalchemy as sa

revision = "0166_course_word_review_daily"
down_revision = "0165_feedback_submitted_platform"
branch_labels = None
depends_on = None

TABLE = "course_word_review_daily"


def upgrade():
    op.create_table(
        TABLE,
        sa.Column("review_day", sa.Date(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False, autoincrement=False),
        sa.Column("skill", sa.String(length=16), nullable=False),
        sa.Column("source", sa.String(length=16), nullable=False),
        sa.Column("box_before", sa.SmallInteger(), nullable=False, autoincrement=False),
        sa.Column("timing", sa.String(length=8), nullable=False),
        sa.Column("correct_count", sa.Integer(), nullable=False),
        sa.Column("wrong_count", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"],
            name="fk_course_word_review_daily_user_id_users", ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "review_day", "user_id", "skill", "source", "box_before", "timing",
            name="pk_course_word_review_daily",
        ),
        # Short names: the metadata convention adds `ck_<table>_` (as in 0072).
        sa.CheckConstraint("skill IN ('recognition', 'pronunciation')", name="skill"),
        sa.CheckConstraint(
            "source IN ('practice', 'voice', 'mistake_review', 'learning_loop', 'unspecified')",
            name="source",
        ),
        sa.CheckConstraint("timing IN ('new', 'early', 'due', 'late', 'break')", name="timing"),
        sa.CheckConstraint("box_before >= 0 AND box_before <= 4", name="box_before"),
        sa.CheckConstraint("correct_count >= 0 AND wrong_count >= 0", name="counts"),
    )


def downgrade():
    if op.get_bind().scalar(sa.text(f"SELECT 1 FROM {TABLE} LIMIT 1")):
        raise RuntimeError("Refusing populated SRS review evidence downgrade")
    op.drop_table(TABLE)
