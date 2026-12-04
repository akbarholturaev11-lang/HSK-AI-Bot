"""Record submitted_platform across learner feedback and bug report intake tables."""
from alembic import op
import sqlalchemy as sa

revision = "0165_feedback_submitted_platform"
down_revision = "0164_course_exercise_receipts"
branch_labels = None
depends_on = None

_TABLES = (
    "bot_feedbacks",
    "release_feedback_responses",
    "admin_pwa_native_reports",
)


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    for table in _TABLES:
        cols = {col["name"] for col in inspector.get_columns(table)}
        if "submitted_platform" not in cols:
            op.add_column(
                table,
                sa.Column("submitted_platform", sa.String(24), nullable=True),
            )


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    for table in _TABLES:
        cols = {col["name"] for col in inspector.get_columns(table)}
        if "submitted_platform" in cols:
            op.drop_column(table, "submitted_platform")
