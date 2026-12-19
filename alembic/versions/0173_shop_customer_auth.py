"""Purpose-isolated, single-use Shop customer codes and account-only sessions."""
from alembic import op
import sqlalchemy as sa

revision = "0173_shop_customer_auth"
down_revision = "0172_shared_principals"
branch_labels = None
depends_on = None


def upgrade():
    metadata = sa.MetaData()
    sa.Table("shared_principals", metadata, sa.Column("id", sa.String(36), primary_key=True))
    sessions = sa.Table("customer_account_sessions", metadata,
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column("principal_id", sa.String(36), sa.ForeignKey("shared_principals.id", ondelete="RESTRICT"), index=True),
        sa.Column("epoch", sa.Integer, nullable=False), sa.Column("method", sa.String(32), nullable=False),
        sa.Column("auth_time", sa.Integer, nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)))
    codes = sa.Table("customer_authorization_codes", metadata,
        sa.Column("code_hash", sa.String(64), primary_key=True),
        sa.Column("principal_id", sa.String(36), sa.ForeignKey("shared_principals.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("session_hash", sa.String(64), sa.ForeignKey("customer_account_sessions.token_hash", ondelete="RESTRICT"), nullable=False),
        sa.Column("client_id", sa.String(128), nullable=False),
        sa.Column("redirect_uri", sa.String(2048), nullable=False),
        sa.Column("challenge", sa.String(43), nullable=False),
        sa.Column("state", sa.String(256), nullable=False), sa.Column("nonce", sa.String(256), nullable=False),
        sa.Column("epoch", sa.Integer, nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True)))
    attempts = sa.Table("customer_login_attempts", metadata,
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("browser_hash", sa.String(64), nullable=False),
        sa.Column("provider", sa.String(16), nullable=False),
        sa.Column("authorization_json", sa.Text, nullable=False),
        sa.Column("expected_principal_id", sa.String(36)),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True)),
        sa.Column("telegram_id", sa.String(32)), sa.Column("return_hash", sa.String(64)))
    for table in (sessions, codes, attempts):
        table.create(op.get_bind(), checkfirst=True)


def downgrade():
    # Retain consumed records during rollback. An empty QA database may reverse.
    for table in ("customer_login_attempts", "customer_authorization_codes", "customer_account_sessions"):
        if op.get_bind().scalar(sa.text(f"SELECT count(*) FROM {table}")):
            raise RuntimeError("Stop issuance; preserve customer auth history before rollback")
    for table in ("customer_login_attempts", "customer_authorization_codes", "customer_account_sessions"):
        op.drop_table(table)
