"""Scoped Admin message destination claims (plan §16.8.1 B, §5.3.1).

Creates one empty child table under the existing outbound recipient: one row
per signed destination (telegram, pwa, android) of a scoped job. No backfill;
Telegram-only jobs keep the original recipient-only contract. Downgrade
refuses while any claim exists, so scoped jobs are never silently turned
back into legacy ones.
"""
from alembic import op
import sqlalchemy as sa

revision = "0175_admin_pwa_outbound_destination_claims"
down_revision = "0174_course_ad_creative_target_clients"
branch_labels = None
depends_on = None

TABLE = "admin_pwa_outbound_destination_claims"


def upgrade():
    op.create_table(
        TABLE,
        sa.Column("job_id", sa.String(36), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("destination", sa.String(16), nullable=False),
        sa.Column("target_hash", sa.String(64), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("attempted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("job_id", "user_id", "destination", name="pk_pwa_outbound_claim"),
        sa.ForeignKeyConstraint(
            ["job_id", "user_id"],
            ["admin_pwa_outbound_recipients.job_id", "admin_pwa_outbound_recipients.user_id"],
            ondelete="CASCADE", name="fk_pwa_outbound_claim_recipient",
        ),
        sa.CheckConstraint("destination IN ('telegram','pwa','android')", name="ck_pwa_outbound_claim_destination"),
        sa.CheckConstraint(
            "status IN ('pending','attempting','attempted','uncertain','skipped')",
            name="ck_pwa_outbound_claim_status",
        ),
    )
    op.create_index("ix_pwa_outbound_claim_pending", TABLE, ["job_id", "status", "user_id", "destination"])


def downgrade():
    bind = op.get_bind()
    if bind.execute(sa.text(f"SELECT 1 FROM {TABLE} LIMIT 1")).first() is not None:
        raise RuntimeError(f"{TABLE} is not empty; stop scoped jobs and let them expire first")
    op.drop_index("ix_pwa_outbound_claim_pending", table_name=TABLE)
    op.drop_table(TABLE)
