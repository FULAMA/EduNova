from datetime import date
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from src.academic.domain.entities.academic_class import AcademicClass
from src.academic.domain.entities.academic_year import AcademicYear, AcademicYearStatus
from src.academic.domain.entities.enrollment import Enrollment, EnrollmentStatus
from src.academic.domain.entities.student import Student
from src.identity.domain.entities.user import User
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership, seed_tenant


OTHER_TENANT_ID = uuid4()


def _admin_client(container):
    admin = User(uuid4(), f"admin-{uuid4().hex[:8]}@tenant.test", "hash", "ADMIN")
    container._user_repository().save(admin)
    seed_membership(container, admin.id, tenant_id=TEST_TENANT_ID, role="ADMIN")
    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=admin.id, role="ADMIN", tenant_id=TEST_TENANT_ID,
    )
    client = TestClient(create_app(container))
    client.headers["Authorization"] = f"Bearer {token}"
    return client, admin


def test_hr_mutations_cannot_target_staff_or_classes_from_another_tenant():
    container = ApplicationContainer(database_path=":memory:")
    client, admin = _admin_client(container)
    seed_tenant(container, OTHER_TENANT_ID)

    foreign_staff = User(uuid4(), f"staff-{uuid4().hex[:8]}@tenant.test", "hash", "PROF")
    container._user_repository().save(foreign_staff)
    seed_membership(container, foreign_staff.id, tenant_id=OTHER_TENANT_ID, role="PROF")
    hr_repo = __import__("src.infrastructure.repositories.sqlite_staff_hr_repository", fromlist=["SQLiteStaffHRRepository"]).SQLiteStaffHRRepository(container._database)
    foreign_profile = hr_repo.upsert_profile(
        OTHER_TENANT_ID, foreign_staff.id, foreign_staff.id,
        {"first_name": "Prof", "last_name": "B", "position": "Enseignant"},
    )

    cross_profile = client.put(
        f"/hr/staff/{foreign_staff.id}/profile",
        json={"first_name": "Intrus", "last_name": "Test", "position": "Direction"},
    )
    assert cross_profile.status_code == 404

    cross_contract = client.post(
        f"/hr/staff/{foreign_profile['id']}/contracts",
        json={"contract_type": "FIXED_TERM", "start_date": "2026-09-01"},
    )
    assert cross_contract.status_code == 404

    own_profile = hr_repo.upsert_profile(
        TEST_TENANT_ID, admin.id, admin.id,
        {"first_name": "Admin", "last_name": "A", "position": "Administrateur"},
    )
    foreign_class_id = uuid4()
    with container._database.connect() as connection:
        connection.execute(
            "INSERT INTO academic_classes(id,tenant_id,name) VALUES(?,?,?)",
            (str(foreign_class_id), str(OTHER_TENANT_ID), "Classe B"),
        )
    cross_assignment = client.post(
        f"/hr/staff/{own_profile['id']}/assignments",
        json={
            "assignment_type": "CLASS", "target_id": str(foreign_class_id),
            "label": "Classe B", "start_date": "2026-09-01",
        },
    )
    assert cross_assignment.status_code == 404


def test_enrollment_mutations_cannot_close_or_transfer_another_tenants_record():
    container = ApplicationContainer(database_path=":memory:")
    client, _ = _admin_client(container)
    seed_tenant(container, OTHER_TENANT_ID)

    student = Student(
        id=uuid4(), tenant_id=OTHER_TENANT_ID,
        first_name="Amina", last_name="B",
    )
    container._student_repository().save(student)
    year = AcademicYear(
        id=uuid4(), tenant_id=OTHER_TENANT_ID, label="2026-2027",
        start_date=date(2026, 9, 1), end_date=date(2027, 6, 30),
        status=AcademicYearStatus.ACTIVE,
    )
    container._academic_year_repository().save(year)
    school_class = AcademicClass(
        id=uuid4(), tenant_id=OTHER_TENANT_ID, name="6eme B",
    )
    container._academic_class_repository().save(school_class)
    enrollment = Enrollment(
        id=uuid4(), tenant_id=OTHER_TENANT_ID, student_id=student.id,
        academic_year_id=year.id, academic_class_id=school_class.id,
        enrollment_date=date(2026, 9, 3), status=EnrollmentStatus.ACTIVE,
    )
    container._enrollment_repository().save(enrollment)

    withdraw = client.post(
        f"/enrollments/{enrollment.id}/withdraw",
        json={"end_date": "2026-11-01", "reason": "Tentative cross-tenant"},
    )
    assert withdraw.status_code == 404
    assert container._enrollment_repository().find_by_id(
        enrollment.id, OTHER_TENANT_ID,
    ).status is EnrollmentStatus.ACTIVE

    graduate = client.post(
        f"/enrollments/{enrollment.id}/graduate",
        json={"end_date": "2026-11-01"},
    )
    assert graduate.status_code == 404
    assert container._enrollment_repository().find_by_id(
        enrollment.id, OTHER_TENANT_ID,
    ).status is EnrollmentStatus.ACTIVE

    transfer = client.post(
        f"/enrollments/{enrollment.id}/transfer",
        json={"new_class_id": str(uuid4()), "transfer_date": "2026-11-02", "reason": "Tentative cross-tenant"},
    )
    assert transfer.status_code == 404



