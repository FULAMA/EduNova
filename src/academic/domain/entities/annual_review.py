from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from src.academic.domain.entities.deliberation import DeliberationDecision


class AnnualReviewStatus(StrEnum):
    PREPARED = "PREPARED"
    VALIDATED = "VALIDATED"


@dataclass(frozen=True)
class AnnualReview:
    id: UUID
    tenant_id: UUID
    student_id: UUID
    academic_year_id: UUID
    academic_calendar_id: UUID
    revision: int
    decision: DeliberationDecision
    reason: str
    source_records: tuple[tuple[UUID, int], ...]
    status: AnnualReviewStatus
    created_by: UUID
    created_at: datetime
    validated_by: UUID | None = None
    validated_at: datetime | None = None
