from datetime import date, datetime, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

from src.academic.domain.entities.academic_class import AcademicClass
from src.academic.domain.entities.academic_year import AcademicYear, AcademicYearStatus
from src.academic.domain.entities.class_subject import ClassSubject
from src.academic.domain.entities.subject import Subject
from src.academic.domain.entities.teacher_assignment import TeacherAssignment
from src.identity.domain.entities.user import User
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership


SESSION_DATE = date(2027, 1, 12)


def _client(role: str = "ADMIN", tenant_id=TEST_TENANT_ID):
    container = ApplicationContainer(database_path=":memory:")
    user = User(uuid4(), f"{role.lower()}-{uuid4().hex[:8]}@edunova.test", "hashed", role)
    container._user_repository().save(user)
    seed_membership(container, user.id, tenant_id=tenant_id, role=role)
    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=user.id, role=role, tenant_id=tenant_id,
    )
    client = TestClient(create_app(container))
    client.headers["Authorization"] = f"Bearer {token}"
    return client, container, user


def _seed_schedule(container, class_count: int = 1, teacher_count: int = 1):
    year_id = uuid4()
    container._academic_year_repository().save(
        AcademicYear(
            id=year_id, tenant_id=TEST_TENANT_ID, label="2026-2027",
            start_date=date(2026, 9, 1), end_date=date(2027, 6, 30),
            status=AcademicYearStatus.ACTIVE,
        )
    )
    subject_id = uuid4()
    container._subject_repository().save(
        Subject(
            id=subject_id, tenant_id=TEST_TENANT_ID, name="Mathématiques",
            code=f"MATH-{uuid4().hex[:5].upper()}", coefficient=2.0,
        )
    )
    classes = []
    for index in range(class_count):
        class_id = uuid4()
        classes.append(class_id)
        container._academic_class_repository().save(
            AcademicClass(id=class_id, tenant_id=TEST_TENANT_ID, name=f"Classe {index + 1}")
        )
        container._class_subject_repository().save(
            ClassSubject(
                id=uuid4(), tenant_id=TEST_TENANT_ID,
                academic_class_id=class_id, subject_id=subject_id, coefficient=2.0,
            )
        )
    teachers = []
    for index in range(teacher_count):
        teacher = User(uuid4(), f"teacher-{index}-{uuid4().hex[:5]}@edunova.test", "hash", "PROF")
        container._user_repository().save(teacher)
        seed_membership(container, teacher.id, tenant_id=TEST_TENANT_ID, role="PROF")
        teachers.append(teacher)
    return year_id, subject_id, classes, teachers


def _create_session(client, class_id, subject_id, teacher_id, year_id, starts="09:00", ends="10:00", room="A-101", option_id=None):
    return client.post(
        "/timetable/sessions",
        json={
            "academic_class_id": str(class_id),
            "academic_option_id": str(option_id) if option_id else None,
            "subject_id": str(subject_id),
            "teacher_user_id": str(teacher_id),
            "academic_year_id": str(year_id),
            "session_date": SESSION_DATE.isoformat(),
            "starts_at": starts,
            "ends_at": ends,
            "room": room,
        },
    )


def _assign(container, class_id, subject_id, teacher, year_id, assigned_by):
    container._teacher_assignment_repository().save(
        TeacherAssignment(
            tenant_id=TEST_TENANT_ID,
            teacher_user_id=teacher.id,
            academic_class_id=class_id,
            subject_id=subject_id,
            academic_year_id=year_id,
            assigned_by=assigned_by,
            assigned_at=datetime.now(timezone.utc),
        )
    )


