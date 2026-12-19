from dataclasses import dataclass
from datetime import date
from enum import StrEnum
import math
from uuid import UUID


class AssessmentType(StrEnum):
    QUIZ = "QUIZ"
    HOMEWORK = "HOMEWORK"
    TEST = "TEST"
    EXAM = "EXAM"
    ORAL = "ORAL"
    PRACTICAL = "PRACTICAL"
    PROJECT = "PROJECT"


class AssessmentStatus(StrEnum):
    DRAFT = "DRAFT"
    PUBLISHED = "PUBLISHED"
    CLOSED = "CLOSED"


@dataclass(frozen=True)
class AssessmentDefinition:
    id: UUID
    tenant_id: UUID
    academic_year_id: UUID
    academic_period_id: UUID
    academic_class_id: UUID
    subject_id: UUID
    teacher_user_id: UUID
    title: str
    assessment_type: AssessmentType
    assessment_date: date
    maximum_score: float
    weight: float = 1.0
    status: AssessmentStatus = AssessmentStatus.DRAFT
    policy_profile_id: UUID | None = None
    policy_version: int | None = None
    policy_snapshot_json: str | None = None

    def __post_init__(self) -> None:
        if not self.title.strip() or len(self.title.strip()) > 160:
            raise ValueError("Le titre doit contenir entre 1 et 160 caractères.")
        if not math.isfinite(self.maximum_score) or self.maximum_score <= 0:
            raise ValueError("Le maximum doit être un nombre fini supérieur à zéro.")
        if not math.isfinite(self.weight) or self.weight <= 0:
            raise ValueError("Le poids doit être un nombre fini supérieur à zéro.")
        if self.policy_version is not None and self.policy_version <= 0:
            raise ValueError("La version de politique académique doit être positive.")
