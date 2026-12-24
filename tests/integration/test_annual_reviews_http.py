from dataclasses import replace
from datetime import date, datetime, timezone
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from src.academic.domain.entities.academic_calendar import AcademicCalendar
from src.academic.domain.entities.academic_class import AcademicClass
from src.academic.domain.entities.academic_period import AcademicPeriod, AcademicPeriodStatus
from src.academic.domain.entities.academic_year import AcademicYear, AcademicYearStatus
from src.academic.domain.entities.enrollment import Enrollment
from src.academic.domain.entities.student_academic_record import AcademicRecordStatus, StudentAcademicRecord
from src.academic.domain.entities.student_assignment import StudentAssignment, StudentAssignmentStatus
from src.academic.domain.value_objects.subject_result import SubjectResult
from src.identity.domain.entities.user import User
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership


def annual_fixture(*, missing_record=False, source_closed=True):
    container = ApplicationContainer(database_path=":memory:")
    user = User(uuid4(), f"annual-{uuid4()}@example.test", "hash", "ADMIN")
    container._user_repository().save(user)
    seed_membership(container, user.id, role="ADMIN")
    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=user.id, role="ADMIN", tenant_id=TEST_TENANT_ID,
    )
    client = TestClient(create_app(container))
    client.headers["Authorization"] = f"Bearer {token}"
    student_id, source_year, target_year, calendar_id, source_class, target_class = (uuid4() for _ in range(6))
    with container._database.connect() as connection:
        connection.execute(
            "INSERT INTO students (id, tenant_id, first_name, last_name, active) VALUES (?, ?, ?, ?, 1)",
            (str(student_id), str(TEST_TENANT_ID), "Ada", "Test"),
        )
    years = container._academic_year_repository()
    years.save(AcademicYear(
        source_year, TEST_TENANT_ID, "2025-2026", date(2025, 9, 1), date(2026, 7, 31),
        AcademicYearStatus.CLOSED if source_closed else AcademicYearStatus.ACTIVE,
    ))
    years.save(AcademicYear(
        target_year, TEST_TENANT_ID, "2026-2027", date(2026, 9, 1), date(2027, 7, 31),
        AcademicYearStatus.ACTIVE if source_closed else AcademicYearStatus.DRAFT,
    ))
    for class_id, name in ((source_class, "Sixième"), (target_class, "Septième")):
        container._academic_class_repository().save(AcademicClass(class_id, TEST_TENANT_ID, name))
    container._academic_calendar_repository().save(AcademicCalendar(calendar_id, TEST_TENANT_ID, "Trimestres"))
    periods = []
    for name, start, end in (
        ("Période 1", date(2025, 9, 1), date(2025, 12, 20)),
        ("Période 2", date(2026, 1, 5), date(2026, 7, 31)),
    ):
        period_id = uuid4()
        periods.append(period_id)
        container._academic_period_repository().save(AcademicPeriod(
            period_id, TEST_TENANT_ID, name, start, end, source_year,
            AcademicPeriodStatus.CLOSED, calendar_id,
        ))
    records = container._student_academic_record_repository()
    for period_id in periods[:1] if missing_record else periods:
        records.save(StudentAcademicRecord(
            tenant_id=TEST_TENANT_ID, student_id=student_id, academic_period_id=period_id,
            subject_results=(SubjectResult(uuid4(), 14, 1),), general_average=14,
            failed_subjects=0, credits_obtained=0, total_credits=30,
            status=AcademicRecordStatus.VALIDATED,
        ))
    now = datetime.now(timezone.utc)
    assignment = container._student_assignment_repository().save_active(StudentAssignment(
        uuid4(), TEST_TENANT_ID, student_id, source_year, source_class, None,
        StudentAssignmentStatus.ACTIVE, user.id, now, now,
    ))
    container._enrollment_repository().save(Enrollment(
        uuid4(), TEST_TENANT_ID, student_id, source_year, source_class,
        date(2025, 9, 1),
    ))
    payload = {
        "student_id": str(student_id), "academic_year_id": str(source_year),
        "academic_calendar_id": str(calendar_id), "decision": "ADMITTED",
        "reason": "Décision du conseil de classe",
    }
    promotion = {
        "source_assignment_id": str(assignment.id), "target_year_id": str(target_year),
        "target_class_id": str(target_class),
    }
    return client, container, payload, promotion, periods


