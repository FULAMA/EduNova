import sqlite3
from datetime import date
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from src.academic.domain.entities.academic_calendar import AcademicCalendar
from src.academic.domain.entities.academic_class import AcademicClass
from src.academic.domain.entities.academic_option import AcademicOption
from src.academic.domain.entities.class_option import ClassOption
from src.academic.domain.entities.academic_period import AcademicPeriod, AcademicPeriodStatus
from src.academic.domain.entities.academic_year import AcademicYear, AcademicYearStatus
from src.academic.domain.entities.enrollment import EnrollmentStatus
from src.identity.domain.entities.user import User, UserStatus
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from src.tenancy.domain.entities.membership import Membership, MembershipRole, MembershipStatus
from src.tenancy.domain.entities.tenant import Tenant
from tests.support.security import TEST_JWT_SECRET


def _auth_client(
    container: ApplicationContainer,
    tenant_id: UUID,
    role: str = "ADMIN",
    user_id: UUID | None = None,
) -> tuple[TestClient, UUID]:
    uid = user_id or uuid4()
    if container._tenant_repository().find_by_id(tenant_id) is None:
        container._tenant_repository().save(
            Tenant(
                id=tenant_id,
                name=f"Ecole {tenant_id.hex[:6]}",
                slug=f"ecole-{tenant_id.hex[:6]}",
                active=True,
            )
        )
    if container._user_repository().find_by_id(uid) is None:
        container._user_repository().save(
            User(
                id=uid,
                email=f"{role.lower()}-{uid.hex[:6]}@edunova.test",
                password_hash="hashed-password",
                role=role,
                is_active=True,
            )
        )
    container._membership_repository().save(
        Membership(
            id=uuid4(),
            user_id=uid,
            tenant_id=tenant_id,
            role=MembershipRole.parse(role),
            active=True,
            status=MembershipStatus.ACTIVE,
        )
    )
    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=uid,
        role=role,
        tenant_id=tenant_id,
    )
    client = TestClient(create_app(container))
    client.headers.update({"Authorization": f"Bearer {token}"})
    return client, uid


def test_student_lifecycle_transitions_and_audit_trail():
    container = ApplicationContainer(database_path=":memory:")
    tenant_a = uuid4()
    tenant_b = uuid4()
    admin_a, _ = _auth_client(container, tenant_a, "ADMIN")
    admin_b, _ = _auth_client(container, tenant_b, "ADMIN")
    teacher_a, _ = _auth_client(container, tenant_a, "PROF")

    created = admin_a.post(
        "/students",
        json={"first_name": "Kofi", "last_name": "Annan"},
    )
    assert created.status_code == 201
    student_id = created.json()["id"]

    # Unauthorized role rejected
    assert (
        teacher_a.post(f"/students/{student_id}/suspend", json={"reason": "Test"}).status_code
        == 403
    )
    # Cross-tenant isolation
    assert (
        admin_b.post(f"/students/{student_id}/suspend", json={"reason": "Hors tenant"}).status_code
        == 404
    )

    suspended = admin_a.post(
        f"/students/{student_id}/suspend",
        json={"reason": "Absence prolongee non justifiee"},
    )
    assert suspended.status_code == 200
    assert suspended.json()["status"] == "SUSPENDED"
    assert suspended.json()["active"] is False
    # The administrative register and detail endpoint must expose the same source-of-truth status.
    listed_student = next(
        item for item in admin_a.get("/students").json() if item["id"] == student_id
    )
    detailed_student = admin_a.get(f"/students/{student_id}").json()
    assert listed_student["status"] == detailed_student["status"] == "SUSPENDED"
    assert listed_student["active"] is detailed_student["active"] is False

    reactivated = admin_a.post(f"/students/{student_id}/reactivate")
    assert reactivated.status_code == 200
    assert reactivated.json()["status"] == "ENROLLED"
    assert reactivated.json()["active"] is True

    # A terminal student lifecycle transition must close all active academic records.
    year_id = uuid4()
    container._academic_year_repository().save(
        AcademicYear(
            id=year_id,
            tenant_id=tenant_a,
            label="2026-2027",
            start_date=date(2026, 9, 1),
            end_date=date(2027, 6, 30),
            status=AcademicYearStatus.ACTIVE,
        )
    )
    academic_class = AcademicClass(
        id=uuid4(), tenant_id=tenant_a, name="Terminale scientifique"
    )
    container._academic_class_repository().save(academic_class)
    enrollment = admin_a.post(
        "/enrollments",
        json={
            "student_id": student_id,
            "academic_year_id": str(year_id),
            "academic_class_id": str(academic_class.id),
            "enrollment_date": "2026-09-05",
        },
    )
    assert enrollment.status_code == 201, enrollment.text
    enrollment_id = UUID(enrollment.json()["id"])

    graduated = admin_a.post(f"/students/{student_id}/graduate")
    assert graduated.status_code == 200
    assert graduated.json()["status"] == "GRADUATED"
    assert graduated.json()["active"] is False
    closed_enrollment = container._enrollment_repository().find_by_id(
        enrollment_id, tenant_a
    )
    assert closed_enrollment is not None
    assert closed_enrollment.status is EnrollmentStatus.GRADUATED
    assignment_history = admin_a.get(
        "/student-assignments", params={"student_id": student_id}
    )
    assert assignment_history.status_code == 200
    assert len(assignment_history.json()) == 1
    assert assignment_history.json()[0]["status"] == "CLOSED"

    # Terminal state rejects reactivation
    assert admin_a.post(f"/students/{student_id}/reactivate").status_code == 400

    # DM-003 audit trail endpoint scoped to tenant
    audit_a = admin_a.get(
        "/audit/lifecycle",
        params={"aggregate_type": "STUDENT", "aggregate_id": student_id},
    )
    assert audit_a.status_code == 200
    events = audit_a.json()["items"]
    assert len(events) == 3
    assert {item["to_status"] for item in events} == {"SUSPENDED", "ENROLLED", "GRADUATED"}
    assert admin_b.get(
        "/audit/lifecycle",
        params={"aggregate_type": "STUDENT", "aggregate_id": student_id},
    ).json()["items"] == []


