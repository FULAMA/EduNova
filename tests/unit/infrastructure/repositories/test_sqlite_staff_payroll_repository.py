from decimal import Decimal
from uuid import UUID, uuid4

import pytest

from src.infrastructure.persistence.database import SQLiteDatabase
from src.infrastructure.repositories.sqlite_staff_hr_repository import SQLiteStaffHRRepository
from src.infrastructure.repositories.sqlite_staff_payroll_repository import SQLiteStaffPayrollRepository


def _setup():
    database = SQLiteDatabase(":memory:")
    database.initialize()
    tenant_id, staff_user_id, actor_id = uuid4(), uuid4(), uuid4()
    with database.connect() as connection:
        connection.execute(
            "INSERT INTO tenants (id, name, slug, active) VALUES (?, ?, ?, 1)",
            (str(tenant_id), "École Paie", f"paie-{tenant_id.hex}"),
        )
        for user_id, email, role in (
            (staff_user_id, "agent@example.cd", "PROF"),
            (actor_id, "admin@example.cd", "ADMIN"),
        ):
            connection.execute(
                """INSERT INTO users (id, email, password_hash, role, is_active,
                       lifecycle_status, two_factor_enabled, two_factor_secret)
                   VALUES (?, ?, 'hash', ?, 1, 'ACTIVE', 0, NULL)""",
                (str(user_id), email, role),
            )
            connection.execute(
                """INSERT INTO memberships (id, user_id, tenant_id, role, active, lifecycle_status)
                   VALUES (?, ?, ?, ?, 1, 'ACTIVE')""",
                (str(uuid4()), str(user_id), str(tenant_id), role),
            )
    staff_profile = SQLiteStaffHRRepository(database).upsert_profile(
        tenant_id, staff_user_id, actor_id,
        {"first_name": "Aline", "last_name": "Kanku", "position": "Enseignante", "staff_code": "ENS-1", "employment_status": "ACTIVE"},
    )
    return database, SQLiteStaffPayrollRepository(database), tenant_id, actor_id, UUID(staff_profile["id"])


def test_manual_net_pay_and_confirmed_partial_cash_payouts_are_auditable():
    database, repository, tenant_id, actor_id, profile_id = _setup()
    run = repository.create_run(tenant_id, actor_id, {
        "label": "Décembre 2026", "period_start": "2026-12-01", "period_end": "2026-12-31",
        "lines": [{"staff_profile_id": str(profile_id), "net_amount": "250.00", "currency": "USD"}],
    })
    assert run["status"] == "DRAFT"
    assert run["lines"][0]["net_amount"] == "250.00"

    run = repository.publish_run(tenant_id, UUID(run["id"]), actor_id)
    line_id = UUID(run["lines"][0]["id"])
    first = repository.record_disbursement(
        tenant_id, line_id, Decimal("100.00"), "USD", "cash-1", actor_id,
    )
    retry = repository.record_disbursement(
        tenant_id, line_id, Decimal("100.00"), "USD", "cash-1", actor_id,
    )
    assert first["id"] == retry["id"]
    current = repository.get_run(tenant_id, UUID(run["id"]))["lines"][0]
    assert (current["amount_paid"], current["amount_remaining"], current["payment_status"]) == (
        "100.00", "150.00", "PARTIELLEMENT_PAYE",
    )

    repository.record_disbursement(tenant_id, line_id, Decimal("150.00"), "USD", "cash-2", actor_id)
    current = repository.get_run(tenant_id, UUID(run["id"]))["lines"][0]
    assert (current["amount_paid"], current["amount_remaining"], current["payment_status"]) == (
        "250.00", "0.00", "EN_ORDRE",
    )
    with pytest.raises(ValueError, match="solde net restant"):
        repository.record_disbursement(tenant_id, line_id, Decimal("1.00"), "USD", "cash-3", actor_id)

    repository.reverse_disbursement(tenant_id, UUID(first["id"]), "Erreur de montant", actor_id)
    current = repository.get_run(tenant_id, UUID(run["id"]))["lines"][0]
    assert (current["amount_paid"], current["amount_remaining"], current["payment_status"]) == (
        "150.00", "100.00", "PARTIELLEMENT_PAYE",
    )
    with database.connect() as connection:
        assert connection.execute("SELECT COUNT(*) FROM staff_payroll_disbursement_reversals").fetchone()[0] == 1


def test_payroll_rejects_duplicate_staff_and_unpublished_disbursement():
    database, repository, tenant_id, actor_id, profile_id = _setup()
    lines = [{"staff_profile_id": str(profile_id), "net_amount": "100.00", "currency": "CDF"}]
    run = repository.create_run(tenant_id, actor_id, {
        "label": "Janvier 2027", "period_start": "2027-01-01", "period_end": "2027-01-31",
        "lines": lines,
    })
    line_id = UUID(run["lines"][0]["id"])
    run = repository.update_draft_line(
        tenant_id, line_id, Decimal("120.00"), "USD", "Correction avant publication", actor_id,
    )
    assert (run["lines"][0]["net_amount"], run["lines"][0]["currency"]) == ("120.00", "USD")
    with pytest.raises(ValueError, match="période doit être publiée"):
        repository.record_disbursement(tenant_id, line_id, Decimal("10.00"), "USD", "before-publish", actor_id)
    with pytest.raises(ValueError, match="libellé"):
        repository.create_run(tenant_id, actor_id, {
            "label": "Janvier 2027", "period_start": "2027-01-01", "period_end": "2027-01-31",
            "lines": lines,
        })
    with pytest.raises(ValueError, match="une fois"):
        repository.create_run(tenant_id, actor_id, {
            "label": "Février 2027", "period_start": "2027-02-01", "period_end": "2027-02-28",
            "lines": lines + lines,
        })
    repository.publish_run(tenant_id, UUID(run["id"]), actor_id)
    with pytest.raises(ValueError, match="avant la publication"):
        repository.update_draft_line(tenant_id, line_id, Decimal("125.00"), "USD", "Trop tard", actor_id)
    with database.connect() as connection:
        assert connection.execute("SELECT COUNT(*) FROM staff_pay_run_line_changes").fetchone()[0] == 1
