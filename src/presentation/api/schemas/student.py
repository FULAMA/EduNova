from datetime import date
from uuid import UUID

from pydantic import BaseModel, Field


class StudentPersonalDetailsFields(BaseModel):
    post_name: str | None = Field(default=None, max_length=100)
    birth_date: date | None = None
    birth_place: str | None = Field(default=None, max_length=150)
    address: str | None = Field(default=None, max_length=300)
    father_name: str | None = Field(default=None, max_length=160)
    father_profession: str | None = Field(default=None, max_length=120)
    mother_name: str | None = Field(default=None, max_length=160)
    mother_profession: str | None = Field(default=None, max_length=120)
    guardian_name: str | None = Field(default=None, max_length=160)
    family_medical_history: str | None = Field(default=None, max_length=1000)


class StudentCreateRequest(StudentPersonalDetailsFields):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: str | None = Field(default=None, max_length=254)
    phone: str | None = Field(default=None, max_length=40)
    registration_number: str | None = Field(default=None, max_length=50)


class StudentUpdateRequest(StudentPersonalDetailsFields):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: str | None = Field(default=None, max_length=254)
    phone: str | None = Field(default=None, max_length=40)
    registration_number: str | None = Field(default=None, max_length=50)
    active: bool | None = None


class StudentSummaryResponse(BaseModel):
    id: UUID
    first_name: str
    last_name: str
    email: str | None
    registration_number: str | None = None
    active: bool
    status: str = "ENROLLED"


class StudentProfileResponse(StudentSummaryResponse, StudentPersonalDetailsFields):
    phone: str | None = None


class StudentDuplicateCandidateResponse(BaseModel):
    id: UUID
    first_name: str
    last_name: str
    registration_number: str | None = None


class StudentCreatedResponse(StudentProfileResponse):
    potential_duplicates: list[StudentDuplicateCandidateResponse] = Field(default_factory=list)


class StudentSuspendRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


class StudentLifecycleResponse(StudentProfileResponse):
    status: str
