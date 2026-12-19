from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class IssueSchoolDocumentRequest(BaseModel):
    document_type: Literal["ENROLLMENT_CERTIFICATE", "SCHOOLING_CERTIFICATE"]


class IssuedSchoolDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    student_id: UUID
    document_type: str
    document_number: str
    issued_at: datetime
    pdf_sha256: str
    template_version: str
