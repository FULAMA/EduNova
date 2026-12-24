import re
from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


EmploymentStatus = Literal["ACTIVE", "ON_LEAVE", "SUSPENDED", "ENDED"]
ContractType = Literal["PERMANENT", "FIXED_TERM", "PROBATION", "CONSULTANCY", "INTERNSHIP", "VOLUNTEER"]
ContractStatus = Literal["DRAFT", "ACTIVE", "EXPIRED", "TERMINATED"]
AssignmentType = Literal["DEPARTMENT", "POSITION", "CLASS", "SUBJECT", "DUTY"]
AssignmentStatus = Literal["ACTIVE", "ENDED"]
LeaveType = Literal["ANNUAL", "SICK", "MATERNITY", "PATERNITY", "FAMILY", "UNPAID", "OTHER"]
LeaveDecision = Literal["APPROVED", "REJECTED"]
StaffRole = Literal["ADMIN", "DIRECTION", "PROF", "ACCOUNTANT", "CASHIER", "SECRETARIAT"]


class StaffProfileInput(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    professional_phone: str | None = Field(default=None, max_length=40)
    staff_code: str | None = Field(default=None, max_length=40)
    position: str = Field(min_length=1, max_length=120)
    department: str | None = Field(default=None, max_length=120)
    hire_date: date | None = None
    employment_status: EmploymentStatus = "ACTIVE"


class StaffContractInput(BaseModel):
    contract_type: ContractType
    reference: str | None = Field(default=None, max_length=80)
    start_date: date
    end_date: date | None = None
    status: ContractStatus = "DRAFT"
    notes: str | None = Field(default=None, max_length=2000)


class StaffAssignmentInput(BaseModel):
    assignment_type: AssignmentType
    target_id: UUID | None = None
    label: str = Field(min_length=1, max_length=160)
    start_date: date
    end_date: date | None = None
    status: AssignmentStatus = "ACTIVE"


class StaffLeaveInput(BaseModel):
    leave_type: LeaveType
    start_date: date
    end_date: date
    reason: str | None = Field(default=None, max_length=1000)


class StaffLeaveDecisionInput(BaseModel):
    decision: LeaveDecision
    reason: str | None = Field(default=None, max_length=1000)


class StaffInvitationInput(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    role: StaffRole
    expires_in_hours: int = Field(default=72, ge=1, le=168)

    @field_validator("email")
    @classmethod
    def normalize_and_validate_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized):
            raise ValueError("Adresse e-mail invalide.")
        return normalized


class StaffInvitationAcceptInput(BaseModel):
    token: str = Field(min_length=32, max_length=200)