def test_annual_review_can_be_prepared_validated_and_used_for_promotion():
    client, container, payload, promotion, periods = annual_fixture()
    options = client.get("/annual-reviews", params={
        "student_id": payload["student_id"], "academic_year_id": payload["academic_year_id"],
    })
    assert options.status_code == 200
    assert options.json()["year_closed"] is True
    assert options.json()["review"] is None
    prepared = client.post("/annual-reviews", json=payload)
    assert prepared.status_code == 201, prepared.text
    review = prepared.json()
    assert review["status"] == "PREPARED"
    assert [item[0] for item in review["source_records"]] == [str(period) for period in periods]
    assert client.post("/student-assignments/promote", json={
        **promotion, "annual_review_id": review["id"],
    }).status_code == 409
    validated = client.post(f"/annual-reviews/{review['id']}/validate")
    assert validated.status_code == 200
    assert validated.json()["status"] == "VALIDATED"
    first = client.post("/student-assignments/promote", json={**promotion, "annual_review_id": review["id"]})
    retry = client.post("/student-assignments/promote", json={**promotion, "annual_review_id": review["id"]})
    assert first.status_code == retry.status_code == 201, first.text
    assert first.json()["id"] == retry.json()["id"]
    target_enrollment = container._enrollment_repository().find_active_by_student(
        UUID(payload["student_id"]), TEST_TENANT_ID,
        UUID(promotion["target_year_id"]),
    )
    assert target_enrollment is not None
    assert target_enrollment.academic_class_id == UUID(promotion["target_class_id"])
    target_assignments = container._student_assignment_repository().list_by_student(
        UUID(payload["student_id"]), TEST_TENANT_ID,
    )
    assert sum(item.academic_year_id == UUID(promotion["target_year_id"])
               for item in target_assignments) == 1
    source_assignment = container._student_assignment_repository().find_by_id(
        UUID(promotion["source_assignment_id"]), TEST_TENANT_ID,
    )
    assert source_assignment.status is StudentAssignmentStatus.CLOSED
    with container._database.connect() as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM student_annual_promotion_audit WHERE tenant_id=? AND annual_review_id=?",
            (str(TEST_TENANT_ID), review["id"]),
        ).fetchone()[0] == 1


def test_promotion_rolls_back_target_enrollment_when_assignment_insert_fails():
    client, container, payload, promotion, _ = annual_fixture()
    review = client.post("/annual-reviews", json=payload).json()
    assert client.post(f"/annual-reviews/{review['id']}/validate").status_code == 200
    with container._database.connect() as connection:
        connection.execute(
            f"""CREATE TRIGGER reject_promotion_assignment
                BEFORE INSERT ON student_assignments
                WHEN NEW.academic_year_id='{promotion['target_year_id']}'
                BEGIN SELECT RAISE(ABORT, 'forced assignment failure'); END"""
        )

    response = client.post("/student-assignments/promote", json={
        **promotion, "annual_review_id": review["id"],
    })

    assert response.status_code == 409
    assert container._enrollment_repository().find_active_by_student(
        UUID(payload["student_id"]), TEST_TENANT_ID, UUID(promotion["target_year_id"]),
    ) is None
    assignments = container._student_assignment_repository().list_by_student(
        UUID(payload["student_id"]), TEST_TENANT_ID,
    )
    assert all(item.academic_year_id != UUID(promotion["target_year_id"]) for item in assignments)
    with container._database.connect() as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM student_annual_promotion_audit WHERE annual_review_id=?",
            (review["id"],),
        ).fetchone()[0] == 0


