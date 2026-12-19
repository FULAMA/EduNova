"""
Tests d'intégration HTTP — Pointage collectif et accès enseignant (DM-043, E2, RB-PORT-003).

Scénarios vérifiés :
1. ADMIN pointe toute la classe en un appel (POST /attendance/bulk -> 201)
2. Le roster reflète le pointage collectif (GET /attendance/roster)
3. Un enseignant affecté à la classe peut lire le roster et pointer la classe
4. Un enseignant non affecté est refusé (403)
5. Un élève dupliqué dans le payload est rejeté (400)
6. Un élève sans affectation active est rejeté (400)
7. Un PARENT/STUDENT ne peut ni lire le roster ni pointer (403)
8. Le refus d'enseignant ne crée aucun relevé partiel (atomicité)
"""

from datetime import date, datetime, timezone
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from src.academic.domain.entities.academic_class import AcademicClass
from src.academic.domain.entities.academic_period import AcademicPeriod
from src.identity.domain.entities.user import User
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership


def _client_for(role: str, container=None):
    container = container or ApplicationContainer(database_path=":memory:")
    user = User(uuid4(), f"{role.lower()}-{uuid4().hex[:6]}@example.test", "hash", role)
    container._user_repository().save(user)
    seed_membership(container, user.id, role=role)
    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=user.id, role=role, tenant_id=TEST_TENANT_ID,
    )
    client = TestClient(create_app(container))
    client.headers["Authorization"] = f"Bearer {token}"
    return client, container, user


def _seed_classroom(container, admin_id, student_count=2):
    """Année active + période + classe + élèves affectés. Retourne (year_id, period_id, class_id, student_ids)."""
    class_id = uuid4()
    container._academic_class_repository().save(AcademicClass(class_id, TEST_TENANT_ID, "3eme A"))

    admin_client, _, _ = _client_for("ADMIN", container)
    year_id = admin_client.post("/academic-years", json={
        "label": "2026-2027",
        "start_date": "2026-09-01", "end_date": "2027-07-31",
    }).json()["id"]
    assert admin_client.post(f"/academic-years/{year_id}/activate").status_code == 200

    period_id = uuid4()
    container._academic_period_repository().save(AcademicPeriod(
        id=period_id, tenant_id=TEST_TENANT_ID, name="Trimestre 1",
        start_date=date(2026, 9, 1), end_date=date(2026, 12, 20),
        academic_year_id=UUID(year_id),
    ))

    student_ids = []
    for index in range(student_count):
        student_id = uuid4()
        with container._database.connect() as connection:
            connection.execute(
                "INSERT INTO students (id, tenant_id, first_name, last_name, active) VALUES (?, ?, ?, ?, 1)",
                (str(student_id), str(TEST_TENANT_ID), f"Eleve{index}", "Test"),
            )
        now = datetime.now(timezone.utc).isoformat()
        with container._database.connect() as connection:
            connection.execute(
                """INSERT INTO student_assignments
                   (id, tenant_id, student_id, academic_year_id, academic_class_id,
                    academic_option_id, status, created_by, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, NULL, 'ACTIVE', ?, ?, ?)""",
                (str(uuid4()), str(TEST_TENANT_ID), str(student_id), str(year_id),
                 str(class_id), str(admin_id), now, now),
            )
        student_ids.append(student_id)
    return year_id, period_id, class_id, student_ids


