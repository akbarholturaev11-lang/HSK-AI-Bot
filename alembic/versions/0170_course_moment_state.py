"""Once-only learner moment state on the course profile (ALR-15/16/17).

One nullable text column holding a tiny JSON object: the pending moment
decided when an award starts a streak, and the key last reported shown. It is
not a log, so it needs no retention; it is removed with the profile row.
Additive and nullable: PostgreSQL adds it without rewriting the table.
"""
from alembic import op
import sqlalchemy as sa

revision = "0170_course_moment_state"
down_revision = "0169_smart_followup_shadow"
branch_labels = None
depends_on = None

TABLE = "course_miniapp_profiles"
COLUMN = "moment_state"


def _present():
    return COLUMN in {column["name"] for column in sa.inspect(op.get_bind()).get_columns(TABLE)}


def upgrade():
    # Isolated QA runners may create the latest metadata, then replay from an
    # older stamp. Production receives the missing column.
    if not _present():
        with op.batch_alter_table(TABLE) as batch:
            batch.add_column(sa.Column(COLUMN, sa.Text(), nullable=True))


def downgrade():
    if _present():
        with op.batch_alter_table(TABLE) as batch:
            batch.drop_column(COLUMN)
