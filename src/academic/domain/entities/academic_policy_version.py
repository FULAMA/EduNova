from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from src.academic.domain.policies.academic_policy import AcademicPolicy


@dataclass(frozen=True)
class AcademicPolicyVersion:
    id: UUID
    tenant_id: UUID
    version: int
    policy: AcademicPolicy
    active: bool
    created_by: UUID | None
    created_at: datetime

    def __post_init__(self) -> None:
        if self.version <= 0:
            raise ValueError("La version de la politique doit etre positive.")
