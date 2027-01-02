"""ONE-TIME schema setup for a separate, empty Railway Universal QA project.

NEVER run this against production or the old staging project. This does not
import, clone, read or copy any learner data from anywhere. It first creates
an empty schema from the current ORM models, stamps the historical baseline
only on the NEW empty QA DB, then executes reviewed post-baseline migrations and checks the head.

The historical Alembic base cannot create all course tables from scratch.
This explicitly isolated QA path is not a replacement for a production
migration. On any failure, quarantine DB for manual inspection; no retry
against partially initialized schema.
"""
from __future__ import annotations

import asyncio
import os

from sqlalchemy.engine import make_url

QA_PROJECT_ID = "adfa0e91-0905-4cf6-82cb-ddcc806fa3c3"
QA_ENVIRONMENT_ID = "3fcae398-1bca-4162-b839-57875ac20bc6"
QA_SERVICE_ID = "a56e0543-d4b3-44dd-a080-eb5c93174756"
QA_ENVIRONMENT = "qa"
QA_HOST = "postgres.railway.internal"
QA_DATABASE = "railway"
EXPECTED_BASELINE = "0102_payment_review_preview"
EXPECTED_HEAD = "0187_story_part_views"
# These reviewed migrations create tables unconditionally. Defer their DDL
# until after the empty ORM baseline is stamped; never precreate and then skip
# their migrations. This list is reviewed alongside EXPECTED_HEAD.
MIGRATION_CREATED_TABLES = frozenset({
    "smart_reminder_baseline_members", "smart_reminder_baseline_totals",
    "smart_reminder_analysis_events", "smart_reminder_analysis_monthly",
    "smart_reminder_analysis_situation_monthly",
    "smart_reminder_analysis_checkpoints",
    "smart_reminder_reservation_observations",
    "smart_reminder_android_grants",
    "smart_reminder_rollout",
    "lava_invoices", "lava_webhook_events", "pwa_exit_offers",
    "smart_reminder_routing",
    "smart_reminder_mutations",
    "smart_reminder_preferences", "smart_reminder_consents",
    "smart_reminder_capabilities", "smart_reminder_jobs", "smart_reminder_attempts",
    "admin_pwa_outbound_jobs", "admin_pwa_outbound_recipients", "admin_pwa_outbound_events", "admin_pwa_outbound_destination_claims", "admin_pwa_authorities", "admin_pwa_payout_proofs", "admin_pwa_campaign_assets",
    "public_site_traffic_daily", "admin_pwa_sessions", "admin_pwa_approvals",
    "admin_pwa_oauth_attempts", "admin_pwa_enrollment_grants",
    "admin_pwa_credentials", "admin_pwa_registration_challenges",
    "admin_pwa_authentication_challenges", "admin_pwa_step_ups",
    "admin_pwa_payment_reviews", "admin_pwa_payment_outbox",
    "admin_pwa_mcp_access_grants",
    "admin_pwa_mcp_authorizations",
    "admin_pwa_native_reports",
    "admin_pwa_inbox_triage", "admin_pwa_inbox_triage_audit",
    "admin_pwa_push_subscriptions", "admin_pwa_push_outbox", "admin_pwa_command_audit",
    "learner_pwa_push_subscriptions", "learner_pwa_push_outbox",
    "admin_pwa_mcp_audit", "admin_pwa_mcp_quotas",
    "diagnostic_incidents", "diagnostic_receipts",
    "course_adaptive_plans", "course_exercise_receipts", "course_word_review_daily",
    "course_friendships", "course_friend_quests", "story_part_progress", "story_part_views", "user_words",
    "shared_principals", "principal_providers", "principal_conflicts",
    "customer_account_sessions", "customer_authorization_codes", "customer_login_attempts",
})


def _registered_model_metadata():
    from app.db import models  # noqa: F401
    from app.db.base import Base
    # Normal startup registers this through app.main. The isolated initializer
    # must also register it without importing the HTTP app or creating a bot.
    from app.db.models.notification_template import NotificationTemplate  # noqa: F401

    return Base.metadata


def validate_target(env: dict[str, str]) -> None:
    if env.get("RAILWAY_PROJECT_ID") != QA_PROJECT_ID:
        raise RuntimeError("standalone_qa_wrong_project")
    if env.get("RAILWAY_ENVIRONMENT_NAME") != QA_ENVIRONMENT:
        raise RuntimeError("standalone_qa_wrong_environment")
    if env.get("RAILWAY_ENVIRONMENT_ID") != QA_ENVIRONMENT_ID or env.get("RAILWAY_SERVICE_ID") != QA_SERVICE_ID:
        raise RuntimeError("standalone_qa_wrong_operator_binding")
    if env.get("HSK_QA_EMPTY_DB_BOOTSTRAP") != "I_APPROVE_EMPTY_QA_DB":
        raise RuntimeError("standalone_qa_not_approved")
    try:
        parsed = make_url(env.get("DATABASE_URL", ""))
    except Exception as exc:
        raise RuntimeError("standalone_qa_invalid_database") from exc
    if (parsed.host or "").lower() != QA_HOST or parsed.database != QA_DATABASE:
        raise RuntimeError("standalone_qa_database_not_isolated")


