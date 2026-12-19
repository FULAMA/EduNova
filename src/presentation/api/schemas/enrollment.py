from datetime import date
from uuid import UUID

from pydantic import BaseModel, Field


class EnrollmentCreateRequest(BaseModel):
    student_id: UUID
    academic_year_id: UUID
    academic_class_id: UUID
    academic_option_id: UUID | None = None
    enrollment_date: date | None = None
    previous_establishment: str | None = Field(default=None, max_length=200)
    previous_class: str | None = Field(default=None, max_length=120)
    transfer_reason: str | None = Field(default=None, max_length=500)


class EnrollmentTransferRequest(BaseModel):
    new_class_id: UUID | None = None
    new_option_id: UUID | None = None
    external_destination: str | None = Field(default=None, max_length=200)
    transfer_date: date | None = None
    reason: str | None = Field(default=None, max_length=500)


class EnrollmentCloseRequest(BaseModel):
    end_date: date | None = None
    reason: str | None = Field(default=None, max_length=500)


class EnrollmentResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    student_id: UUID
    academic_year_id: UUID
    academic_class_id: UUID
    enrollment_date: date
    end_date: date | None
    status: str
    previous_establishment: str | None = None
    previous_class: str | None = None
    transfer_reason: str | None = None
