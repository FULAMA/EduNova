from datetime import date
from uuid import uuid4

from fastapi.testclient import TestClient

from src.academic.domain.entities.academic_period import AcademicPeriod
from src.academic.domain.entities.student_academic_record import (
    AcademicRecordStatus,
    StudentAcademicRecord,
)
from src.identity.domain.entities.user import User
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership


def _admin_client():
    container = ApplicationContainer(database_path=":memory:")
    admin = User(uuid4(), "admin-deliberation@example.test", "hash", "ADMIN")
    container._user_repository().save(admin)
    seed_membership(container, admin.id, role="ADMIN")
    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=admin.id, role="ADMIN", tenant_id=TEST_TENANT_ID,
    )
    client = TestClient(create_app(container))
    client.headers["Authorization"] = f"Bearer {token}"
    return container, client, admin


def test_get_deliberation_is_read_only_and_post_prepares_it():
    container, client, admin = _admin_client()
    student_id, period_id = uuid4(), uuid4()
    with container._database.connect() as connection:
        connection.execute(
            "INSERT INTO students (id, tenant_id, first_name, last_name, email, active) VALUES (?, ?, 'Test', 'Student', NULL, 1)",
            (str(student_id), str(TEST_TENANT_ID)),
        )
    container._academic_period_repository().save(AcademicPeriod(
        period_id, TEST_TENANT_ID, "Période 1", date(2026, 9, 1), date(2026, 12, 20),
    ))
    container._student_academic_record_repository().save(StudentAcademicRecord(
        tenant_id=TEST_TENANT_ID, student_id=student_id, academic_period_id=period_id,
        subject_results=(), general_average=14.0, failed_subjects=0,
        credits_obtained=0, total_credits=30, status=AcademicRecordStatus.VALIDATED,
    ))
    path = f"/academic-records/{student_id}/{period_id}/deliberation"

    before = client.get(path)
    assert before.status_code == 404
    with container._database.connect() as connection:
        assert connection.execute("SELECT COUNT(*) FROM academic_deliberations").fetchone()[0] == 0

    prepared = client.post(path)
    assert prepared.status_code == 200, prepared.text
    assert prepared.json()["scope"] == "PERIOD"
    assert prepared.json()["decision"] == "ADMITTED"

    retrieved = client.get(path)
    assert retrieved.status_code == 200
    assert retrieved.json()["deliberation_id"] == prepared.json()["deliberation_id"]
    with container._database.connect() as connection:
        assert connection.execute("SELECT COUNT(*) FROM academic_deliberations").fetchone()[0] == 1


def test_empty_validated_record_cannot_generate_deliberation():
    container, client, _admin = _admin_client()
    student_id, period_id = uuid4(), uuid4()
    with container._database.connect() as connection:
        connection.execute(
            "INSERT INTO students (id, tenant_id, first_name, last_name, email, active) VALUES (?, ?, 'Empty', 'Record', NULL, 1)",
            (str(student_id), str(TEST_TENANT_ID)),
        )
    container._academic_period_repository().save(AcademicPeriod(
        period_id, TEST_TENANT_ID, "Période 1", date(2026, 9, 1), date(2026, 12, 20),
    ))
    container._student_academic_record_repository().save(StudentAcademicRecord(
        tenant_id=TEST_TENANT_ID, student_id=student_id, academic_period_id=period_id,
        subject_results=(), general_average=0.0, failed_subjects=0,
        credits_obtained=0, total_credits=30, status=AcademicRecordStatus.VALIDATED,
    ))
    response = client.post(f"/academic-records/{student_id}/{period_id}/deliberation")
    assert response.status_code == 400
    assert "aucun résultat de matière" in response.json()["detail"].lower()
