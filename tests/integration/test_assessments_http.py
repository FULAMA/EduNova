
from datetime import date, datetime, timezone
import json
from uuid import uuid4

from src.academic.domain.entities.academic_period import AcademicPeriod, AcademicPeriodStatus
from src.academic.domain.entities.teacher_assignment import TeacherAssignment
from src.academic.domain.entities.student_academic_record import AcademicRecordStatus, StudentAcademicRecord
from tests.integration.test_teacher_assignment_http import _make_client, _seed_academic_fixtures
from tests.support.tenant import TEST_TENANT_ID


def test_teacher_can_create_assessment_only_for_active_assigned_period():
    client, container, teacher = _make_client(role="TEACHER")
    year_id, class_id, subject_id = _seed_academic_fixtures(container)
    period_id = uuid4()
    container._academic_period_repository().save(AcademicPeriod(
        id=period_id,
        tenant_id=TEST_TENANT_ID,
        name="Trimestre 1",
        start_date=date(2026, 9, 1),
        end_date=date(2026, 12, 20),
        academic_year_id=year_id,
        status=AcademicPeriodStatus.ACTIVE,
    ))
    container._teacher_assignment_repository().save(TeacherAssignment(
        tenant_id=TEST_TENANT_ID,
        teacher_user_id=teacher.id,
        academic_class_id=class_id,
        subject_id=subject_id,
        academic_year_id=year_id,
        assigned_by=teacher.id,
        assigned_at=datetime.now(timezone.utc),
    ))

    response = client.post("/assessments", json={
        "academic_year_id": str(year_id),
        "academic_period_id": str(period_id),
        "academic_class_id": str(class_id),
        "subject_id": str(subject_id),
        "title": "Interrogation algèbre",
        "assessment_type": "QUIZ",
        "assessment_date": "2026-10-15",
        "maximum_score": 20,
        "weight": 1,
    })
    assert response.status_code == 201, response.text
    assert response.json()["status"] == "DRAFT"
    row = container._database.connect().execute(
        "SELECT policy_snapshot_json, policy_profile_id, policy_version FROM assessments WHERE id = ?",
        (response.json()["id"],),
    ).fetchone()
    snapshot = json.loads(row["policy_snapshot_json"])
    assert snapshot["source"] == "LEGACY_DEFAULT"
    assert snapshot["grading_scale"] == 20.0
    assert row["policy_profile_id"] is None
    assert row["policy_version"] is None


def test_teacher_cannot_create_assessment_for_unassigned_subject():
    client, container, _teacher = _make_client(role="TEACHER")
    year_id, class_id, subject_id = _seed_academic_fixtures(container)
    period_id = uuid4()
    container._academic_period_repository().save(AcademicPeriod(
        id=period_id,
        tenant_id=TEST_TENANT_ID,
        name="Trimestre 1",
        start_date=date(2026, 9, 1),
        end_date=date(2026, 12, 20),
        academic_year_id=year_id,
        status=AcademicPeriodStatus.ACTIVE,
    ))
    response = client.post("/assessments", json={
        "academic_year_id": str(year_id),
        "academic_period_id": str(period_id),
        "academic_class_id": str(class_id),
        "subject_id": str(subject_id),
        "title": "Interrogation algèbre",
        "assessment_type": "QUIZ",
        "assessment_date": "2026-10-15",
        "maximum_score": 20,
    })
    assert response.status_code == 403


def test_gradebook_consolidation_is_reserved_to_admin_and_direction():
    payload = {
        "academic_class_id": str(uuid4()),
        "academic_year_id": str(uuid4()),
        "subject_id": str(uuid4()),
        "academic_period_id": str(uuid4()),
    }

    teacher_client, _teacher_container, _teacher = _make_client(role="TEACHER")
    forbidden = teacher_client.post("/assessments/gradebook/consolidate", json=payload)
    assert forbidden.status_code == 403

    admin_client, _admin_container, _admin = _make_client(role="ADMIN")
    missing_source = admin_client.post("/assessments/gradebook/consolidate", json=payload)
    assert missing_source.status_code == 409
    assert "Aucune évaluation publiée" in missing_source.json()["detail"]


