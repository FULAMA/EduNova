from dataclasses import dataclass
from datetime import datetime
from uuid import UUID
import math


@dataclass(frozen=True)
class AssessmentGrade:
    id: UUID
    tenant_id: UUID
    assessment_id: UUID
    student_id: UUID
    score: float
    recorded_by: UUID
    recorded_at: datetime
    feedback: str | None = None

    def __post_init__(self) -> None:
        if not math.isfinite(self.score) or self.score < 0:
            raise ValueError("La note doit être un nombre fini et non négatif.")
        if self.feedback is not None and len(self.feedback) > 1000:
            raise ValueError("Le commentaire ne peut pas dépasser 1000 caractères.")
