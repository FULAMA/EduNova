from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from uuid import UUID


class GuardianRelationshipType(str, Enum):
    FATHER = "FATHER"
    MOTHER = "MOTHER"
    LEGAL_GUARDIAN = "LEGAL_GUARDIAN"
    GRANDPARENT = "GRANDPARENT"
    UNCLE_AUNT = "UNCLE_AUNT"
    SIBLING = "SIBLING"
    OTHER = "OTHER"


@dataclass(frozen=True)
class StudentGuardian:
    relationship_id: UUID
    guardian_id: UUID
    student_id: UUID
    full_name: str
    phone: str | None
    email: str | None
    relationship_type: GuardianRelationshipType
    is_emergency_contact: bool
    can_pick_up: bool
    effective_from: datetime
    effective_until: datetime | None
    status: str
