"""Neutral Learning Loop receipts, independent of start reservations/progress.

No settings are enabled, no existing learner rows are modified. Private
snapshots expire after 90 days; a separate start_by bounds first display.
"""
from alembic import op
import sqlalchemy as sa

revision = "0164_course_exercise_receipts"
down_revision = "0163_smart_baseline_recheck"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "course_exercise_receipts",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("request_digest", sa.String(64), nullable=False),
        sa.Column("purpose", sa.String(24), nullable=False),
        sa.Column("level", sa.String(16), nullable=False),
        sa.Column("lesson_order", sa.Integer(), nullable=False),
        sa.Column("language", sa.String(2), nullable=False),
        sa.Column("client", sa.String(16), nullable=False),
        sa.Column("capability", sa.String(32), nullable=False),
        sa.Column("snapshot_json", sa.Text(), nullable=False),
        sa.Column("snapshot_digest", sa.String(64), nullable=False),
        sa.Column("assignment_json", sa.Text(), nullable=False),
        sa.Column("slot_open", sa.Boolean(), nullable=False),
        sa.Column("key_exposed", sa.Boolean(), nullable=False),
        *[sa.Column(name, sa.DateTime(timezone=True), nullable=False)
          for name in ("created_at", "start_by", "expires_at")],
        *[sa.Column(name, sa.DateTime(timezone=True), nullable=True)
          for name in ("started_at", "revealed_at", "first_response_at")],
        sa.Column("response_json", sa.Text(), nullable=True),
        sa.Column("verdict_json", sa.Text(), nullable=True),
        sa.UniqueConstraint("user_id", "request_id", name="uq_course_receipt_request"),
        sa.CheckConstraint("purpose IN ('formative','mission','probe_immediate','probe_delayed')", name="ck_course_receipt_purpose"),
        sa.CheckConstraint("start_by > created_at AND expires_at > start_by", name="ck_course_receipt_deadlines"),
        sa.CheckConstraint("started_at IS NULL OR started_at < start_by", name="ck_course_receipt_start"),
        sa.CheckConstraint("first_response_at IS NULL OR started_at IS NOT NULL", name="ck_course_receipt_response"),
        sa.CheckConstraint("revealed_at IS NULL OR key_exposed OR started_at IS NOT NULL", name="ck_course_receipt_reveal"),
    )
    op.create_index("ix_course_receipt_expiry", "course_exercise_receipts", ["expires_at", "id"])
    op.create_index("uq_course_receipt_open", "course_exercise_receipts", ["user_id"], unique=True,
                    postgresql_where=sa.text("slot_open"), sqlite_where=sa.text("slot_open"))


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT 1 FROM course_exercise_receipts LIMIT 1")):
        raise RuntimeError("Refusing populated course receipt downgrade")
    op.drop_table("course_exercise_receipts")
