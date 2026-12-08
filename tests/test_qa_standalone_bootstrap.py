"""Never permit the standalone QA initializer to contact arbitrary DBs."""
import importlib.util
from contextlib import asynccontextmanager
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/qa_standalone_bootstrap.py"
spec = importlib.util.spec_from_file_location("qa_standalone_bootstrap", SCRIPT)
mod = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = mod
spec.loader.exec_module(mod)

SAFE = {
    "RAILWAY_PROJECT_ID": mod.QA_PROJECT_ID,
    "RAILWAY_ENVIRONMENT_ID": mod.QA_ENVIRONMENT_ID,
    "RAILWAY_SERVICE_ID": mod.QA_SERVICE_ID,
    "RAILWAY_ENVIRONMENT_NAME": "qa",
    "HSK_QA_EMPTY_DB_BOOTSTRAP": "I_APPROVE_EMPTY_QA_DB",
    "DATABASE_URL": "postgresql+asyncpg://test:dummy@postgres.railway.internal:5432/railway",
}


class StandaloneQAInitializerTests(unittest.TestCase):
    def test_explicit_isolated_project_is_accepted(self):
        mod.validate_target(SAFE)

    def test_all_other_environments_are_rejected(self):
        deltas = [
            {"RAILWAY_PROJECT_ID": "7f737cb9-be6a-45cd-b6b3-8263b41d1cfd"},
            {"RAILWAY_ENVIRONMENT_ID": "other"},
            {"RAILWAY_SERVICE_ID": "other"},
            {"RAILWAY_PROJECT_ID": "82d12023-f6cd-46ce-ad43-b73fcc037027"},
            {"RAILWAY_ENVIRONMENT_NAME": "production"},
            {"RAILWAY_ENVIRONMENT_NAME": "staging"},
            {"HSK_QA_EMPTY_DB_BOOTSTRAP": "false"},
            {"DATABASE_URL": SAFE["DATABASE_URL"].replace("postgres.railway.internal", "production-postgres.railway.internal")},
            {"DATABASE_URL": SAFE["DATABASE_URL"].replace("/railway", "/production")},
            {"DATABASE_URL": "broken"},
        ]
        for delta in deltas:
            with self.subTest(delta=delta), self.assertRaises(RuntimeError):
                mod.validate_target(SAFE | delta)

    def test_only_empty_database_is_initialized(self):
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("standalone_qa_database_not_empty", source)
        self.assertIn("ensure_database_empty()", source)
        self.assertIn("NO_IMPORTED_ROWS", source)
        self.assertNotIn("pg_dump", source)
        self.assertNotIn("DROP DATABASE", source)

    def test_reviewed_head_matches_the_current_single_migration_head(self):
        from alembic.script import ScriptDirectory

        config = mod._reviewed_alembic_config()
        self.assertEqual(ScriptDirectory.from_config(config).get_heads(),
                         [mod.EXPECTED_HEAD])
        self.assertEqual(mod.EXPECTED_BASELINE, "0102_payment_review_preview")
        # This is an explicit reviewed upgrade, not an arbitrary accepted head.
        self.assertEqual(mod.EXPECTED_HEAD, "0166_pwa_signup_source")

    def test_signup_source_migration_preserves_existing_accounts_and_is_reentrant(self):
        import sqlalchemy as sa
        from alembic.migration import MigrationContext
        from alembic.operations import Operations

        path = SCRIPT.parents[1] / "alembic/versions/0166_pwa_signup_source.py"
        migration_spec = importlib.util.spec_from_file_location("qa_signup_source_migration", path)
        migration = importlib.util.module_from_spec(migration_spec)
        migration_spec.loader.exec_module(migration)
        engine = sa.create_engine("sqlite://")
        with engine.begin() as connection:
            for table in ("users", "desktop_link_requests"):
                connection.execute(sa.text(f"CREATE TABLE {table} (id INTEGER PRIMARY KEY)"))
                connection.execute(sa.text(f"INSERT INTO {table} (id) VALUES (1)"))
            with patch.object(migration, "op", Operations(MigrationContext.configure(connection))):
                migration.upgrade()
                migration.upgrade()
                for table in ("users", "desktop_link_requests"):
                    cols = {col["name"]: col for col in sa.inspect(connection).get_columns(table)}
                    self.assertTrue(cols["signup_declared_source"]["nullable"])
                    self.assertIsNone(connection.execute(sa.text(
                        f"SELECT signup_declared_source FROM {table} WHERE id=1")).scalar_one())
                migration.downgrade()
                for table in ("users", "desktop_link_requests"):
                    self.assertEqual(connection.execute(sa.text(f"SELECT id FROM {table}")).scalar_one(), 1)
                    self.assertNotIn("signup_declared_source", {
                        col["name"] for col in sa.inspect(connection).get_columns(table)})
        engine.dispose()

    def test_new_or_multiple_heads_stop_before_any_schema_creation_or_stamp(self):
        for heads in ([], ["0110_unreviewed"], [mod.EXPECTED_HEAD, "other_head"]):
            with self.subTest(heads=heads), \
                 patch.dict(os.environ, SAFE, clear=True), \
                 patch("alembic.script.ScriptDirectory.from_config") as revisions, \
                 patch.object(mod, "_create_empty_orm_schema") as create, \
                 patch("alembic.command.stamp") as stamp, \
                 patch("alembic.command.upgrade") as upgrade:
                revisions.return_value.get_heads.return_value = heads
                with self.assertRaisesRegex(RuntimeError, "unreviewed_schema_head"):
                    mod.main()
                create.assert_not_called()
                stamp.assert_not_called()
                upgrade.assert_not_called()

    def test_all_new_tables_are_deferred_to_their_real_migrations_only(self):
        metadata = mod._registered_model_metadata()
        initial = {table.name for table in mod._initial_schema_tables(metadata)}
        expected = {
            "smart_reminder_baseline_members", "smart_reminder_baseline_totals",
            "smart_reminder_analysis_events", "smart_reminder_analysis_monthly",
            "smart_reminder_analysis_checkpoints",
            "smart_reminder_reservation_observations",
            "smart_reminder_android_grants", "smart_reminder_rollout", "smart_reminder_routing", "smart_reminder_mutations",
            "smart_reminder_preferences", "smart_reminder_consents", "smart_reminder_capabilities",
            "smart_reminder_jobs", "smart_reminder_attempts",
            "admin_pwa_outbound_jobs", "admin_pwa_outbound_recipients", "admin_pwa_outbound_events", "admin_pwa_payout_proofs", "admin_pwa_campaign_assets",
            "public_site_traffic_daily", "admin_pwa_sessions", "admin_pwa_approvals",
            "admin_pwa_oauth_attempts", "admin_pwa_enrollment_grants",
            "admin_pwa_credentials", "admin_pwa_registration_challenges",
            "admin_pwa_authentication_challenges", "admin_pwa_step_ups",
            "admin_pwa_payment_reviews", "admin_pwa_payment_outbox",
            "admin_pwa_mcp_access_grants",
            "admin_pwa_mcp_authorizations",
            "admin_pwa_mcp_audit", "admin_pwa_mcp_quotas",
            "admin_pwa_native_reports", "admin_pwa_inbox_triage", "admin_pwa_inbox_triage_audit",
            "admin_pwa_push_subscriptions", "admin_pwa_push_outbox", "admin_pwa_command_audit",
            "learner_pwa_push_subscriptions", "learner_pwa_push_outbox",
            "lava_invoices", "lava_webhook_events", "pwa_exit_offers",
            "diagnostic_incidents", "diagnostic_receipts",
            "course_adaptive_plans", "course_exercise_receipts",
        }
        self.assertEqual(set(metadata.tables) - initial, expected)
        self.assertIn("user_identities", initial)
        self.assertIn("users", initial)
        self.assertIn("notification_templates", initial)

    def test_initial_tables_never_reference_a_deferred_migration_parent(self):
        metadata = mod._registered_model_metadata()
        initial = mod._initial_schema_tables(metadata)
        dangling = [(table.name, foreign_key.column.table.name)
                    for table in initial for foreign_key in table.foreign_keys
                    if foreign_key.column.table.name in mod.MIGRATION_CREATED_TABLES]
        self.assertEqual(dangling, [], "defer migration-owned children with their parents")

    def test_migration_owned_index_is_deferred_without_mutating_live_metadata(self):
        metadata=mod._registered_model_metadata()
        name='ix_messages_admin_pwa_technical_recent'
        self.assertIn(name,{index.name for index in metadata.tables['messages'].indexes})
        baseline={table.name:table for table in mod._initial_schema_tables(metadata)}
        self.assertNotIn(name,{index.name for index in baseline['messages'].indexes})
        self.assertIn(name,{index.name for index in metadata.tables['messages'].indexes})

    def test_fresh_cli_process_registers_every_orm_model_without_importing_app(self):
        # Shared test-process imports can hide a missing registration: the HTTP
        # app imports NotificationTemplate, but the empty bootstrap must not.
        code = """
import importlib
import pkgutil
import sys
from scripts.qa_standalone_bootstrap import _registered_model_metadata
from app.db import models
metadata = _registered_model_metadata()
registered = set(metadata.tables)
for module in pkgutil.iter_modules(models.__path__):
    importlib.import_module(models.__name__ + '.' + module.name)
assert set(metadata.tables) == registered, sorted(set(metadata.tables) - registered)
assert 'notification_templates' in registered
assert 'app.main' not in sys.modules
"""
        result = subprocess.run(
            [sys.executable, "-c", code], cwd=SCRIPT.parent.parent,
            capture_output=True, text=True, timeout=30,
            env={"PATH": os.defpath, "DATABASE_URL": SAFE["DATABASE_URL"]},
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_local_or_unapproved_targets_are_never_enabled_for_rehearsal(self):
        for database in ("postgresql+asyncpg://test:dummy@127.0.0.1:5432/hsk_critical_test",
                         "postgresql+asyncpg://test:dummy@localhost:5432/railway"):
            with self.subTest(database=database), self.assertRaisesRegex(RuntimeError, "not_isolated"):
                mod.validate_target(SAFE | {"DATABASE_URL": database})


class StandaloneQASchemaSafetyTests(unittest.IsolatedAsyncioTestCase):
    def engine(self, connection):
        @asynccontextmanager
        async def connect():
            yield connection
        return SimpleNamespace(connect=connect, begin=MagicMock(), dispose=AsyncMock())

    async def test_nonempty_database_aborts_before_any_schema_write(self):
        connection = SimpleNamespace(run_sync=AsyncMock(return_value=["existing_table"]))
        engine = self.engine(connection)
        with patch("app.db.session.engine", engine):
            with self.assertRaisesRegex(RuntimeError, "database_not_empty"):
                await mod._create_empty_orm_schema()
        engine.begin.assert_not_called()
        engine.dispose.assert_awaited_once()

    async def test_traffic_schema_and_empty_identity_rows_are_verified(self):
        required = set(mod._registered_model_metadata().tables) | {"alembic_version"}
        columns = [{"name": name, "nullable": False} for name in ("visit_day", "source", "visits")]
        primary = {"constrained_columns": ["visit_day", "source"]}
        for case in ("valid", "missing_table", "missing_notification_table",
                     "bad_columns", "bad_primary_key", "identity_rows", "pwa_rows",
                     "missing_control", "changed_control"):
            with self.subTest(case=case):
                missing = ("public_site_traffic_daily" if case == "missing_table" else
                           "notification_templates" if case == "missing_notification_table" else None)
                tables = required - {missing}
                shape = columns[:-1] if case == "bad_columns" else columns
                key = {"constrained_columns": ["source"]} if case == "bad_primary_key" else primary
                def execute(statement):
                    query = str(statement)
                    if "SELECT id, generation, stage, status" in query:
                        state = (1, 0, 1, "waiting") if case == "changed_control" else (1, 0, 0, "waiting")
                        return SimpleNamespace(one=lambda: state)
                    value = (mod.EXPECTED_HEAD if "version_num" in query else
                             (0 if case == "missing_control" else 1) if "FROM smart_reminder_rollout" in query else
                             1 if ((case == "identity_rows" and "FROM user_identities" in query)
                                   or (case == "pwa_rows" and "FROM admin_pwa_credentials" in query)) else 0)
                    return SimpleNamespace(scalar=lambda: value)
                connection = SimpleNamespace(
                    run_sync=AsyncMock(side_effect=[tables, (shape, key)]),
                    execute=AsyncMock(side_effect=execute),
                )
                engine = self.engine(connection)
                with patch("app.db.session.engine", engine):
                    if case == "valid":
                        await mod.verify_qa_tables()
                    else:
                        expected = ("missing_schema_tables" if missing else
                                    "unexpected_control_state" if case in {"missing_control", "changed_control"} else
                                    "unexpected_user_rows" if case in {"identity_rows", "pwa_rows"} else
                                    "bad_public_traffic_schema")
                        with self.assertRaisesRegex(RuntimeError, expected):
                            await mod.verify_qa_tables()
                engine.dispose.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
