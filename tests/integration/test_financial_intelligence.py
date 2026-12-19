from uuid import uuid4

import pytest

from src.infrastructure.persistence.database import SQLiteDatabase
from src.infrastructure.repositories.sqlite_financial_intelligence_repository import SQLiteFinancialIntelligenceRepository


@pytest.fixture
def finance_context():
    db = SQLiteDatabase(":memory:")
    db.initialize()
    tenant, admin, student = uuid4(), uuid4(), uuid4()
    with db.connect() as conn:
        conn.execute("INSERT INTO tenants(id,name,slug,active) VALUES(?,?,?,1)",
                     (str(tenant), "École finance", f"finance-{tenant.hex}"))
        conn.execute(
            """INSERT INTO users(id,email,password_hash,role,is_active,lifecycle_status,two_factor_enabled,two_factor_secret)
               VALUES(?,?,?,'ADMIN',1,'ACTIVE',0,NULL)""",
            (str(admin), "admin@finance.cd", "test-hash"),
        )
        conn.execute(
            """INSERT INTO students(id,tenant_id,first_name,last_name,email,phone,active,registration_number,lifecycle_status)
               VALUES(?,?,?,?,?,?,1,?,'ENROLLED')""",
            (str(student), str(tenant), "Malaika", "Lutumba", None, None, "EL-020"),
        )
    yield db, SQLiteFinancialIntelligenceRepository(db), tenant, admin, student
    if db._connection:
        db._connection.close()


def _insert_charge_payment(db, tenant, admin, student, amount, currency, recorded_at, receipt, charge_amount=None, charge_currency=None):
    charge_id, payment_id = uuid4(), uuid4()
    with db.connect() as conn:
        conn.execute(
            """INSERT INTO billing_charges(id,tenant_id,student_id,description,amount,currency,due_date,status,lifecycle_status)
               VALUES(?,?,?,?,?,?,?,'OPEN','OPEN')""",
            (str(charge_id), str(tenant), str(student), "Frais scolaire", str(charge_amount or amount),
             charge_currency or currency, "2027-01-01"),
        )
        conn.execute(
            """INSERT INTO billing_payments
               (id,tenant_id,charge_id,student_id,amount,currency,idempotency_key,status,recorded_by,recorded_at,receipt_number,lifecycle_status)
               VALUES(?,?,?,?,?,?,?,'CONFIRMED',?,?,?,'CONFIRMED')""",
            (str(payment_id), str(tenant), str(charge_id), str(student), str(amount),
             currency, str(uuid4()), str(admin), recorded_at, receipt),
        )
    return payment_id, charge_id


def test_financial_summary_uses_three_complete_months_and_reports_receivables(finance_context):
    db, repo, tenant, admin, student = finance_context
    _insert_charge_payment(db, tenant, admin, student, "100.00", "USD", "2026-09-10T10:00:00+00:00", "R-SEP")
    _insert_charge_payment(db, tenant, admin, student, "200.00", "USD", "2026-10-10T10:00:00+00:00", "R-OCT")
    _insert_charge_payment(db, tenant, admin, student, "300.00", "USD", "2026-11-10T10:00:00+00:00", "R-NOV")
    summary = repo.get_summary(tenant)
    assert summary["forecast_by_currency"]["USD"]["monthly_run_rate_estimate"] == 200.0
    assert summary["forecast_by_currency"]["USD"]["next_90_days_run_rate_estimate"] == 600.0
    assert summary["forecast_is_bank_balance"] is False


def test_detects_overpayment_currency_mismatch_and_missing_receipt(finance_context):
    db, repo, tenant, admin, student = finance_context
    payment_id, _ = _insert_charge_payment(
        db, tenant, admin, student, "75.00", "CDF", "2026-11-10T10:00:00+00:00", "", charge_amount="50.00", charge_currency="USD"
    )
    summary = repo.get_summary(tenant)
    assert summary["anomalies"]["overpaid_charges"] == 1
    assert summary["anomalies"]["payment_currency_mismatches"] == 1
    assert summary["anomalies"]["confirmed_payments_without_receipt_number"] == 1