async def ensure_database_empty() -> None:
    from sqlalchemy import inspect
    from app.db.session import engine
    async with engine.connect() as connection:
        existing = await connection.run_sync(
            lambda conn: inspect(conn).get_table_names(schema="public")
        )
    if existing:
        raise RuntimeError("standalone_qa_database_not_empty")


async def verify_qa_tables() -> None:
    from sqlalchemy import inspect, text
    from app.db.session import engine
    try:
        async with engine.connect() as con:
            tables = set(await con.run_sync(
                lambda conn: inspect(conn).get_table_names(schema="public")
            ))
            required = set(_registered_model_metadata().tables) | {"alembic_version"}
            if not required.issubset(tables):
                raise RuntimeError("standalone_qa_missing_schema_tables")
            version = (await con.execute(text("SELECT version_num FROM alembic_version"))).scalar()
            if version != EXPECTED_HEAD:
                raise RuntimeError("standalone_qa_bad_schema_revision")
            traffic_columns, traffic_primary_key = await con.run_sync(lambda conn: (
                inspect(conn).get_columns("public_site_traffic_daily", schema="public"),
                inspect(conn).get_pk_constraint("public_site_traffic_daily", schema="public"),
            ))
            if ({column["name"] for column in traffic_columns} != {"visit_day", "source", "visits"}
                    or any(column["nullable"] for column in traffic_columns)
                    or set(traffic_primary_key["constrained_columns"]) != {"visit_day", "source"}):
                raise RuntimeError("standalone_qa_bad_public_traffic_schema")
            for table in ("users", "payments", "referrals", "course_progress",
                          "user_identities", *sorted(MIGRATION_CREATED_TABLES)):
                n = (await con.execute(text(f"SELECT count(*) FROM {table}"))).scalar()
                if table == "smart_reminder_rollout":
                    # 0150 seeds one inert control row, never learner activity.
                    if n != 1:
                        raise RuntimeError("standalone_qa_unexpected_control_state")
                    row = (await con.execute(text(
                        "SELECT id, generation, stage, status FROM smart_reminder_rollout"
                    ))).one()
                    if tuple(row) != (1, 0, 0, "waiting"):
                        raise RuntimeError("standalone_qa_unexpected_control_state")
                elif n != 0:
                    raise RuntimeError("standalone_qa_unexpected_user_rows")
    finally:
        await engine.dispose()


async def _create_empty_orm_schema() -> None:
    # The shared pool must be disposed before Alembic opens another event loop.
    from app.db.session import engine, _ensure_bootstrap_columns, _ensure_bootstrap_indexes
    try:
        await ensure_database_empty()
        metadata = _registered_model_metadata()
        async with engine.begin() as connection:
            await connection.run_sync(lambda conn: metadata.create_all(
                conn, tables=_initial_schema_tables(metadata),
            ))
            await _ensure_bootstrap_columns(connection)
            await _ensure_bootstrap_indexes(connection)
    finally:
        await engine.dispose()


def _initial_schema_tables(metadata):
    # ORM metadata contains the latest index as well as latest columns. An
    # empty baseline must defer the 0127-owned technical index to its migration,
    # without mutating the process-global application metadata.
    from sqlalchemy import MetaData
    baseline = MetaData()
    for table in metadata.tables.values():
        table.to_metadata(baseline)
    messages = baseline.tables.get("messages")
    if messages is not None:
        for index in list(messages.indexes):
            if index.name == "ix_messages_admin_pwa_technical_recent":
                messages.indexes.remove(index)
    return [table for table in baseline.sorted_tables
            if table.name not in MIGRATION_CREATED_TABLES]


def _reviewed_alembic_config():
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    config = Config("alembic.ini")
    if ScriptDirectory.from_config(config).get_heads() != [EXPECTED_HEAD]:
        raise RuntimeError("standalone_qa_unreviewed_schema_head")
    return config


def main() -> None:
    validate_target(dict(os.environ))
    from alembic import command
    cfg = _reviewed_alembic_config()
    asyncio.run(_create_empty_orm_schema())
    # QA ONLY. ORM-created tables model the latest empty schema; migration
    # post-baseline revisions then apply/refuse their actual schema changes.
    command.stamp(cfg, EXPECTED_BASELINE)
    command.upgrade(cfg, "head")
    asyncio.run(verify_qa_tables())
    print("STANDALONE_QA_SCHEMA_PASS; NO_IMPORTED_ROWS; HEAD=" + EXPECTED_HEAD)


if __name__ == "__main__":
    main()