def test_tenant_uid_in_token_requires_matching_membership():
    container = ApplicationContainer(database_path=":memory:")
    client, admin = _admin_client(container)
    seed_tenant(container, OTHER_TENANT_ID)
    foreign_context_token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=admin.id, role="ADMIN", tenant_id=OTHER_TENANT_ID,
    )
    client.headers["Authorization"] = f"Bearer {foreign_context_token}"
    response = client.get("/hr/staff")
    assert response.status_code == 403

def test_hr_leave_and_invitation_mutations_are_tenant_scoped():
    container = ApplicationContainer(database_path=":memory:")
    client, _ = _admin_client(container)
    seed_tenant(container, OTHER_TENANT_ID)
    repo = __import__(
        "src.infrastructure.repositories.sqlite_staff_hr_repository",
        fromlist=["SQLiteStaffHRRepository"],
    ).SQLiteStaffHRRepository(container._database)

    foreign_staff = User(uuid4(), f"leave-{uuid4().hex[:8]}@tenant.test", "hash", "PROF")
    container._user_repository().save(foreign_staff)
    seed_membership(container, foreign_staff.id, tenant_id=OTHER_TENANT_ID, role="PROF")
    profile = repo.upsert_profile(
        OTHER_TENANT_ID, foreign_staff.id, foreign_staff.id,
        {"first_name": "Prof", "last_name": "C", "position": "Enseignant"},
    )
    leave = repo.request_leave(
        OTHER_TENANT_ID, UUID(profile["id"]), foreign_staff.id,
        {"leave_type": "ANNUAL", "start_date": "2026-12-20", "end_date": "2026-12-22", "reason": "CongÃ©"},
    )

    foreign_admin = User(uuid4(), f"other-admin-{uuid4().hex[:8]}@tenant.test", "hash", "ADMIN")
    container._user_repository().save(foreign_admin)
    seed_membership(container, foreign_admin.id, tenant_id=OTHER_TENANT_ID, role="ADMIN")
    invitation, _token = repo.create_invitation(
        OTHER_TENANT_ID, foreign_admin.id, "ADMIN",
        f"invite-{uuid4().hex[:8]}@tenant.test", "PROF",
    )

    cross_leave_decision = client.post(
        f"/hr/leave-requests/{leave['id']}/decision",
        json={"decision": "APPROVED", "reason": "Tentative cross-tenant"},
    )
    assert cross_leave_decision.status_code == 404
    assert repo.get_leave(OTHER_TENANT_ID, UUID(leave["id"]))["status"] == "PENDING"

    cross_invitation_revoke = client.post(
        f"/hr/invitations/{invitation['id']}/revoke",
    )
    assert cross_invitation_revoke.status_code == 404
    assert next(
        item for item in repo.list_invitations(OTHER_TENANT_ID)
        if item["id"] == str(invitation["id"])
    )["status"] == "PENDING"


def test_hr_rejects_non_staff_profiles_and_inactive_assignment_targets():
    container = ApplicationContainer(database_path=":memory:")
    _client, admin = _admin_client(container)
    repo = __import__(
        "src.infrastructure.repositories.sqlite_staff_hr_repository",
        fromlist=["SQLiteStaffHRRepository"],
    ).SQLiteStaffHRRepository(container._database)

    student = User(uuid4(), f"student-{uuid4().hex[:8]}@tenant.test", "hash", "STUDENT")
    container._user_repository().save(student)
    seed_membership(container, student.id, tenant_id=TEST_TENANT_ID, role="STUDENT")

    try:
        repo.upsert_profile(
            TEST_TENANT_ID, student.id, admin.id,
            {"first_name": "Élève", "last_name": "Test", "position": "Élève"},
        )
    except ValueError as exc:
        assert "membre du personnel" in str(exc)
    else:
        raise AssertionError("Un élève ne doit pas recevoir de dossier RH.")

    profile = repo.upsert_profile(
        TEST_TENANT_ID, admin.id, admin.id,
        {"first_name": "Admin", "last_name": "A", "position": "Administrateur"},
    )
    inactive_class_id = uuid4()
    inactive_subject_id = uuid4()
    with container._database.connect() as connection:
        connection.execute(
            "INSERT INTO academic_classes(id, tenant_id, name, active) VALUES (?, ?, ?, 0)",
            (str(inactive_class_id), str(TEST_TENANT_ID), "Classe archivée"),
        )
        connection.execute(
            """INSERT INTO subjects(id, tenant_id, name, code, coefficient, active)
               VALUES (?, ?, ?, ?, ?, 0)""",
            (str(inactive_subject_id), str(TEST_TENANT_ID), "Matière archivée",
             f"OFF-{uuid4().hex[:8]}", 1.0),
        )

    for assignment_type, target_id in (
        ("CLASS", inactive_class_id),
        ("SUBJECT", inactive_subject_id),
    ):
        try:
            repo.create_assignment(
                TEST_TENANT_ID, UUID(profile["id"]), admin.id,
                {
                    "assignment_type": assignment_type,
                    "target_id": str(target_id),
                    "label": "Affectation interdite",
                    "start_date": "2026-09-01",
                    "status": "ACTIVE",
                },
            )
        except ValueError as exc:
            assert "inactive" in str(exc)
        else:
            raise AssertionError("Une cible inactive ne doit pas recevoir d'affectation.")

    with container._database.connect() as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM staff_assignments WHERE tenant_id=?",
            (str(TEST_TENANT_ID),),
        ).fetchone()[0]
    assert count == 0
