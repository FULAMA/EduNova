import sqlite3

from src.infrastructure.persistence.migrations.runner import MigrationRunner
from src.infrastructure.persistence.migrations.versions import (
    migration_072_academic_class_activation,
)


def test_migration_072_preserves_existing_classes_as_active_and_adds_activation_flag():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.execute(
        "CREATE TABLE academic_classes (id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, name TEXT NOT NULL)"
    )
    connection.execute(
        "INSERT INTO academic_classes(id, tenant_id, name) VALUES ('class-1', 'tenant-1', '6e A')"
    )

    runner = MigrationRunner(connection)
    runner.register_module(migration_072_academic_class_activation)
    runner.run()

    existing = connection.execute(
        "SELECT active FROM academic_classes WHERE id = 'class-1'"
    ).fetchone()
    assert existing["active"] == 1

    connection.execute(
        "INSERT INTO academic_classes(id, tenant_id, name, active) VALUES ('class-2', 'tenant-1', '6e B', 0)"
    )
    inactive = connection.execute(
        "SELECT active FROM academic_classes WHERE id = 'class-2'"
    ).fetchone()
    assert inactive["active"] == 0


def test_migration_072_is_safe_when_activation_column_already_exists():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.execute(
        "CREATE TABLE academic_classes (id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, name TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1)"
    )

    runner = MigrationRunner(connection)
    runner.register_module(migration_072_academic_class_activation)
    runner.run()

    indexes = connection.execute(
        "PRAGMA index_list(academic_classes)"
    ).fetchall()
    assert any(row["name"] == "ix_academic_classes_tenant_active_name" for row in indexes)
