"""Streak goals after 50 days: 75, 100, 150, 200, 250, 300 and 365.

Only the check on ``streak_target_days`` grows; no row is rewritten. The table has
one row for each learner, so checking them takes milliseconds, and
``lock_timeout`` makes the migration fail cleanly instead of queueing learners
behind a long transaction.

The larger goals are offered only while the streak journey is open.
"""
from alembic import op
import sqlalchemy as sa

revision = "0182_streak_goal_ladder"
down_revision = "0181_course_friend_quests"
branch_labels = None
depends_on = None

TABLE = "course_miniapp_profiles"
NAME = "ck_course_miniapp_profiles_streak_target_days"
BEFORE = "(7, 14, 30, 50)"
AFTER = "(7, 14, 30, 50, 75, 100, 150, 200, 250, 300, 365)"


def _replace(values: str) -> None:
    op.execute(sa.text("SET LOCAL lock_timeout = '5s'"))
    # The constraint can carry another name on a database built from metadata.
    for check in sa.inspect(op.get_bind()).get_check_constraints(TABLE):
        if "streak_target_days" in str(check.get("sqltext") or "").lower():
            op.drop_constraint(op.f(check["name"]), TABLE, type_="check")
    op.execute(sa.text(
        f"ALTER TABLE {TABLE} ADD CONSTRAINT {NAME} "
        f"CHECK (streak_target_days IS NULL OR streak_target_days IN {values})"))


def upgrade():
    if op.get_bind().dialect.name == "postgresql":
        _replace(AFTER)


def downgrade():
    if op.get_bind().dialect.name != "postgresql":
        return
    # A goal the older code does not know becomes the largest one it does.
    op.execute(sa.text(f"UPDATE {TABLE} SET streak_target_days = 50 WHERE streak_target_days > 50"))
    _replace(BEFORE)
