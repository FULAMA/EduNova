from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AddSubjectResultRequestSchema(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    subject_id: UUID
    average: float = Field(ge=0)
    reason: str = Field(min_length=8, max_length=500)
    provenance: str = Field(min_length=3, max_length=120)
