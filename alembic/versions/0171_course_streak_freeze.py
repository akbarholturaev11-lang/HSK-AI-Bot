"""Streak freezes on the course profile (ALR-05 + ALR-10).

Two columns on ``course_miniapp_profiles``:

- ``streak_freezes``: the learner's reserve, 0 to 2, used one per missed day
  by the award that resumes the streak.
- ``streak_freeze_state``: a tiny JSON object with the recent days a freeze
  or a Pro repair covered (for the week row), the month of the last repair,
  the last broken streak (for the 48-hour repair window) and the last path
  chest opened. It is not a log: it keeps two weeks of days at most and is
  removed with the profile row.
"""
from alembic import op
import sqlalchemy as sa

revision = "0171_course_streak_freeze"
down_revision = "0170_course_moment_state"
branch_labels = None
depends_on = None


TABLE = "course_miniapp_profiles"
FREEZE_CHECK = "streak_freezes >= 0 AND streak_freezes <= 2"


def upgrade():
    bind = op.get_bind()
    # Like 0154: tolerate QA runners that create the latest metadata first.
    columns = {column["name"] for column in sa.inspect(bind).get_columns(TABLE)}
    if "streak_freezes" not in columns:
        op.add_column(TABLE, sa.Column("streak_freezes", sa.Integer(), nullable=False, server_default="0"))
    if "streak_freeze_state" not in columns:
        op.add_column(TABLE, sa.Column("streak_freeze_state", sa.Text(), nullable=True))
    if bind.dialect.name != "sqlite":
        existing = sa.inspect(bind).get_check_constraints(TABLE)
        if not any("streak_freezes" in str(check.get("sqltext") or "").lower() for check in existing):
            op.create_check_constraint(op.f("ck_course_miniapp_profiles_streak_freezes"), TABLE, FREEZE_CHECK)


def downgrade():
    if op.get_bind().dialect.name != "sqlite":
        op.drop_constraint(op.f("ck_course_miniapp_profiles_streak_freezes"), TABLE, type_="check")
    op.drop_column(TABLE, "streak_freeze_state")
    op.drop_column(TABLE, "streak_freezes")
