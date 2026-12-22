"""Course friends: one row per pair of learners, the Friends switch, the age rule.

A new empty table, one ``course_miniapp_profiles`` column with a constant
default and two empty ``users`` columns, so no existing row is read or
rewritten. This needs a short lock on ``users``; ``lock_timeout`` makes the migration fail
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
AGE = (("age_checked_at", sa.DateTime(timezone=True)), ("child_until", sa.Date()))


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
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("users")}
    for name, kind in AGE:
        if name not in columns:
            op.add_column("users", sa.Column(name, kind, nullable=True))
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
    # 1970-01-01 only says that a grown-up's age is known (`learner_age.GROWN_UP`).
    if bind.scalar(sa.text("SELECT 1 FROM users WHERE child_until > '1970-01-01' LIMIT 1")):
        raise RuntimeError("Refusing to forget which learners the age rule protects")
    for name, _kind in AGE:
        op.drop_column("users", name)
    op.drop_column(PROFILES, "friends_enabled")
    op.drop_table(TABLE)
    _set_lock_timeout("DEFAULT")
