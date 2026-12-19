from dataclasses import dataclass
from datetime import datetime
from uuid import UUID, uuid4

from src.shared.domain.events.domain_event import DomainEvent


@dataclass(frozen=True)
class SchoolDocumentRequestResolved(DomainEvent):
    tenant_id: UUID
    request_id: UUID
    outcome: str
    actor_id: UUID

    @classmethod
    def create(
        cls, *, occurred_at: datetime, tenant_id: UUID, request_id: UUID,
        outcome: str, actor_id: UUID,
    ) -> "SchoolDocumentRequestResolved":
        if outcome not in {"ISSUED", "REJECTED"}:
            raise ValueError("A resolved document request must be issued or rejected.")
        return cls(uuid4(), occurred_at, tenant_id, request_id, outcome, actor_id)
