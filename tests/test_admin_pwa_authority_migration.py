"""The owner authority table starts empty and never drops authorization history."""

from datetime import datetime, timedelta, timezone
import importlib.util
from pathlib import Path
import unittest

from alembic.migration import MigrationContext
from alembic.operations import Operations
import sqlalchemy as sa

from app.db.models.admin_pwa_authority import AdminPwaAuthority


MIGRATION_PATH = Path(__file__).resolve().parents[1] / "alembic/versions/0177_admin_pwa_authority.py"
SPEC = importlib.util.spec_from_file_location("admin_pwa_authority_0172", MIGRATION_PATH)
MIGRATION = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MIGRATION)


def apply_migration(connection, *, direction):
    with Operations.context(MigrationContext.configure(connection)):
        getattr(MIGRATION, direction)()


class AdminPwaAuthorityMigrationTests(unittest.TestCase):
    def setUp(self):
        self.engine = sa.create_engine("sqlite:///:memory:")
        self.addCleanup(self.engine.dispose)
        self.conn = self.engine.connect()
        self.addCleanup(self.conn.close)
        self.conn.exec_driver_sql("PRAGMA foreign_keys=ON")
        self.conn.exec_driver_sql("CREATE TABLE users (id INTEGER PRIMARY KEY)")
        self.conn.exec_driver_sql("CREATE TABLE admin_pwa_sessions (id INTEGER PRIMARY KEY)")
        self.conn.exec_driver_sql("INSERT INTO users VALUES (1), (2), (3)")
        self.conn.exec_driver_sql("INSERT INTO admin_pwa_sessions VALUES (10)")
        self.authority = AdminPwaAuthority.__table__
        self.now = datetime(2026, 12, 17, tzinfo=timezone.utc)

    def _add(self, **override):
        values = dict(user_id=1, role="owner", granted_at=self.now, granted_by_user_id=2)
        values.update(override)
        return self.conn.execute(self.authority.insert().values(**values))

    def test_empty_roundtrip_changes_only_authority_table(self):
        before = set(sa.inspect(self.conn).get_table_names())
        apply_migration(self.conn, direction="upgrade")
        inspector = sa.inspect(self.conn)
        self.assertEqual(set(inspector.get_table_names()) - before, {self.authority.name})
        self.assertEqual(self.conn.execute(sa.select(self.authority)).all(), [])
        self.assertEqual({c["name"] for c in inspector.get_columns(self.authority.name)},
                         set(self.authority.columns.keys()))
        self.assertEqual(inspector.get_pk_constraint(self.authority.name)["constrained_columns"], ["user_id"])
        self.assertEqual({f["name"] for f in inspector.get_foreign_keys(self.authority.name)},
                         {c.name for c in self.authority.foreign_key_constraints})
        self.assertEqual({c["name"] for c in inspector.get_check_constraints(self.authority.name)},
                         {c.name for c in self.authority.constraints if isinstance(c, sa.CheckConstraint)})
        self.assertEqual(inspector.get_indexes(self.authority.name), [])
        apply_migration(self.conn, direction="downgrade")
        self.assertEqual(set(sa.inspect(self.conn).get_table_names()), before)
        self.assertEqual(self.conn.exec_driver_sql("SELECT id FROM users ORDER BY id").all(), [(1,), (2,), (3,)])
        self.assertEqual(self.conn.exec_driver_sql("SELECT id FROM admin_pwa_sessions").scalar_one(), 10)

    def test_canonical_owner_and_revocation_constraints(self):
        apply_migration(self.conn, direction="upgrade")
        checks = (
            {"role": "shop"},
            {"user_id": 404},
            {"granted_by_user_id": 404},
            {"revoked_at": self.now - timedelta(seconds=1)},
            {"revoke_reason": "Reason without revocation"},
            {"revoked_at": self.now, "revoke_reason": "x" * 201},
        )
        for fields in checks:
            with self.subTest(fields=fields):
                with self.assertRaises(sa.exc.IntegrityError), self.conn.begin_nested():
                    self._add(**fields)
        self._add()
        with self.assertRaises(sa.exc.IntegrityError), self.conn.begin_nested():
            self._add()
        with self.assertRaises(sa.exc.IntegrityError), self.conn.begin_nested():
            self.conn.exec_driver_sql("DELETE FROM users WHERE id=2")
        with self.assertRaises(sa.exc.IntegrityError), self.conn.begin_nested():
            self.conn.exec_driver_sql("DELETE FROM users WHERE id=1")
        self.conn.exec_driver_sql("DELETE FROM users WHERE id=3")
        self._add(user_id=2, revoked_at=self.now + timedelta(seconds=1), revoke_reason="Fixture revoked")
        self.assertEqual(self.conn.execute(sa.select(self.authority.c.user_id)).scalars().all(), [1, 2])

    def test_active_and_revoked_history_each_refuse_downgrade(self):
        apply_migration(self.conn, direction="upgrade")
        self._add()
        with self.assertRaisesRegex(RuntimeError, "Refusing populated"):
            apply_migration(self.conn, direction="downgrade")
        self.conn.execute(self.authority.update().values(revoked_at=self.now, revoke_reason="Fixture revoked"))
        with self.assertRaisesRegex(RuntimeError, "Refusing populated"):
            apply_migration(self.conn, direction="downgrade")
        actual = self.conn.execute(sa.select(self.authority.c.revoke_reason)).scalar_one()
        self.assertEqual(actual, "Fixture revoked")
