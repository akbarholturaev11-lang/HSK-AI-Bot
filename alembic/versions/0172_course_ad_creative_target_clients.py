"""Optional 3-leaf platform mask on course_ad_creatives (§6.2.3 / C10).

Additive and nullable: PostgreSQL adds the column without rewriting the table.
No backfill: existing rows stay NULL and retain historical effective placement
behavior. An explicit empty string ('') serves nowhere; non-empty values are
restricted to canonical subsets of miniapp, pwa, and android (never desktop).
"""
from alembic import op
import sqlalchemy as sa

revision = "0172_course_ad_creative_target_clients"
down_revision = "0171_course_streak_freeze"
branch_labels = None
depends_on = None

TABLE = "course_ad_creatives"
CONSTRAINT = "ck_course_ad_creatives_target_clients"
TARGET_CLIENTS_CHECK = (
    "target_clients IS NULL OR target_clients IN ("
    "'', 'miniapp', 'pwa', 'android', "
    "'miniapp,pwa', 'miniapp,android', 'pwa,android', 'miniapp,pwa,android'"
    ")"
)


def upgrade():
    bind = op.get_bind()
    columns = {column["name"] for column in sa.inspect(bind).get_columns(TABLE)}
    if "target_clients" not in columns:
        op.add_column(TABLE, sa.Column("target_clients", sa.String(length=32), nullable=True))
    if bind.dialect.name != "sqlite":
        existing = sa.inspect(bind).get_check_constraints(TABLE)
        if not any("target_clients" in str(check.get("sqltext") or "").lower() for check in existing):
            op.create_check_constraint(op.f(CONSTRAINT), TABLE, TARGET_CLIENTS_CHECK)


def downgrade():
    if op.get_bind().dialect.name != "sqlite":
        op.drop_constraint(op.f(CONSTRAINT), TABLE, type_="check")
    op.drop_column(TABLE, "target_clients")
