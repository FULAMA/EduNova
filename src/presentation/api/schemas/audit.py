from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class LifecycleAuditEventResponse(BaseModel):
    event_id: UUID
    aggregate_type: str
    aggregate_id: UUID
    tenant_id: UUID | None
    from_status: str
    to_status: str
    actor_id: UUID
    actor_role: str
    reason: str | None
    occurred_at: datetime


class LifecycleAuditListResponse(BaseModel):
    items: list[LifecycleAuditEventResponse]
    total: int
    limit: int
    offset: int
