from datetime import datetime
from pydantic import BaseModel, Field
from uuid import UUID


class SecretariatAssignmentInput(BaseModel):
    assigned_to: UUID
    due_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=1000)


class SecretariatWorkStatusInput(BaseModel):
    status: str
    notes: str | None = Field(default=None, max_length=1000)
