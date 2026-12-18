import importlib.util
import unittest
from pathlib import Path

import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations

from app.db.shared_principal_backfill import backfill_shared_principals


class PrincipalMigrationTests(unittest.TestCase):
    def setUp(self):
        self.engine = sa.create_engine("sqlite://")
        self.connection = self.engine.connect()
        self.connection.exec_driver_sql("CREATE TABLE users (id INTEGER PRIMARY KEY, telegram_id BIGINT, status TEXT)")
        self.connection.exec_driver_sql("CREATE TABLE user_identities (user_id INTEGER, provider TEXT, subject_hash TEXT)")
        spec = importlib.util.spec_from_file_location("principal_migration", Path("alembic/versions/0172_shared_principals.py"))
        self.migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.migration)
        self.migration.op = Operations(MigrationContext.configure(self.connection))
        self.migration.upgrade()
        self.connection.commit()

    def tearDown(self):
        self.connection.close()
        self.engine.dispose()

    def test_backfill_twice_nullable_duplicate_tombstone_and_rollback(self):
        self.connection.exec_driver_sql("INSERT INTO users VALUES (11,NULL,'pro'), (12,42,'free'), (13,42,'deleted')")
        self.connection.exec_driver_sql("INSERT INTO user_identities VALUES (11,'google','g1'), (12,'google','collision'), (13,'google','collision')")
        self.connection.commit()
        transaction = self.connection.begin()
        digest = lambda subject: "hashed-" + subject
        backfill_shared_principals(self.connection, digest)
        before = self.connection.execute(sa.text("SELECT * FROM shared_principals ORDER BY legacy_user_id")).all()
        backfill_shared_principals(self.connection, digest)
        self.assertEqual(before, self.connection.execute(sa.text("SELECT * FROM shared_principals ORDER BY legacy_user_id")).all())
        self.assertEqual([row.learner_user_id for row in before], [11,12,13])
        self.assertEqual(before[-1].status, "deleted")
        self.assertEqual(self.connection.scalar(sa.text("SELECT count(*) FROM users")), 3)
        self.assertEqual(self.connection.scalar(sa.text("SELECT count(*) FROM principal_conflicts")), 4)
        self.assertEqual(self.connection.scalar(sa.text("SELECT count(*) FROM principal_providers WHERE status='quarantined'")), 2)
        with self.assertRaises(RuntimeError):
            self.migration.downgrade()
        transaction.rollback()
        self.assertEqual(self.connection.scalar(sa.text("SELECT count(*) FROM shared_principals")), 0)
        self.assertEqual(self.connection.scalar(sa.text("SELECT count(*) FROM users")), 3)

    def test_additive_upgrade_and_empty_downgrade(self):
        self.migration.upgrade()
        self.migration.downgrade()
        self.assertFalse(sa.inspect(self.connection).has_table("shared_principals"))
        self.assertTrue(sa.inspect(self.connection).has_table("users"))

    def test_customer_auth_migration_twice_and_empty_rollback(self):
        spec = importlib.util.spec_from_file_location("customer_migration", Path("alembic/versions/0173_shop_customer_auth.py"))
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)
        migration.op = self.migration.op
        migration.upgrade()
        migration.upgrade()
        self.assertTrue(sa.inspect(self.connection).has_table("customer_authorization_codes"))
        migration.downgrade()
        self.assertTrue(sa.inspect(self.connection).has_table("shared_principals"))