@pytest.mark.parametrize("existing_object", ["enrollment", "assignment"])
def test_promotion_rejects_a_preexisting_partial_target(existing_object):
    client, container, payload, promotion, _ = annual_fixture()
    review = client.post("/annual-reviews", json=payload).json()
    assert client.post(f"/annual-reviews/{review['id']}/validate").status_code == 200
    student_id = UUID(payload["student_id"])
    target_year_id = UUID(promotion["target_year_id"])
    target_class_id = UUID(promotion["target_class_id"])
    if existing_object == "enrollment":
        container._enrollment_repository().save(Enrollment(
            uuid4(), TEST_TENANT_ID, student_id, target_year_id, target_class_id,
            date(2026, 9, 1),
        ))
    else:
        source_assignment = container._student_assignment_repository().find_by_id(
            UUID(promotion["source_assignment_id"]), TEST_TENANT_ID,
        )
        now = datetime.now(timezone.utc)
        container._student_assignment_repository().save_active(StudentAssignment(
            uuid4(), TEST_TENANT_ID, student_id, target_year_id, target_class_id,
            None, StudentAssignmentStatus.ACTIVE, source_assignment.created_by, now, now,
        ))

    response = client.post("/student-assignments/promote", json={
        **promotion, "annual_review_id": review["id"],
    })

    assert response.status_code == 409
    assignments = container._student_assignment_repository().list_by_student(
        student_id, TEST_TENANT_ID,
    )
    enrollments = container._enrollment_repository().find_by_student(student_id, TEST_TENANT_ID)
    if existing_object == "enrollment":
        assert sum(item.academic_year_id == target_year_id for item in enrollments) == 1
        assert all(item.academic_year_id != target_year_id for item in assignments)
    else:
        assert sum(item.academic_year_id == target_year_id for item in assignments) == 1
        assert all(item.academic_year_id != target_year_id for item in enrollments)


def test_promotion_reuses_a_matching_preexisting_target_pair():
    client, container, payload, promotion, _ = annual_fixture()
    review = client.post("/annual-reviews", json=payload).json()
    assert client.post(f"/annual-reviews/{review['id']}/validate").status_code == 200
    student_id = UUID(payload["student_id"])
    target_year_id = UUID(promotion["target_year_id"])
    target_class_id = UUID(promotion["target_class_id"])
    source_assignment = container._student_assignment_repository().find_by_id(
        UUID(promotion["source_assignment_id"]), TEST_TENANT_ID,
    )
    target_assignment = StudentAssignment(
        uuid4(), TEST_TENANT_ID, student_id, target_year_id, target_class_id,
        None, StudentAssignmentStatus.ACTIVE, source_assignment.created_by,
        datetime.now(timezone.utc), datetime.now(timezone.utc),
    )
    container._enrollment_repository().save(Enrollment(
        uuid4(), TEST_TENANT_ID, student_id, target_year_id, target_class_id,
        date(2026, 9, 1),
    ))
    container._student_assignment_repository().save_active(target_assignment)

    response = client.post("/student-assignments/promote", json={
        **promotion, "annual_review_id": review["id"],
    })

    assert response.status_code == 201, response.text
    assert response.json()["id"] == str(target_assignment.id)
    with container._database.connect() as connection:
        audit = connection.execute(
            "SELECT target_assignment_id,target_year_id,target_class_id,actor_user_id "
            "FROM student_annual_promotion_audit WHERE annual_review_id=?",
            (review["id"],),
        ).fetchone()
    assert audit["target_assignment_id"] == str(target_assignment.id)
    assert audit["target_year_id"] == promotion["target_year_id"]
    assert audit["target_class_id"] == promotion["target_class_id"]


def test_annual_review_requires_complete_closed_year():
    for options in ({"missing_record": True}, {"source_closed": False}):
        client, _, payload, _, _ = annual_fixture(**options)
        response = client.post("/annual-reviews", json=payload)
        assert response.status_code == 409, response.text


def test_changed_record_requires_a_new_annual_review():
    client, container, payload, promotion, periods = annual_fixture()
    prepared = client.post("/annual-reviews", json=payload).json()
    assert client.post(f"/annual-reviews/{prepared['id']}/validate").status_code == 200
    repo = container._student_academic_record_repository()
    record = repo.find_by_student_and_period(
        UUID(payload["student_id"]), periods[0], TEST_TENANT_ID,
    )
    repo.save(replace(record, version=record.version + 1), expected_version=record.version)
    assert client.post("/student-assignments/promote", json={
        **promotion, "annual_review_id": prepared["id"],
    }).status_code == 409
    replacement = client.post("/annual-reviews", json=payload).json()
    assert replacement["revision"] == prepared["revision"] + 1
    assert client.post(f"/annual-reviews/{replacement['id']}/validate").status_code == 200
    assert client.post("/student-assignments/promote", json={
        **promotion, "annual_review_id": prepared["id"],
    }).status_code == 409
