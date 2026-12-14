"""Once-only learner moment state on the course profile (ALR-15/16/17).

One nullable text column holding a tiny JSON object: the pending moment
decided when an award starts a streak, and the key last reported shown. It is
not a log, so it needs no retention; it is removed with the profile row.
"""
from alembic import op
import sqlalchemy as sa

revision = "0170_course_moment_state"
down_revision = "0169_smart_followup_shadow"
branch_labels = None
depends_on = None


def upgrade():
    # Like 0154: tolerate QA runners that create the latest metadata first.
    # Production still receives the missing column as an additive ALTER.
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("course_miniapp_profiles")}
    if "moment_state" in columns:
        return
    with op.batch_alter_table("course_miniapp_profiles") as batch:
        batch.add_column(sa.Column("moment_state", sa.Text(), nullable=True))


def downgrade():
    with op.batch_alter_table("course_miniapp_profiles") as batch:
        batch.drop_column("moment_state")
