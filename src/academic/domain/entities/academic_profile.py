from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True)
class AcademicProfile:
    id: UUID
    tenant_id: UUID
    level: str
    program: str | None
    academic_option_id: UUID | None
    version: int
    periods_profile: dict
    policy_id: UUID | None
    active: bool
    created_by: UUID | None
    created_at: datetime

    def __post_init__(self) -> None:
        if not self.level.strip():
            raise ValueError("Le niveau academique est obligatoire.")
        if self.version <= 0:
            raise ValueError("La version du profil doit etre positive.")
