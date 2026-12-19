import sqlite3

import pytest

from src.infrastructure.persistence.migrations.runner import MigrationRunner
from src.infrastructure.persistence.migrations.versions import migration_078_assessment_gradebook


def _database() -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    runner = MigrationRunner(connection)
    runner.register_module(migration_078_assessment_gradebook)
    runner.run()
    return connection


def _assessment(connection: sqlite3.Connection, tenant: str, assessment_id: str) -> None:
    connection.execute(
        """
        INSERT INTO assessments (
            id, tenant_id, academic_year_id, academic_period_id,
            academic_class_id, subject_id, teacher_user_id, title,
            assessment_type, assessment_date, maximum_score, weight,
            status, created_by, created_at
        ) VALUES (?, ?, 'year', 'period', 'class', 'subject', 'teacher',
                  'Interrogation 1', 'QUIZ', '2026-10-01', 20, 1, 'DRAFT',
                  'teacher', '2026-10-01T08:00:00+00:00')
        """,
        (assessment_id, tenant),
    )


def test_assessment_and_grade_are_scoped_by_tenant_and_assessment():
    connection = _database()
    _assessment(connection, "tenant-a", "assessment-a")
    _assessment(connection, "tenant-b", "assessment-a")
    connection.execute(
        """
        INSERT INTO assessment_grades (
            id, tenant_id, assessment_id, student_id, score,
            recorded_by, recorded_at
        ) VALUES ('grade-a', 'tenant-a', 'assessment-a', 'student-a',
                  14, 'teacher-a', '2026-10-01T09:00:00+00:00')
        """,
    )
    assert connection.execute(
        "SELECT count(*) FROM assessment_grades WHERE tenant_id = 'tenant-a'"
    ).fetchone()[0] == 1
    assert connection.execute(
        "SELECT count(*) FROM assessment_grades WHERE tenant_id = 'tenant-b'"
    ).fetchone()[0] == 0


def test_database_rejects_score_above_assessment_maximum():
    connection = _database()
    _assessment(connection, "tenant-a", "assessment-a")
    with pytest.raises(sqlite3.IntegrityError, match="grade exceeds assessment maximum"):
        connection.execute(
            """
            INSERT INTO assessment_grades (
                id, tenant_id, assessment_id, student_id, score,
                recorded_by, recorded_at
            ) VALUES ('grade-a', 'tenant-a', 'assessment-a', 'student-a',
                      21, 'teacher-a', '2026-10-01T09:00:00+00:00')
            """,
        )


def test_assessment_grade_unique_per_student_and_assessment():
    connection = _database()
    _assessment(connection, "tenant-a", "assessment-a")
    values = ("grade-a", "tenant-a", "assessment-a", "student-a", 12, "teacher", "2026-10-01")
    connection.execute(
        """INSERT INTO assessment_grades
           (id, tenant_id, assessment_id, student_id, score, recorded_by, recorded_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        values,
    )
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            """INSERT INTO assessment_grades
               (id, tenant_id, assessment_id, student_id, score, recorded_by, recorded_at)
               VALUES ('grade-b', 'tenant-a', 'assessment-a', 'student-a', 13, 'teacher', '2026-10-02')"""
        )
