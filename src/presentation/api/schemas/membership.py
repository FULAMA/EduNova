from uuid import UUID

from pydantic import BaseModel, Field


class MembershipReasonRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


class MembershipRoleChangeRequest(BaseModel):
    role: str = Field(min_length=1, max_length=40)
    reason: str | None = Field(default=None, max_length=500)


class MembershipResponse(BaseModel):
    id: UUID
    user_id: UUID
    tenant_id: UUID
    role: str
    active: bool
    status: str
