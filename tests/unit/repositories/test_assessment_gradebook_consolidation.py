import json
import sqlite3
from datetime import datetime, timezone
from uuid import uuid4

import pytest

from src.academic.domain.entities.assessment_grade import AssessmentGrade
from src.academic.domain.entities.student_academic_record import StudentAcademicRecord
from src.infrastructure.persistence.database import SQLiteDatabase
from src.infrastructure.events.codec import decode_integration_event
from src.infrastructure.repositories.sqlite_assessment_repository import SQLiteAssessmentRepository
from src.infrastructure.repositories.sqlite_student_academic_record_repository import (
    SQLiteStudentAcademicRecordRepository,
)


def _seed_context(*, include_second_record=True, add_second_student_grades=False):
    database = SQLiteDatabase(":memory:")
    database.initialize()
    tenant_id, student_id, second_student_id = uuid4(), uuid4(), uuid4()
    year_id, class_id, period_id, subject_id = uuid4(), uuid4(), uuid4(), uuid4()
    actor_id = uuid4()
    policy = {
        "id": None, "version": None, "source": "LEGACY_DEFAULT",
        "evaluation_mode": "NUMERIC", "grading_scale": 20.0,
        "passing_average": 10.0, "minimum_subject_average": 8.0,
        "max_failed_subjects": 2, "rounding_precision": 2,
    }
    with database.connect() as connection:
        connection.execute(
            "INSERT INTO tenants (id, name, slug, active) VALUES (?, ?, ?, 1)",
            (str(tenant_id), "École de test", f"ecole-{tenant_id.hex[:8]}"),
        )
        connection.execute(
            "INSERT INTO academic_years (id, tenant_id, label, start_date, end_date, status) VALUES (?, ?, ?, ?, ?, ?)",
            (str(year_id), str(tenant_id), "2026-2027", "2026-09-01", "2027-06-30", "ACTIVE"),
        )
        connection.execute(
            "INSERT INTO academic_classes (id, tenant_id, name, active) VALUES (?, ?, ?, 1)",
            (str(class_id), str(tenant_id), "1re humanité"),
        )
        connection.execute(
            "INSERT INTO academic_periods (id, tenant_id, name, start_date, end_date, academic_year_id, status) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (str(period_id), str(tenant_id), "Période 1", "2026-09-01", "2026-12-20", str(year_id), "ACTIVE"),
        )
        connection.execute(
            "INSERT INTO students (id, tenant_id, first_name, last_name, active) VALUES (?, ?, 'Élève', 'Test', 1)",
            (str(student_id), str(tenant_id)),
        )
        connection.execute(
            "INSERT INTO students (id, tenant_id, first_name, last_name, active) VALUES (?, ?, 'Élève', 'Second', 1)",
            (str(second_student_id), str(tenant_id)),
        )
        connection.execute(
            "INSERT INTO student_assignments (id, tenant_id, student_id, academic_year_id, academic_class_id, academic_option_id, status, created_by, created_at, updated_at) VALUES (?, ?, ?, ?, ?, NULL, 'ACTIVE', ?, ?, ?)",
            (str(uuid4()), str(tenant_id), str(student_id), str(year_id), str(class_id), str(actor_id), "2026-09-01", "2026-09-01"),
        )
        connection.execute(
            "INSERT INTO student_assignments (id, tenant_id, student_id, academic_year_id, academic_class_id, academic_option_id, status, created_by, created_at, updated_at) VALUES (?, ?, ?, ?, ?, NULL, 'ACTIVE', ?, ?, ?)",
            (str(uuid4()), str(tenant_id), str(second_student_id), str(year_id), str(class_id), str(actor_id), "2026-09-01", "2026-09-01"),
        )
        connection.execute(
            "INSERT INTO subjects (id, tenant_id, name, code, coefficient, active) VALUES (?, ?, ?, ?, ?, 1)",
            (str(subject_id), str(tenant_id), "Mathématiques", "MATH-01", 1.0),
        )
        connection.execute(
            "INSERT INTO class_subjects (id, tenant_id, academic_class_id, subject_id, coefficient, academic_option_id, active) VALUES (?, ?, ?, ?, ?, NULL, 1)",
            (str(uuid4()), str(tenant_id), str(class_id), str(subject_id), 3.0),
        )

    repository = SQLiteStudentAcademicRecordRepository(database)
    for current_student in (student_id, second_student_id) if include_second_record else (student_id,):
        record = StudentAcademicRecord(
            tenant_id=tenant_id, student_id=current_student, academic_period_id=period_id,
            subject_results=(), general_average=0.0, failed_subjects=0,
            credits_obtained=0.0, total_credits=30.0,
            policy_snapshot_json=json.dumps(policy, sort_keys=True),
        )
        repository.save(record, operation="CREATED", actor_id=actor_id)

    assessment_ids = (uuid4(), uuid4())
    with database.connect() as connection:
        for index, (assessment_id, maximum, weight, score) in enumerate(
            zip(assessment_ids, (10.0, 20.0), (1.0, 2.0), (8.0, 15.0))
        ):
            connection.execute("""
                INSERT INTO assessments (
                    id, tenant_id, academic_year_id, academic_period_id,
                    academic_class_id, subject_id, teacher_user_id, title,
                    assessment_type, assessment_date, maximum_score, weight,
                    status, created_by, created_at, review_status, version,
                    policy_snapshot_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'TEST', ?, ?, ?, 'PUBLISHED', ?, ?, 'APPROVED', 3, ?)
            """, (
                str(assessment_id), str(tenant_id), str(year_id), str(period_id),
                str(class_id), str(subject_id), str(actor_id), f"Test {index + 1}",
                f"2026-10-{index + 10:02d}", maximum, weight, str(actor_id),
                "2026-10-01T00:00:00+00:00", json.dumps(policy, sort_keys=True),
            ))
            target_students = [student_id, second_student_id] if add_second_student_grades else [student_id]
            for target_student in target_students:
                connection.execute("""
                    INSERT INTO assessment_grades (
                        id, tenant_id, assessment_id, student_id, score, recorded_by,
                        recorded_at, subject_coefficient_snapshot
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 3.0)
                """, (
                    str(uuid4()), str(tenant_id), str(assessment_id), str(target_student),
                    score, str(actor_id), "2026-11-01T00:00:00+00:00",
                ))
    return database, repository, tenant_id, student_id, second_student_id, year_id, class_id, period_id, subject_id, actor_id, assessment_ids


