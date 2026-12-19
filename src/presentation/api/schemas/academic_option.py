from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AcademicOptionInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    code: str = Field(min_length=2, max_length=20, pattern=r"^[A-Za-z0-9_-]+$")


class AcademicOptionResponse(BaseModel):
    id: UUID
    name: str
    code: str
    active: bool
