"""Add account-only principals without changing users or provider ownership.

Backfill is an explicit keyed operation, not a migration-time secret read.
See docs/SHOP_SHARED_AUTH.md. Downgrade refuses to erase mapping history.
"""
from alembic import op
import sqlalchemy as sa

revision = "0172_shared_principals"
down_revision = "0171_course_streak_freeze"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    metadata = sa.MetaData()
    sa.Table("users", metadata, sa.Column("id", sa.Integer, primary_key=True))
    principals = sa.Table("shared_principals", metadata,
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("learner_user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL"), unique=True),
        sa.Column("legacy_user_id", sa.Integer, unique=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("revocation_epoch", sa.Integer, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    providers = sa.Table("principal_providers", metadata,
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("principal_id", sa.String(36), sa.ForeignKey("shared_principals.id", ondelete="RESTRICT")),
        sa.Column("provider", sa.String(16), nullable=False),
        sa.Column("subject_hash", sa.String(64), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("provider", "subject_hash", name="uq_principal_provider_subject"))
    sa.Index("ix_principal_providers_principal_id", providers.c.principal_id)
    conflicts = sa.Table("principal_conflicts", metadata,
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("provider", sa.String(16), nullable=False),
        sa.Column("subject_hash", sa.String(64), nullable=False),
        sa.Column("legacy_user_id", sa.Integer, nullable=False),
        sa.Column("reason", sa.String(40), nullable=False),
        sa.UniqueConstraint("provider", "subject_hash", "legacy_user_id", name="uq_principal_conflict"))
    for table in (principals, providers, conflicts):
        table.create(bind, checkfirst=True)


def downgrade():
    bind = op.get_bind()
    for table in ("shared_principals", "principal_providers", "principal_conflicts"):
        if sa.inspect(bind).has_table(table) and bind.scalar(sa.text(f"SELECT count(*) FROM {table}")):
            raise RuntimeError("Disable issuance and preserve principal history; populated downgrade refused")
    for table in ("principal_conflicts", "principal_providers", "shared_principals"):
        if sa.inspect(bind).has_table(table):
            op.drop_table(table)
