
from datetime import date, datetime, timezone
import json
from uuid import uuid4

from src.academic.domain.entities.academic_period import AcademicPeriod, AcademicPeriodStatus
from src.academic.domain.entities.teacher_assignment import TeacherAssignment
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
