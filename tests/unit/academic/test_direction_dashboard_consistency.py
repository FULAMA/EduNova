from datetime import date
from decimal import Decimal
from uuid import uuid4

from src.academic.application.use_cases.get_direction_dashboard import GetDirectionDashboard
from src.billing.application.service import BillingService, BillingSummary
from src.billing.domain.entities import Charge, ChargeStatus
from src.billing.domain.money import Currency, Money
from src.infrastructure.persistence.database import SQLiteDatabase


def test_dashboard_uses_current_year_and_reconciles_amounts():
    db = SQLiteDatabase(":memory:")
    tenant = str(uuid4())
    current, future = str(uuid4()), str(uuid4())
    class_a, class_b = str(uuid4()), str(uuid4())
    student_a, student_b, unassigned = str(uuid4()), str(uuid4()), str(uuid4())
    charge_a, charge_b, charge_c, written_off, cancelled = (str(uuid4()) for _ in range(5))
    with db.connect() as conn:
        conn.executescript("""
            CREATE TABLE academic_years (id TEXT, tenant_id TEXT, label TEXT, start_date TEXT, end_date TEXT, status TEXT);
            CREATE TABLE students (id TEXT, tenant_id TEXT, active INTEGER);
            CREATE TABLE academic_classes (id TEXT, tenant_id TEXT, name TEXT);
            CREATE TABLE student_assignments (id TEXT, tenant_id TEXT, student_id TEXT,
              academic_year_id TEXT, academic_class_id TEXT, status TEXT, updated_at TEXT);
            CREATE TABLE billing_charges (id TEXT, tenant_id TEXT, student_id TEXT, currency TEXT,
              amount TEXT, status TEXT, lifecycle_status TEXT);
            CREATE TABLE billing_payments (id TEXT, tenant_id TEXT, charge_id TEXT, amount TEXT, status TEXT);
            CREATE TABLE billing_counter_entries (tenant_id TEXT, original_payment_id TEXT, amount TEXT);
        """)
        conn.executemany("INSERT INTO academic_years VALUES (?, ?, ?, ?, ?, ?)", [
            (current, tenant, "2026-2027", "2026-09-01", "2027-06-30", "ACTIVE"),
            (future, tenant, "2027-2028", "2027-09-01", "2028-06-30", "ACTIVE"),
        ])
        conn.executemany("INSERT INTO students VALUES (?, ?, 1)", [
            (student_a, tenant), (student_b, tenant), (unassigned, tenant),
        ])
        conn.executemany("INSERT INTO academic_classes VALUES (?, ?, ?)", [
            (class_a, tenant, "Classe A"), (class_b, tenant, "Classe B"),
        ])
        conn.executemany("INSERT INTO student_assignments VALUES (?, ?, ?, ?, ?, 'ACTIVE', ?)", [
            (str(uuid4()), tenant, student_a, current, class_a, "2026-10-01"),
            (str(uuid4()), tenant, student_b, current, class_a, "2026-10-01"),
            (str(uuid4()), tenant, student_a, future, class_b, "2027-10-01"),
        ])
        conn.executemany("INSERT INTO billing_charges VALUES (?, ?, ?, ?, ?, 'OPEN', ?)", [
            (charge_a, tenant, student_a, "USD", "100.10", "PARTIALLY_PAID"),
            (charge_b, tenant, student_b, "USD", "20.10", "SETTLED"),
            (charge_c, tenant, unassigned, "CDF", "50.00", "OPEN"),
            (written_off, tenant, student_a, "USD", "999.00", "WRITTEN_OFF"),
            (cancelled, tenant, student_a, "USD", "100.00", "CANCELLED"),
        ])
        p1, p2, p3 = (str(uuid4()) for _ in range(3))
        conn.executemany("INSERT INTO billing_payments VALUES (?, ?, ?, ?, 'CONFIRMED')", [
            (p1, tenant, charge_a, "30.05"), (p2, tenant, charge_a, "10.00"),
            (p3, tenant, charge_b, "20.10"),
        ])
        conn.execute("INSERT INTO billing_counter_entries VALUES (?, ?, ?)", (tenant, p2, "10.00"))
    from uuid import UUID
    result = GetDirectionDashboard(db).execute(UUID(tenant), today=date(2026, 12, 18))
    assert result.academic_year_label == "2026-2027"
    assert [(h.class_name, h.active_students) for h in result.headcount_by_class] == [("Classe A", 2)]
    assert {x.currency: x.amount for x in result.expected_amounts} == {"CDF": Decimal("50.00"), "USD": Decimal("120.20")}
    assert {x.currency: x.amount for x in result.paid_amounts} == {"USD": Decimal("50.15")}
    assert {x.currency: x.amount for x in result.remaining_amounts} == {"CDF": Decimal("50.00"), "USD": Decimal("70.05")}
    assert {x.class_name for x in result.financial_by_class} == {"Classe A", "Sans classe"}
    assert next(x for x in result.recovery_rates if x.currency == "USD").rate_percent == Decimal("41.72")


def test_written_off_charges_do_not_increase_student_balance():
    tenant, student = uuid4(), uuid4()
    def charge(amount, status):
        return Charge(uuid4(), tenant, student, "Frais", Money(Decimal(amount), Currency.USD), None, status)
    summary = BillingSummary((charge("10.00", ChargeStatus.OPEN), charge("90.00", ChargeStatus.WRITTEN_OFF)), ())
    balance = BillingService.calculate_balances(summary)[0]
    assert balance.total_charged == Decimal("10.00")
    assert balance.outstanding == Decimal("10.00")
