from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CreateSchoolDocumentRequest(BaseModel):
    student_id: UUID
    document_type: Literal["ENROLLMENT_CERTIFICATE", "SCHOOLING_CERTIFICATE"]
    purpose: str | None = Field(default=None, max_length=500)


class DecideSchoolDocumentRequest(BaseModel):
    decision: Literal["APPROVED", "REJECTED"]
    reason: str | None = Field(default=None, max_length=1000)


class SchoolDocumentRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    student_id: UUID
    requester_user_id: UUID
    requester_role: str
    document_type: str
    purpose: str | None
    status: str
    created_at: datetime
    reviewed_by: UUID | None
    reviewed_at: datetime | None
    decision_reason: str | None
    issued_document_id: UUID | None
    student_first_name: str
    student_last_name: str
    requester_email: str | None = None
