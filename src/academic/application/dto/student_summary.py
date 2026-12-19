from dataclasses import dataclass, field
from uuid import UUID

from src.academic.domain.entities.student_personal_details import StudentPersonalDetails


@dataclass(frozen=True)
class StudentDuplicateCandidate:
    id: UUID
    first_name: str
    last_name: str
    registration_number: str | None = None


@dataclass(frozen=True)
class StudentSummary:
    id: UUID
    first_name: str
    last_name: str
    email: str | None
    active: bool
    registration_number: str | None = None
    potential_duplicates: tuple[StudentDuplicateCandidate, ...] = ()
    status: str = "ENROLLED"
    phone: str | None = None
    personal_details: StudentPersonalDetails = field(default_factory=StudentPersonalDetails)