def _assign_teacher(container, teacher_id, class_id, year_id, admin_id):
    admin_client, _, _ = _client_for("ADMIN", container)
    subject_id = admin_client.post("/academic-catalogues/subjects", json={
        "name": f"Maths-{uuid4().hex[:6]}", "code": f"M{uuid4().hex[:6]}", "coefficient": 2,
    }).json()["id"]
    with container._database.connect() as connection:
        connection.execute(
            """INSERT INTO teacher_assignments
               (tenant_id, teacher_user_id, academic_class_id, subject_id, academic_year_id,
                assigned_by, assigned_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (str(TEST_TENANT_ID), str(teacher_id), str(class_id), str(subject_id),
             str(year_id), str(admin_id), datetime.now(timezone.utc).isoformat()),
        )


def test_admin_records_whole_class_at_once():
    client, container, admin = _client_for("ADMIN")
    year_id, period_id, class_id, student_ids = _seed_classroom(container, admin.id)

    resp = client.post("/attendance/bulk", json={
        "academic_class_id": str(class_id),
        "academic_year_id": str(year_id),
        "academic_period_id": str(period_id),
        "attendance_date": "2026-10-05",
        "entries": [
            {"student_id": str(student_ids[0]), "status": "PRESENT"},
            {"student_id": str(student_ids[1]), "status": "ABSENT", "justified": True},
        ],
    })
    assert resp.status_code == 201, resp.text
    recorded = resp.json()
    assert len(recorded) == 2
    assert {r["status"] for r in recorded} == {"PRESENT", "ABSENT"}

    roster = client.get(
        f"/attendance/roster?academic_class_id={class_id}"
        f"&academic_period_id={period_id}&attendance_date=2026-10-05"
    ).json()
    statuses = {entry["student_id"]: entry["status"] for entry in roster}
    assert statuses[str(student_ids[0])] == "PRESENT"
    assert statuses[str(student_ids[1])] == "ABSENT"
    by_student = {entry["student_id"]: entry for entry in roster}
    assert by_student[str(student_ids[0])]["justified"] is False
    assert by_student[str(student_ids[1])]["justified"] is True


def test_bulk_conflict_rolls_back_every_new_record():
    client, container, admin = _client_for("ADMIN")
    year_id, period_id, class_id, student_ids = _seed_classroom(container, admin.id)

    existing = client.post("/attendance", json={
        "student_id": str(student_ids[1]),
        "academic_class_id": str(class_id),
        "academic_year_id": str(year_id),
        "academic_period_id": str(period_id),
        "attendance_date": "2026-10-05",
        "status": "PRESENT",
    })
    assert existing.status_code == 201, existing.text

    response = client.post("/attendance/bulk", json={
        "academic_class_id": str(class_id),
        "academic_year_id": str(year_id),
        "academic_period_id": str(period_id),
        "attendance_date": "2026-10-05",
        "entries": [
            {"student_id": str(student_ids[0]), "status": "ABSENT"},
            {"student_id": str(student_ids[1]), "status": "ABSENT"},
        ],
    })
    assert response.status_code == 409

    roster = client.get(
        f"/attendance/roster?academic_class_id={class_id}"
        f"&academic_period_id={period_id}&attendance_date=2026-10-05"
    )
    by_student = {entry["student_id"]: entry for entry in roster.json()}
    assert by_student[str(student_ids[0])]["status"] is None
    assert by_student[str(student_ids[1])]["status"] == "PRESENT"


def test_direction_office_member_can_roster_and_bulk_record():
    admin_client, container, admin = _client_for("ADMIN")
    year_id, period_id, class_id, student_ids = _seed_classroom(container, admin.id)
    office_client, _, _ = _client_for("DIRECTION", container)

    roster = office_client.get(
        f"/attendance/roster?academic_class_id={class_id}"
        f"&academic_period_id={period_id}&attendance_date=2026-10-05"
    )
    assert roster.status_code == 200
    assert len(roster.json()) == 2
    assert office_client.get('/academic-catalogues/periods').status_code == 200

    response = office_client.post("/attendance/bulk", json={
        "academic_class_id": str(class_id),
        "academic_year_id": str(year_id),
        "academic_period_id": str(period_id),
        "attendance_date": "2026-10-05",
        "entries": [
            {"student_id": str(student_ids[0]), "status": "PRESENT"},
            {"student_id": str(student_ids[1]), "status": "ABSENT", "justified": True},
        ],
    })
    assert response.status_code == 201, response.text
    assert all(item["recorded_by"] for item in response.json())

    # DIRECTION peut aussi consulter les relevés et corriger avec contrôle de version.
    record_id = response.json()[1]["id"]
    records = office_client.get(
        f"/attendance/students/{student_ids[1]}/records?academic_period_id={period_id}"
    )
    assert records.status_code == 200
    corrected = office_client.put(f"/attendance/{record_id}", json={
        "status": "ABSENT", "justified": False, "expected_version": 1,
    })
    assert corrected.status_code == 200
    assert corrected.json()["version"] == 2


def test_assigned_teacher_can_roster_and_bulk_record():
    client, container, admin = _client_for("ADMIN")
    year_id, period_id, class_id, student_ids = _seed_classroom(container, admin.id)
    teacher_client, _, teacher = _client_for("TEACHER", container)
    _assign_teacher(container, teacher.id, class_id, year_id, admin.id)

    roster = teacher_client.get(
        f"/attendance/roster?academic_class_id={class_id}"
        f"&academic_period_id={period_id}&attendance_date=2026-10-05"
    )
    assert roster.status_code == 200
    assert len(roster.json()) == 2

    resp = teacher_client.post("/attendance/bulk", json={
        "academic_class_id": str(class_id),
        "academic_year_id": str(year_id),
        "academic_period_id": str(period_id),
        "attendance_date": "2026-10-05",
        "entries": [
            {"student_id": str(student_ids[0]), "status": "LATE"},
            {"student_id": str(student_ids[1]), "status": "PRESENT"},
        ],
    })
    assert resp.status_code == 201, resp.text


def test_unassigned_teacher_is_rejected_without_partial_writes():
    client, container, admin = _client_for("ADMIN")
    year_id, period_id, class_id, student_ids = _seed_classroom(container, admin.id)
    teacher_client, _, teacher = _client_for("TEACHER", container)

    resp = teacher_client.post("/attendance/bulk", json={
        "academic_class_id": str(class_id),
        "academic_year_id": str(year_id),
        "academic_period_id": str(period_id),
        "attendance_date": "2026-10-05",
        "entries": [{"student_id": str(student_ids[0]), "status": "PRESENT"}],
    })
    assert resp.status_code == 403

    # Aucun relevé créé (atomicité du refus)
    roster = client.get(
        f"/attendance/roster?academic_class_id={class_id}"
        f"&academic_period_id={period_id}&attendance_date=2026-10-05"
    ).json()
    assert all(entry["status"] is None for entry in roster)


def test_unassigned_teacher_cannot_read_roster():
    client, container, admin = _client_for("ADMIN")
    year_id, period_id, class_id, _ = _seed_classroom(container, admin.id)
    teacher_client, _, _ = _client_for("TEACHER", container)

    resp = teacher_client.get(
        f"/attendance/roster?academic_class_id={class_id}"
        f"&academic_period_id={period_id}&attendance_date=2026-10-05"
    )
    assert resp.status_code == 403


def test_duplicate_student_in_payload_rejected():
    client, container, admin = _client_for("ADMIN")
    year_id, period_id, class_id, student_ids = _seed_classroom(container, admin.id)

    resp = client.post("/attendance/bulk", json={
        "academic_class_id": str(class_id),
        "academic_year_id": str(year_id),
        "academic_period_id": str(period_id),
        "attendance_date": "2026-10-05",
        "entries": [
            {"student_id": str(student_ids[0]), "status": "PRESENT"},
            {"student_id": str(student_ids[0]), "status": "ABSENT"},
        ],
    })
    assert resp.status_code == 400


def test_student_without_active_assignment_rejected():
    client, container, admin = _client_for("ADMIN")
    year_id, period_id, class_id, student_ids = _seed_classroom(container, admin.id)
    outsider = uuid4()
    with container._database.connect() as connection:
        connection.execute(
            "INSERT INTO students (id, tenant_id, first_name, last_name, active) VALUES (?, ?, 'Hors', 'Classe', 1)",
            (str(outsider), str(TEST_TENANT_ID)),
        )

    resp = client.post("/attendance/bulk", json={
        "academic_class_id": str(class_id),
        "academic_year_id": str(year_id),
        "academic_period_id": str(period_id),
        "attendance_date": "2026-10-05",
        "entries": [{"student_id": str(outsider), "status": "PRESENT"}],
    })
    assert resp.status_code == 400


def test_suspended_student_cannot_be_pointed_even_with_stale_active_assignment():
    client, container, admin = _client_for("ADMIN")
    year_id, period_id, class_id, student_ids = _seed_classroom(container, admin.id)
    with container._database.connect() as connection:
        connection.execute(
            "UPDATE students SET active = 0 WHERE tenant_id = ? AND id = ?",
            (str(TEST_TENANT_ID), str(student_ids[1])),
        )

    response = client.post("/attendance/bulk", json={
        "academic_class_id": str(class_id),
        "academic_year_id": str(year_id),
        "academic_period_id": str(period_id),
        "attendance_date": "2026-10-05",
        "entries": [
            {"student_id": str(student_ids[0]), "status": "PRESENT"},
            {"student_id": str(student_ids[1]), "status": "ABSENT"},
        ],
    })
    assert response.status_code == 400
    with container._database.connect() as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM attendance_records WHERE tenant_id = ?",
            (str(TEST_TENANT_ID),),
        ).fetchone()[0]
    assert count == 0


def test_parent_and_student_cannot_access_roster_or_bulk():
    client, container, admin = _client_for("ADMIN")
    year_id, period_id, class_id, student_ids = _seed_classroom(container, admin.id)
    parent_client, _, _ = _client_for("PARENT", container)

    assert parent_client.get(
        f"/attendance/roster?academic_class_id={class_id}"
        f"&academic_period_id={period_id}&attendance_date=2026-10-05"
    ).status_code == 403
    assert parent_client.post("/attendance/bulk", json={
        "academic_class_id": str(class_id),
        "academic_year_id": str(year_id),
        "academic_period_id": str(period_id),
        "attendance_date": "2026-10-05",
        "entries": [{"student_id": str(student_ids[0]), "status": "PRESENT"}],
    }).status_code == 403


def test_roster_authorization_uses_active_tenant_membership_role():
    admin_client, container, admin = _client_for("ADMIN")
    year_id, period_id, class_id, _ = _seed_classroom(container, admin.id)
    office_client, _, office = _client_for("DIRECTION", container)

    # The global user role must never override the active tenant membership role.
    with container._database.connect() as connection:
        connection.execute(
            "UPDATE memberships SET role='PARENT' WHERE user_id=? AND tenant_id=?",
            (str(office.id), str(TEST_TENANT_ID)),
        )

    response = office_client.get(
        f"/attendance/roster?academic_class_id={class_id}"
        f"&academic_period_id={period_id}&attendance_date=2026-10-05"
    )
    assert response.status_code == 403


def test_canonical_prof_role_can_roster_and_bulk_record():
    client, container, admin = _client_for("ADMIN")
    year_id, period_id, class_id, student_ids = _seed_classroom(container, admin.id)
    prof_client, _, prof = _client_for("PROF", container)
    _assign_teacher(container, prof.id, class_id, year_id, admin.id)

    roster = prof_client.get(
        f"/attendance/roster?academic_class_id={class_id}"
        f"&academic_period_id={period_id}&attendance_date=2026-10-05"
    )
    assert roster.status_code == 200
    response = prof_client.post("/attendance/bulk", json={
        "academic_class_id": str(class_id),
        "academic_year_id": str(year_id),
        "academic_period_id": str(period_id),
        "attendance_date": "2026-10-05",
        "entries": [{"student_id": str(student_ids[0]), "status": "PRESENT"}],
    })
    assert response.status_code == 201, response.text
