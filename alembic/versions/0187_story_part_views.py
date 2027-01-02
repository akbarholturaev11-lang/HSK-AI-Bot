"""Lenta: what a learner did with every video that was on the screen.

One new table. It starts with the parts that were started before it existed: one
watched to its end was watched whole, and of the others nothing more is known than
that the learner left them. ``story_part_progress`` holds a few hundred short rows,
so reading it takes milliseconds; its own rows stay as they are, and the daily
limit keeps counting them alone.
"""
from alembic import op
import sqlalchemy as sa

revision = "0187_story_part_views"
down_revision = "0186_ad_view_offer_action"
branch_labels = None
depends_on = None

TABLE = "story_part_views"


def _set_lock_timeout(value: str) -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute(sa.text(f"SET LOCAL lock_timeout = {value}"))


def upgrade():
    _set_lock_timeout("'5s'")
    if not sa.inspect(op.get_bind()).has_table(TABLE):  # QA runners create the latest metadata first
        op.create_table(
            TABLE,
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"),
                      primary_key=True, autoincrement=False),
            sa.Column("series", sa.String(32), primary_key=True),
            sa.Column("part", sa.SmallInteger(), primary_key=True, autoincrement=False),
            sa.Column("share", sa.SmallInteger(), nullable=False),
            sa.Column("place", sa.SmallInteger(), nullable=True),
            sa.Column("passed", sa.SmallInteger(), nullable=False),
            sa.Column("seen_at", sa.DateTime(timezone=True), nullable=False),
            # op.f: the final name, not re-prefixed by the metadata naming convention.
            sa.CheckConstraint("part > 0", name=op.f("ck_story_part_views_part")),
            sa.CheckConstraint("share BETWEEN 0 AND 100", name=op.f("ck_story_part_views_share")),
        )
    op.execute(sa.text(
        f"INSERT INTO {TABLE} (user_id, series, part, share, place, passed, seen_at) "
        "SELECT user_id, series, part, CASE WHEN finished_at IS NULL THEN 0 ELSE 100 END, NULL, 0, "
        "COALESCE(finished_at, started_at) FROM story_part_progress AS old WHERE NOT EXISTS ("
        f"SELECT 1 FROM {TABLE} AS known WHERE known.user_id = old.user_id "
        "AND known.series = old.series AND known.part = old.part)"))
    # Later migrations of the same transaction keep the server's own limit.
    _set_lock_timeout("DEFAULT")


def downgrade():
    """Forgets how much of a video was watched; what was started and finished stays."""
    _set_lock_timeout("'5s'")
    op.drop_table(TABLE)
    _set_lock_timeout("DEFAULT")
