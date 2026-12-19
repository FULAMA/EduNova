from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


DocumentType = Literal[
    "BIRTH_CERTIFICATE", "IDENTITY_DOCUMENT", "PHOTO", "MEDICAL_CERTIFICATE",
    "PREVIOUS_REPORT_CARD", "TRANSFER_CERTIFICATE", "ENROLLMENT_FORM",
    "PARENT_AUTHORIZATION", "OTHER",
]


class StudentDocumentUploadRequest(BaseModel):
    document_type: DocumentType
    title: str = Field(min_length=2, max_length=160)
    filename: str = Field(min_length=1, max_length=180)
    mime_type: Literal["application/pdf", "image/jpeg", "image/png"]
    content_base64: str = Field(min_length=4, max_length=7_000_000)
    issued_on: date | None = None
    expires_on: date | None = None
    description: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def validate_dates(self):
        if self.issued_on and self.expires_on and self.expires_on < self.issued_on:
            raise ValueError("La date d'expiration précède la date d'émission.")
        return self


class StudentDocumentResponse(BaseModel):
    id: UUID
    student_id: UUID
    document_type: str
    title: str
    filename: str
    mime_type: str
    file_size: int
    sha256: str
    issued_on: date | None
    expires_on: date | None
    description: str | None
    status: str
    uploaded_at: datetime
    archived_at: datetime | None


class StudentDocumentAuditResponse(BaseModel):
    id: UUID
    document_id: UUID
    actor_user_id: UUID
    action: str
    details: str
    occurred_at: datetime


class StudentDossierTimelineResponse(BaseModel):
    id: UUID
    category: str
    action: str
    details: str
    actor_id: UUID
    actor_role: str | None
    occurred_at: datetime
