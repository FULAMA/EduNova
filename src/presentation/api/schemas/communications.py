from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.communications.domain.entities.announcement import AnnouncementAudience


class AnnouncementInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str
    body: str
    audience: AnnouncementAudience


class AnnouncementResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    title: str
    body: str
    audience: AnnouncementAudience
    status: str
    created_by: UUID
    created_at: datetime
    published_by: UUID | None
    published_at: datetime | None
    archived_by: UUID | None
    archived_at: datetime | None
