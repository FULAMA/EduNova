from datetime import date, datetime, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

from src.academic.domain.entities.academic_period import AcademicPeriod, AcademicPeriodStatus
from src.academic.domain.entities.academic_class import AcademicClass
from src.academic.domain.entities.academic_year import AcademicYear, AcademicYearStatus
from src.academic.domain.entities.student_assignment import StudentAssignment, StudentAssignmentStatus
from src.academic.domain.entities.deliberation import Deliberation, DeliberationDecision
from src.academic.domain.entities.student_academic_record import AcademicRecordStatus, StudentAcademicRecord
from src.academic.domain.entities.subject import Subject
from src.academic.domain.value_objects.subject_result import SubjectResult
from src.identity.domain.entities.user import User
from src.infrastructure.repositories.sqlite_deliberation_repository import SQLiteDeliberationRepository
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from src.school.domain.entities.school_profile import SchoolProfile
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership


def authenticated_client(container, user, tenant_id=TEST_TENANT_ID):
    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=user.id, role=user.role, tenant_id=tenant_id,
    )
    client = TestClient(create_app(container))
    client.headers["Authorization"] = f"Bearer {token}"
    return client


def test_report_card_is_published_only_after_validated_deliberation_and_is_student_scoped():
    container = ApplicationContainer(database_path=":memory:")
    admin = User(uuid4(), "admin-report-card@example.test", "hash", "ADMIN")
    student_user = User(uuid4(), "student-report-card@example.test", "hash", "STUDENT")
    container._user_repository().save(admin)
    container._user_repository().save(student_user)
    seed_membership(container, admin.id, role="ADMIN")
    seed_membership(container, student_user.id, role="STUDENT")
    admin_client = authenticated_client(container, admin)
    student_client = authenticated_client(container, student_user)

    student_id, period_id, deliberation_id = uuid4(), uuid4(), uuid4()
    with container._database.connect() as connection:
        connection.execute(
            "INSERT INTO students (id, tenant_id, first_name, last_name, email, phone, active) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (str(student_id), str(TEST_TENANT_ID), "Eleve", "Bulletin", None, None, 1),
        )
        connection.execute(
            "UPDATE students SET registration_number = ? WHERE tenant_id = ? AND id = ?",
            ("MAT-2026-001", str(TEST_TENANT_ID), str(student_id)),
        )
    container._school_profile_repository().save(
        SchoolProfile(TEST_TENANT_ID, "Ecole Exemple", "Institut Umoja", address="Gombe"),
        admin.id,
    )
    subject_id = uuid4()
    container._subject_repository().save(
        Subject(subject_id, TEST_TENANT_ID, "Mathématiques", "MATH", 2),
    )
    year_id, class_id = uuid4(), uuid4()
    container._academic_year_repository().save(AcademicYear(
        year_id, TEST_TENANT_ID, "2026-2027", date(2026, 9, 1),
        date(2027, 7, 31), AcademicYearStatus.ACTIVE,
    ))
    container._academic_class_repository().save(
        AcademicClass(class_id, TEST_TENANT_ID, "Classe bulletin")
    )
    now = datetime.now(timezone.utc)
    container._student_assignment_repository().save_active(StudentAssignment(
        uuid4(), TEST_TENANT_ID, student_id, year_id, class_id, None,
        StudentAssignmentStatus.ACTIVE, admin.id, now, now,
    ))
    with container._database.connect() as connection:
        connection.execute(
            """
            INSERT INTO enrollments (
                id, tenant_id, student_id, academic_year_id, academic_class_id,
                enrollment_date, end_date, status
            ) VALUES (?, ?, ?, ?, ?, '2026-09-01', NULL, 'ACTIVE')
            """,
            (str(uuid4()), str(TEST_TENANT_ID), str(student_id), str(year_id), str(class_id)),
        )
    container._academic_period_repository().save(AcademicPeriod(
        period_id, TEST_TENANT_ID, "Trimestre 1", date(2026, 9, 1), date(2026, 12, 20),
        academic_year_id=year_id, status=AcademicPeriodStatus.ACTIVE,
    ))
    container._student_academic_record_repository().save(StudentAcademicRecord(
        tenant_id=TEST_TENANT_ID, student_id=student_id, academic_period_id=period_id,
        subject_results=(SubjectResult(subject_id, 14, 2),), general_average=14, failed_subjects=0,
        credits_obtained=20, total_credits=30, status=AcademicRecordStatus.VALIDATED,
    ))
    deliberation = SQLiteDeliberationRepository(container._database).save(Deliberation(
        student_id=student_id, average=14, failed_subjects=0,
        decision=DeliberationDecision.ADMITTED, tenant_id=TEST_TENANT_ID,
        academic_period_id=period_id, record_version=1, id=deliberation_id,
        status="VALIDATED", version=2, created_by=admin.id,
        created_at=datetime.now(timezone.utc), validated_by=admin.id,
        validated_at=datetime.now(timezone.utc),
    ))
    assert admin_client.post("/student-links", json={
        "user_id": str(student_user.id), "student_id": str(student_id),
    }).status_code == 201

    prepared = admin_client.post(
        f"/report-cards/{student_id}/{period_id}/prepare",
        json={"deliberation_id": str(deliberation.id)},
    )
    assert prepared.status_code == 201
    report_card_id = prepared.json()["id"]
    assert prepared.json()["status"] == "DRAFT"
    administrative_cards = admin_client.get(f"/report-cards/admin/students/{student_id}")
    assert administrative_cards.status_code == 200
    assert administrative_cards.json()[0]["id"] == report_card_id
    assert administrative_cards.json()[0]["status"] == "DRAFT"
    assert student_client.get(f"/report-cards/admin/students/{student_id}").status_code == 403
    assert student_client.get("/report-cards").json() == []

    published = admin_client.post(f"/report-cards/{report_card_id}/publish")
    assert published.status_code == 200
    assert published.json()["status"] == "ISSUED"
    snapshot = published.json()["snapshot"]
    assert snapshot["school"]["display_name"] == "Institut Umoja"
    assert snapshot["school"]["tenant_id"] == str(TEST_TENANT_ID)
    assert snapshot["student"]["full_name"] == "Eleve Bulletin"
    assert snapshot["student"]["registration_number"] == "MAT-2026-001"
    assert snapshot["student"]["class_name"] == "Classe bulletin"
    assert snapshot["academic"]["year_label"] == "2026-2027"
    assert snapshot["subject_results"][0]["subject_name"] == "Mathématiques"
    assert admin_client.get(f"/report-cards/admin/students/{student_id}").json()[0]["status"] == "ISSUED"
    cards = student_client.get("/report-cards")
    assert cards.status_code == 200
    assert cards.json()[0]["id"] == report_card_id
    assert cards.json()[0]["snapshot"]["record_version"] == 1
    assert cards.json()[0]["snapshot"]["deliberation"]["scope"] == "PERIOD"
    assert student_client.get(f"/report-cards/{report_card_id}").status_code == 200
    pdf = student_client.get(f"/report-cards/{report_card_id}/pdf")
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF")


