"""Add optional PWA signup campaign source (disabled by default)."""
from alembic import op
import sqlalchemy as sa

revision = "0166_pwa_signup_source"
down_revision = "0165_feedback_submitted_platform"
branch_labels = None
depends_on = None


def upgrade():
    for table in ("users", "desktop_link_requests"):
        cols = {col["name"] for col in sa.inspect(op.get_bind()).get_columns(table)}
        if "signup_declared_source" not in cols:
            op.add_column(table, sa.Column("signup_declared_source", sa.String(24), nullable=True))


def downgrade():
    for table in ("desktop_link_requests", "users"):
        cols = {col["name"] for col in sa.inspect(op.get_bind()).get_columns(table)}
        if "signup_declared_source" in cols:
            op.drop_column(table, "signup_declared_source")
