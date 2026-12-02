"""Bounded durable Smart analysis reconciliation checkpoints."""
from alembic import op
import sqlalchemy as sa


revision = "0162_smart_analysis_checkpoints"
down_revision = "0161_android_pro_funnel"
branch_labels = None
depends_on = None

TABLE = "smart_reminder_analysis_checkpoints"
INDEX = "ix_smart_analysis_checkpoint_checked"


def upgrade():
    op.create_table(TABLE,
        sa.Column("job_id", sa.String(length=36), nullable=False),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["smart_reminder_jobs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("job_id"),
    )
    op.create_index(INDEX, TABLE, ["checked_at"], unique=False)


def downgrade():
    bind = op.get_bind()
    populated = bind.scalar(sa.text(f"SELECT 1 FROM {TABLE} LIMIT 1"))
    if populated:
        raise RuntimeError("Refusing populated Smart analysis checkpoint downgrade")
    op.drop_index(INDEX, table_name=TABLE)
    op.drop_table(TABLE)
