from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from src.academic.domain.entities.academic_calendar import AcademicCalendar
from src.academic.domain.entities.academic_class import AcademicClass
from src.academic.domain.entities.class_subject import ClassSubject
from src.academic.domain.entities.subject import Subject
from src.identity.domain.entities.user import User
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership


def _user(container: ApplicationContainer, role: str) -> User:
    user = User(uuid4(), f"cycle-{role.lower()}-{uuid4()}@example.test", "hash", role)
    container._user_repository().save(user)
    seed_membership(container, user.id, tenant_id=TEST_TENANT_ID, role=role)
    return user


def _authenticate(client: TestClient, user: User, role: str) -> None:
    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=user.id, role=role, tenant_id=TEST_TENANT_ID,
    )
    client.headers["Authorization"] = f"Bearer {token}"


def test_school_cycle_from_student_record_to_next_year_is_tenant_scoped_and_consistent():
    """Cross-module journey with a disposable in-memory DB; admission workflow is absent."""
    container = ApplicationContainer(database_path=":memory:")
    admin_user = _user(container, "ADMIN")
    teacher_user = _user(container, "TEACHER")
    student_user = _user(container, "STUDENT")
    app = create_app(container)
    admin, teacher, student_portal = TestClient(app), TestClient(app), TestClient(app)
    _authenticate(admin, admin_user, "ADMIN")
    _authenticate(teacher, teacher_user, "TEACHER")
    _authenticate(student_portal, student_user, "STUDENT")

    student_response = admin.post("/students", json={
        "first_name": "Amina", "last_name": "Kalala", "registration_number": "E2E-2026-01",
        "address": "Gombe", "father_name": "Jean Kalala", "mother_name": "Marie Kalala",
    })
    assert student_response.status_code == 201, student_response.text
    student_id = UUID(student_response.json()["id"])
    assert admin.post("/student-links", json={
        "user_id": str(student_user.id), "student_id": str(student_id),
    }).status_code == 201

    source_year_response = admin.post("/academic-years", json={
        "label": "2026-2027", "start_date": "2026-09-01", "end_date": "2027-07-31",
    })
    assert source_year_response.status_code == 201, source_year_response.text
    source_year_id = UUID(source_year_response.json()["id"])
    assert admin.post(f"/academic-years/{source_year_id}/activate").status_code == 200

    source_class_id, subject_id, calendar_id = uuid4(), uuid4(), uuid4()
    container._academic_class_repository().save(
        AcademicClass(source_class_id, TEST_TENANT_ID, "Sixième A")
    )
    container._subject_repository().save(
        Subject(subject_id, TEST_TENANT_ID, "Mathématiques", "MATH-E2E", 2.0)
    )
    container._academic_calendar_repository().save(
        AcademicCalendar(calendar_id, TEST_TENANT_ID, "Trimestres")
    )
    period_response = admin.post("/academic-catalogues/periods", json={
        "academic_year_id": str(source_year_id), "academic_calendar_id": str(calendar_id),
        "name": "Trimestre 1", "start_date": "2026-09-01", "end_date": "2026-12-20",
    })
    assert period_response.status_code == 201, period_response.text
    period_id = UUID(period_response.json()["id"])
    assert admin.post(f"/academic-catalogues/periods/{period_id}/activate").status_code == 200

    enrollment = admin.post("/enrollments", json={
        "student_id": str(student_id), "academic_year_id": str(source_year_id),
        "academic_class_id": str(source_class_id), "enrollment_date": "2026-09-01",
    })
    assert enrollment.status_code == 201, enrollment.text
    source_enrollment_id = UUID(enrollment.json()["id"])
    source_assignments = container._student_assignment_repository().list_by_student(
        student_id, TEST_TENANT_ID,
    )
    source_assignment = next(item for item in source_assignments if item.academic_year_id == source_year_id)
    assert source_assignment.academic_class_id == source_class_id
    assert source_assignment.status.value == "ACTIVE"
    assert any(item.id == student_id for item in container._student_repository().list_active_by_class_and_year(
        TEST_TENANT_ID, source_class_id, source_year_id,
    ))

    assert admin.put("/school-profile", json={
        "legal_name": "École Exemple", "display_name": "Institut Umoja", "address": "Gombe",
    }).status_code == 200
    container._class_subject_repository().save(
        ClassSubject(uuid4(), TEST_TENANT_ID, source_class_id, subject_id, 2.0)
    )
    assigned_teacher = admin.post("/teacher-assignments", json={
        "teacher_user_id": str(teacher_user.id), "academic_class_id": str(source_class_id),
        "subject_id": str(subject_id), "academic_year_id": str(source_year_id),
    })
    assert assigned_teacher.status_code == 201, assigned_teacher.text

    charge = admin.post("/billing/charges", json={
        "student_id": str(student_id), "description": "Frais du trimestre",
        "amount": "100.00", "currency": "USD", "due_date": "2026-10-31",
    })
    assert charge.status_code == 201, charge.text
    first_payment = admin.post("/billing/payments", json={
        "charge_id": charge.json()["id"], "amount": "40.00", "currency": "USD",
        "idempotency_key": "cycle-e2e-part-1",
    })
    second_payment = admin.post("/billing/payments", json={
        "charge_id": charge.json()["id"], "amount": "60.00", "currency": "USD",
        "idempotency_key": "cycle-e2e-part-2",
    })
    assert first_payment.status_code == second_payment.status_code == 200
    financial_summary = admin.get(f"/billing/students/{student_id}/summary")
    assert financial_summary.status_code == 200, financial_summary.text
    assert financial_summary.json()["balances"][0]["outstanding"] == "0.00"

    attendance = admin.post("/attendance", json={
        "student_id": str(student_id), "academic_class_id": str(source_class_id),
        "academic_year_id": str(source_year_id), "academic_period_id": str(period_id),
        "attendance_date": "2026-10-05", "status": "PRESENT",
    })
    assert attendance.status_code == 201, attendance.text
    attendance_records = admin.get(
        f"/attendance/students/{student_id}/records?academic_period_id={period_id}"
    )
    assert attendance_records.status_code == 200
    assert attendance_records.json()[0]["status"] == "PRESENT"

    record_created = admin.post("/academic-records", json={
        "student_id": str(student_id), "academic_period_id": str(period_id), "total_credits": 30,
    })
    assert record_created.status_code == 201, record_created.text
    assessment = teacher.post("/assessments", json={
        "academic_year_id": str(source_year_id), "academic_period_id": str(period_id),
        "academic_class_id": str(source_class_id), "subject_id": str(subject_id),
        "title": "Évaluation de mathématiques", "assessment_type": "QUIZ",
        "assessment_date": "2026-10-15", "maximum_score": 20, "weight": 1,
    })
    assert assessment.status_code == 201, assessment.text
    assessment_id = UUID(assessment.json()["id"])
    assessment_row = container._assessment_repository().find_assessment(TEST_TENANT_ID, assessment_id)
    assert assessment_row["academic_class_id"] == str(source_class_id)
    assert assessment_row["academic_year_id"] == str(source_year_id)
    assert assessment_row["teacher_user_id"] == str(teacher_user.id)
    roster = container._student_repository().list_active_by_class_and_year(
        TEST_TENANT_ID, UUID(assessment_row["academic_class_id"]), UUID(assessment_row["academic_year_id"]),
    )
    assert any(item.id == student_id for item in roster), [str(item.id) for item in roster]
    grade_response = teacher.post(f"/assessments/{assessment_id}/grades", json={
        "student_id": str(student_id), "score": 16,
    })
    assert grade_response.status_code == 201, grade_response.text
    assert teacher.post(f"/assessments/{assessment_id}/submit").status_code == 200
    assessment_row = container._assessment_repository().find_assessment(TEST_TENANT_ID, assessment_id)
    published = admin.post(f"/assessments/{assessment_id}/publish", json={
        "expected_version": assessment_row["version"],
    })
    assert published.status_code == 200, published.text
    consolidated = admin.post("/assessments/gradebook/consolidate", json={
        "academic_class_id": str(source_class_id), "academic_year_id": str(source_year_id),
        "subject_id": str(subject_id), "academic_period_id": str(period_id),
    })
    assert consolidated.status_code == 200, consolidated.text
    assert consolidated.json()["consolidated"] == 1
    record = admin.get(f"/academic-records/{student_id}/{period_id}")
    assert record.status_code == 200, record.text
    assert record.json()["status"] == "DRAFT"
    assert record.json()["subject_results"][0]["average"] == 16
    assert admin.post(f"/academic-records/{student_id}/{period_id}/validate", json={
        "expected_version": record.json()["version"],
    }).status_code == 200

    assert admin.post(f"/academic-catalogues/periods/{period_id}/close").status_code == 200
    closed_year = admin.post(f"/academic-years/{source_year_id}/close")
    assert closed_year.status_code == 200, closed_year.text
    deliberation = admin.post(f"/academic-records/{student_id}/{period_id}/deliberation")
    assert deliberation.status_code == 200, deliberation.text
    assert deliberation.json()["decision"] == "ADMITTED"
    validated_deliberation = admin.post(
        f"/academic-records/deliberations/{deliberation.json()['deliberation_id']}/validate",
        json={"expected_version": deliberation.json()["deliberation_version"]},
    )
    assert validated_deliberation.status_code == 200, validated_deliberation.text
    report_card = admin.post(f"/report-cards/{student_id}/{period_id}/prepare", json={
        "deliberation_id": deliberation.json()["deliberation_id"],
    })
    assert report_card.status_code == 201, report_card.text
    issued_report = admin.post(f"/report-cards/{report_card.json()['id']}/publish")
    assert issued_report.status_code == 200, issued_report.text
    assert issued_report.json()["snapshot"]["student"]["registration_number"] == "E2E-2026-01"
    target_year = admin.post("/academic-years", json={
        "label": "2027-2028", "start_date": "2027-09-01", "end_date": "2028-07-31",
    })
    assert target_year.status_code == 201, target_year.text
    target_year_id = UUID(target_year.json()["id"])
    assert admin.post(f"/academic-years/{target_year_id}/activate").status_code == 200
    target_class_id = uuid4()
    container._academic_class_repository().save(
        AcademicClass(target_class_id, TEST_TENANT_ID, "Septième A")
    )
    annual_review = admin.post("/annual-reviews", json={
        "student_id": str(student_id), "academic_year_id": str(source_year_id),
        "academic_calendar_id": str(calendar_id), "decision": "ADMITTED",
        "reason": "Décision du conseil de classe (simulation isolée)",
    })
    assert annual_review.status_code == 201, annual_review.text
    validated_review = admin.post(f"/annual-reviews/{annual_review.json()['id']}/validate")
    assert validated_review.status_code == 200, validated_review.text
    promoted = admin.post("/student-assignments/promote", json={
        "source_assignment_id": str(source_assignment.id), "annual_review_id": annual_review.json()["id"],
        "target_year_id": str(target_year_id), "target_class_id": str(target_class_id),
    })
    assert promoted.status_code == 201, promoted.text
    retried = admin.post("/student-assignments/promote", json={
        "source_assignment_id": str(source_assignment.id), "annual_review_id": annual_review.json()["id"],
        "target_year_id": str(target_year_id), "target_class_id": str(target_class_id),
    })
    assert retried.status_code == 201, retried.text
    assert retried.json()["id"] == promoted.json()["id"]

    portal_profile = container.get_student_portal_profile().execute(student_user.id, TEST_TENANT_ID)
    assert portal_profile.student.id == student_id
    student_cards = student_portal.get("/report-cards")
    assert student_cards.status_code == 200, student_cards.text
    assert student_cards.json()[0]["id"] == issued_report.json()["id"]

    target_enrollment = container._enrollment_repository().find_active_by_student(
        student_id, TEST_TENANT_ID, target_year_id,
    )
    assert target_enrollment is not None
    assert target_enrollment.academic_class_id == target_class_id
    historical_enrollment = container._enrollment_repository().find_active_by_student(
        student_id, TEST_TENANT_ID, source_year_id,
    )
    assert historical_enrollment is not None
    assert historical_enrollment.id == source_enrollment_id
    assert container._student_assignment_repository().find_by_id(
        source_assignment.id, TEST_TENANT_ID,
    ).status.value == "CLOSED"
    historical_enrollments = container._enrollment_repository().find_by_student(student_id, TEST_TENANT_ID)
    source_enrollment = next(item for item in historical_enrollments if item.id == source_enrollment_id)
    assert source_enrollment.status.value == "ACTIVE"
