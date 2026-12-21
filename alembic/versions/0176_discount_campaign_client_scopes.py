"""Optional display, notice and checkout client scopes on discount campaigns (§6.3).

Three additive nullable columns, no backfill. NULL keeps today's behaviour
(every client; legacy Android-first notice with Telegram fallback). A set
value is a canonical subset of telegram, pwa and android: display = where
the promotional offer block appears (Кўрсатиш), notice = where the offer
notice is delivered with no fallback (Хабар бериш), checkout = where the
discounted price is quoted and accepted (Фойдаланиш). Desktop and new
clients are never included by a set value; Play never opens checkout.
"""
from alembic import op
import sqlalchemy as sa

revision = "0176_discount_campaign_client_scopes"
down_revision = "0175_admin_pwa_outbound_destination_claims"
branch_labels = None
depends_on = None

TABLE = "discount_campaigns"
SUBSETS = ("'telegram', 'pwa', 'android', 'telegram,pwa', 'telegram,android', "
           "'pwa,android', 'telegram,pwa,android'")
COLUMNS = ("display_clients", "checkout_clients", "notify_destinations")


def upgrade():
    bind = op.get_bind()
    existing = {column["name"] for column in sa.inspect(bind).get_columns(TABLE)}
    for name in COLUMNS:
        if name not in existing:
            op.add_column(TABLE, sa.Column(name, sa.String(length=32), nullable=True))
    if bind.dialect.name != "sqlite":
        for name in COLUMNS:
            op.create_check_constraint(f"ck_discount_campaigns_{name}", TABLE,
                                       f"{name} IS NULL OR {name} IN ({SUBSETS})")


def downgrade():
    if op.get_bind().dialect.name != "sqlite":
        for name in COLUMNS:
            op.drop_constraint(f"ck_discount_campaigns_{name}", TABLE, type_="check")
    for name in COLUMNS:
        op.drop_column(TABLE, name)