def test_published_assessments_consolidate_weighted_average_once_and_emit_outbox():
    database, repository, tenant, student, _, year, class_id, period, subject, actor, assessment_ids = _seed_context()
    with database.connect() as connection:
        connection.execute(
            "UPDATE student_assignments SET status = 'CLOSED', closed_at = '2026-12-01' WHERE tenant_id = ? AND student_id = ?",
            (str(tenant), str(student)),
        )
    result = repository.consolidate_published_assessments(
        tenant_id=tenant, academic_class_id=class_id, academic_year_id=year,
        subject_id=subject, academic_period_id=period, actor_id=actor,
        occurred_at=datetime.now(timezone.utc),
    )
    assert result["consolidated"] == 1
    assert result["students_with_grades"] == 1
    assert result["atomic"] is True

    record = repository.find_by_student_and_period(student, period, tenant)
    assert record is not None
    assert record.version == 2
    assert record.subject_results[0].average == pytest.approx(15.33)
    assert record.subject_results[0].coefficient == 3.0
    assert record.general_average == pytest.approx(15.33)

    with database.connect() as connection:
        sync = connection.execute("SELECT * FROM assessment_record_subject_sync").fetchone()
        audit_count = connection.execute("SELECT COUNT(*) FROM assessment_record_consolidation_audit").fetchone()[0]
        event = connection.execute(
            "SELECT event_type, payload_json FROM integration_outbox WHERE tenant_id = ?",
            (str(tenant),),
        ).fetchone()
    assert sync["graded_assessments"] == 2
    assert sync["total_assessments"] == 2
    assert sync["coverage_percent"] == 100.0
    assert json.loads(sync["source_assessment_ids_json"]) == sorted(str(item) for item in assessment_ids)
    assert audit_count == 1
    assert event["event_type"] == "academic.subject_result_consolidated"
    assert str(subject) in event["payload_json"]
    decoded = decode_integration_event(
        event["event_type"], 1, str(tenant), event["payload_json"],
    )
    assert decoded.student_id == student
    assert decoded.record_version == 2
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        with database.connect() as audit_connection:
            audit_connection.execute("UPDATE assessment_record_consolidation_audit SET new_average = 0")
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        with database.connect() as audit_connection:
            audit_connection.execute("DELETE FROM assessment_record_consolidation_audit")

    second = repository.consolidate_published_assessments(
        tenant_id=tenant, academic_class_id=class_id, academic_year_id=year,
        subject_id=subject, academic_period_id=period, actor_id=actor,
        occurred_at=datetime.now(timezone.utc),
    )
    assert second["consolidated"] == 0
    assert second["unchanged"] == 1
    assert repository.find_by_student_and_period(student, period, tenant).version == 2
    with database.connect() as connection:
        assert connection.execute("SELECT COUNT(*) FROM assessment_record_consolidation_audit").fetchone()[0] == 1
        assert connection.execute("SELECT COUNT(*) FROM integration_outbox").fetchone()[0] == 1
        new_assessment_id = uuid4()
        connection.execute("""
            INSERT INTO assessments (
                id, tenant_id, academic_year_id, academic_period_id, academic_class_id,
                subject_id, teacher_user_id, title, assessment_type, assessment_date,
                maximum_score, weight, status, created_by, created_at, review_status,
                version, policy_snapshot_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Test additionnel', 'TEST', '2026-11-20',
                      10, 1, 'PUBLISHED', ?, ?, 'APPROVED', 3, ?)
        """, (
            str(new_assessment_id), str(tenant), str(year), str(period), str(class_id),
            str(subject), str(actor), str(actor), "2026-11-20T00:00:00+00:00",
            json.dumps({
                "id": None, "version": None, "source": "LEGACY_DEFAULT",
                "evaluation_mode": "NUMERIC", "grading_scale": 20.0,
                "passing_average": 10.0, "minimum_subject_average": 8.0,
                "max_failed_subjects": 2, "rounding_precision": 2,
            }, sort_keys=True),
        ))
        connection.execute("""
            INSERT INTO assessment_grades (
                id, tenant_id, assessment_id, student_id, score, recorded_by,
                recorded_at, subject_coefficient_snapshot
            ) VALUES (?, ?, ?, ?, 10, ?, '2026-11-21T00:00:00+00:00', 3.0)
        """, (str(uuid4()), str(tenant), str(new_assessment_id), str(student), str(actor)))

    reconciled = repository.consolidate_published_assessments(
        tenant_id=tenant, academic_class_id=class_id, academic_year_id=year,
        subject_id=subject, academic_period_id=period, actor_id=actor,
        occurred_at=datetime.now(timezone.utc),
    )
    assert reconciled["consolidated"] == 1
    refreshed = repository.find_by_student_and_period(student, period, tenant)
    assert refreshed.version == 3
    assert refreshed.subject_results[0].average == pytest.approx(16.5)
    with database.connect() as connection:
        assert connection.execute("SELECT COUNT(*) FROM assessment_record_consolidation_audit").fetchone()[0] == 2
        assert connection.execute("SELECT COUNT(*) FROM integration_outbox").fetchone()[0] == 2


