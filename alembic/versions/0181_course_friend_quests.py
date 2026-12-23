"""Friend quests: one row per pair and week, and two switches of the learner.

A new empty table and two ``course_miniapp_profiles`` columns with a constant
default, so no existing row is read or rewritten. ``lock_timeout`` makes the
migration fail cleanly instead of queueing learners behind a long transaction.

The feature stays closed until both Quests and Friends are open.
"""
from alembic import op
import sqlalchemy as sa

revision = "0181_course_friend_quests"
down_revision = "0180_course_friendships"
branch_labels = None
depends_on = None

TABLE = "course_friend_quests"
PROFILES = "course_miniapp_profiles"
SWITCHES = ("friend_quests_enabled", "friend_reminders_enabled")


def _set_lock_timeout(value: str) -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute(sa.text(f"SET LOCAL lock_timeout = {value}"))


def upgrade():
    _set_lock_timeout("'5s'")
    op.create_table(
        TABLE,
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_low_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_high_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(8), nullable=False),
        sa.Column("offered_by_id", sa.Integer(), nullable=False),
        sa.Column("offered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("declined_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("goal", sa.Integer(), nullable=True),
        sa.Column("low_nudged_on", sa.Date(), nullable=True),
        sa.Column("high_nudged_on", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_low_id", "user_high_id", "ends_at", name="uq_course_friend_quests_week"),
        # op.f: the final name, not re-prefixed by the metadata naming convention.
        sa.CheckConstraint("user_low_id < user_high_id", name=op.f("ck_course_friend_quests_pair_order")),
        sa.CheckConstraint("status IN ('offered', 'active', 'declined', 'ended')",
                           name=op.f("ck_course_friend_quests_status")),
        sa.CheckConstraint("offered_by_id = user_low_id OR offered_by_id = user_high_id",
                           name=op.f("ck_course_friend_quests_sender")),
        sa.CheckConstraint("status <> 'active' OR (accepted_at IS NOT NULL AND goal > 0)",
                           name=op.f("ck_course_friend_quests_started")),
    )
    op.create_index("ix_course_friend_quests_user_high_id", TABLE, ["user_high_id"])
    # Like 0171: tolerate QA runners that create the latest metadata first.
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns(PROFILES)}
    for name in SWITCHES:
        if name not in columns:
            op.add_column(PROFILES, sa.Column(name, sa.Boolean(), nullable=False, server_default=sa.true()))
    # Later migrations of the same transaction keep the server's own limit.
    _set_lock_timeout("DEFAULT")


def downgrade():
    """Drops only weeks, which end by themselves; friendships are in 0180."""
    _set_lock_timeout("'5s'")
    for name in SWITCHES:
        op.drop_column(PROFILES, name)
    op.drop_table(TABLE)
    _set_lock_timeout("DEFAULT")
