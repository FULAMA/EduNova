from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AcademicStructureCreateInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=2, max_length=120)
    template_key: Literal["RDC_2026"] | None = None


class AcademicStructureNodeInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    parent_node_id: UUID | None = None
    node_type: Literal["CYCLE", "PATHWAY", "GRADE"]
    code: str = Field(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=1, max_length=120)
    sort_order: int = Field(default=0, ge=0, le=10000)
    duration_years: int | None = Field(default=None, ge=1, le=20)
    official_reference: str | None = Field(default=None, max_length=300)
    reference_status: Literal["OFFICIAL", "ORIENTATION", "EXAMPLE", "CUSTOM"] = "CUSTOM"
    metadata: dict = Field(default_factory=dict)


class AcademicStructureNodeResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    profile_id: UUID
    parent_node_id: UUID | None
    node_type: str
    code: str
    name: str
    sort_order: int
    duration_years: int | None
    official_reference: str | None
    reference_status: str
    metadata: dict


class AcademicStructureResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    name: str
    version: int
    status: str
    template_key: str | None
    template_version: str | None
    created_at: datetime
    updated_at: datetime
    nodes: list[AcademicStructureNodeResponse] = Field(default_factory=list)


class AcademicClassStructureAssignmentInput(BaseModel):
    profile_id: UUID
    grade_node_id: UUID


class AcademicClassStructureAssignmentResponse(BaseModel):
    tenant_id: UUID
    academic_class_id: UUID
    class_name: str
    profile_id: UUID
    grade_node_id: UUID
    grade_name: str
