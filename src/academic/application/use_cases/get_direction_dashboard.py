import logging
import sqlite3
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID

from src.academic.application.dto.direction_dashboard import (
    ClassFinancialSituationView,
    ClassHeadcountView,
    CurrencyAmountView,
    DashboardInsightsView,
    DirectionDashboardView,
    RecoveryRateView,
)


logger = logging.getLogger(__name__)


def _money_map_to_tuple(values: dict[str, Decimal]) -> tuple[CurrencyAmountView, ...]:
    return tuple(
        CurrencyAmountView(currency=currency, amount=amount.quantize(Decimal("0.01")))
        for currency, amount in sorted(values.items())
        if amount != 0
    )


def _add_amount(bucket: dict[str, Decimal], currency: str, amount: Decimal) -> None:
    bucket[currency] = bucket.get(currency, Decimal("0")) + amount


@dataclass(frozen=True)
class _AcademicSnapshot:
    year_label: str | None
    active_students: int
    headcounts: tuple[ClassHeadcountView, ...]
    class_names: dict[str, str]
    student_classes: dict[str, str]
    unassigned_students: int | None
    multiple_class_students: int | None
    year_status: str | None
    year_in_progress: bool | None


@dataclass(frozen=True)
class _Charge:
    id: str
    student_id: str
    currency: str
    amount: Decimal


@dataclass(frozen=True)
class _FinanceSnapshot:
    charges: tuple[_Charge, ...]
    paid_by_charge: dict[str, Decimal]
    overdue_ids: frozenset[str] | None


