"""Add the empty Admin PWA owner-authority record (A / §3.1.1).

No grant, enrollment, runtime policy change, or backfill follows from the DDL.
"""

from alembic import op
import sqlalchemy as sa


revision = "0177_admin_pwa_authority"
down_revision = "0176_discount_campaign_client_scopes"
branch_labels = None
depends_on = None

TABLE = "admin_pwa_authorities"


def upgrade():
    op.create_table(
        TABLE,
        sa.Column("user_id", sa.Integer(), nullable=False, autoincrement=False),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("granted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("granted_by_user_id", sa.Integer(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoke_reason", sa.String(200), nullable=True),
        sa.PrimaryKeyConstraint("user_id", name=op.f(f"pk_{TABLE}")),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], ondelete="RESTRICT", name=op.f(f"fk_{TABLE}_user_id_users"),
        ),
        sa.ForeignKeyConstraint(
            ["granted_by_user_id"], ["users.id"], ondelete="RESTRICT",
            name=op.f(f"fk_{TABLE}_granted_by_user_id_users"),
        ),
        sa.CheckConstraint("role = 'owner'", name=op.f(f"ck_{TABLE}_owner_only")),
        sa.CheckConstraint(
            "revoked_at IS NULL OR revoked_at >= granted_at",
            name=op.f(f"ck_{TABLE}_revoked_after_grant"),
        ),
        sa.CheckConstraint(
            "revoke_reason IS NULL OR (revoked_at IS NOT NULL AND length(revoke_reason) <= 200)",
            name=op.f(f"ck_{TABLE}_bounded_revocation_reason"),
        ),
    )


def downgrade():
    if op.get_context().as_sql:
        raise RuntimeError("Owner authority downgrade requires a verified empty table")
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        # Keep a pending grant from appearing between the emptiness check and DROP.
        bind.execute(sa.text("SET LOCAL lock_timeout = '5000'"))
        bind.execute(sa.text(f"LOCK TABLE {TABLE} IN ACCESS EXCLUSIVE MODE"))
    if bind.scalar(sa.text(f"SELECT 1 FROM {TABLE} LIMIT 1")):
        raise RuntimeError("Refusing populated Admin PWA authority downgrade; preserve grant history")
    op.drop_table(TABLE)
