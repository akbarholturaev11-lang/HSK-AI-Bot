"""Persist the bounded recheck time for Smart baseline observations."""
from alembic import op
import sqlalchemy as sa


revision = "0163_smart_baseline_recheck"
down_revision = "0162_smart_analysis_checkpoints"
branch_labels = None
depends_on = None

TABLE = "smart_reminder_baseline_members"
COLUMN = "last_reconciled_at"


def upgrade():
    op.add_column(TABLE, sa.Column(COLUMN, sa.DateTime(timezone=True), nullable=True))


def downgrade():
    bind = op.get_bind()
    checked = bind.scalar(sa.text(f"SELECT 1 FROM {TABLE} WHERE {COLUMN} IS NOT NULL LIMIT 1"))
    if checked:
        raise RuntimeError("Refusing populated Smart baseline recheck downgrade")
    op.drop_column(TABLE, COLUMN)
