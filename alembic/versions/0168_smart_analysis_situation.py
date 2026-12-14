"""Anonymous monthly Smart analysis facts by copy situation (ALR-12b).

A sibling of ``smart_reminder_analysis_monthly`` (month x stage x channel),
which stays unchanged: changing its primary key would break the upsert of
the instance still serving during a rolling deploy. Only delivered attempts
and job-level study outcomes are split by situation. The situation is the
prefix of the job's stored ``content_key`` (``none`` for Admin custom or
default text). Existing raw facts (kept 90 days, D21) are backfilled; older
months keep only their totals.
"""
from datetime import timezone
import re

from alembic import op
import sqlalchemy as sa

revision = "0168_smart_analysis_situation"
down_revision = "0167_course_ad_view_client"
branch_labels = None
depends_on = None

TABLE = "smart_reminder_analysis_situation_monthly"
SITUATIONS = ("none", "daily", "streak", "comeback", "long_break", "review", "slipping", "habit")
STAGES = ("provider_accepted", "client_posted_unverified", "study_day_after_attempt", "contact_study_24h")
CHANNELS = ("telegram", "android", "pwa")
# Frozen copy of smart_reminder_messages.POOLS at this revision.
POOLS = {"daily": 8, "streak": 6, "comeback": 8, "long_break": 10, "review": 6, "slipping": 6, "habit": 8}
KEY = re.compile(r"(daily|streak|comeback|long_break|review|slipping|habit)\.v([1-9][0-9]?)")


def _in(column, values):
    return f"{column} IN (" + ", ".join(repr(v) for v in values) + ")"


def _situation(key):
    match = KEY.fullmatch(key) if isinstance(key, str) else None
    return match.group(1) if match and int(match.group(2)) <= POOLS[match.group(1)] else "none"


def upgrade():
    op.create_table(
        TABLE,
        sa.Column("month", sa.Date(), nullable=False),
        sa.Column("situation", sa.String(16), nullable=False),
        sa.Column("stage", sa.String(32), nullable=False),
        sa.Column("channel", sa.String(16), nullable=False),
        sa.Column("fact_count", sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint("month", "situation", "stage", "channel", name=op.f(f"pk_{TABLE}")),
        sa.CheckConstraint(_in("situation", SITUATIONS), name=op.f(f"ck_{TABLE}_situation")),
        sa.CheckConstraint(_in("stage", STAGES), name=op.f(f"ck_{TABLE}_stage")),
        sa.CheckConstraint(_in("channel", CHANNELS), name=op.f(f"ck_{TABLE}_channel")),
        sa.CheckConstraint("fact_count >= 0", name=op.f(f"ck_{TABLE}_fact_count")),
    )
    events = sa.table("smart_reminder_analysis_events", sa.column("job_id", sa.String),
                      sa.column("stage", sa.String), sa.column("channel", sa.String),
                      sa.column("occurred_at", sa.DateTime(timezone=True)))
    jobs = sa.table("smart_reminder_jobs", sa.column("id", sa.String), sa.column("content_key", sa.String))
    rows = op.get_bind().execute(sa.select(events.c.occurred_at, events.c.stage, events.c.channel,
        jobs.c.content_key).select_from(events.join(jobs, jobs.c.id == events.c.job_id))
        .where(events.c.stage.in_(STAGES), events.c.channel.in_(CHANNELS)))
    buckets = {}
    for occurred_at, stage, channel, content_key in rows:
        at = occurred_at if occurred_at.tzinfo is None else occurred_at.astimezone(timezone.utc)
        key = (at.date().replace(day=1), _situation(content_key), stage, channel)
        buckets[key] = buckets.get(key, 0) + 1
    if buckets:
        op.bulk_insert(sa.table(TABLE, sa.column("month", sa.Date), sa.column("situation", sa.String),
            sa.column("stage", sa.String), sa.column("channel", sa.String), sa.column("fact_count", sa.BigInteger)),
            [{"month": m, "situation": s, "stage": st, "channel": c, "fact_count": n}
             for (m, s, st, c), n in sorted(buckets.items())])


def downgrade():
    if op.get_bind().execute(sa.text(f"SELECT 1 FROM {TABLE} LIMIT 1")).first():
        raise RuntimeError("Refusing populated Smart situation analysis downgrade; preserve the readout history")
    op.drop_table(TABLE)
