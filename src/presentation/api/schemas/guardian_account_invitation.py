from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class GuardianAccountInvitationAcceptRequest(BaseModel):
    token: str = Field(min_length=40, max_length=256)


class GuardianAccountInvitationResponse(BaseModel):
    invitation_id: UUID
    target_email: str
    token: str
    expires_at: datetime


class GuardianAccountLinkResponse(BaseModel):
    student_id: UUID
    relationship_type: str
    status: str = "ACTIVE"
