from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class AcademicPolicyCreateInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=2, max_length=120)
    scope_type: Literal["SCHOOL", "GRADE", "ACADEMIC_YEAR"]
    scope_id: UUID | None = None
    evaluation_mode: Literal["NUMERIC", "COMPETENCY", "HYBRID"] = "NUMERIC"
    grading_scale: float | None = Field(default=None, gt=0, le=1000)
    passing_average: float | None = Field(default=None, ge=0, le=1000)
    minimum_subject_average: float | None = Field(default=None, ge=0, le=1000)
    max_failed_subjects: int | None = Field(default=None, ge=0, le=1000)
    rounding_precision: int = Field(default=2, ge=0, le=6)
    competency_levels: list[str] = Field(default_factory=list, max_length=20)
    effective_from: date | None = None
    effective_to: date | None = None

    @model_validator(mode="before")
    @classmethod
    def apply_numeric_defaults(cls, values):
        if isinstance(values, dict) and values.get("evaluation_mode", "NUMERIC") != "COMPETENCY":
            values.setdefault("grading_scale", 20)
            values.setdefault("passing_average", 10)
            values.setdefault("minimum_subject_average", 8)
            values.setdefault("max_failed_subjects", 2)
        return values

    @model_validator(mode="after")
    def validate_policy(self):
        if self.scope_type == "SCHOOL" and self.scope_id is not None:
            raise ValueError("Une politique école ne doit pas avoir de scope_id.")
        if self.scope_type != "SCHOOL" and self.scope_id is None:
            raise ValueError("Ce périmètre exige un scope_id.")
        if self.evaluation_mode == "COMPETENCY":
            if any(value is not None for value in (
                self.grading_scale, self.passing_average,
                self.minimum_subject_average, self.max_failed_subjects,
            )):
                raise ValueError("Le mode compétences ne prend pas de seuils numériques.")
            if len(self.competency_levels) < 2:
                raise ValueError("Définissez au moins deux niveaux de maîtrise.")
        else:
            if None in (self.grading_scale, self.passing_average, self.minimum_subject_average, self.max_failed_subjects):
                raise ValueError("Les paramètres numériques sont obligatoires.")
            if self.passing_average > self.grading_scale:
                raise ValueError("La moyenne de passage dépasse l'échelle.")
            if self.minimum_subject_average > self.grading_scale:
                raise ValueError("Le seuil matière dépasse l'échelle.")
        if self.effective_from and self.effective_to and self.effective_to < self.effective_from:
            raise ValueError("La date de fin doit être postérieure à la date de début.")
        if any(not item.strip() for item in self.competency_levels):
            raise ValueError("Les niveaux de maîtrise ne peuvent pas être vides.")
        return self


class AcademicPolicyResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    name: str
    version: int
    scope_type: str
    scope_id: UUID | None
    scope_key: str
    status: str
    evaluation_mode: str
    grading_scale: float | None
    passing_average: float | None
    minimum_subject_average: float | None
    max_failed_subjects: int | None
    rounding_precision: int
    competency_levels: list[str]
    effective_from: date | None
    effective_to: date | None
    created_at: datetime
    updated_at: datetime
