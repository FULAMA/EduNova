from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class GoogleLoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id_token: str = Field(min_length=1)
    tenant_id: UUID | None = None
    tenant_identifier: str | None = Field(default=None, min_length=2, max_length=80)
    nonce: str = Field(min_length=1, max_length=256)