def test_post_publication_correction_is_admin_only_versioned_and_blocks_validated_record():
    client, container, admin = _make_client(role="ADMIN")
    year_id, class_id, subject_id = _seed_academic_fixtures(container)
    period_id, student_id, assessment_id = uuid4(), uuid4(), uuid4()
    container._academic_period_repository().save(AcademicPeriod(
        id=period_id, tenant_id=TEST_TENANT_ID, name="Trimestre correction",
        start_date=date(2026, 9, 1), end_date=date(2026, 12, 20),
        academic_year_id=year_id, status=AcademicPeriodStatus.ACTIVE,
    ))
    with container._database.connect() as connection:
        connection.execute(
            "INSERT INTO students (id, tenant_id, first_name, last_name, email, phone, active) VALUES (?, ?, ?, ?, ?, ?, 1)",
            (str(student_id), str(TEST_TENANT_ID), "Ada", "Test", None, None),
        )
        connection.execute("""
            INSERT INTO assessments (
                id, tenant_id, academic_year_id, academic_period_id, academic_class_id,
                subject_id, teacher_user_id, title, assessment_type, assessment_date,
                maximum_score, weight, status, created_by, created_at, published_at,
                review_status, reviewed_by, reviewed_at, version
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Test publié', 'TEST', '2026-10-01',
                      20, 1, 'PUBLISHED', ?, '2026-10-01', '2026-10-02',
                      'APPROVED', ?, '2026-10-02', 3)
        """, (
            str(assessment_id), str(TEST_TENANT_ID), str(year_id), str(period_id),
            str(class_id), str(subject_id), str(admin.id), str(admin.id), str(admin.id),
        ))
        connection.execute("""
            INSERT INTO assessment_grades (
                id, tenant_id, assessment_id, student_id, score, recorded_by, recorded_at
            ) VALUES ('published-grade', ?, ?, ?, 12, ?, '2026-10-01')
        """, (str(TEST_TENANT_ID), str(assessment_id), str(student_id), str(admin.id)))

    corrected = client.put(f"/assessments/{assessment_id}/grades/{student_id}", json={
        "score": 15, "reason": "Rectification validée par la direction", "expected_version": 1,
    })
    assert corrected.status_code == 200, corrected.text
    assert corrected.json() == {"student_id": str(student_id), "score": 15, "version": 2, "reconsolidation_required": True}
    audit = client.get(f"/assessments/{assessment_id}/grades/{student_id}/audit")
    assert audit.status_code == 200
    assert audit.json()[0]["before_score"] == 12
    assert audit.json()[0]["after_score"] == 15
    assert audit.json()[0]["reason"] == "Rectification validée par la direction"

    validated_student_id, validated_assessment_id = uuid4(), uuid4()
    with container._database.connect() as connection:
        connection.execute(
            "INSERT INTO students (id, tenant_id, first_name, last_name, email, phone, active) VALUES (?, ?, 'Dossier', 'Validé', NULL, NULL, 1)",
            (str(validated_student_id), str(TEST_TENANT_ID)),
        )
        connection.execute("""
            INSERT INTO assessments (
                id, tenant_id, academic_year_id, academic_period_id, academic_class_id,
                subject_id, teacher_user_id, title, assessment_type, assessment_date,
                maximum_score, weight, status, created_by, created_at, published_at,
                review_status, reviewed_by, reviewed_at, version
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Test validé', 'TEST', '2026-10-01',
                      20, 1, 'PUBLISHED', ?, '2026-10-01', '2026-10-02',
                      'APPROVED', ?, '2026-10-02', 3)
        """, (
            str(validated_assessment_id), str(TEST_TENANT_ID), str(year_id), str(period_id),
            str(class_id), str(subject_id), str(admin.id), str(admin.id), str(admin.id),
        ))
        connection.execute("""
            INSERT INTO assessment_grades (
                id, tenant_id, assessment_id, student_id, score, recorded_by, recorded_at
            ) VALUES ('validated-grade', ?, ?, ?, 12, ?, '2026-10-01')
        """, (str(TEST_TENANT_ID), str(validated_assessment_id), str(validated_student_id), str(admin.id)))
    container._student_academic_record_repository().save(StudentAcademicRecord(
        tenant_id=TEST_TENANT_ID, student_id=validated_student_id, academic_period_id=period_id,
        subject_results=(), general_average=12, failed_subjects=0,
        credits_obtained=20, total_credits=30, status=AcademicRecordStatus.VALIDATED,
    ))
    blocked = client.put(f"/assessments/{validated_assessment_id}/grades/{validated_student_id}", json={
        "score": 14, "reason": "Rectification validée", "expected_version": 1,
    })
    assert blocked.status_code == 409
    assert "révision académique" in blocked.json()["detail"]