def test_gradebook_uses_coefficient_captured_when_the_grade_was_recorded():
    database, repository, tenant, student, _, year, class_id, period, subject, actor, _ = _seed_context()
    assessment_id = uuid4()
    policy = {
        "id": None, "version": None, "source": "LEGACY_DEFAULT",
        "evaluation_mode": "NUMERIC", "grading_scale": 20.0,
        "passing_average": 10.0, "minimum_subject_average": 8.0,
        "max_failed_subjects": 2, "rounding_precision": 2,
    }
    with database.connect() as connection:
        connection.execute("""
            INSERT INTO assessments (
                id, tenant_id, academic_year_id, academic_period_id, academic_class_id,
                subject_id, teacher_user_id, title, assessment_type, assessment_date,
                maximum_score, weight, status, created_by, created_at, review_status,
                version, policy_snapshot_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Test coefficient snapshot', 'TEST', '2026-11-20',
                      10, 1, 'DRAFT', ?, '2026-11-20T00:00:00+00:00', 'DRAFT', 1, ?)
        """, (
            str(assessment_id), str(tenant), str(year), str(period), str(class_id),
            str(subject), str(actor), str(actor), json.dumps(policy, sort_keys=True),
        ))
    grade_repository = SQLiteAssessmentRepository(database)
    grade_repository.save_grade(AssessmentGrade(
        id=uuid4(), tenant_id=tenant, assessment_id=assessment_id, student_id=student,
        score=10.0, recorded_by=actor, recorded_at=datetime.now(timezone.utc),
    ), 10.0)
    with database.connect() as connection:
        saved_grade = connection.execute(
            "SELECT subject_coefficient_snapshot FROM assessment_grades WHERE assessment_id = ?",
            (str(assessment_id),),
        ).fetchone()
        assert saved_grade["subject_coefficient_snapshot"] == 3.0
        connection.execute(
            "UPDATE assessments SET status = 'PUBLISHED', review_status = 'APPROVED' WHERE id = ?",
            (str(assessment_id),),
        )
        connection.execute(
            "UPDATE class_subjects SET coefficient = 4.0 WHERE tenant_id = ? AND academic_class_id = ? AND subject_id = ?",
            (str(tenant), str(class_id), str(subject)),
        )
    result = repository.consolidate_published_assessments(
        tenant_id=tenant, academic_class_id=class_id, academic_year_id=year,
        subject_id=subject, academic_period_id=period, actor_id=actor,
        occurred_at=datetime.now(timezone.utc),
    )
    assert result["consolidated"] == 1
    record = repository.find_by_student_and_period(student, period, tenant)
    assert record.subject_results[0].coefficient == 3.0
    assert record.subject_results[0].average == pytest.approx(16.5)
    with database.connect() as connection:
        sync = connection.execute("SELECT coefficient FROM assessment_record_subject_sync").fetchone()
        audit = connection.execute("SELECT coefficient FROM assessment_record_consolidation_audit").fetchone()
    assert sync["coefficient"] == 3.0
    assert audit["coefficient"] == 3.0


