from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True)
class StudentAccountInvitation:
    id: UUID
    tenant_id: UUID
    student_id: UUID
    enrollment_id: UUID
    token_hash: str
    status: str
    created_by: UUID
    created_at: datetime
    expires_at: datetime
    consumed_at: datetime | None = None
    revoked_at: datetime | None = None