def test_student_withdrawal_closes_records_and_terminal_conflict_rolls_back():
    container = ApplicationContainer(database_path=":memory:")
    tenant_id = uuid4()
    admin, _actor_id = _auth_client(container, tenant_id, "ADMIN")
    year_id = uuid4()
    container._academic_year_repository().save(
        AcademicYear(
            id=year_id,
            tenant_id=tenant_id,
            label="2026-2027",
            start_date=date(2026, 9, 1),
            end_date=date(2027, 6, 30),
            status=AcademicYearStatus.ACTIVE,
        )
    )
    academic_class = AcademicClass(
        id=uuid4(), tenant_id=tenant_id, name="4eme A"
    )
    container._academic_class_repository().save(academic_class)

    withdrawn_student_id = admin.post(
        "/students", json={"first_name": "Nadia", "last_name": "Retrait"}
    ).json()["id"]
    withdrawn_enrollment = admin.post(
        "/enrollments",
        json={
            "student_id": withdrawn_student_id,
            "academic_year_id": str(year_id),
            "academic_class_id": str(academic_class.id),
            "enrollment_date": "2026-09-05",
        },
    )
    assert withdrawn_enrollment.status_code == 201
    withdrawal = admin.post(f"/students/{withdrawn_student_id}/withdraw")
    assert withdrawal.status_code == 200, withdrawal.text
    assert withdrawal.json()["status"] == "WITHDRAWN"
    enrollment_after_withdrawal = container._enrollment_repository().find_by_id(
        UUID(withdrawn_enrollment.json()["id"]), tenant_id
    )
    assert enrollment_after_withdrawal is not None
    assert enrollment_after_withdrawal.status is EnrollmentStatus.WITHDRAWN
    assignments_after_withdrawal = admin.get(
        "/student-assignments", params={"student_id": withdrawn_student_id}
    ).json()
    assert len(assignments_after_withdrawal) == 1
    assert assignments_after_withdrawal[0]["status"] == "CLOSED"

    inconsistent_student_id = admin.post(
        "/students", json={"first_name": "Omar", "last_name": "Incohérent"}
    ).json()["id"]
    inconsistent_enrollment = admin.post(
        "/enrollments",
        json={
            "student_id": inconsistent_student_id,
            "academic_year_id": str(year_id),
            "academic_class_id": str(academic_class.id),
            "enrollment_date": "2026-09-05",
        },
    )
    assert inconsistent_enrollment.status_code == 201
    inconsistent_enrollment_id = UUID(inconsistent_enrollment.json()["id"])
    with container._database.connect() as connection:
        connection.execute(
            "DELETE FROM student_assignments WHERE tenant_id = ? AND student_id = ?",
            (str(tenant_id), inconsistent_student_id),
        )

    rejected = admin.post(f"/students/{inconsistent_student_id}/graduate")
    assert rejected.status_code == 409
    assert admin.get(f"/students/{inconsistent_student_id}").json()["status"] == "ENROLLED"
    still_active = container._enrollment_repository().find_by_id(
        inconsistent_enrollment_id, tenant_id
    )
    assert still_active is not None
    assert still_active.status is EnrollmentStatus.ACTIVE
    with container._database.connect() as connection:
        audit_count = connection.execute(
            """
            SELECT COUNT(*) FROM lifecycle_audit_events
            WHERE tenant_id = ? AND aggregate_type = 'STUDENT' AND aggregate_id = ?
            """,
            (str(tenant_id), inconsistent_student_id),
        ).fetchone()[0]
    assert audit_count == 0


