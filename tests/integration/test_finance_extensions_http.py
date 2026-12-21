import os
from uuid import uuid4

from fastapi.testclient import TestClient

from src.identity.domain.entities.user import User
from src.infrastructure.repositories.sqlite_staff_hr_repository import SQLiteStaffHRRepository
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership


def _client(
    role: str = "ADMIN",
    container: ApplicationContainer | None = None,
    registration_number: str = "EL-2026-001",
):
    if container is None:
        container = (
            ApplicationContainer()
            if os.getenv("EDUNOVA_DATABASE_URL")
            else ApplicationContainer(database_path=":memory:")
        )
    user = User(uuid4(), f"finance-{role.lower()}-{uuid4()}@example.test", "hashed-password", role)
    container._user_repository().save(user)
    seed_membership(container, user.id, tenant_id=TEST_TENANT_ID, role=role)
    with container._database.connect() as connection:
        connection.execute(
            "INSERT INTO school_profiles (tenant_id, legal_name, display_name, logo_url) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(tenant_id) DO NOTHING",
            (str(TEST_TENANT_ID), "EduNova Test", "Ecole Test", "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="),
        )
    student_id = uuid4()
    with container._database.connect() as connection:
        connection.execute(
            "INSERT INTO students (id, tenant_id, first_name, last_name, email, active, registration_number) VALUES (?, ?, ?, ?, ?, 1, ?)",
            (str(student_id), str(TEST_TENANT_ID), "Aline", "Kanku", None, registration_number),
        )
    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=user.id, role=role, tenant_id=TEST_TENANT_ID,
    )
    client = TestClient(create_app(container))
    client.headers.update({"Authorization": f"Bearer {token}"})
    return client, container, user, student_id


def test_class_fee_assignment_portal_summary_and_filtered_pdf():
    client, container, user, student_id = _client()
    year_id, class_id, period_id = uuid4(), uuid4(), uuid4()
    with container._database.connect() as connection:
        connection.execute(
            "INSERT INTO academic_years (id, tenant_id, label, start_date, end_date, status) VALUES (?, ?, ?, ?, ?, 'ACTIVE')",
            (str(year_id), str(TEST_TENANT_ID), "2026-2027", "2026-09-01", "2027-07-31"),
        )
        connection.execute(
            "INSERT INTO academic_classes (id, tenant_id, name) VALUES (?, ?, ?)",
            (str(class_id), str(TEST_TENANT_ID), "6e primaire"),
        )
        connection.execute(
            "INSERT INTO academic_periods (id, tenant_id, name, start_date, end_date, academic_year_id) VALUES (?, ?, ?, ?, ?, ?)",
            (str(period_id), str(TEST_TENANT_ID), "Trimestre 1", "2026-09-01", "2026-12-20", str(year_id)),
        )
        now = "2026-10-01T08:00:00+00:00"
        connection.execute(
            """INSERT INTO student_assignments
               (id, tenant_id, student_id, academic_year_id, academic_class_id, academic_option_id,
                status, created_by, created_at, updated_at, closed_at)
               VALUES (?, ?, ?, ?, ?, NULL, 'ACTIVE', ?, ?, ?, NULL)""",
            (str(uuid4()), str(TEST_TENANT_ID), str(student_id), str(year_id), str(class_id), str(user.id), now, now),
        )
        connection.execute(
            """INSERT INTO enrollments
               (id, tenant_id, student_id, academic_year_id, academic_class_id, enrollment_date, end_date, status)
               VALUES (?, ?, ?, ?, ?, '2026-09-01', NULL, 'ACTIVE')""",
            (str(uuid4()), str(TEST_TENANT_ID), str(student_id), str(year_id), str(class_id)),
        )

    fee = client.post("/billing/fee-types", json={
        "name": "Minerval trimestriel", "description": "Frais du trimestre", "category": "Scolarité",
        "amount": "125.00", "currency": "USD", "academic_period_id": str(period_id),
        "applicability": "CLASS", "target_class_id": str(class_id), "due_date": "2027-01-15",
    })
    assert fee.status_code == 201
    assert fee.json()["due_date"] == "2027-01-15"
    assert client.post(f"/billing/fee-types/{fee.json()['id']}/publish").status_code == 200
    assigned = client.post(f"/billing/fee-types/{fee.json()['id']}/assign-class", json={
        "class_id": str(class_id), "academic_period_id": str(period_id),
    })
    assert assigned.status_code == 201
    assert (assigned.json()["total_eligible_students"], assigned.json()["assigned_count"]) == (1, 1)

    summary = client.get(f"/billing/students/{student_id}/summary").json()
    assert summary["items"][0]["status"] == "À payer"
    assert summary["items"][0]["amount_remaining"] == "125.00"
    assert summary["items"][0]["registration_number"] == "EL-2026-001"
    report_filters = client.get("/billing/report/filters")
    assert report_filters.status_code == 200
    assert report_filters.json()["years"][0]["label"] == "2026-2027"

    parent_user = User(uuid4(), "parent@example.test", "hashed-password", "PARENT")
    student_user = User(uuid4(), "student@example.test", "hashed-password", "STUDENT")
    container._user_repository().save(parent_user)
    container._user_repository().save(student_user)
    seed_membership(container, parent_user.id, tenant_id=TEST_TENANT_ID, role="PARENT")
    seed_membership(container, student_user.id, tenant_id=TEST_TENANT_ID, role="STUDENT")
    with container._database.connect() as connection:
        connection.execute(
            "INSERT INTO parent_student_links (tenant_id, parent_user_id, student_id, relationship_type, created_by, created_at) VALUES (?, ?, ?, 'MOTHER', ?, ?)",
            (str(TEST_TENANT_ID), str(parent_user.id), str(student_id), str(user.id), "2026-10-01T08:00:00+00:00"),
        )
        connection.execute(
            "INSERT INTO student_user_links (tenant_id, user_id, student_id, created_by, created_at) VALUES (?, ?, ?, ?, ?)",
            (str(TEST_TENANT_ID), str(student_user.id), str(student_id), str(user.id), "2026-10-01T08:00:00+00:00"),
        )
    jwt = JwtService(secret_key=TEST_JWT_SECRET)
    parent_token = jwt.create_access_token(user_id=parent_user.id, role="PARENT", tenant_id=TEST_TENANT_ID)
    client.headers.update({"Authorization": f"Bearer {parent_token}"})
    parent_summary = client.get(f"/parent-portal/students/{student_id}/billing/summary")
    assert parent_summary.status_code == 200
    assert parent_summary.json()["items"][0]["fee_name"] == "Minerval trimestriel"
    student_token = jwt.create_access_token(user_id=student_user.id, role="STUDENT", tenant_id=TEST_TENANT_ID)
    client.headers.update({"Authorization": f"Bearer {student_token}"})
    student_summary = client.get("/me/student/billing/summary")
    assert student_summary.status_code == 200
    assert student_summary.json()["items"][0]["status"] == "À payer"
    admin_token = jwt.create_access_token(user_id=user.id, role="ADMIN", tenant_id=TEST_TENANT_ID)
    client.headers.update({"Authorization": f"Bearer {admin_token}"})

    charge_id = assigned.json()["assignments"][0]["charge_id"]
    exemption = client.post(f"/billing/charges/{charge_id}/exemptions", json={"reason": "Décision de la direction"})
    assert exemption.status_code == 201
    assert client.get(f"/billing/students/{student_id}/summary").json()["items"][0]["status"] == "Exonéré"
    revoked = client.post(f"/billing/exemptions/{exemption.json()['id']}/revoke", json={"reason": "Décision annulée"})
    assert revoked.status_code == 200
    assert client.get(f"/billing/students/{student_id}/summary").json()["items"][0]["status"] == "À payer"

    pdf = client.get("/billing/report.pdf", params={
        "academic_year_id": str(year_id), "academic_period_id": str(period_id),
        "class_id": str(class_id), "fee_type_id": fee.json()["id"], "status": "À payer",
    })
    assert pdf.status_code == 200
    assert pdf.headers["content-type"].startswith("application/pdf")
    assert pdf.content.startswith(b"%PDF")
    client.close()