class GetDirectionDashboard:
    def __init__(self, database):
        self._database = database

    def _load_academic(self, tenant: str, day: str, include_insights: bool) -> _AcademicSnapshot:
        with self._database.connect() as connection:
            # Use the same reference year for class counts and financial grouping.
            year = connection.execute(
                """
                SELECT y.id, y.label, y.status, y.start_date, y.end_date FROM academic_years y
                WHERE y.tenant_id = ? AND (
                    y.status = 'ACTIVE' OR (
                        y.status = 'DRAFT' AND EXISTS (
                            SELECT 1 FROM student_assignments sa
                            WHERE sa.tenant_id = y.tenant_id AND sa.academic_year_id = y.id
                              AND sa.status = 'ACTIVE'
                        )
                    )
                )
                ORDER BY CASE
                    WHEN y.status = 'ACTIVE' AND y.start_date <= ? AND y.end_date >= ? THEN 0
                    WHEN y.status = 'ACTIVE' AND y.start_date <= ? THEN 1
                    WHEN y.status = 'ACTIVE' THEN 2
                    ELSE 3 END, y.start_date DESC, y.id
                LIMIT 1
                """, (tenant, day, day, day),
            ).fetchone()
            year_id = year["id"] if year else None
            active_students = connection.execute(
                "SELECT COUNT(*) AS total FROM students WHERE tenant_id = ? AND active = 1",
                (tenant,),
            ).fetchone()["total"]
            headcounts = connection.execute(
                """
                SELECT ac.id AS class_id, ac.name AS class_name,
                       COUNT(DISTINCT s.id) AS active_students
                FROM student_assignments sa
                JOIN academic_classes ac ON ac.tenant_id = sa.tenant_id AND ac.id = sa.academic_class_id
                JOIN students s ON s.tenant_id = sa.tenant_id AND s.id = sa.student_id
                WHERE sa.tenant_id = ? AND sa.academic_year_id = ?
                  AND sa.status = 'ACTIVE' AND s.active = 1
                GROUP BY ac.id, ac.name ORDER BY ac.name, ac.id
                """, (tenant, year_id),
            ).fetchall()
            classes = connection.execute(
                "SELECT id, name FROM academic_classes WHERE tenant_id = ?", (tenant,),
            ).fetchall()
            assignments = connection.execute(
                """
                SELECT student_id, academic_class_id FROM student_assignments
                WHERE tenant_id = ? AND academic_year_id = ? AND status = 'ACTIVE'
                ORDER BY updated_at DESC, id DESC
                """, (tenant, year_id),
            ).fetchall()
            unassigned = multiple = None
            if include_insights and year_id is not None:
                try:
                    quality = connection.execute(
                        """
                        SELECT
                          COALESCE(SUM(CASE WHEN class_count = 0 THEN 1 ELSE 0 END), 0) AS unassigned,
                          COALESCE(SUM(CASE WHEN class_count > 1 THEN 1 ELSE 0 END), 0) AS multiple
                        FROM (
                          SELECT s.id, COUNT(DISTINCT sa.academic_class_id) AS class_count
                          FROM students s
                          LEFT JOIN student_assignments sa
                            ON sa.tenant_id = s.tenant_id AND sa.student_id = s.id
                           AND sa.academic_year_id = ? AND sa.status = 'ACTIVE'
                          WHERE s.tenant_id = ? AND s.active = 1
                          GROUP BY s.id
                        )
                        """, (year_id, tenant),
                    ).fetchone()
                    unassigned, multiple = int(quality["unassigned"]), int(quality["multiple"])
                except sqlite3.DatabaseError:
                    logger.warning("Indicateurs d’affectation indisponibles.", exc_info=True)

        student_classes: dict[str, str] = {}
        for row in assignments:
            student_classes.setdefault(row["student_id"], row["academic_class_id"])
        return _AcademicSnapshot(
            year_label=year["label"] if year else None,
            active_students=int(active_students),
            headcounts=tuple(
                ClassHeadcountView(UUID(row["class_id"]), row["class_name"], int(row["active_students"]))
                for row in headcounts
            ),
            class_names={row["id"]: row["name"] for row in classes},
            student_classes=student_classes,
            unassigned_students=unassigned,
            multiple_class_students=multiple,
            year_status=year["status"] if year else None,
            year_in_progress=year["start_date"] <= day <= year["end_date"] if year else None,
        )

    def _load_finance(self, tenant: str, day: str, include_insights: bool) -> _FinanceSnapshot:
        with self._database.connect() as connection:
            charges = connection.execute(
                """
                SELECT id, student_id, currency, amount FROM billing_charges
                WHERE tenant_id = ?
                  AND COALESCE(lifecycle_status, status) IN ('OPEN', 'PARTIALLY_PAID', 'SETTLED')
                """, (tenant,),
            ).fetchall()
            payments = connection.execute(
                "SELECT charge_id, amount FROM billing_payments WHERE tenant_id = ? AND status = 'CONFIRMED'",
                (tenant,),
            ).fetchall()
            reversals = connection.execute(
                """
                SELECT p.charge_id, e.amount FROM billing_counter_entries e
                JOIN billing_payments p ON p.tenant_id = e.tenant_id AND p.id = e.original_payment_id
                WHERE e.tenant_id = ? AND p.status = 'CONFIRMED'
                """, (tenant,),
            ).fetchall()
            overdue_ids = None
            if include_insights:
                try:
                    overdue_ids = frozenset(
                        row["id"] for row in connection.execute(
                            """SELECT id FROM billing_charges WHERE tenant_id = ? AND due_date < ?
                               AND COALESCE(lifecycle_status, status) IN ('OPEN', 'PARTIALLY_PAID')""",
                            (tenant, day),
                        ).fetchall()
                    )
                except sqlite3.DatabaseError:
                    logger.warning("Indicateurs d’échéance indisponibles.", exc_info=True)

        # Keep monetary arithmetic in Decimal.
        paid_by_charge: dict[str, Decimal] = defaultdict(Decimal)
        for row in payments:
            paid_by_charge[row["charge_id"]] += Decimal(str(row["amount"]))
        for row in reversals:
            paid_by_charge[row["charge_id"]] -= Decimal(str(row["amount"]))
        return _FinanceSnapshot(
            charges=tuple(
                _Charge(row["id"], row["student_id"], row["currency"], Decimal(str(row["amount"])))
                for row in charges
            ),
            paid_by_charge=paid_by_charge,
            overdue_ids=overdue_ids,
        )

    def execute(
        self, tenant_id: UUID, *, today: date | None = None, allow_partial: bool = False,
    ) -> DirectionDashboardView:
        tenant = str(tenant_id)
        day = (today or date.today()).isoformat()
        academic = None
        finance = None
        try:
            academic = self._load_academic(tenant, day, allow_partial)
        except sqlite3.DatabaseError:
            if not allow_partial:
                raise
            logger.warning("Source scolaire du tableau de bord indisponible.", exc_info=True)
        try:
            finance = self._load_finance(tenant, day, allow_partial)
        except sqlite3.DatabaseError:
            if not allow_partial:
                raise
            logger.warning("Source financière du tableau de bord indisponible.", exc_info=True)

        expected: dict[str, Decimal] = {}
        paid: dict[str, Decimal] = {}
        remaining: dict[str, Decimal] = {}
        by_class_expected: dict[str | None, dict[str, Decimal]] = defaultdict(dict)
        by_class_paid: dict[str | None, dict[str, Decimal]] = defaultdict(dict)
        by_class_remaining: dict[str | None, dict[str, Decimal]] = defaultdict(dict)
        overdue_count: int | None = None
        overdue_amounts: dict[str, Decimal] = {}
        if finance is not None:
            if finance.overdue_ids is not None:
                overdue_count = 0
            for charge in finance.charges:
                received = finance.paid_by_charge.get(charge.id, Decimal("0"))
                outstanding = max(Decimal("0"), charge.amount - received)
                if finance.overdue_ids is not None and charge.id in finance.overdue_ids and outstanding > 0:
                    overdue_count = (overdue_count or 0) + 1
                    _add_amount(overdue_amounts, charge.currency, outstanding)
                class_id = academic.student_classes.get(charge.student_id) if academic else None
                for total, grouped, amount in (
                    (expected, by_class_expected, charge.amount),
                    (paid, by_class_paid, received),
                    (remaining, by_class_remaining, outstanding),
                ):
                    _add_amount(total, charge.currency, amount)
                    if academic is not None:
                        _add_amount(grouped[class_id], charge.currency, amount)

        rates = tuple(
            RecoveryRateView(
                currency=currency,
                rate_percent=((paid.get(currency, Decimal("0")) / due) * 100).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                ) if due else None,
            )
            for currency, due in sorted(expected.items())
        )
        names = academic.class_names if academic else {}
        financial = tuple(
            ClassFinancialSituationView(
                class_id=UUID(class_id) if class_id else None,
                class_name=(
                    "Sans classe" if class_id is None else names.get(class_id, "Classe inconnue")
                ),
                expected=_money_map_to_tuple(by_class_expected[class_id]),
                paid=_money_map_to_tuple(by_class_paid[class_id]),
                remaining=_money_map_to_tuple(by_class_remaining[class_id]),
            )
            for class_id in sorted(
                by_class_expected, key=lambda key: (key is None, names.get(key or "", ""), key or "")
            )
        )
        return DirectionDashboardView(
            active_students=academic.active_students if academic else None,
            headcount_by_class=academic.headcounts if academic else (),
            expected_amounts=_money_map_to_tuple(expected),
            paid_amounts=_money_map_to_tuple(paid),
            remaining_amounts=_money_map_to_tuple(remaining),
            recovery_rates=rates,
            financial_by_class=financial,
            academic_year_label=academic.year_label if academic else None,
            academic_available=academic is not None,
            finance_available=finance is not None,
            insights=DashboardInsightsView(
                as_of_date=date.fromisoformat(day),
                unassigned_students=academic.unassigned_students if academic else None,
                multiple_class_students=academic.multiple_class_students if academic else None,
                overdue_charges=overdue_count,
                overdue_amounts=_money_map_to_tuple(overdue_amounts),
                reference_year_status=academic.year_status if academic else None,
                reference_year_in_progress=academic.year_in_progress if academic else None,
            ) if allow_partial else None,
        )
