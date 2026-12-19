from uuid import UUID

from pydantic import BaseModel


class ClassOptionInput(BaseModel):
    academic_option_id: UUID


class ClassOptionResponse(BaseModel):
    id: UUID
    academic_class_id: UUID
    academic_option_id: UUID
    active: bool