def test_enrollment_creation_class_transfer_and_provenance():
    container = ApplicationContainer(database_path=":memory:")
    tenant_a = uuid4()
    tenant_b = uuid4()
    admin_a, actor_id = _auth_client(container, tenant_a, "ADMIN")
    admin_b, _ = _auth_client(container, tenant_b, "ADMIN")

    student_id = admin_a.post(
        "/students", json={"first_name": "Marie", "last_name": "Curie"}
    ).json()["id"]
    year_id = uuid4()
    container._academic_year_repository().save(
        AcademicYear(
            id=year_id,
            tenant_id=tenant_a,
            label="2026-2027",
            start_date=date(2026, 9, 1),
            end_date=date(2027, 6, 30),
            status=AcademicYearStatus.ACTIVE,
        )
    )
    class_a = AcademicClass(id=uuid4(), tenant_id=tenant_a, name="6eme A")
    class_b = AcademicClass(id=uuid4(), tenant_id=tenant_a, name="6eme B")
    container._academic_class_repository().save(class_a)
    container._academic_class_repository().save(class_b)

    first = admin_a.post(
        "/enrollments",
        json={
            "student_id": student_id,
            "academic_year_id": str(year_id),
            "academic_class_id": str(class_a.id),
            "enrollment_date": "2026-09-05",
            "previous_establishment": "Ecole Primaire Lumumba",
        },
    )
    assert first.status_code == 201, first.text
    enrollment_id = first.json()["id"]

    # Admission must create the active operational assignment atomically.
    assignment_history = admin_a.get(
        "/student-assignments", params={"student_id": student_id}
    )
    assert assignment_history.status_code == 200
    assert len(assignment_history.json()) == 1
    assignment_id = assignment_history.json()[0]["id"]
    assert assignment_history.json()[0]["status"] == "ACTIVE"
    assert assignment_history.json()[0]["academic_class_id"] == str(class_a.id)

    # Duplicate active enrollment in same year rejected (409)
    duplicate = admin_a.post(
        "/enrollments",
        json={
            "student_id": student_id,
            "academic_year_id": str(year_id),
            "academic_class_id": str(class_b.id),
        },
    )
    assert duplicate.status_code == 409

    # An admission cannot cross tenant boundaries for either student or class.
    foreign_student = admin_b.post(
        "/students", json={"first_name": "Ada", "last_name": "Lovelace"}
    ).json()["id"]
    foreign_class = AcademicClass(id=uuid4(), tenant_id=tenant_b, name="Classe étrangère")
    container._academic_class_repository().save(foreign_class)
    foreign_student_admission = admin_a.post(
        "/enrollments",
        json={
            "student_id": foreign_student,
            "academic_year_id": str(year_id),
            "academic_class_id": str(class_a.id),
        },
    )
    assert foreign_student_admission.status_code == 404
    foreign_class_admission = admin_a.post(
        "/enrollments",
        json={
            "student_id": student_id,
            "academic_year_id": str(year_id),
            "academic_class_id": str(foreign_class.id),
        },
    )
    assert foreign_class_admission.status_code == 404

    # An option must be active and actively linked to the selected class.
    option_student = admin_a.post(
        "/students", json={"first_name": "Alan", "last_name": "Turing"}
    ).json()["id"]
    option = AcademicOption(
        id=uuid4(), tenant_id=tenant_a, name="Scientifique", code="SCI", active=True
    )
    container._academic_option_repository().save(option)
    container._class_option_repository().save(
        ClassOption(
            id=uuid4(), tenant_id=tenant_a, academic_class_id=class_a.id,
            academic_option_id=option.id, active=False,
        )
    )
    inactive_option_admission = admin_a.post(
        "/enrollments",
        json={
            "student_id": option_student,
            "academic_year_id": str(year_id),
            "academic_class_id": str(class_a.id),
            "academic_option_id": str(option.id),
        },
    )
    assert inactive_option_admission.status_code == 400
    assert admin_a.get(f"/enrollments/students/{option_student}").json() == []
    assert admin_a.get(
        "/student-assignments", params={"student_id": option_student}
    ).json() == []

    # A transfer cannot target an inactive class or an inactive class-option link.
    inactive_class = AcademicClass(
        id=uuid4(), tenant_id=tenant_a, name="Classe archivée", active=False
    )
    container._academic_class_repository().save(inactive_class)
    inactive_class_transfer = admin_a.post(
        f"/enrollments/{enrollment_id}/transfer",
        json={
            "new_class_id": str(inactive_class.id),
            "transfer_date": "2026-10-01",
        },
    )
    assert inactive_class_transfer.status_code == 400
    assert admin_a.get(f"/enrollments/students/{student_id}").json()[0]["status"] == "ACTIVE"

    container._class_option_repository().save(
        ClassOption(
            id=uuid4(), tenant_id=tenant_a, academic_class_id=class_b.id,
            academic_option_id=option.id, active=False,
        )
    )
    inactive_class_option_transfer = admin_a.post(
        f"/enrollments/{enrollment_id}/transfer",
        json={
            "new_class_id": str(class_b.id),
            "new_option_id": str(option.id),
            "transfer_date": "2026-10-01",
        },
    )
    assert inactive_class_option_transfer.status_code == 400
    assert admin_a.get(f"/enrollments/students/{student_id}").json()[0]["status"] == "ACTIVE"

    inactive_option = AcademicOption(
        id=uuid4(), tenant_id=tenant_a, name="Option désactivée",
        code="OFF", active=False,
    )
    container._academic_option_repository().save(inactive_option)
    container._class_option_repository().save(
        ClassOption(
            id=uuid4(), tenant_id=tenant_a, academic_class_id=class_b.id,
            academic_option_id=inactive_option.id, active=True,
        )
    )
    inactive_option_transfer = admin_a.post(
        f"/enrollments/{enrollment_id}/transfer",
        json={
            "new_class_id": str(class_b.id),
            "new_option_id": str(inactive_option.id),
            "transfer_date": "2026-10-01",
        },
    )
    assert inactive_option_transfer.status_code == 400
    assert admin_a.get(f"/enrollments/students/{student_id}").json()[0]["status"] == "ACTIVE"

    # Cross-tenant transfer rejected (404)
    assert (
        admin_b.post(
            f"/enrollments/{enrollment_id}/transfer",
            json={"new_class_id": str(class_b.id)},
        ).status_code
        == 404
    )

    transferred = admin_a.post(
        f"/enrollments/{enrollment_id}/transfer",
        json={
            "new_class_id": str(class_b.id),
            "transfer_date": "2026-10-15",
            "reason": "Reorientation scientifique",
        },
    )
    assert transferred.status_code == 200, transferred.text
    assert transferred.json()["status"] == "ACTIVE"
    assert transferred.json()["academic_class_id"] == str(class_b.id)
    assert transferred.json()["previous_class"] == str(class_a.id)

    history = admin_a.get(f"/enrollments/students/{student_id}").json()
    assert len(history) == 2
    assert {item["status"] for item in history} == {"INTERNAL_TRANSFER", "ACTIVE"}

    assignment_history = admin_a.get(
        "/student-assignments", params={"student_id": student_id}
    )
    assert assignment_history.status_code == 200
    assert len(assignment_history.json()) == 2
    source = next(item for item in assignment_history.json() if item["id"] == assignment_id)
    target = next(item for item in assignment_history.json() if item["academic_class_id"] == str(class_b.id))
    assert source["status"] == "CLOSED"
    assert target["status"] == "ACTIVE"

    external_transfer = admin_a.post(
        f"/enrollments/{transferred.json()['id']}/transfer",
        json={
            "external_destination": "Lycee Technique de Kinshasa",
            "transfer_date": "2026-11-01",
            "reason": "Déménagement familial",
        },
    )
    assert external_transfer.status_code == 200, external_transfer.text
    assert external_transfer.json()["status"] == "TRANSFERRED"
    final_assignment_history = admin_a.get(
        "/student-assignments", params={"student_id": student_id}
    ).json()
    final_target = next(item for item in final_assignment_history if item["id"] == target["id"])
    assert final_target["status"] == "CLOSED"


