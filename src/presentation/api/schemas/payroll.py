from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class StaffPayRunLineInput(BaseModel):
    staff_profile_id: UUID
    net_amount: Decimal = Field(gt=0, max_digits=18, decimal_places=2)
    currency: Literal["USD", "CDF"]


class StaffPayRunCreateRequest(BaseModel):
    label: str = Field(min_length=1, max_length=120)
    period_start: date
    period_end: date
    lines: list[StaffPayRunLineInput] = Field(min_length=1, max_length=1000)


class PayrollDisbursementRequest(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=18, decimal_places=2)
    currency: Literal["USD", "CDF"]
    idempotency_key: str = Field(min_length=1, max_length=120)


class PayrollCorrectionRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


class StaffPayRunLineUpdateRequest(BaseModel):
    net_amount: Decimal = Field(gt=0, max_digits=18, decimal_places=2)
    currency: Literal["USD", "CDF"]
    reason: str = Field(min_length=1, max_length=500)
