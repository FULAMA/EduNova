from dataclasses import dataclass
from datetime import date, datetime, time
from enum import Enum
from uuid import UUID


class TimetableSessionStatus(str, Enum):
    DRAFT = "DRAFT"
    PUBLISHED = "PUBLISHED"
    HELD = "HELD"
    POSTPONED = "POSTPONED"
    CANCELLED = "CANCELLED"
    CLOSED = "CLOSED"


@dataclass(frozen=True)
class TimetableSession:
    id: UUID
    tenant_id: UUID
    academic_class_id: UUID
    subject_id: UUID
    teacher_user_id: UUID
    academic_year_id: UUID
    session_date: date
    starts_at: time
    ends_at: time
    room: str | None
    status: TimetableSessionStatus
    created_by: UUID
    created_at: datetime
    updated_at: datetime
    academic_option_id: UUID | None = None
    version: int = 1

    def __post_init__(self) -> None:
        for value, name in (
            (self.id, "id"),
            (self.tenant_id, "tenant_id"),
            (self.academic_class_id, "academic_class_id"),
            (self.subject_id, "subject_id"),
            (self.teacher_user_id, "teacher_user_id"),
            (self.academic_year_id, "academic_year_id"),
            (self.created_by, "created_by"),
        ):
            if not isinstance(value, UUID):
                raise TypeError(f"{name} doit être un UUID.")
        if self.academic_option_id is not None and not isinstance(self.academic_option_id, UUID):
            raise TypeError("academic_option_id doit être un UUID.")
        if not isinstance(self.session_date, date):
            raise TypeError("session_date doit être une date.")
        if not isinstance(self.starts_at, time) or not isinstance(self.ends_at, time):
            raise TypeError("Les horaires doivent être des heures valides.")
        if self.starts_at >= self.ends_at:
            raise ValueError("L'heure de fin doit être postérieure à l'heure de début.")
        if self.starts_at.tzinfo is not None or self.ends_at.tzinfo is not None:
            raise ValueError("Les horaires scolaires sont exprimés en heure locale sans fuseau.")
        if any(value.second or value.microsecond for value in (self.starts_at, self.ends_at)):
            raise ValueError("Les horaires doivent être précis à la minute.")
        if not isinstance(self.status, TimetableSessionStatus):
            raise TypeError("Le statut de la séance est invalide.")
        if self.version < 1:
            raise ValueError("La version doit être positive.")
        if self.room is not None:
            normalized_room = self.room.strip()
            if not normalized_room:
                object.__setattr__(self, "room", None)
            elif len(normalized_room) > 80:
                raise ValueError("Le nom de la salle ne peut dépasser 80 caractères.")
            else:
                object.__setattr__(self, "room", normalized_room)

    def overlaps(self, other: "TimetableSession") -> bool:
        return (
            self.session_date == other.session_date
            and self.starts_at < other.ends_at
            and self.ends_at > other.starts_at
        )