def test_payroll_publishes_manual_net_and_confirms_partial_cash_payment():
    client, container, user, _ = _client()
    profile = SQLiteStaffHRRepository(container._database).upsert_profile(
        TEST_TENANT_ID, user.id, user.id,
        {"first_name": "Aline", "last_name": "Kanku", "position": "Enseignante", "staff_code": "ENS-001", "employment_status": "ACTIVE"},
    )
    run_response = client.post("/payroll/runs", json={
        "label": "Décembre 2026", "period_start": "2026-12-01", "period_end": "2026-12-31",
        "lines": [{"staff_profile_id": profile["id"], "net_amount": "300.00", "currency": "CDF"}],
    })
    assert run_response.status_code == 201
    run = run_response.json()
    assert run["status"] == "DRAFT"
    line = run["lines"][0]
    changed = client.put(f"/payroll/lines/{line['id']}", json={
        "net_amount": "320.00", "currency": "CDF", "reason": "Net validé avant publication",
    })
    assert changed.status_code == 200
    assert changed.json()["lines"][0]["net_amount"] == "320.00"
    assert client.post(f"/payroll/runs/{run['id']}/publish").status_code == 200
    payout = client.post(f"/payroll/lines/{line['id']}/disbursements", json={
        "amount": "75.00", "currency": "CDF", "idempotency_key": "payroll-cash-1",
    })
    assert payout.status_code == 201
    assert payout.json()["payment_method"] == "CASH"
    refreshed = client.get("/payroll/runs").json()[0]
    assert (refreshed["lines"][0]["amount_paid"], refreshed["lines"][0]["amount_remaining"]) == ("75.00", "245.00")

    report = client.get(f"/payroll/runs/{run['id']}/report.pdf")
    assert report.status_code == 200
    assert report.content.startswith(b"%PDF")
    slip = client.get(f"/payroll/runs/{run['id']}/lines/{line['id']}/payslip.pdf")
    assert slip.status_code == 200
    assert slip.content.startswith(b"%PDF")
    client.close()


def test_cashier_cannot_read_payroll_and_accountant_can():
    container = ApplicationContainer(database_path=":memory:")
    cashier, _, _, _ = _client(role="CASHIER", container=container)
    accountant, _, _, _ = _client(
        role="ACCOUNTANT", container=container, registration_number=f"EL-{uuid4().hex[:10]}"
    )
    run_id = uuid4()
    line_id = uuid4()

    assert cashier.get("/payroll/staff").status_code == 403
    assert cashier.get("/payroll/runs").status_code == 403
    assert cashier.get(f"/payroll/runs/{run_id}/report.pdf").status_code == 403
    assert cashier.get(f"/payroll/runs/{run_id}/lines/{line_id}/payslip.pdf").status_code == 403
    assert accountant.get("/payroll/staff").status_code == 200
    assert accountant.get("/payroll/runs").status_code == 200
    assert accountant.get(f"/payroll/runs/{run_id}/report.pdf").status_code == 404
    assert accountant.get(f"/payroll/runs/{run_id}/lines/{line_id}/payslip.pdf").status_code == 404

    cashier.close()
    accountant.close()
