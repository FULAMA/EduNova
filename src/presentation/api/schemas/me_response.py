from uuid import UUID

from pydantic import BaseModel


class MeResponse(BaseModel):
    id: UUID
    email: str | None
    login_identifier: str | None = None
    role: str
    is_active: bool
    two_factor_enabled: bool