def test_deliberation_rejection_and_billing_charge_close():
    container = ApplicationContainer(database_path=":memory:")
    tenant_a = uuid4()
    admin_a, _ = _auth_client(container, tenant_a, "ADMIN")

    student_id = UUID(
        admin_a.post("/students", json={"first_name": "Alan", "last_name": "Turing"}).json()["id"]
    )
    year_id = uuid4()
    container._academic_year_repository().save(
        AcademicYear(
            id=year_id,
            tenant_id=tenant_a,
            label="2026-2027",
            start_date=date(2026, 9, 1),
            end_date=date(2027, 6, 30),
            status=AcademicYearStatus.ACTIVE,
        )
    )
    cal = AcademicCalendar(id=uuid4(), tenant_id=tenant_a, name="Principal")
    container._academic_calendar_repository().save(cal)
    period_id = uuid4()
    container._academic_period_repository().save(
        AcademicPeriod(
            id=period_id,
            tenant_id=tenant_a,
            name="Trimestre 1",
            start_date=date(2026, 9, 1),
            end_date=date(2026, 12, 20),
            academic_year_id=year_id,
            status=AcademicPeriodStatus.ACTIVE,
            academic_calendar_id=cal.id,
        )
    )
    with container._database.connect() as conn:
        conn.execute(
            """
            INSERT INTO student_academic_records (
                tenant_id, student_id, academic_period_id, general_average,
                failed_subjects, credits_obtained, total_credits, status, version
            ) VALUES (?, ?, ?, 13.5, 0, 30, 30, 'VALIDATED', 1)
            """,
            (str(tenant_a), str(student_id), str(period_id)),
        )

    stored_record = container._student_academic_record_repository().find_by_student_and_period(
        student_id, period_id, tenant_a
    )
    assert stored_record is not None, "The test fixture must seed the tenant-scoped academic record."

    prep = admin_a.post(f"/academic-records/{student_id}/{period_id}/deliberation")
    assert prep.status_code == 200, prep.text
    delib_id = prep.json()["deliberation_id"]
    delib_version = prep.json()["deliberation_version"]

    rejected = admin_a.post(
        f"/academic-records/deliberations/{delib_id}/reject",
        json={"expected_version": delib_version, "reason": "Note TP manquante"},
    )
    assert rejected.status_code == 200
    assert rejected.json()["deliberation_status"] == "REJECTED"

    # Cannot validate an already rejected deliberation
    assert (
        admin_a.post(
            f"/academic-records/deliberations/{delib_id}/validate",
            json={"expected_version": rejected.json()["deliberation_version"]},
        ).status_code
        == 400
    )

    # Billing Charge cancellation & write-off + payment guard
    charge_open = admin_a.post(
        "/billing/charges",
        json={
            "student_id": str(student_id),
            "description": "Laboratoire",
            "amount": "50.00",
            "currency": "USD",
        },
    ).json()
    cancelled = admin_a.post(
        f"/billing/charges/{charge_open['id']}/cancel",
        json={"reason": "Option non suivie"},
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"

    # Cannot write off already cancelled charge (409)
    assert (
        admin_a.post(
            f"/billing/charges/{charge_open['id']}/write-off",
            json={"reason": "Doublon"},
        ).status_code
        == 409
    )

    # Cannot pay a cancelled charge (400)
    assert (
        admin_a.post(
            "/billing/payments",
            json={
                "charge_id": charge_open["id"],
                "amount": "10.00",
                "currency": "USD",
                "idempotency_key": "pay-cancelled",
            },
        ).status_code
        == 400
    )


def test_membership_governance_approve_suspend_reactivate_revoke_and_isolation():
    container = ApplicationContainer(database_path=":memory:")
    tenant_a = uuid4()
    tenant_b = uuid4()
    admin_a, admin_uid = _auth_client(container, tenant_a, "ADMIN")
    direction_a, _ = _auth_client(container, tenant_a, "DIRECTION")
    admin_b, _ = _auth_client(container, tenant_b, "ADMIN")

    target_user_id = uuid4()
    container._user_repository().save(
        User(
            id=target_user_id,
            email="pending-prof@edunova.test",
            password_hash="hashed-password",
            role="PROF",
            is_active=True,
            status=UserStatus.ACTIVE,
        )
    )
    pending_membership_id = uuid4()
    container._membership_repository().save(
        Membership(
            id=pending_membership_id,
            user_id=target_user_id,
            tenant_id=tenant_a,
            role=MembershipRole.PROF,
            active=False,
            status=MembershipStatus.PENDING,
        )
    )

    # Tenant A lists its memberships (including pending)
    listed = admin_a.get("/memberships")
    assert listed.status_code == 200
    assert any(item["id"] == str(pending_membership_id) for item in listed.json())

    # Cross-tenant approval blocked (404)
    assert admin_b.post(f"/memberships/{pending_membership_id}/approve").status_code == 404

    # DIRECTION can approve pending membership
    approved = direction_a.post(f"/memberships/{pending_membership_id}/approve")
    assert approved.status_code == 200
    assert approved.json()["status"] == "ACTIVE"
    assert approved.json()["active"] is True

    # DIRECTION cannot suspend (ADMIN only -> 403)
    assert (
        direction_a.post(
            f"/memberships/{pending_membership_id}/suspend",
            json={"reason": "Tentative direction"},
        ).status_code
        == 403
    )

    # ADMIN suspends -> reactivates -> revokes
    suspended = admin_a.post(
        f"/memberships/{pending_membership_id}/suspend",
        json={"reason": "Conge sans solde"},
    )
    assert suspended.status_code == 200
    assert suspended.json()["status"] == "SUSPENDED"

    reactivated = admin_a.post(f"/memberships/{pending_membership_id}/reactivate")
    assert reactivated.status_code == 200
    assert reactivated.json()["status"] == "ACTIVE"

    revoked = admin_a.post(
        f"/memberships/{pending_membership_id}/revoke",
        json={"reason": "Fin de contrat"},
    )
    assert revoked.status_code == 200
    assert revoked.json()["status"] == "REVOKED"

    # Admin self-suspension blocked
    own_membership = next(
        item["id"] for item in admin_a.get("/memberships").json() if item["user_id"] == str(admin_uid)
    )
    assert (
        admin_a.post(
            f"/memberships/{own_membership}/suspend",
            json={"reason": "Self lock test"},
        ).status_code
        == 400
    )


def test_withdrawal_and_graduation_close_operational_assignment_atomically():
    container = ApplicationContainer(database_path=":memory:")
    tenant_id = uuid4()
    admin, _actor_id = _auth_client(container, tenant_id, "ADMIN")

    year_id = uuid4()
    container._academic_year_repository().save(
        AcademicYear(
            id=year_id,
            tenant_id=tenant_id,
            label="2026-2027",
            start_date=date(2026, 9, 1),
            end_date=date(2027, 6, 30),
            status=AcademicYearStatus.ACTIVE,
        )
    )
    academic_class = AcademicClass(
        id=uuid4(), tenant_id=tenant_id, name="Terminale A"
    )
    container._academic_class_repository().save(academic_class)

    for first_name, endpoint, expected_status in (
        ("Aline", "withdraw", "WITHDRAWN"),
        ("Blaise", "graduate", "GRADUATED"),
    ):
        student_id = UUID(
            admin.post(
                "/students",
                json={"first_name": first_name, "last_name": "Test"},
            ).json()["id"]
        )
        created = admin.post(
            "/enrollments",
            json={
                "student_id": str(student_id),
                "academic_year_id": str(year_id),
                "academic_class_id": str(academic_class.id),
                "enrollment_date": "2026-09-05",
            },
        )
        assert created.status_code == 201, created.text
        enrollment_id = created.json()["id"]

        result = admin.post(
            f"/enrollments/{enrollment_id}/{endpoint}",
            json={"end_date": "2026-12-01", "reason": "Fin de parcours"},
        )
        assert result.status_code == 200, result.text
        assert result.json()["status"] == expected_status

        assignment_history = admin.get(
            "/student-assignments", params={"student_id": str(student_id)}
        )
        assert assignment_history.status_code == 200
        assert len(assignment_history.json()) == 1
        assert assignment_history.json()[0]["status"] == "CLOSED"
        assert assignment_history.json()[0]["closed_at"] is not None

    inconsistent_student_id = UUID(
        admin.post(
            "/students",
            json={"first_name": "Chantal", "last_name": "Incohérence"},
        ).json()["id"]
    )
    inconsistent_enrollment = admin.post(
        "/enrollments",
        json={
            "student_id": str(inconsistent_student_id),
            "academic_year_id": str(year_id),
            "academic_class_id": str(academic_class.id),
            "enrollment_date": "2026-09-05",
        },
    )
    assert inconsistent_enrollment.status_code == 201
    inconsistent_enrollment_id = UUID(inconsistent_enrollment.json()["id"])
    with container._database.connect() as connection:
        connection.execute(
            "DELETE FROM student_assignments WHERE student_id = ? AND tenant_id = ?",
            (str(inconsistent_student_id), str(tenant_id)),
        )

    conflict = admin.post(
        f"/enrollments/{inconsistent_enrollment_id}/withdraw",
        json={"end_date": "2026-12-01", "reason": "Affectation manquante"},
    )
    assert conflict.status_code == 409
    unchanged = container._enrollment_repository().find_by_id(
        inconsistent_enrollment_id, tenant_id
    )
    assert unchanged is not None
    assert unchanged.status.value == "ACTIVE"


def test_enrollment_closure_rolls_back_if_assignment_cannot_be_closed():
    container = ApplicationContainer(database_path=":memory:")
    tenant_id = uuid4()
    admin, _actor_id = _auth_client(container, tenant_id, "ADMIN")

    year_id = uuid4()
    container._academic_year_repository().save(
        AcademicYear(
            id=year_id,
            tenant_id=tenant_id,
            label="2026-2027",
            start_date=date(2026, 9, 1),
            end_date=date(2027, 6, 30),
            status=AcademicYearStatus.ACTIVE,
        )
    )
    academic_class = AcademicClass(
        id=uuid4(), tenant_id=tenant_id, name="6eme A"
    )
    container._academic_class_repository().save(academic_class)
    student_id = UUID(
        admin.post(
            "/students",
            json={"first_name": "Rollback", "last_name": "Test"},
        ).json()["id"]
    )
    created = admin.post(
        "/enrollments",
        json={
            "student_id": str(student_id),
            "academic_year_id": str(year_id),
            "academic_class_id": str(academic_class.id),
            "enrollment_date": "2026-09-05",
        },
    )
    assert created.status_code == 201, created.text
    enrollment_id = UUID(created.json()["id"])

    with container._database.connect() as connection:
        connection.execute(
            """
            CREATE TRIGGER reject_assignment_close
            BEFORE UPDATE ON student_assignments
            WHEN NEW.status = 'CLOSED'
            BEGIN
                SELECT RAISE(ABORT, 'simulated assignment close failure');
            END
            """
        )

    try:
        container.change_enrollment_status().withdraw(
            tenant_id=tenant_id,
            enrollment_id=enrollment_id,
            end_date=date(2026, 12, 1),
            reason="Test rollback",
        )
    except sqlite3.IntegrityError as exc:
        assert "simulated assignment close failure" in str(exc)
    else:
        raise AssertionError("La clôture aurait dû être annulée.")

    enrollment = container._enrollment_repository().find_by_id(
        enrollment_id, tenant_id
    )
    assert enrollment is not None
    assert enrollment.status.value == "ACTIVE"
    assignments = container._student_assignment_repository().list_by_student(
        student_id, tenant_id
    )
    assert len(assignments) == 1
    assert assignments[0].status.value == "ACTIVE"


def test_internal_enrollment_transfer_rolls_back_when_successor_insert_fails():
    container = ApplicationContainer(database_path=":memory:")
    tenant_id = uuid4()
    admin, actor_id = _auth_client(container, tenant_id, "ADMIN")

    student_id = UUID(
        admin.post(
            "/students",
            json={"first_name": "Grace", "last_name": "Hopper"},
        ).json()["id"]
    )
    year_id = uuid4()
    container._academic_year_repository().save(
        AcademicYear(
            id=year_id,
            tenant_id=tenant_id,
            label="2026-2027",
            start_date=date(2026, 9, 1),
            end_date=date(2027, 6, 30),
            status=AcademicYearStatus.ACTIVE,
        )
    )
    source_class = AcademicClass(id=uuid4(), tenant_id=tenant_id, name="5eme A")
    target_class = AcademicClass(id=uuid4(), tenant_id=tenant_id, name="5eme B")
    container._academic_class_repository().save(source_class)
    container._academic_class_repository().save(target_class)

    created = admin.post(
        "/enrollments",
        json={
            "student_id": str(student_id),
            "academic_year_id": str(year_id),
            "academic_class_id": str(source_class.id),
            "enrollment_date": "2026-09-05",
        },
    )
    assert created.status_code == 201, created.text
    enrollment_id = UUID(created.json()["id"])

    assignments = admin.get(
        "/student-assignments", params={"student_id": str(student_id)}
    )
    assert assignments.status_code == 200
    assert len(assignments.json()) == 1
    assignment_id = UUID(assignments.json()[0]["id"])
    assert assignments.json()[0]["status"] == "ACTIVE"

    # Simuler une erreur de persistance sur la nouvelle inscription.
    with container._database.connect() as connection:
        connection.execute(
            f"""
            CREATE TRIGGER reject_successor_enrollment
            BEFORE INSERT ON enrollments
            WHEN NEW.academic_class_id = '{target_class.id}'
            BEGIN
                SELECT RAISE(ABORT, 'simulated successor insert failure');
            END
            """
        )

    try:
        container.transfer_enrollment().execute(
            tenant_id=tenant_id,
            enrollment_id=enrollment_id,
            new_class_id=target_class.id,
            transfer_date=date(2026, 10, 15),
            reason="Test de rollback",
            actor_id=actor_id,
        )
    except sqlite3.IntegrityError as exc:
        assert "simulated successor insert failure" in str(exc)
    else:
        raise AssertionError("Le transfert aurait dû échouer sur l'insertion cible.")

    active = container._enrollment_repository().find_active_by_student(
        student_id,
        tenant_id,
        year_id,
    )
    assert active is not None
    assert active.id == enrollment_id
    assert active.academic_class_id == source_class.id

    history = container._enrollment_repository().find_by_student(
        student_id,
        tenant_id,
    )
    assert len(history) == 1

    assignment_repository = container._student_assignment_repository()
    source_assignment = assignment_repository.find_by_id(assignment_id, tenant_id)
    assert source_assignment is not None
    assert source_assignment.status.value == "ACTIVE"
    assignment_history = assignment_repository.list_by_student(student_id, tenant_id)
    assert len(assignment_history) == 1
    assert all(item.academic_class_id != target_class.id for item in assignment_history)
    assert history[0].status.value == "ACTIVE"