def test_reconciliation_matches_reference_and_fallback_without_modifying_payments(finance_context):
    db, repo, tenant, admin, student = finance_context
    payment_id, _ = _insert_charge_payment(
        db, tenant, admin, student, "75.00", "USD", "2026-12-10T10:00:00+00:00", "RECEIPT-75"
    )
    batch = repo.import_statement(tenant, admin, "releve-decembre.csv", [
        {"external_reference": "RECEIPT-75", "amount": "75.00", "currency": "USD",
         "transaction_date": "2026-12-10", "description": "Paiement frais"},
    ])
    assert batch["matched_count"] == 1
    assert batch["items"][0]["match_status"] == "MATCHED"
    assert batch["items"][0]["matched_payment_id"] == str(payment_id)
    with db.connect() as conn:
        assert conn.execute("SELECT status FROM billing_payments WHERE id=?", (str(payment_id),)).fetchone()[0] == "CONFIRMED"
    _insert_charge_payment(
        db, tenant, admin, student, "50.00", "USD", "2026-12-10T10:00:00+00:00", "RECEIPT-50"
    )
    fallback = repo.import_statement(tenant, admin, "releve-sans-reference.csv", [
        {"external_reference": "REF-INCONNUE", "amount": "50.00", "currency": "USD",
         "transaction_date": "2026-12-11", "description": None},
    ])
    assert fallback["items"][0]["match_status"] == "MATCHED_BY_AMOUNT_DATE"
    repeated = repo.import_statement(tenant, admin, "releve-repeated.csv", [
        {"external_reference": "RECEIPT-75", "amount": "75.00", "currency": "USD",
         "transaction_date": "2026-12-10"},
    ])
    assert repeated["items"][0]["match_status"] == "ALREADY_RECONCILED"


def test_reconciliation_flags_mismatches_duplicate_rows_and_rejects_duplicate_import(finance_context):
    db, repo, tenant, admin, student = finance_context
    payment_id, _ = _insert_charge_payment(
        db, tenant, admin, student, "100.00", "USD", "2026-12-10T10:00:00+00:00", "REC-100"
    )
    mismatch = repo.import_statement(tenant, admin, "releve-mismatch.csv", [
        {"external_reference": "REC-100", "amount": "99.00", "currency": "USD",
         "transaction_date": "2026-12-10"},
    ])
    assert mismatch["items"][0]["match_status"] == "AMOUNT_MISMATCH"
    duplicate_rows = repo.import_statement(tenant, admin, "releve-double.csv", [
        {"external_reference": "REC-100", "amount": "100.00", "currency": "USD",
         "transaction_date": "2026-12-10"},
        {"external_reference": "REC-100", "amount": "100.00", "currency": "USD",
         "transaction_date": "2026-12-10"},
    ])
    assert [row["match_status"] for row in duplicate_rows["items"]] == ["MATCHED", "AMBIGUOUS"]
    with pytest.raises(ValueError):
        repo.import_statement(tenant, admin, "releve-double.csv", [
            {"external_reference": "REC-100", "amount": "100.00", "currency": "USD",
             "transaction_date": "2026-12-10"},
            {"external_reference": "REC-100", "amount": "100.00", "currency": "USD",
             "transaction_date": "2026-12-10"},
        ])
    with pytest.raises(LookupError):
        repo.get_batch(uuid4(), duplicate_rows["id"])


def test_reconciliation_validates_decimal_precision_and_currency(finance_context):
    db, repo, tenant, admin, student = finance_context
    with pytest.raises(ValueError):
        repo.import_statement(tenant, admin, "bad-precision.csv", [
            {"amount": "10.001", "currency": "USD", "transaction_date": "2026-12-10"},
        ])
    with pytest.raises(ValueError):
        repo.import_statement(tenant, admin, "bad-currency.csv", [
            {"amount": "10.00", "currency": "US1", "transaction_date": "2026-12-10"},
        ])
