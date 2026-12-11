import sqlite3
from datetime import date
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from src.academic.domain.entities.academic_calendar import AcademicCalendar
from src.academic.domain.entities.academic_class import AcademicClass
from src.academic.domain.entities.academic_period import AcademicPeriod, AcademicPeriodStatus
from src.academic.domain.entities.academic_year import AcademicYear, AcademicYearStatus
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

    reactivated = admin_a.post(f"/students/{student_id}/reactivate")
    assert reactivated.status_code == 200
    assert reactivated.json()["status"] == "ENROLLED"
    assert reactivated.json()["active"] is True

    graduated = admin_a.post(f"/students/{student_id}/graduate")
    assert graduated.status_code == 200
    assert graduated.json()["status"] == "GRADUATED"
    assert graduated.json()["active"] is False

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


def test_enrollment_creation_class_transfer_and_provenance():
    container = ApplicationContainer(database_path=":memory:")
    tenant_a = uuid4()
    tenant_b = uuid4()
    admin_a, _ = _auth_client(container, tenant_a, "ADMIN")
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

    prep = admin_a.get(f"/academic-records/{student_id}/{period_id}/deliberation")
    assert prep.status_code == 200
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


def test_internal_enrollment_transfer_rolls_back_when_successor_insert_fails():
    container = ApplicationContainer(database_path=":memory:")
    tenant_id = uuid4()
    admin, _ = _auth_client(container, tenant_id, "ADMIN")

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
    assert history[0].status.value == "ACTIVE"
