from datetime import date
from pydantic import BaseModel, Field
from uuid import UUID


class StudentSupportInterventionInput(BaseModel):
    student_id: UUID
    academic_period_id: UUID
    assigned_to: UUID
    intervention_type: str = "ACADEMIC"
    priority: str = "MEDIUM"
    objective: str = Field(min_length=1, max_length=1000)
    action_plan: list[str] = Field(min_length=1, max_length=10)
    follow_up_date: date
    source_risk_level: str | None = None
    source_risk_score: int | None = Field(default=None, ge=0, le=100)


class StudentSupportStatusInput(BaseModel):
    status: str
    outcome: str | None = Field(default=None, max_length=2000)
