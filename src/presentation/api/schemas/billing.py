from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from src.billing.domain.money import Currency


class ChargeCreateRequest(BaseModel):
    student_id: UUID
    description: str = Field(min_length=1, max_length=200)
    amount: Decimal = Field(gt=0, max_digits=18, decimal_places=2)
    currency: Currency
    due_date: date | None = None


class ChargeCloseRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


class FeeTypeCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)
    category: str = Field(min_length=1, max_length=80)
    amount: Decimal = Field(gt=0, max_digits=18, decimal_places=2)
    currency: Currency
    academic_period_id: UUID | None = None
    applicability: str = "ESTABLISHMENT"
    target_class_id: UUID | None = None
    due_date: date | None = None


class ChargeResponse(BaseModel):
    id: UUID
    student_id: UUID
    description: str
    amount: Decimal
    currency: Currency
    due_date: date | None
    status: str


class PaymentCreateRequest(BaseModel):
    charge_id: UUID
    amount: Decimal = Field(gt=0, max_digits=18, decimal_places=2)
    currency: Currency
    idempotency_key: str = Field(min_length=1, max_length=120)
    payment_method: Literal["CASH"] = "CASH"


class PaymentResponse(BaseModel):
    id: UUID
    charge_id: UUID
    student_id: UUID
    amount: Decimal
    currency: Currency
    idempotency_key: str
    status: str
    recorded_by: UUID
    recorded_at: datetime
    receipt_number: str
    receipt_status: str
    payment_method: str = "UNSPECIFIED"


class PaymentCorrectionRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


class CounterEntryResponse(BaseModel):
    id: UUID
    original_payment_id: UUID
    amount: Decimal
    currency: Currency
    reason: str
    recorded_by: UUID
    recorded_at: datetime


class CurrencyBalanceResponse(BaseModel):
    currency: Currency
    total_charged: Decimal
    total_paid: Decimal
    total_waived: Decimal
    outstanding: Decimal


class BillingSummaryResponse(BaseModel):
    charges: list[ChargeResponse]
    payments: list[PaymentResponse]
    balances: list[CurrencyBalanceResponse] = Field(default_factory=list)
    items: list[FeeReportItemResponse] = Field(default_factory=list)


class PaymentListResponse(BaseModel):
    items: list[PaymentResponse]
    total: int
    limit: int
    offset: int


class ArrearItemResponse(BaseModel):
    charge_id: UUID
    student_id: UUID
    description: str
    currency: Currency
    amount_due: Decimal
    amount_paid: Decimal
    amount_remaining: Decimal
    due_date: date | None
    charge_status: str
    overdue: bool
    class_id: UUID | None = None


class ArrearListResponse(BaseModel):
    items: list[ArrearItemResponse]
    total: int
    limit: int
    offset: int


class FeeTypeResponse(BaseModel):
    id: UUID
    name: str
    description: str
    category: str
    amount: Decimal
    currency: Currency
    academic_period_id: UUID | None
    due_date: date | None = None
    target_class_id: UUID | None
    applicability: str
    status: str
    version: int
    created_by: UUID
    created_at: datetime
    updated_at: datetime


class FeeAssignmentRequest(BaseModel):
    student_id: UUID
    academic_period_id: UUID | None = None


class FeeAssignmentResponse(BaseModel):
    id: UUID
    fee_type_id: UUID
    fee_type_version: int
    student_id: UUID
    academic_period_id: UUID | None
    snapshot_class_id: UUID | None
    charge_id: UUID
    amount: Decimal
    currency: Currency
    created_by: UUID
    created_at: datetime



class ClassFeeAssignmentRequest(BaseModel):
    class_id: UUID
    academic_period_id: UUID


class ClassFeeAssignmentResponse(BaseModel):
    fee_type_id: UUID
    class_id: UUID
    academic_period_id: UUID
    total_eligible_students: int
    assigned_count: int
    already_assigned_count: int
    assignments: list[FeeAssignmentResponse]


class FeeExemptionRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


class FeeExemptionResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    charge_id: UUID
    amount: Decimal
    reason: str
    granted_by: UUID
    granted_at: datetime


class FeeReportItemResponse(BaseModel):
    charge_id: UUID
    student_id: UUID
    registration_number: str | None
    student_name: str
    fee_type_id: UUID | None
    fee_name: str
    academic_year_id: UUID | None
    academic_year_label: str | None
    academic_period_id: UUID | None
    period_name: str | None
    class_id: UUID | None
    class_name: str | None
    currency: Currency
    amount_due: Decimal
    amount_paid: Decimal
    amount_waived: Decimal
    amount_remaining: Decimal
    due_date: date | None
    status: str


class CreateArrearReminderRequest(BaseModel):
    channel: str = Field(..., description="Canal de relance: SMS, EMAIL, LETTER, PHONE, IN_PERSON")
    recipient: str = Field(..., min_length=1, max_length=255, description="Coordonnees ou identite du destinataire")
    notes: str | None = Field(None, max_length=1000, description="Notes contextuelles sur la relance")


class ArrearReminderResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    charge_id: UUID
    student_id: UUID
    channel: str
    recipient: str
    notes: str | None
    sent_at: datetime
    sent_by: UUID