def test_admin_can_create_and_publish_timetable_session():
    client, container, admin = _client()
    year_id, subject_id, classes, teachers = _seed_schedule(container)
    _assign(container, classes[0], subject_id, teachers[0], year_id, admin.id)

    created = _create_session(client, classes[0], subject_id, teachers[0].id, year_id)
    assert created.status_code == 201, created.text
    assert created.json()["status"] == "DRAFT"
    session_id = created.json()["id"]

    published = client.post(f"/timetable/sessions/{session_id}/publish")
    assert published.status_code == 200, published.text
    assert published.json()["status"] == "PUBLISHED"
    assert published.json()["version"] == 2


def test_publish_rejects_class_teacher_and_room_overlaps():
    client, container, admin = _client()
    year_id, subject_id, classes, teachers = _seed_schedule(container, class_count=2, teacher_count=2)
    _assign(container, classes[0], subject_id, teachers[0], year_id, admin.id)
    _assign(container, classes[1], subject_id, teachers[0], year_id, admin.id)
    _assign(container, classes[1], subject_id, teachers[1], year_id, admin.id)

    first = _create_session(client, classes[0], subject_id, teachers[0].id, year_id, room="Room 1")
    assert first.status_code == 201, first.text
    assert client.post(f"/timetable/sessions/{first.json()['id']}/publish").status_code == 200

    # Same class and overlapping time.
    class_conflict = _create_session(
        client, classes[0], subject_id, teachers[0].id, year_id,
        starts="09:30", ends="10:30", room="Room 2",
    )
    assert class_conflict.status_code == 201
    response = client.post(f"/timetable/sessions/{class_conflict.json()['id']}/publish")
    assert response.status_code == 409
    assert response.json()["detail"]["conflicting_session_ids"] == [first.json()["id"]]

    # Same teacher, different class and room.
    teacher_conflict = _create_session(
        client, classes[1], subject_id, teachers[0].id, year_id,
        starts="09:15", ends="09:45", room="Room 3",
    )
    assert teacher_conflict.status_code == 201
    assert client.post(f"/timetable/sessions/{teacher_conflict.json()['id']}/publish").status_code == 409

    # Same room, different class and teacher.
    room_conflict = _create_session(
        client, classes[1], subject_id, teachers[1].id, year_id,
        starts="09:15", ends="09:45", room=" room 1 ",
    )
    assert room_conflict.status_code == 201
    assert client.post(f"/timetable/sessions/{room_conflict.json()['id']}/publish").status_code == 409


def test_timetable_creation_requires_active_teacher_assignment():
    client, container, _ = _client()
    year_id, subject_id, classes, teachers = _seed_schedule(container)
    response = _create_session(client, classes[0], subject_id, teachers[0].id, year_id)
    assert response.status_code == 400
    assert "Affectation enseignant active" in response.json()["detail"]


def test_timetable_creation_rejects_date_outside_academic_year():
    client, container, admin = _client()
    year_id, subject_id, classes, teachers = _seed_schedule(container)
    _assign(container, classes[0], subject_id, teachers[0], year_id, admin.id)
    response = client.post(
        "/timetable/sessions",
        json={
            "academic_class_id": str(classes[0]),
            "subject_id": str(subject_id),
            "teacher_user_id": str(teachers[0].id),
            "academic_year_id": str(year_id),
            "session_date": "2027-08-01",
            "starts_at": "09:00",
            "ends_at": "10:00",
        },
    )
    assert response.status_code == 400
    assert "appartenir à l'année scolaire" in response.json()["detail"]


def test_teacher_can_only_list_own_timetable_sessions():
    admin_client, container, admin = _client()
    year_id, subject_id, classes, teachers = _seed_schedule(container, teacher_count=2)
    _assign(container, classes[0], subject_id, teachers[0], year_id, admin.id)
    _assign(container, classes[0], subject_id, teachers[1], year_id, admin.id)
    own = _create_session(admin_client, classes[0], subject_id, teachers[0].id, year_id)
    other = _create_session(
        admin_client, classes[0], subject_id, teachers[1].id, year_id,
        starts="11:00", ends="12:00",
    )
    assert own.status_code == 201
    assert other.status_code == 201
    assert admin_client.post(f"/timetable/sessions/{own.json()['id']}/publish").status_code == 200

    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=teachers[0].id, role="PROF", tenant_id=TEST_TENANT_ID,
    )
    teacher_client = TestClient(create_app(container))
    teacher_client.headers["Authorization"] = f"Bearer {token}"
    response = teacher_client.get("/timetable/sessions/mine")
    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["teacher_user_id"] == str(teachers[0].id)


