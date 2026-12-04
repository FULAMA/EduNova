from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel
from pydantic import Field


class ReportCardResponse(BaseModel):
    id: UUID
    student_id: UUID
    academic_period_id: UUID
    deliberation_id: UUID
    deliberation_version: int
    record_version: int
    report_version: int
    status: str
    snapshot: dict[str, Any]
    snapshot_hash: str
    created_at: datetime | None
    issued_at: datetime | None


class PrepareReportCardRequest(BaseModel):
    deliberation_id: UUID


class CorrectReportCardRequest(BaseModel):
    deliberation_id: UUID
    reason: str = Field(min_length=5, max_length=1000)
