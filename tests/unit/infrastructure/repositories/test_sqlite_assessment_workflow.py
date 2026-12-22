from datetime import datetime, timezone
import sqlite3
from uuid import UUID, uuid4

import pytest

from src.infrastructure.persistence.database import SQLiteDatabase
from src.infrastructure.persistence.migrations.runner import MigrationRunner
from src.infrastructure.persistence.migrations.versions import (
    migration_078_assessment_gradebook,
    migration_079_assessment_workflow_audit,
)
from src.infrastructure.repositories.sqlite_assessment_repository import SQLiteAssessmentRepository

TENANT_ID = UUID(int=1)
ASSESSMENT_ID = UUID(int=2)
STUDENT_ID = UUID(int=3)


def _repository():
    database = SQLiteDatabase(":memory:")
    connection = database.connect()
    runner = MigrationRunner(connection)
    runner.register_module(migration_078_assessment_gradebook)
    runner.register_module(migration_079_assessment_workflow_audit)
    runner.run()
    connection.execute("""
        INSERT INTO assessments (
            id, tenant_id, academic_year_id, academic_period_id,
            academic_class_id, subject_id, teacher_user_id, title,
            assessment_type, assessment_date, maximum_score, weight,
            status, created_by, created_at
        ) VALUES (?, ?, 'y1', 'p1', 'c1', 's1', 'u1', 'Test',
                  'TEST', '2026-10-01', 20, 1, 'DRAFT', 'u1', '2026-10-01')
    """, (str(ASSESSMENT_ID), str(TENANT_ID)))
    connection.execute("""
        INSERT INTO assessment_grades (
            id, tenant_id, assessment_id, student_id, score,
            recorded_by, recorded_at
        ) VALUES ('g1', ?, ?, ?, 12, 'u1', '2026-10-01')
    """, (str(TENANT_ID), str(ASSESSMENT_ID), str(STUDENT_ID)))
    connection.commit()
    return SQLiteAssessmentRepository(database)


def test_assessment_review_publish_and_close_are_versioned_transitions():
    repository = _repository()
    actor_id = uuid4()
    now = datetime.now(timezone.utc)
    assert repository.submit_for_review(TENANT_ID, ASSESSMENT_ID, actor_id, now)
    assert repository.find_assessment(TENANT_ID, ASSESSMENT_ID)["version"] == 2
    assert repository.publish(TENANT_ID, ASSESSMENT_ID, actor_id, now, 2)
    published = repository.find_assessment(TENANT_ID, ASSESSMENT_ID)
    assert published["status"] == "PUBLISHED"
    assert published["review_status"] == "APPROVED"
    assert not repository.close_assessment(TENANT_ID, ASSESSMENT_ID, actor_id, now, 2)
    assert repository.close_assessment(TENANT_ID, ASSESSMENT_ID, actor_id, now, 3)
    assert repository.find_assessment(TENANT_ID, ASSESSMENT_ID)["status"] == "CLOSED"
    events = repository.list_workflow_audit(TENANT_ID, ASSESSMENT_ID)
    assert [event["action"] for event in events] == ["SUBMITTED", "PUBLISHED", "CLOSED"]
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        connection = repository._database.connect()
        connection.execute("UPDATE assessment_workflow_audit SET reason = 'tampered' WHERE assessment_id = ?", (str(ASSESSMENT_ID),))


def test_grade_correction_requires_reason_and_writes_audit_atomically():
    repository = _repository()
    actor_id = uuid4()
    now = datetime.now(timezone.utc)
    result = repository.correct_grade(
        TENANT_ID, ASSESSMENT_ID, STUDENT_ID, 15, "corrigé", "Erreur de transcription",
        actor_id, now, 1, 20,
    )
    assert result["version"] == 2
    audit = repository.list_grade_audit(TENANT_ID, ASSESSMENT_ID, STUDENT_ID)
    assert len(audit) == 1
    assert audit[0]["before_score"] == 12
    assert audit[0]["after_score"] == 15
    assert audit[0]["reason"] == "Erreur de transcription"
    with pytest.raises(RuntimeError, match="version"):
        repository.correct_grade(
            TENANT_ID, ASSESSMENT_ID, STUDENT_ID, 16, None, "Nouvelle correction",
            actor_id, now, 1, 20,
        )


def test_post_publication_grade_correction_is_admin_gated_by_versioned_audit():
    repository = _repository()
    actor_id = uuid4()
    now = datetime.now(timezone.utc)
    assert repository.submit_for_review(TENANT_ID, ASSESSMENT_ID, actor_id, now)
    assert repository.publish(TENANT_ID, ASSESSMENT_ID, actor_id, now, 2)

    with pytest.raises(ValueError, match="autorisation administrative"):
        repository.correct_grade(
            TENANT_ID, ASSESSMENT_ID, STUDENT_ID, 15, None, "Rectification signée",
            actor_id, now, 1, 20,
        )

    result = repository.correct_grade(
        TENANT_ID, ASSESSMENT_ID, STUDENT_ID, 15, None, "Rectification signée",
        actor_id, now, 1, 20, allow_published=True,
    )
    assert result["version"] == 2
    audit = repository.list_grade_audit(TENANT_ID, ASSESSMENT_ID, STUDENT_ID)
    assert len(audit) == 1
    assert audit[0]["before_score"] == 12
    assert audit[0]["after_score"] == 15
    assert audit[0]["reason"] == "Rectification signée"


def test_assessment_cannot_be_submitted_without_any_grade():
    repository = _repository()
    connection = repository._database.connect()
    connection.execute("DELETE FROM assessment_grades WHERE assessment_id = ?", (str(ASSESSMENT_ID),))
    connection.commit()
    assert not repository.submit_for_review(
        TENANT_ID, ASSESSMENT_ID, uuid4(), datetime.now(timezone.utc)
    )


def test_returned_assessment_can_be_resubmitted_with_a_new_audit_version():
    repository = _repository()
    actor_id = uuid4()
    now = datetime.now(timezone.utc)
    assert repository.submit_for_review(TENANT_ID, ASSESSMENT_ID, actor_id, now)
    assert repository.request_changes(
        TENANT_ID, ASSESSMENT_ID, actor_id, now, "Préciser la correction", 2,
    )
    returned = repository.find_assessment(TENANT_ID, ASSESSMENT_ID)
    assert returned["review_status"] == "CHANGES_REQUESTED"
    assert returned["version"] == 3
    assert repository.submit_for_review(TENANT_ID, ASSESSMENT_ID, actor_id, now)
    assert repository.publish(TENANT_ID, ASSESSMENT_ID, actor_id, now, 4)
    events = repository.list_workflow_audit(TENANT_ID, ASSESSMENT_ID)
    assert [event["action"] for event in events] == [
        "SUBMITTED", "CHANGES_REQUESTED", "SUBMITTED", "PUBLISHED",
    ]
