from uuid import uuid4

from datetime import date, datetime, timezone
from fastapi.testclient import TestClient

from src.infrastructure.security.jwt_service import JwtService
from src.identity.domain.entities.user import User
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership
from src.infrastructure.repositories.sqlite_deliberation_repository import SQLiteDeliberationRepository
from src.academic.domain.entities.academic_year import AcademicYear, AcademicYearStatus
from src.academic.domain.entities.academic_period import (
    AcademicPeriod,
    AcademicPeriodStatus,
)
from src.academic.domain.entities.academic_class import AcademicClass
from src.academic.domain.entities.class_subject import ClassSubject
from src.academic.domain.entities.student_assignment import StudentAssignment, StudentAssignmentStatus
from src.academic.domain.entities.subject import Subject
from src.infrastructure.repositories.sqlite_academic_year_repository import SQLiteAcademicYearRepository
from src.infrastructure.repositories.sqlite_academic_period_repository import SQLiteAcademicPeriodRepository
from src.infrastructure.repositories.sqlite_academic_class_repository import SQLiteAcademicClassRepository
from src.infrastructure.repositories.sqlite_class_subject_repository import SQLiteClassSubjectRepository
from src.infrastructure.repositories.sqlite_student_assignment_repository import SQLiteStudentAssignmentRepository
from src.infrastructure.repositories.sqlite_subject_repository import SQLiteSubjectRepository
from src.infrastructure.repositories.sqlite_teacher_assignment_repository import SQLiteTeacherAssignmentRepository
from src.academic.domain.entities.teacher_assignment import TeacherAssignment




def seed_eligible_context(container, user_id, student_id, period_id, subject_count=2):
    year_id, class_id = uuid4(), uuid4()
    SQLiteAcademicYearRepository(container._database).save(AcademicYear(
        year_id, TEST_TENANT_ID, "2026-2027", date(2026, 9, 1), date(2027, 6, 30), AcademicYearStatus.ACTIVE,
    ))
    SQLiteAcademicClassRepository(container._database).save(AcademicClass(class_id, TEST_TENANT_ID, "6e"))
    container._test_academic_year_id = year_id
    container._test_academic_class_id = class_id
    SQLiteAcademicPeriodRepository(container._database).save(AcademicPeriod(
        period_id, TEST_TENANT_ID, "Trimestre 1", date(2026, 9, 1),
        date(2026, 12, 20), year_id, AcademicPeriodStatus.ACTIVE,
    ))
    now = datetime.now(timezone.utc)
    SQLiteStudentAssignmentRepository(container._database).save(StudentAssignment(
        uuid4(), TEST_TENANT_ID, student_id, year_id, class_id, None,
        StudentAssignmentStatus.ACTIVE, user_id, now, now,
    ))
    subjects = []
    subject_repository = SQLiteSubjectRepository(container._database)
    class_subject_repository = SQLiteClassSubjectRepository(container._database)
    for index in range(subject_count):
        subject = Subject(uuid4(), TEST_TENANT_ID, f"Matiere {index + 1}", f"T{uuid4().hex[:8]}", 1)
        subject_repository.save(subject)
        class_subject_repository.save(ClassSubject(
            uuid4(), TEST_TENANT_ID, class_id, subject.id, float(index + 2), active=True,
        ))
        subjects.append(subject)
    container._test_subjects = tuple(subjects)
    return tuple(subjects)


