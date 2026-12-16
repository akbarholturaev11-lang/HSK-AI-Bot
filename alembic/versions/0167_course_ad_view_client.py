"""Record the server-verified platform of each course ad view (NXT-019).

Additive and nullable: PostgreSQL adds the column without rewriting the
table. No backfill; earlier rows keep NULL and are reported as unknown.
The existing created_at index already serves the bounded Admin summary.
"""
from alembic import op
import sqlalchemy as sa

revision = "0167_course_ad_view_client"
down_revision = "0166_course_word_review_daily"
branch_labels = None
depends_on = None

TABLE = "course_ad_views"


def upgrade():
    bind = op.get_bind()
    # Isolated QA runners may create the latest metadata, then replay from an
    # older stamp. Production receives the missing column.
    if "client" not in {column["name"] for column in sa.inspect(bind).get_columns(TABLE)}:
        op.add_column(TABLE, sa.Column("client", sa.String(length=16), nullable=True))


def downgrade():
    op.drop_column(TABLE, "client")
