from datetime import date
from pydantic import BaseModel, ConfigDict, Field
from uuid import UUID

from src.academic.domain.entities.assessment_definition import AssessmentType


class CreateAssessmentRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    academic_year_id: UUID
    teacher_user_id: UUID | None = None
    academic_period_id: UUID
    academic_class_id: UUID
    subject_id: UUID
    title: str = Field(min_length=1, max_length=160)
    assessment_type: AssessmentType
    assessment_date: date
    maximum_score: float = Field(gt=0)
    weight: float = Field(default=1.0, gt=0)


class RecordAssessmentGradeRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    student_id: UUID
    score: float = Field(ge=0)
    feedback: str | None = Field(default=None, max_length=1000)


class AssessmentReviewRequest(BaseModel):
    expected_version: int = Field(ge=1)


class AssessmentChangesRequest(BaseModel):
    expected_version: int = Field(ge=1)
    note: str = Field(min_length=1, max_length=1000)


class ConsolidateAssessmentGradebookRequest(BaseModel):
    academic_class_id: UUID
    academic_year_id: UUID
    subject_id: UUID
    academic_period_id: UUID


class CorrectAssessmentGradeRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    score: float = Field(ge=0)
    feedback: str | None = Field(default=None, max_length=1000)
    reason: str = Field(min_length=1, max_length=1000)
    expected_version: int = Field(ge=1)
