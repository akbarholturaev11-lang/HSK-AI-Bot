"""One-time external claim reference on personal discount campaigns (§11.3).

A Premium QR code printed by HSK AI Shop becomes, on its single verified
claim, one personal ``discount_campaigns`` row for the claiming account. The
nullable ``external_claim_ref`` holds ``shopqr:`` plus a SHA-256 of the
Shop's opaque code id (never the code itself); the unique index makes the
claim atomic across devices, retries and concurrent requests. Existing rows
stay NULL and unaffected (NULLs never collide).
"""
from alembic import op
import sqlalchemy as sa

revision = "0178_discount_campaign_external_claim_ref"
down_revision = "0177_admin_pwa_authority"
branch_labels = None
depends_on = None

TABLE = "discount_campaigns"
COLUMN = "external_claim_ref"
INDEX = "uq_discount_campaigns_external_claim_ref"


def upgrade():
    bind = op.get_bind()
    existing = {column["name"] for column in sa.inspect(bind).get_columns(TABLE)}
    if COLUMN not in existing:
        op.add_column(TABLE, sa.Column(COLUMN, sa.String(length=80), nullable=True))
    indexes = {index["name"] for index in sa.inspect(bind).get_indexes(TABLE)}
    if INDEX not in indexes:
        op.create_index(INDEX, TABLE, [COLUMN], unique=True)


def downgrade():
    op.drop_index(INDEX, table_name=TABLE)
    op.drop_column(TABLE, COLUMN)