def test_direction_role_can_prepare_publish_and_correct_report_card():
    container = ApplicationContainer(database_path=":memory:")
    direction = User(uuid4(), "direction-bulletin@example.test", "hash", "DIRECTION")
    container._user_repository().save(direction)
    seed_membership(container, direction.id, role="DIRECTION")
    direction_client = authenticated_client(container, direction)

    student_id, period_id, deliberation_id = uuid4(), uuid4(), uuid4()
    with container._database.connect() as connection:
        connection.execute(
            "INSERT INTO students (id, tenant_id, first_name, last_name, email, phone, active) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (str(student_id), str(TEST_TENANT_ID), "Eleve", "Direction", None, None, 1),
        )
    container._academic_period_repository().save(AcademicPeriod(
        period_id, TEST_TENANT_ID, "Trimestre 1", date(2026, 9, 1), date(2026, 12, 20),
    ))
    container._student_academic_record_repository().save(StudentAcademicRecord(
        tenant_id=TEST_TENANT_ID, student_id=student_id, academic_period_id=period_id,
        subject_results=(), general_average=16, failed_subjects=0,
        credits_obtained=25, total_credits=30, status=AcademicRecordStatus.VALIDATED,
    ))
    deliberation = SQLiteDeliberationRepository(container._database).save(Deliberation(
        student_id=student_id, average=16, failed_subjects=0,
        decision=DeliberationDecision.ADMITTED, tenant_id=TEST_TENANT_ID,
        academic_period_id=period_id, record_version=1, id=deliberation_id,
        status="VALIDATED", version=2, created_by=direction.id,
        created_at=datetime.now(timezone.utc), validated_by=direction.id,
        validated_at=datetime.now(timezone.utc),
    ))

    # DIRECTION prépare le bulletin
    prepared = direction_client.post(
        f"/report-cards/{student_id}/{period_id}/prepare",
        json={"deliberation_id": str(deliberation.id)},
    )
    assert prepared.status_code == 201
    rc_id = prepared.json()["id"]

    # DIRECTION publie le bulletin (BUL-TECH-02 validé)
    published = direction_client.post(f"/report-cards/{rc_id}/publish")
    assert published.status_code == 200
    assert published.json()["status"] == "ISSUED"

    # DIRECTION corrige le bulletin (BUL-TECH-02 validé)
    correction_deliberation = SQLiteDeliberationRepository(container._database).save(
        Deliberation(
            student_id=student_id,
            average=16,
            failed_subjects=0,
            decision=DeliberationDecision.ADMITTED,
            tenant_id=TEST_TENANT_ID,
            academic_period_id=period_id,
            record_version=1,
            id=uuid4(),
            status="VALIDATED",
            version=3,
            created_by=direction.id,
            created_at=datetime.now(timezone.utc),
            validated_by=direction.id,
            validated_at=datetime.now(timezone.utc),
            previous_version_id=deliberation.id,
        )
    )
    corrected = direction_client.post(
        f"/report-cards/{rc_id}/correct",
        json={"deliberation_id": str(correction_deliberation.id)},
    )
    assert corrected.status_code == 200
    assert corrected.json()["status"] == "ISSUED"
    assert corrected.json()["report_version"] == 2
