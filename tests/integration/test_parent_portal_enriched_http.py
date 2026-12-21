"""
Tests d'intégration HTTP — Portail parent enrichi (RB-PORT-001, E4).

Scénarios vérifiés :
1. Le parent consulte les présences de son enfant (GET /parent-portal/students/{id}/attendance)
2. Le parent consulte la situation financière de son enfant (GET .../billing/summary)
3. Un parent non rattaché est refusé (403) sur présences et frais
4. Un parent ne voit pas les présences d'un élève d'un autre établissement
"""

from datetime import date, datetime, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

from src.academic.domain.entities.attendance import Attendance, AttendanceStatus
from src.identity.domain.entities.parent_student_link import ParentStudentLink, RelationshipType
from src.identity.domain.entities.user import User
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership


def _client_for(role: str, container, user: User | None = None):
    user = user or User(uuid4(), f"{role.lower()}-{uuid4().hex[:6]}@example.test", "hash", role)
    container._user_repository().save(user)
    seed_membership(container, user.id, role=role)
    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=user.id, role=role, tenant_id=TEST_TENANT_ID,
    )
    client = TestClient(create_app(container))
    client.headers["Authorization"] = f"Bearer {token}"
    return client, container, user


def _seed_child(container, parent_id):
    """Élève rattaché au parent + année/classe/période + présences. Retourne (student_id, period_id)."""
    student_id, period_id, year_id, class_id = uuid4(), uuid4(), uuid4(), uuid4()
    with container._database.connect() as connection:
        connection.execute(
            "INSERT INTO students (id, tenant_id, first_name, last_name, active) VALUES (?, ?, ?, ?, 1)",
            (str(student_id), str(TEST_TENANT_ID), "Junior", "Tshilombo"),
        )
        connection.execute(
            "INSERT INTO academic_years (id, tenant_id, label, start_date, end_date, status) "
            "VALUES (?, ?, ?, ?, ?, 'ACTIVE')",
            (str(year_id), str(TEST_TENANT_ID), "2026-2027", "2026-09-01", "2027-07-31"),
        )
        connection.execute(
            "INSERT INTO academic_periods (id, tenant_id, name, start_date, end_date, academic_year_id, status) "
            "VALUES (?, ?, ?, ?, ?, ?, 'ACTIVE')",
            (str(period_id), str(TEST_TENANT_ID), "Trimestre 1",
             "2026-09-01", "2026-12-20", str(year_id)),
        )
        connection.execute(
            "INSERT INTO academic_classes (id, tenant_id, name) VALUES (?, ?, ?)",
            (str(class_id), str(TEST_TENANT_ID), "3eme A"),
        )

    container._parent_student_link_repository().save(ParentStudentLink(
        tenant_id=TEST_TENANT_ID,
        parent_user_id=parent_id,
        student_id=student_id,
        relationship_type=RelationshipType.FATHER,
        created_by=parent_id,
        created_at=datetime.now(timezone.utc),
    ))

    attendance_repo = container._attendance_repository()
    for attendance_date, status in (
        (date(2026, 10, 3), AttendanceStatus.ABSENT),
        (date(2026, 10, 4), AttendanceStatus.PRESENT),
    ):
        attendance_repo.record(Attendance(
            id=uuid4(), tenant_id=TEST_TENANT_ID, student_id=student_id,
            academic_class_id=class_id, academic_year_id=year_id,
            academic_period_id=period_id, attendance_date=attendance_date,
            status=status, justified=False, recorded_by=None,
        ))
    return student_id, period_id


def test_parent_reads_child_attendance():
    container = ApplicationContainer(database_path=":memory:")
    parent_client, _, parent = _client_for("PARENT", container)
    student_id, period_id = _seed_child(container, parent.id)

    resp = parent_client.get(
        f"/parent-portal/students/{student_id}/attendance?academic_period_id={period_id}"
    )
    assert resp.status_code == 200, resp.text
    records = resp.json()
    assert len(records) == 2
    assert {r["status"] for r in records} == {"ABSENT", "PRESENT"}


def test_parent_attendance_periods_are_scoped_to_linked_children():
    container = ApplicationContainer(database_path=":memory:")
    parent_client, _, parent = _client_for("PARENT", container)
    student_id, period_id = _seed_child(container, parent.id)
    other_parent_client, _, _ = _client_for("PARENT", container)

    periods = parent_client.get(f"/parent-portal/students/{student_id}/periods")
    assert periods.status_code == 200, periods.text
    assert [period["id"] for period in periods.json()] == [str(period_id)]
    assert other_parent_client.get(
        f"/parent-portal/students/{student_id}/periods"
    ).status_code == 403


def test_unlinked_parent_is_rejected_for_attendance_and_fees():
    container = ApplicationContainer(database_path=":memory:")
    _, _, parent = _client_for("PARENT", container)
    student_id, period_id = _seed_child(container, parent.id)
    other_client, _, _ = _client_for("PARENT", container)

    assert other_client.get(
        f"/parent-portal/students/{student_id}/attendance?academic_period_id={period_id}"
    ).status_code == 403
    assert other_client.get(
        f"/parent-portal/students/{student_id}/billing/summary"
    ).status_code == 403


def test_parent_reads_child_billing_summary_empty():
    container = ApplicationContainer(database_path=":memory:")
    parent_client, _, parent = _client_for("PARENT", container)
    student_id, _ = _seed_child(container, parent.id)

    resp = parent_client.get(f"/parent-portal/students/{student_id}/billing/summary")
    assert resp.status_code == 200, resp.text
    assert resp.json()["balances"] == []


def test_parent_cannot_read_other_tenant_student():
    container = ApplicationContainer(database_path=":memory:")
    parent_client, _, parent = _client_for("PARENT", container)
    student_id, period_id = _seed_child(container, parent.id)

    other_container = ApplicationContainer(database_path=":memory:")
    other_client, _, _ = _client_for("PARENT", other_container)

    resp = other_client.get(
        f"/parent-portal/students/{student_id}/attendance?academic_period_id={period_id}"
    )
    assert resp.status_code == 403
