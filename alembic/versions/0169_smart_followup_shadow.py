"""Shadow facts for the D39 second same-day contact (ALR-12 phase 2).

Extends only the raw/monthly analysis stage constraints with
``followup_shadow_candidate`` and ``followup_shadow_suppressed``. Nothing is
sent: the facts record when the approved follow-up would have been due.
"""
from alembic import op
import sqlalchemy as sa

revision = "0169_smart_followup_shadow"
down_revision = "0168_smart_analysis_situation"
branch_labels = None
depends_on = None

OLD = ("'reserved', 'in_flight', 'provider_accepted', 'client_posted_unverified', 'confirmed_not_displayed', "
       "'outcome_unknown', 'cancelled', 'expired', 'definite_failure', 'shadow_candidate', 'shadow_suppressed', "
       "'client_reported_open', 'verified_study_after_attempt', 'verified_study_after_report', "
       "'study_day_after_attempt', 'study_day_after_report', 'contact_study_24h', 'study_unit_24h'")
NEW = "'followup_shadow_candidate', 'followup_shadow_suppressed'"
TABLES = {"smart_reminder_analysis_events": OLD,
          "smart_reminder_analysis_monthly": OLD + ", 'shadow_reserved', 'shadow_refused'"}


def _stages(table, values):
    with op.batch_alter_table(table) as batch:
        name = op.f("ck_" + table + "_stage")
        batch.drop_constraint(name, type_="check")
        batch.create_check_constraint(name, "stage IN (" + values + ")")


def upgrade():
    for table, old in TABLES.items():
        _stages(table, old + ", " + NEW)


def downgrade():
    for table in TABLES:
        if op.get_bind().execute(sa.text(f"SELECT 1 FROM {table} WHERE stage IN (" + NEW + ") LIMIT 1")).first():
            raise RuntimeError("Refusing populated follow-up shadow downgrade; preserve observed facts")
    for table, old in TABLES.items():
        _stages(table, old)