def test_non_management_roles_cannot_create_or_publish_timetable():
    client, container, _ = _client(role="PROF")
    year_id, subject_id, classes, teachers = _seed_schedule(container)
    response = _create_session(client, classes[0], subject_id, teachers[0].id, year_id)
    assert response.status_code == 403


def test_distinct_academic_groups_can_run_parallel_sessions():
    client, container, admin = _client()
    year_id, subject_id, classes, teachers = _seed_schedule(container, teacher_count=2)
    _assign(container, classes[0], subject_id, teachers[0], year_id, admin.id)
    _assign(container, classes[0], subject_id, teachers[1], year_id, admin.id)

    option_ids = [uuid4(), uuid4()]
    with container._database.connect() as connection:
        for index, option_id in enumerate(option_ids, start=1):
            connection.execute(
                "INSERT INTO academic_options (id, tenant_id, name, code, active) VALUES (?, ?, ?, ?, 1)",
                (str(option_id), str(TEST_TENANT_ID), f"Option {index}", f"OPT-{index}"),
            )
            connection.execute(
                "INSERT INTO class_options (id, tenant_id, academic_class_id, academic_option_id, active) VALUES (?, ?, ?, ?, 1)",
                (str(uuid4()), str(TEST_TENANT_ID), str(classes[0]), str(option_id)),
            )
            connection.execute(
                "INSERT INTO class_subjects (id, tenant_id, academic_class_id, subject_id, coefficient, academic_option_id, active) VALUES (?, ?, ?, ?, 2, ?, 1)",
                (str(uuid4()), str(TEST_TENANT_ID), str(classes[0]), str(subject_id), str(option_id)),
            )

    listed_options = client.get(f"/timetable/class-options?academic_class_id={classes[0]}")
    assert listed_options.status_code == 200
    assert {item["id"] for item in listed_options.json()} == {str(item) for item in option_ids}

    first = _create_session(
        client, classes[0], subject_id, teachers[0].id, year_id,
        room="Room A", option_id=option_ids[0],
    )
    second = _create_session(
        client, classes[0], subject_id, teachers[1].id, year_id,
        room="Room B", option_id=option_ids[1],
    )
    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    assert client.post(f"/timetable/sessions/{first.json()['id']}/publish").status_code == 200
    assert client.post(f"/timetable/sessions/{second.json()['id']}/publish").status_code == 200


def test_timetable_sessions_are_isolated_between_tenants():
    first_client, container, admin = _client()
    year_id, subject_id, classes, teachers = _seed_schedule(container)
    _assign(container, classes[0], subject_id, teachers[0], year_id, admin.id)
    created = _create_session(first_client, classes[0], subject_id, teachers[0].id, year_id)
    assert created.status_code == 201, created.text

    second_tenant = uuid4()
    second_admin = User(uuid4(), f"second-admin-{uuid4().hex[:6]}@edunova.test", "hashed", "ADMIN")
    container._user_repository().save(second_admin)
    seed_membership(container, second_admin.id, tenant_id=second_tenant, role="ADMIN")
    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=second_admin.id, role="ADMIN", tenant_id=second_tenant,
    )
    second_client = TestClient(create_app(container))
    second_client.headers["Authorization"] = f"Bearer {token}"

    listing = second_client.get("/timetable/sessions")
    assert listing.status_code == 200
    assert listing.json() == {"items": [], "total": 0}
    publish = second_client.post(f"/timetable/sessions/{created.json()['id']}/publish")
    assert publish.status_code == 404
