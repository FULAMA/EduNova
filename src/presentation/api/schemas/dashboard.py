from datetime import date
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel

from src.billing.domain.money import Currency


class CurrencyAmount(BaseModel):
    currency: Currency
    amount: Decimal


class DashboardInsights(BaseModel):
    as_of_date: date
    unassigned_students: int | None
    multiple_class_students: int | None
    overdue_charges: int | None
    overdue_amounts: list[CurrencyAmount]
    reference_year_status: str | None = None
    reference_year_in_progress: bool | None = None


class RecoveryRate(BaseModel):
    currency: Currency
    rate_percent: Decimal | None


class ClassHeadcount(BaseModel):
    class_id: UUID
    class_name: str
    active_students: int


class ClassFinancialSituation(BaseModel):
    class_id: UUID | None
    class_name: str
    expected: list[CurrencyAmount]
    paid: list[CurrencyAmount]
    remaining: list[CurrencyAmount]


class DirectionDashboardResponse(BaseModel):
    active_students: int | None
    headcount_by_class: list[ClassHeadcount]
    expected_amounts: list[CurrencyAmount]
    paid_amounts: list[CurrencyAmount]
    remaining_amounts: list[CurrencyAmount]
    recovery_rates: list[RecoveryRate]
    financial_by_class: list[ClassFinancialSituation]
    academic_year_label: str | None = None
    academic_available: bool = True
    finance_available: bool = True
    insights: DashboardInsights | None = None
