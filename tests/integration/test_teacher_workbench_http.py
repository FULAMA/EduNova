from datetime import date, datetime, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

from src.academic.domain.entities.academic_class import AcademicClass
from src.academic.domain.entities.academic_period import AcademicPeriod
from src.academic.domain.entities.academic_year import AcademicYear, AcademicYearStatus
from src.academic.domain.entities.class_subject import ClassSubject
from src.academic.domain.entities.student import Student
from src.academic.domain.entities.student_academic_record import StudentAcademicRecord
from src.academic.domain.entities.student_assignment import StudentAssignment, StudentAssignmentStatus
from src.academic.domain.entities.subject import Subject
from src.academic.domain.entities.teacher_assignment import TeacherAssignment
from src.identity.domain.entities.user import User
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership


def make_user(container, role: str, tenant_id=TEST_TENANT_ID):
    user = User(uuid4(), f"{role.lower()}-{uuid4().hex[:8]}@example.test", "hash", role)
    container._user_repository().save(user)
    seed_membership(container, user.id, tenant_id=tenant_id, role=role)
    return user


def client_for(container, user, tenant_id=TEST_TENANT_ID):
    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=user.id, role=user.role, tenant_id=tenant_id,
    )
    client = TestClient(create_app(container))
    client.headers["Authorization"] = f"Bearer {token}"
    return client


def seed_workbench(container, teacher, include_student=True):
    administrator = make_user(container, "ADMIN")
    year_id, class_id, subject_id, period_id = uuid4(), uuid4(), uuid4(), uuid4()
    container._academic_year_repository().save(AcademicYear(
        year_id, TEST_TENANT_ID, "2026-2027", date(2026, 9, 1), date(2027, 6, 30), AcademicYearStatus.ACTIVE,
    ))
    container._academic_class_repository().save(AcademicClass(class_id, TEST_TENANT_ID, "6e Sciences"))
    subject = Subject(subject_id, TEST_TENANT_ID, "Biologie", "BIO", 3)
    container._subject_repository().save(subject)
    container._academic_period_repository().save(AcademicPeriod(
        period_id, TEST_TENANT_ID, "Trimestre 1", date(2026, 9, 1), date(2026, 12, 20), year_id,
    ))
    container._class_subject_repository().save(ClassSubject(
        uuid4(), TEST_TENANT_ID, class_id, subject_id, 3.0,
    ))
    container._teacher_assignment_repository().save(TeacherAssignment(
        TEST_TENANT_ID, teacher.id, class_id, subject_id, year_id, administrator.id, datetime.now(timezone.utc),
    ))

    student_id = uuid4()
    if include_student:
        container._student_repository().save(Student(student_id, TEST_TENANT_ID, "Amina", "Kabila"))
        now = datetime.now(timezone.utc)
        container._student_assignment_repository().save(StudentAssignment(
            uuid4(), TEST_TENANT_ID, student_id, year_id, class_id, None,
            StudentAssignmentStatus.ACTIVE, administrator.id, now, now,
        ))
        container._student_academic_record_repository().save(StudentAcademicRecord(
            TEST_TENANT_ID, student_id, period_id, (), 0, 0, 0, 20,
        ))
    return class_id, subject_id, period_id, student_id


def test_teacher_can_view_only_assigned_class_worklist_and_enter_draft_result():
    container = ApplicationContainer(database_path=":memory:")
    teacher = make_user(container, "TEACHER")
    class_id, subject_id, period_id, student_id = seed_workbench(container, teacher)
    client = client_for(container, teacher)

    worklist = client.get(f"/teacher/workbench/classes/{class_id}/subjects/{subject_id}/periods/{period_id}")
    assert worklist.status_code == 200, worklist.text
    assert worklist.json()["class_label"] == "6e Sciences"
    assert worklist.json()["subject_label"] == "Biologie"
    assert worklist.json()["items"][0]["first_name"] == "Amina"
    assert "general_average" not in worklist.json()["items"][0]

    response = client.post(
        f"/teacher/workbench/classes/{class_id}/students/{student_id}/periods/{period_id}/subjects/{subject_id}/draft-result",
        json={"average": 15.5},
    )
    assert response.status_code == 200, response.text
    assert response.json()["average"] == 15.5
    assert response.json()["coefficient"] == 3
    record = container._student_academic_record_repository().find_by_student_and_period(student_id, period_id, TEST_TENANT_ID)
    assert record is not None and record.status.value == "DRAFT"
    assert record.general_average == 15.5


def test_teacher_cannot_access_an_unassigned_subject_or_class():
    container = ApplicationContainer(database_path=":memory:")
    teacher = make_user(container, "PROF")
    class_id, subject_id, period_id, _ = seed_workbench(container, teacher)
    other_class_id, other_subject_id = uuid4(), uuid4()
    client = client_for(container, teacher)

    denied_class = client.get(f"/teacher/workbench/classes/{other_class_id}/subjects/{subject_id}/periods/{period_id}")
    denied_subject = client.get(f"/teacher/workbench/classes/{class_id}/subjects/{other_subject_id}/periods/{period_id}")
    assert denied_class.status_code == 403
    assert denied_subject.status_code == 403


def test_teacher_cannot_enter_grade_for_student_outside_assigned_class():
    container = ApplicationContainer(database_path=":memory:")
    teacher = make_user(container, "TEACHER")
    class_id, subject_id, period_id, _ = seed_workbench(container, teacher)
    client = client_for(container, teacher)
    response = client.post(
        f"/teacher/workbench/classes/{class_id}/students/{uuid4()}/periods/{period_id}/subjects/{subject_id}/draft-result",
        json={"average": 12},
    )
    assert response.status_code == 404


def test_non_teacher_cannot_use_workbench():
    container = ApplicationContainer(database_path=":memory:")
    admin = make_user(container, "ADMIN")
    class_id, subject_id, period_id, _ = seed_workbench(container, make_user(container, "TEACHER"))
    response = client_for(container, admin).get(f"/teacher/workbench/classes/{class_id}/subjects/{subject_id}/periods/{period_id}")
    assert response.status_code == 403
