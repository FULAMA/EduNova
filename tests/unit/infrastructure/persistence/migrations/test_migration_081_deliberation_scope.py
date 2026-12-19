import sqlite3

import pytest

from src.infrastructure.persistence.migrations.versions import migration_081_deliberation_scope


def _database() -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.execute("""
        CREATE TABLE academic_deliberations (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            student_id TEXT NOT NULL,
            academic_period_id TEXT NOT NULL
        )
    """)
    connection.execute(
        "INSERT INTO academic_deliberations (id, tenant_id, student_id, academic_period_id) VALUES ('legacy', 'tenant', 'student', 'period')"
    )
    return connection


def test_existing_deliberations_receive_period_scope_and_new_scope_is_constrained():
    connection = _database()

    migration_081_deliberation_scope.upgrade(connection)

    assert connection.execute(
        "SELECT scope FROM academic_deliberations WHERE id = 'legacy'"
    ).fetchone()[0] == "PERIOD"
    connection.execute(
        "INSERT INTO academic_deliberations (id, tenant_id, student_id, academic_period_id, scope) VALUES ('annual', 'tenant', 'student-2', 'period-2', 'ANNUAL')"
    )
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            "INSERT INTO academic_deliberations (id, tenant_id, student_id, academic_period_id, scope) VALUES ('invalid', 'tenant', 'student-3', 'period-3', 'INVALID')"
        )


def test_migration_is_safe_to_run_twice():
    connection = _database()
    migration_081_deliberation_scope.upgrade(connection)
    migration_081_deliberation_scope.upgrade(connection)
    assert "scope" in {
        row[1] for row in connection.execute("PRAGMA table_info(academic_deliberations)")
    }
