import sqlite3

import pytest

from src.infrastructure.persistence.migrations.runner import MigrationRunner
from src.infrastructure.persistence.migrations.versions import (
    migration_078_assessment_gradebook,
    migration_079_assessment_workflow_audit,
)


def _database() -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    runner = MigrationRunner(connection)
    runner.register_module(migration_078_assessment_gradebook)
    runner.register_module(migration_079_assessment_workflow_audit)
    runner.run()
    return connection


def _seed(connection: sqlite3.Connection) -> None:
    connection.execute("""
        INSERT INTO assessments (
            id, tenant_id, academic_year_id, academic_period_id,
            academic_class_id, subject_id, teacher_user_id, title,
            assessment_type, assessment_date, maximum_score, weight,
            status, created_by, created_at
        ) VALUES ('a1', 't1', 'y1', 'p1', 'c1', 's1', 'u1', 'Test',
                  'TEST', '2026-10-01', 20, 1, 'DRAFT', 'u1', '2026-10-01')
    """)
    connection.execute("""
        INSERT INTO assessment_grades (
            id, tenant_id, assessment_id, student_id, score,
            recorded_by, recorded_at
        ) VALUES ('g1', 't1', 'a1', 'st1', 12, 'u1', '2026-10-01')
    """)


def test_workflow_metadata_defaults_to_draft_and_supports_optimistic_version():
    connection = _database()
    _seed(connection)
    row = connection.execute("SELECT review_status, version FROM assessments WHERE id = 'a1'").fetchone()
    assert tuple(row) == ("DRAFT", 1)
    grade = connection.execute("SELECT version FROM assessment_grades WHERE id = 'g1'").fetchone()
    assert grade[0] == 1


def test_grade_audit_is_append_only():
    connection = _database()
    _seed(connection)
    connection.execute("""
        INSERT INTO assessment_grade_audit (
            id, tenant_id, assessment_id, student_id, grade_id, action,
            before_score, after_score, reason, actor_user_id, occurred_at,
            previous_version, new_version
        ) VALUES ('audit1', 't1', 'a1', 'st1', 'g1', 'CORRECTED',
                  12, 14, 'Erreur de saisie', 'u2', '2026-10-02', 1, 2)
    """)
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        connection.execute("UPDATE assessment_grade_audit SET after_score = 15 WHERE id = 'audit1'")
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        connection.execute("DELETE FROM assessment_grade_audit WHERE id = 'audit1'")


def test_workflow_migration_is_idempotent_when_upgrade_is_called_twice():
    connection = _database()
    migration_079_assessment_workflow_audit.upgrade(connection)
    assert connection.execute("SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = 'assessment_grade_audit'").fetchone()[0] == 1
