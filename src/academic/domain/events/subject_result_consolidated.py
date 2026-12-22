from dataclasses import dataclass
from datetime import datetime
from uuid import UUID, uuid4

from src.shared.domain.events.domain_event import DomainEvent


@dataclass(frozen=True)
class SubjectResultConsolidated(DomainEvent):
    tenant_id: UUID
    student_id: UUID
    academic_period_id: UUID
    subject_id: UUID
    average: float
    coefficient: float
    source_assessment_ids: tuple[UUID, ...]
    record_version: int
    actor_id: UUID | None = None

    @classmethod
    def create(
        cls, *, occurred_at: datetime, tenant_id: UUID, student_id: UUID,
        academic_period_id: UUID, subject_id: UUID, average: float,
        coefficient: float, source_assessment_ids: tuple[UUID, ...],
        record_version: int, actor_id: UUID | None = None,
    ) -> "SubjectResultConsolidated":
        return cls(
            event_id=uuid4(), occurred_at=occurred_at, tenant_id=tenant_id,
            student_id=student_id, academic_period_id=academic_period_id,
            subject_id=subject_id, average=average, coefficient=coefficient,
            source_assessment_ids=source_assessment_ids, record_version=record_version,
            actor_id=actor_id,
        )
