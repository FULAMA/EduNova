from datetime import date, datetime, time
from uuid import UUID

from pydantic import BaseModel, Field

from src.timetable.domain.entities.timetable_session import TimetableSessionStatus


class CreateTimetableSessionInput(BaseModel):
    academic_class_id: UUID
    academic_option_id: UUID | None = None
    subject_id: UUID
    teacher_user_id: UUID
    academic_year_id: UUID
    session_date: date
    starts_at: time
    ends_at: time
    room: str | None = Field(default=None, max_length=80)


class TimetableSessionResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    academic_class_id: UUID
    academic_option_id: UUID | None = None
    subject_id: UUID
    teacher_user_id: UUID
    academic_year_id: UUID
    session_date: date
    starts_at: time
    ends_at: time
    room: str | None
    status: TimetableSessionStatus
    created_by: UUID
    created_at: datetime
    updated_at: datetime
    version: int


class TimetableSessionListResponse(BaseModel):
    items: list[TimetableSessionResponse]
    total: int


class TimetableClassOptionResponse(BaseModel):
    id: UUID
    name: str
