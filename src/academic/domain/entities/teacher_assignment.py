from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True)
class TeacherAssignment:
    tenant_id: UUID
    teacher_user_id: UUID
    academic_class_id: UUID
    subject_id: UUID
    academic_year_id: UUID
    assigned_by: UUID
    assigned_at: datetime
    revoked_at: datetime | None = None
    revoked_by: UUID | None = None
    revocation_reason: str | None = None

    def __post_init__(self) -> None:
        for val, name in (
            (self.tenant_id, "tenant_id"),
            (self.teacher_user_id, "teacher_user_id"),
            (self.academic_class_id, "academic_class_id"),
            (self.subject_id, "subject_id"),
            (self.academic_year_id, "academic_year_id"),
            (self.assigned_by, "assigned_by"),
        ):
            if not isinstance(val, UUID):
                raise TypeError(f"L'identifiant {name} doit etre un UUID.")
        if not isinstance(self.assigned_at, datetime):
            raise TypeError("assigned_at doit etre une date/heure valide.")
        if self.revoked_at is not None and not isinstance(self.revoked_at, datetime):
            raise TypeError("revoked_at doit etre une date/heure valide.")
        if self.revoked_by is not None and not isinstance(self.revoked_by, UUID):
            raise TypeError("revoked_by doit etre un UUID.")
        if (self.revoked_at is None) != (self.revoked_by is None):
            raise ValueError("revoked_at et revoked_by doivent etre renseignes ensemble.")
        if self.revoked_at is None and self.revocation_reason is not None:
            raise ValueError("Une raison de révocation exige une révocation.")
        if self.revocation_reason is not None and not self.revocation_reason.strip():
            raise ValueError("La raison de révocation ne peut pas etre vide.")