def test_consolidation_is_atomic_when_any_student_has_no_academic_record():
    database, repository, tenant, student, second_student, year, class_id, period, subject, actor, _ = _seed_context(
        include_second_record=False, add_second_student_grades=True,
    )
    with pytest.raises(ValueError, match="doit être créé"):
        repository.consolidate_published_assessments(
            tenant_id=tenant, academic_class_id=class_id, academic_year_id=year,
            subject_id=subject, academic_period_id=period, actor_id=actor,
            occurred_at=datetime.now(timezone.utc),
        )
    record = repository.find_by_student_and_period(student, period, tenant)
    assert record is not None
    assert record.version == 1
    assert record.subject_results == ()
    with database.connect() as connection:
        assert connection.execute("SELECT COUNT(*) FROM assessment_record_subject_sync").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM assessment_record_consolidation_audit").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM integration_outbox").fetchone()[0] == 0


def test_consolidation_refuses_to_overwrite_a_manually_entered_subject_result():
    database, repository, tenant, student, _, year, class_id, period, subject, actor, _ = _seed_context()
    with database.connect() as connection:
        connection.execute(
            "INSERT INTO subject_results (student_id, academic_period_id, tenant_id, subject_id, average, coefficient, position) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (str(student), str(period), str(tenant), str(subject), 12.0, 3.0, 0),
        )
    with pytest.raises(ValueError, match="hors du cahier de notes"):
        repository.consolidate_published_assessments(
            tenant_id=tenant, academic_class_id=class_id, academic_year_id=year,
            subject_id=subject, academic_period_id=period, actor_id=actor,
            occurred_at=datetime.now(timezone.utc),
        )
