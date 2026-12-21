"""Expense category and owner hours on the owner ledger (§9.3, NXT-020).

Two nullable columns on ``portfolio_transactions``, no backfill:
``expense_category`` (fixed / variable / acquisition / investment) for manual
expenses, NULL meaning not categorized; ``hours`` for the non-cash owner time
entries (``transaction_type = 'time'``, source ``owner_time``). Money totals
filter by ``profit`` / ``expense`` and never include time entries.
"""
from alembic import op
import sqlalchemy as sa

revision = "0179_portfolio_category_and_owner_time"
down_revision = "0178_discount_campaign_external_claim_ref"
branch_labels = None
depends_on = None

TABLE = "portfolio_transactions"
CATEGORY_CHECK = f"ck_{TABLE}_expense_category"
HOURS_CHECK = f"ck_{TABLE}_hours"


def upgrade():
    bind = op.get_bind()
    existing = {column["name"] for column in sa.inspect(bind).get_columns(TABLE)}
    if "expense_category" not in existing:
        op.add_column(TABLE, sa.Column("expense_category", sa.String(length=16), nullable=True))
    if "hours" not in existing:
        op.add_column(TABLE, sa.Column("hours", sa.Numeric(6, 2), nullable=True))
    if bind.dialect.name != "sqlite":
        checks = {c["name"] for c in sa.inspect(bind).get_check_constraints(TABLE)}
        # op.f: the final name, not re-prefixed by the metadata naming convention.
        if CATEGORY_CHECK not in checks:
            op.create_check_constraint(op.f(CATEGORY_CHECK), TABLE,
                "expense_category IS NULL OR expense_category IN ('fixed', 'variable', 'acquisition', 'investment')")
        if HOURS_CHECK not in checks:
            op.create_check_constraint(op.f(HOURS_CHECK), TABLE, "hours IS NULL OR (hours > 0 AND hours <= 168)")


def downgrade():
    bind = op.get_bind()
    if bind.dialect.name != "sqlite":
        checks = {c["name"] for c in sa.inspect(bind).get_check_constraints(TABLE)}
        for name in (HOURS_CHECK, CATEGORY_CHECK):
            if name in checks:
                op.drop_constraint(op.f(name), TABLE, type_="check")
    # Owner time rows exist only with the hours column; drop them with it so
    # the older code never reads a non-cash row as money.
    op.execute(sa.text("DELETE FROM portfolio_transactions WHERE transaction_type = 'time'"))
    existing = {column["name"] for column in sa.inspect(bind).get_columns(TABLE)}
    for name in ("hours", "expense_category"):
        if name in existing:
            op.drop_column(TABLE, name)