def create_authenticated_client(student_id, role="ADMIN", active=True, raise_server_exceptions=True, period_id=None, subject_count=2):
    container = ApplicationContainer(
        database_path=":memory:"
    )
    app = create_app(container)
    client = TestClient(app, raise_server_exceptions=raise_server_exceptions)
    app.state.container = container

    user = User(
        id=uuid4(),
        email=f"{role.lower()}-{uuid4()}@edunova.com",
        password_hash="hashed-password",
        role=role,
        is_active=active,
    )

    container._user_repository().save(user)

    seed_membership(
        container,
        user.id,
        tenant_id=TEST_TENANT_ID,
        role=role,
    )

    with container._database.connect() as connection:
        connection.execute(
            """
            INSERT INTO students (
                id,
                tenant_id,
                first_name,
                last_name,
                email,
                phone,
                active
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(student_id),
                str(TEST_TENANT_ID),
                "Test",
                "Student",
                None,
                None,
                1,
            ),
        )

    if period_id is not None and role == "ADMIN":
        seed_eligible_context(container, user.id, student_id, period_id, subject_count)

    jwt_service = JwtService(secret_key=TEST_JWT_SECRET)

    token = jwt_service.create_access_token(
        user_id=user.id,
        role=role,
        tenant_id=TEST_TENANT_ID,
    )

    client.headers.update(
        {
            "Authorization": f"Bearer {token}"
        }
    )

    return client


def test_academic_record_writes_require_admin_role():
    student_id = uuid4()
    period_id = uuid4()
    client = create_authenticated_client(student_id, role="TEACHER")

    create_response = client.post(
        "/academic-records",
        json={"student_id": str(student_id), "academic_period_id": str(period_id), "total_credits": 30.0},
    )
    add_response = client.post(
        f"/academic-records/{student_id}/{period_id}/subjects",
        json={"subject_id": str(uuid4()), "average": 15.0},
    )

    assert create_response.status_code == 403
    assert add_response.status_code == 403


def test_academic_record_writes_reject_inactive_account_with_valid_token():
    student_id = uuid4()
    period_id = uuid4()
    client = create_authenticated_client(student_id, active=False)

    create_response = client.post(
        "/academic-records",
        json={"student_id": str(student_id), "academic_period_id": str(period_id), "total_credits": 30.0},
    )
    add_response = client.post(
        f"/academic-records/{student_id}/{period_id}/subjects",
        json={"subject_id": str(uuid4()), "average": 15.0},
    )

    assert create_response.status_code == 401
    assert create_response.json()["detail"] == "Compte desactive."
    assert add_response.status_code == 401
    assert add_response.json()["detail"] == "Compte desactive."


def test_academic_record_api_rejects_non_finite_numeric_values():
    student_id = uuid4()
    period_id = uuid4()
    client = create_authenticated_client(student_id, period_id=period_id)

    create_response = client.post(
        "/academic-records",
        json={"student_id": str(student_id), "academic_period_id": str(period_id), "total_credits": "Infinity"},
    )
    add_response = client.post(
        f"/academic-records/{student_id}/{period_id}/subjects",
        json={"subject_id": str(uuid4()), "average": "NaN"},
    )

    assert create_response.status_code == 422
    assert add_response.status_code == 422


def test_subject_result_and_integration_event_are_committed_together():
    student_id = uuid4()
    period_id = uuid4()
    client = create_authenticated_client(student_id, raise_server_exceptions=False, period_id=period_id)
    container = client.app.state.container

    assert client.post(
        "/academic-records",
        json={"student_id": str(student_id), "academic_period_id": str(period_id), "total_credits": 30.0},
    ).status_code == 201

    subject_id = container._test_subjects[0].id
    response = client.post(
        f"/academic-records/{student_id}/{period_id}/subjects",
        json={"subject_id": str(subject_id), "average": 15.0, "reason": "Reprise historique validée", "provenance": "Dossier scolaire papier"},
    )
    assert response.status_code == 201, response.text

    persisted = container._student_academic_record_repository().find_by_student_and_period(
        student_id, period_id, TEST_TENANT_ID
    )
    assert persisted is not None
    assert [result.subject_id for result in persisted.subject_results] == [subject_id]
    with container._database.connect() as connection:
        event = connection.execute(
            "SELECT event_type,status,payload_json,actor_id FROM integration_outbox WHERE tenant_id=?",
            (str(TEST_TENANT_ID),),
        ).fetchone()
    assert event is not None
    assert event["event_type"] == "academic.subject_result_added"
    assert event["status"] == "PENDING"
    assert event["actor_id"]
    assert str(subject_id) in event["payload_json"]


def test_full_academic_record_http_sqlite_workflow():
    student_id = uuid4()
    academic_period_id = uuid4()
    client = create_authenticated_client(student_id, period_id=academic_period_id)
    math_subject_id, physics_subject_id = (subject.id for subject in client.app.state.container._test_subjects)

    response = client.post(
        "/academic-records",
        json={
            "student_id": str(student_id),
            "academic_period_id": str(academic_period_id),
            "total_credits": 30.0,
        },
    )

    assert response.status_code == 201

    response = client.post(
        f"/academic-records/{student_id}/{academic_period_id}/subjects",
        json={
            "subject_id": str(math_subject_id),
            "average": 15.0,
            "reason": "Saisie exceptionnelle de test",
            "provenance": "Relevé vérifié",
        },
    )

    assert response.status_code == 201

    response = client.post(
        f"/academic-records/{student_id}/{academic_period_id}/subjects",
        json={
            "subject_id": str(physics_subject_id),
            "average": 12.0,
            "reason": "Saisie exceptionnelle de test",
            "provenance": "Relevé vérifié",
        },
    )

    assert response.status_code == 201

    response = client.get(
        f"/academic-records/{student_id}/{academic_period_id}"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["student_id"] == str(student_id)
    assert data["academic_period_id"] == str(academic_period_id)
    assert data["total_credits"] == 30.0
    assert len(data["subject_results"]) == 2


def test_duplicate_academic_record_create_keeps_http_conflict_contract():
    student_id = uuid4()
    period_id = uuid4()
    client = create_authenticated_client(student_id, period_id=period_id)
    payload = {
        "student_id": str(student_id),
        "academic_period_id": str(period_id),
        "total_credits": 30.0,
    }

    assert client.post("/academic-records", json=payload).status_code == 201
    duplicate = client.post("/academic-records", json=payload)

    assert duplicate.status_code == 409
    assert duplicate.json()["detail"] == "Academic record already exists"




def test_academic_record_read_returns_real_subject_values_without_mutation():
    student_id = uuid4()
    period_id = uuid4()
    client = create_authenticated_client(student_id, period_id=period_id)
    subject_id = client.app.state.container._test_subjects[0].id
    assert client.post("/academic-records", json={"student_id": str(student_id), "academic_period_id": str(period_id), "total_credits": 24.0}).status_code == 201
    assert client.post(f"/academic-records/{student_id}/{period_id}/subjects", json={"subject_id": str(subject_id), "average": 14.5, "reason": "Reprise historique validée", "provenance": "Dossier scolaire papier"}).status_code == 201

    before = client.get(f"/academic-records/{student_id}/{period_id}").json()
    after = client.get(f"/academic-records/{student_id}/{period_id}").json()

    assert before == after
    assert before["general_average"] == 14.5
    assert before["subject_results"][0]["average"] == 14.5
    assert before["subject_results"][0]["coefficient"] == 2.0


def test_academic_record_period_list_only_returns_records_for_student():
    student_id = uuid4()
    period_id = uuid4()
    client = create_authenticated_client(student_id, period_id=period_id)
    assert client.post("/academic-records", json={"student_id": str(student_id), "academic_period_id": str(period_id), "total_credits": 24.0}).status_code == 201

    response = client.get(f"/academic-records/students/{student_id}/periods")

    assert response.status_code == 200
    assert response.json() == [{"id": str(period_id), "name": "Trimestre 1"}]
    assert client.get(f"/academic-records/students/{uuid4()}/periods").json() == []


def test_academic_record_read_rejects_unknown_period():
    student_id = uuid4()
    client = create_authenticated_client(student_id)
    response = client.get(f"/academic-records/{student_id}/{uuid4()}")
    assert response.status_code == 404


def test_academic_record_read_rejects_teacher_role():
    student_id = uuid4()
    client = create_authenticated_client(student_id, role="TEACHER")
    response = client.get(f"/academic-records/{student_id}/{uuid4()}")
    assert response.status_code == 403


def test_direction_can_access_administrative_academic_record_workflow():
    student_id, period_id = uuid4(), uuid4()
    client = create_authenticated_client(student_id, role="DIRECTION")
    response = client.get(f"/academic-records/{student_id}/{period_id}")
    assert response.status_code == 404
    assert client.get(f"/academic-records/students/{student_id}/available-periods").status_code == 200


def test_academic_record_validation_correction_and_version_conflict():
    student_id = uuid4()
    period_id = uuid4()
    client = create_authenticated_client(student_id, period_id=period_id)

    assert client.post(
        "/academic-records",
        json={
            "student_id": str(student_id),
            "academic_period_id": str(period_id),
            "total_credits": 30.0,
        },
    ).status_code == 201

    validated = client.post(
        f"/academic-records/{student_id}/{period_id}/validate",
        json={"expected_version": 1},
    )
    assert validated.status_code == 200
    assert validated.json()["status"] == "VALIDATED"
    assert validated.json()["version"] == 2

    conflict = client.post(
        f"/academic-records/{student_id}/{period_id}/correct",
        json={
            "expected_version": 0,
            "reason": "Correction de test",
            "general_average": 16.0,
            "failed_subjects": 0,
            "credits_obtained": 30.0,
        },
    )
    assert conflict.status_code == 409

    corrected = client.post(
        f"/academic-records/{student_id}/{period_id}/correct",
        json={
            "expected_version": 2,
            "reason": "Correction de test",
            "general_average": 16.0,
            "failed_subjects": 0,
            "credits_obtained": 30.0,
        },
    )
    assert corrected.status_code == 200
    assert corrected.json()["status"] == "DRAFT"
    assert corrected.json()["version"] == 3

    history = client.get(
        f"/academic-records/{student_id}/{period_id}/history"
    )
    assert history.status_code == 200
    assert history.json()[-1]["operation"] == "CORRECTED"
    assert history.json()[-1]["reason"] == "Correction de test"


def test_http_correction_ignores_forged_aggregate_values():
    student_id, period_id = uuid4(), uuid4()
    client = create_authenticated_client(student_id, period_id=period_id)
    subjects = client.app.state.container._test_subjects

    assert client.post(
        "/academic-records",
        json={
            "student_id": str(student_id),
            "academic_period_id": str(period_id),
            "total_credits": 30.0,
        },
    ).status_code == 201

    for subject, average in zip(subjects, (14.0, 8.0)):
        assert client.post(
            f"/academic-records/{student_id}/{period_id}/subjects",
            json={"subject_id": str(subject.id), "average": average, "reason": "Saisie exceptionnelle de test", "provenance": "Relevé vérifié"},
        ).status_code == 201

    validated = client.post(
        f"/academic-records/{student_id}/{period_id}/validate",
        json={"expected_version": 3},
    )
    assert validated.status_code == 200

    corrected = client.post(
        f"/academic-records/{student_id}/{period_id}/correct",
        json={
            "expected_version": 4,
            "reason": "Correction de test",
            "general_average": 20.0,
            "failed_subjects": 99,
            "credits_obtained": 30.0,
        },
    )

    assert corrected.status_code == 200
    assert corrected.json()["general_average"] == 10.4
    assert corrected.json()["failed_subjects"] == 0
    assert corrected.json()["credits_obtained"] == 0.0


def test_academic_record_history_returns_404_when_record_does_not_exist():
    student_id, period_id = uuid4(), uuid4()
    client = create_authenticated_client(student_id)

    response = client.get(
        f"/academic-records/{student_id}/{period_id}/history"
    )

    assert response.status_code == 404


def test_academic_record_history_requires_admin_role():
    student_id, period_id = uuid4(), uuid4()
    client = create_authenticated_client(student_id, role="TEACHER")

    response = client.get(
        f"/academic-records/{student_id}/{period_id}/history"
    )

    assert response.status_code == 403


def test_academic_record_history_hides_corrupt_storage_error():
    student_id, period_id = uuid4(), uuid4()
    client = create_authenticated_client(student_id, period_id=period_id)

    assert client.post(
        "/academic-records",
        json={
            "student_id": str(student_id),
            "academic_period_id": str(period_id),
            "total_credits": 30.0,
        },
    ).status_code == 201
    assert client.post(
        f"/academic-records/{student_id}/{period_id}/validate",
        json={"expected_version": 1},
    ).status_code == 200

    database = client.app.state.container._database
    with database.connect() as connection:
        connection.execute(
            "UPDATE student_academic_record_history SET snapshot_json = ?",
            ("{invalid-json",),
        )

    response = client.get(f"/academic-records/{student_id}/{period_id}/history")

    assert response.status_code == 503
    assert response.json()["detail"] == "L'historique du dossier est temporairement indisponible."
    assert "invalid-json" not in response.text


def test_academic_record_history_returns_service_unavailable_when_storage_is_missing():
    student_id, period_id = uuid4(), uuid4()
    client = create_authenticated_client(student_id, period_id=period_id)

    assert client.post(
        "/academic-records",
        json={
            "student_id": str(student_id),
            "academic_period_id": str(period_id),
            "total_credits": 30.0,
        },
    ).status_code == 201
    assert client.post(
        f"/academic-records/{student_id}/{period_id}/validate",
        json={"expected_version": 1},
    ).status_code == 200

    database = client.app.state.container._database
    with database.connect() as connection:
        connection.execute("DROP TABLE student_academic_record_history")

    response = client.get(f"/academic-records/{student_id}/{period_id}/history")

    assert response.status_code == 503
    assert response.json()["detail"] == "L'historique du dossier est temporairement indisponible."


def test_deliberation_returns_404_when_record_does_not_exist():
    student_id, period_id = uuid4(), uuid4()
    client = create_authenticated_client(student_id)

    response = client.get(
        f"/academic-records/{student_id}/{period_id}/deliberation"
    )

    assert response.status_code == 404


def test_available_periods_and_subject_coefficients_come_from_eligible_assignments():
    student_id, period_id = uuid4(), uuid4()
    client = create_authenticated_client(student_id, period_id=period_id)
    container = client.app.state.container

    available = client.get(f"/academic-records/students/{student_id}/available-periods")
    assert available.status_code == 200
    assert available.json() == [{
        "id": str(period_id), "name": "Trimestre 1",
        "academic_year_id": str(container._academic_year_repository().list_by_tenant(TEST_TENANT_ID)[0].id),
        "academic_year_label": "2026-2027",
        "has_record": False,
    }]

    subjects = client.get(f"/academic-records/students/{student_id}/periods/{period_id}/subjects")
    assert subjects.status_code == 200
    assert [row["coefficient"] for row in subjects.json()] == [2.0, 3.0]

    assert client.post("/academic-records", json={
        "student_id": str(student_id), "academic_period_id": str(period_id), "total_credits": 30,
    }).status_code == 201
    forged = client.post(f"/academic-records/{student_id}/{period_id}/subjects", json={
        "subject_id": str(container._test_subjects[0].id), "average": 15, "coefficient": 999,
    })
    assert forged.status_code == 422
    added = client.post(f"/academic-records/{student_id}/{period_id}/subjects", json={
        "subject_id": str(container._test_subjects[0].id), "average": 15,
        "reason": "Reprise historique validée", "provenance": "Dossier scolaire papier",
    })
    assert added.status_code == 201
    assert added.json()["coefficient"] == 2.0
    assert client.get(f"/academic-records/students/{student_id}/available-periods").json()[0]["has_record"] is True


def test_inactive_class_subject_is_not_available_or_writable():
    student_id, period_id = uuid4(), uuid4()
    client = create_authenticated_client(student_id, period_id=period_id)
    container = client.app.state.container
    subject_id = container._test_subjects[0].id
    with container._database.connect() as connection:
        connection.execute("UPDATE class_subjects SET active = 0 WHERE subject_id = ?", (str(subject_id),))
    assert client.get(f"/academic-records/students/{student_id}/periods/{period_id}/subjects").json() == [
        {"id": str(container._test_subjects[1].id), "name": container._test_subjects[1].name, "coefficient": 3.0}
    ]
    assert client.post("/academic-records", json={
        "student_id": str(student_id), "academic_period_id": str(period_id), "total_credits": 30,
    }).status_code == 201
    rejected = client.post(f"/academic-records/{student_id}/{period_id}/subjects", json={
        "subject_id": str(subject_id), "average": 15,
        "reason": "Reprise historique validée", "provenance": "Dossier scolaire papier",
    })
    assert rejected.status_code == 404


def test_unlinked_historical_period_remains_visible_but_cannot_start_a_new_record():
    student_id, period_id = uuid4(), uuid4()
    client = create_authenticated_client(student_id, period_id=uuid4())
    container = client.app.state.container
    with container._database.connect() as connection:
        connection.execute(
            "INSERT INTO academic_periods (id, tenant_id, name, start_date, end_date) VALUES (?, ?, ?, ?, ?)",
            (str(period_id), str(TEST_TENANT_ID), "Ancienne periode", "2025-09-01", "2025-12-20"),
        )
    response = client.post("/academic-records", json={
        "student_id": str(student_id), "academic_period_id": str(period_id), "total_credits": 30,
    })
    assert response.status_code == 400
    assert "historique" in response.json()["detail"]
    assert all(row["id"] != str(period_id) for row in client.get(
        f"/academic-records/students/{student_id}/available-periods"
    ).json())


def test_manual_subject_result_is_reserved_to_administration():
    student_id, period_id = uuid4(), uuid4()
    admin_client = create_authenticated_client(student_id, period_id=period_id)
    container = admin_client.app.state.container
    subject = container._test_subjects[0]

    created = admin_client.post(
        "/academic-records",
        json={
            "student_id": str(student_id),
            "academic_period_id": str(period_id),
            "total_credits": 30.0,
        },
    )
    assert created.status_code == 201

    assigned_teacher = User(
        id=uuid4(),
        email=f"teacher-{uuid4()}@edunova.com",
        password_hash="hashed-password",
        role="TEACHER",
        is_active=True,
    )
    unassigned_teacher = User(
        id=uuid4(),
        email=f"teacher-{uuid4()}@edunova.com",
        password_hash="hashed-password",
        role="TEACHER",
        is_active=True,
    )
    container._user_repository().save(assigned_teacher)
    container._user_repository().save(unassigned_teacher)
    seed_membership(container, assigned_teacher.id, tenant_id=TEST_TENANT_ID, role="TEACHER")
    seed_membership(container, unassigned_teacher.id, tenant_id=TEST_TENANT_ID, role="TEACHER")

    now = datetime.now(timezone.utc)
    SQLiteTeacherAssignmentRepository(container._database).save(TeacherAssignment(
        tenant_id=TEST_TENANT_ID,
        teacher_user_id=assigned_teacher.id,
        academic_class_id=container._test_academic_class_id,
        subject_id=subject.id,
        academic_year_id=container._test_academic_year_id,
        assigned_by=assigned_teacher.id,
        assigned_at=now,
    ))

    jwt_service = JwtService(secret_key=TEST_JWT_SECRET)

    def teacher_client(user):
        client = TestClient(admin_client.app)
        token = jwt_service.create_access_token(
            user_id=user.id,
            role="TEACHER",
            tenant_id=TEST_TENANT_ID,
        )
        client.headers.update({"Authorization": f"Bearer {token}"})
        return client

    assigned_response = teacher_client(assigned_teacher).post(
        f"/academic-records/{student_id}/{period_id}/subjects",
        json={"subject_id": str(subject.id), "average": 15.5, "reason": "Correction", "provenance": "Relevé"},
    )
    assert assigned_response.status_code == 403

    manual_result = admin_client.post(
        f"/academic-records/{student_id}/{period_id}/subjects",
        json={"subject_id": str(subject.id), "average": 15.5,
              "reason": "Reprise historique validée", "provenance": "Relevé signé"},
    )
    assert manual_result.status_code == 201
    history = admin_client.get(f"/academic-records/{student_id}/{period_id}/history")
    assert history.status_code == 200
    assert history.json()[-1]["actor_id"]
    assert history.json()[-1]["operation"] == "MANUAL_SUBJECT_RESULT_ADDED"
    assert "Reprise historique validée" in history.json()[-1]["reason"]
    assert "Relevé signé" in history.json()[-1]["reason"]

    denied = teacher_client(unassigned_teacher).post(
        f"/academic-records/{student_id}/{period_id}/subjects",
        json={"subject_id": str(container._test_subjects[1].id), "average": 12.0, "reason": "Correction", "provenance": "Relevé"},
    )
    assert denied.status_code == 403


def test_new_record_snapshots_active_school_policy_and_enforces_its_scale():
    student_id = uuid4()
    period_id = uuid4()
    client = create_authenticated_client(student_id, period_id=period_id)
    container = client.app.state.container

    created_policy = client.post("/academic-policies", json={
        "name": "Échelle cent points",
        "scope_type": "SCHOOL",
        "evaluation_mode": "NUMERIC",
        "grading_scale": 100,
        "passing_average": 50,
        "minimum_subject_average": 40,
        "max_failed_subjects": 1,
        "rounding_precision": 1,
        "effective_from": "2026-09-01",
    })
    assert created_policy.status_code == 201, created_policy.text
    policy = created_policy.json()
    activated = client.post(f"/academic-policies/{policy['id']}/activate")
    assert activated.status_code == 200, activated.text

    created_record = client.post("/academic-records", json={
        "student_id": str(student_id),
        "academic_period_id": str(period_id),
        "total_credits": 30.0,
    })
    assert created_record.status_code == 201, created_record.text

    record = container._student_academic_record_repository().find_by_student_and_period(
        student_id, period_id, TEST_TENANT_ID,
    )
    assert record is not None
    assert record.grading_scale == 100
    assert str(record.policy_profile_id) == policy["id"]
    assert record.policy_version == 1
    assert '"source": "CONFIGURED"' in record.policy_snapshot_json

    # Change the active school policy after record creation. The existing
    # record must continue to use its original 100-point snapshot.
    archived = client.post(f"/academic-policies/{policy['id']}/archive")
    assert archived.status_code == 200, archived.text
    replacement = client.post("/academic-policies", json={
        "name": "Nouvelle échelle cinquante points",
        "scope_type": "SCHOOL",
        "evaluation_mode": "NUMERIC",
        "grading_scale": 50,
        "passing_average": 25,
        "minimum_subject_average": 20,
        "max_failed_subjects": 1,
        "rounding_precision": 0,
        "effective_from": "2026-09-01",
    })
    assert replacement.status_code == 201, replacement.text
    assert client.post(f"/academic-policies/{replacement.json()['id']}/activate").status_code == 200

    subject_id = container._test_subjects[0].id
    accepted = client.post(
        f"/academic-records/{student_id}/{period_id}/subjects",
        json={"subject_id": str(subject_id), "average": 75, "reason": "Reprise historique validée", "provenance": "Dossier scolaire papier"},
    )
    assert accepted.status_code == 201, accepted.text
    persisted = container._student_academic_record_repository().find_by_student_and_period(
        student_id, period_id, TEST_TENANT_ID,
    )
    assert persisted.grading_scale == 100
    assert persisted.policy_profile_id == record.policy_profile_id
    assert persisted.policy_version == 1
    with container._database.connect() as connection:
        import sqlite3
        try:
            connection.execute(
                "UPDATE student_academic_records SET grading_scale = 50 WHERE tenant_id = ? AND student_id = ? AND academic_period_id = ?",
                (str(TEST_TENANT_ID), str(student_id), str(period_id)),
            )
        except sqlite3.IntegrityError as exc:
            assert "snapshot is immutable" in str(exc)
        else:
            raise AssertionError("The database must prevent rewriting a record policy snapshot.")

    rejected = client.post(
        f"/academic-records/{student_id}/{period_id}/subjects",
        json={"subject_id": str(container._test_subjects[1].id), "average": 101, "reason": "Correction", "provenance": "Relevé vérifié"},
    )
    assert rejected.status_code == 422
    assert "0 et 100" in rejected.json()["detail"]

    # The same frozen policy must drive deliberation and the report-card evidence.
    active_assignment = container._student_assignment_repository().list_by_student(
        student_id, TEST_TENANT_ID,
    )[0]
    validated_record = persisted.validate()
    container._student_academic_record_repository().save(
        validated_record, expected_version=persisted.version,
        operation="VALIDATED", actor_id=active_assignment.created_by,
    )
    prepared_deliberation = container.prepare_deliberation().execute(
        TEST_TENANT_ID, student_id, period_id, active_assignment.created_by,
    )
    assert prepared_deliberation.grading_scale == 100
    assert prepared_deliberation.policy_profile_id == record.policy_profile_id
    deliberation_repository = SQLiteDeliberationRepository(container._database)
    loaded_deliberation = deliberation_repository.find_by_id(
        prepared_deliberation.id, TEST_TENANT_ID,
    )
    assert loaded_deliberation.policy_snapshot_json == persisted.policy_snapshot_json
    validated_deliberation = deliberation_repository.validate(
        loaded_deliberation.id, TEST_TENANT_ID, loaded_deliberation.version,
        active_assignment.created_by,
    )
    report_card = container.prepare_report_card().build(
        TEST_TENANT_ID, student_id, period_id, validated_deliberation.id,
        active_assignment.created_by,
    )
    assert report_card.snapshot["policy_snapshot"] == persisted.policy_snapshot_json
    assert report_card.snapshot["grading_scale"] == 100


def test_policy_resolution_precedence_is_grade_then_year_then_school():
    student_id, period_id = uuid4(), uuid4()
    client = create_authenticated_client(student_id, period_id=period_id)
    container = client.app.state.container
    class_id = container._test_academic_class_id
    year_id = container._test_academic_year_id

    def create_and_activate(name, scope_type, scale, scope_id=None):
        payload = {
            "name": name, "scope_type": scope_type, "evaluation_mode": "NUMERIC",
            "grading_scale": scale, "passing_average": scale / 2,
            "minimum_subject_average": scale / 4, "max_failed_subjects": 2,
            "rounding_precision": 1, "effective_from": "2026-09-01",
        }
        if scope_id is not None:
            payload["scope_id"] = str(scope_id)
        response = client.post("/academic-policies", json=payload)
        assert response.status_code == 201, response.text
        profile = response.json()
        activated = client.post(f"/academic-policies/{profile['id']}/activate")
        assert activated.status_code == 200, activated.text
        return profile

    school_policy = create_and_activate("École", "SCHOOL", 100)
    year_policy = create_and_activate("Année", "ACADEMIC_YEAR", 80, year_id)

    structure = client.post("/academic-structures", json={"name": "Structure pour résolution"})
    assert structure.status_code == 201, structure.text
    profile_id = structure.json()["id"]
    cycle = client.post(f"/academic-structures/{profile_id}/nodes", json={
        "node_type": "CYCLE", "code": "CYCLE_TEST", "name": "Cycle test",
    })
    assert cycle.status_code == 201, cycle.text
    grade = client.post(f"/academic-structures/{profile_id}/nodes", json={
        "node_type": "GRADE", "code": "GRADE_TEST", "name": "Niveau test",
        "parent_node_id": cycle.json()["id"],
    })
    assert grade.status_code == 201, grade.text
    assert client.post(f"/academic-structures/{profile_id}/activate").status_code == 200
    assignment = client.post(f"/academic-structures/classes/{class_id}/assignment", json={
        "profile_id": profile_id, "grade_node_id": grade.json()["id"],
    })
    assert assignment.status_code == 201, assignment.text
    grade_policy = create_and_activate("Niveau", "GRADE", 60, grade.json()["id"])

    repository = container.manage_academic_policies()._repository
    resolved = repository.resolve_effective_policy(
        TEST_TENANT_ID, class_id, year_id, "2026-09-01",
    )
    assert resolved["id"] == grade_policy["id"]

    client.post(f"/academic-policies/{grade_policy['id']}/archive")
    resolved = repository.resolve_effective_policy(TEST_TENANT_ID, class_id, year_id, "2026-09-01")
    assert resolved["id"] == year_policy["id"]

    client.post(f"/academic-policies/{year_policy['id']}/archive")
    resolved = repository.resolve_effective_policy(TEST_TENANT_ID, class_id, year_id, "2026-09-01")
    assert resolved["id"] == school_policy["id"]
