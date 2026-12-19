from pydantic import BaseModel, Field
from uuid import UUID


class PermissionOverrideInput(BaseModel):
    permission_key: str = Field(min_length=3, max_length=100)
    effect: str
    reason: str = Field(min_length=5, max_length=500)
    expires_in_days: int | None = Field(default=None, ge=1, le=365)


class PermissionDelegationInput(BaseModel):
    grantee_user_id: UUID
    permission_key: str = Field(min_length=3, max_length=100)
    reason: str = Field(min_length=5, max_length=500)
    expires_in_days: int = Field(default=7, ge=1, le=30)
