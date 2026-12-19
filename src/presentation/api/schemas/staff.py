from pydantic import BaseModel
from uuid import UUID


class StaffMemberResponse(BaseModel):
    membership_id: UUID
    user_id: UUID
    tenant_id: UUID
    role: str
    membership_status: str
    email: str
    account_status: str
    account_active: bool
    two_factor_enabled: bool
