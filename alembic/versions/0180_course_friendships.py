"""Course friends: one row per pair of learners, and the Friends switch.

A new empty table and one ``course_miniapp_profiles`` column with a constant
default, so no existing row is read or rewritten. Creating the foreign keys
needs a short lock on ``users``; ``lock_timeout`` makes the migration fail
cleanly instead of queueing every sign-in behind a long transaction.

The feature stays closed: ``COURSE_FRIENDS_ENABLED`` is off by default.
"""
from alembic import op
import sqlalchemy as sa

revision = "0180_course_friendships"
down_revision = "0179_portfolio_category_and_owner_time"
branch_labels = None
depends_on = None

TABLE = "course_friendships"
PROFILES = "course_miniapp_profiles"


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
        sa.Column("requested_by_id", sa.Integer(), nullable=True),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source", sa.String(8), nullable=True),
        *[sa.Column(name, sa.DateTime(timezone=True), nullable=True)
          for name in ("declined_at", "accepted_at", "low_blocked_at", "high_blocked_at")],
        *[sa.Column(name, sa.DateTime(timezone=True), nullable=False) for name in ("created_at", "updated_at")],
        sa.UniqueConstraint("user_low_id", "user_high_id", name="uq_course_friendships_pair"),
        # op.f: the final name, not re-prefixed by the metadata naming convention.
        sa.CheckConstraint("user_low_id < user_high_id", name=op.f("ck_course_friendships_pair_order")),
        sa.CheckConstraint("status IN ('pending', 'friends', 'ended')", name=op.f("ck_course_friendships_status")),
        sa.CheckConstraint(
            "requested_by_id IS NULL OR requested_by_id = user_low_id OR requested_by_id = user_high_id",
            name=op.f("ck_course_friendships_requester")),
        sa.CheckConstraint(
            "(status = 'ended') OR (requested_by_id IS NOT NULL AND requested_at IS NOT NULL)",
            name=op.f("ck_course_friendships_request")),
        sa.CheckConstraint("status <> 'friends' OR accepted_at IS NOT NULL",
                           name=op.f("ck_course_friendships_accepted")),
    )
    op.create_index("ix_course_friendships_user_high_id", TABLE, ["user_high_id"])
    # Like 0171: tolerate QA runners that create the latest metadata first.
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns(PROFILES)}
    if "friends_enabled" not in columns:
        op.add_column(PROFILES, sa.Column("friends_enabled", sa.Boolean(), nullable=False, server_default=sa.true()))
    # Later migrations of the same transaction keep the server's own limit.
    _set_lock_timeout("DEFAULT")


def downgrade():
    bind = op.get_bind()
    _set_lock_timeout("'5s'")
    if bind.dialect.name == "postgresql":
        # No friendship may appear between the emptiness check and DROP.
        op.execute(sa.text(f"LOCK TABLE {TABLE} IN ACCESS EXCLUSIVE MODE"))
    if bind.scalar(sa.text(f"SELECT 1 FROM {TABLE} LIMIT 1")):
        raise RuntimeError("Refusing populated course friendships downgrade; it would delete learners' friends")
    op.drop_column(PROFILES, "friends_enabled")
    op.drop_table(TABLE)
    _set_lock_timeout("DEFAULT")
