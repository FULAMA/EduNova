from datetime import date
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.academic.domain.entities.attendance import (
    AbsenceJustificationStatus,
    AttendanceStatus,
    MakeUpStatus,
)


class AttendanceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    student_id: UUID
    academic_class_id: UUID
    academic_year_id: UUID
    academic_period_id: UUID
    attendance_date: date
    status: AttendanceStatus
    justified: bool = False
    justification_status: AbsenceJustificationStatus = AbsenceJustificationStatus.NOT_APPLICABLE
    justification_reason: str | None = None
    make_up_status: MakeUpStatus = MakeUpStatus.NOT_REQUIRED
    make_up_due_date: date | None = None


class AttendanceRosterEntryResponse(BaseModel):
    student_id: UUID
    first_name: str
    last_name: str
    status: AttendanceStatus | None
    justified: bool
    justification_status: AbsenceJustificationStatus
    justification_reason: str | None = None
    make_up_status: MakeUpStatus
    make_up_due_date: date | None = None


class AttendanceResponse(BaseModel):
    id: UUID
    student_id: UUID
    academic_class_id: UUID
    academic_year_id: UUID
    academic_period_id: UUID
    attendance_date: date
    status: AttendanceStatus
    justified: bool
    justification_status: AbsenceJustificationStatus
    justification_reason: str | None = None
    make_up_status: MakeUpStatus
    make_up_due_date: date | None = None
    recorded_by: UUID | None
    version: int


class AttendanceCorrectionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: AttendanceStatus
    justified: bool = False
    expected_version: int
    justification_status: AbsenceJustificationStatus = AbsenceJustificationStatus.NOT_APPLICABLE
    justification_reason: str | None = None
    make_up_status: MakeUpStatus = MakeUpStatus.NOT_REQUIRED
    make_up_due_date: date | None = None


class AttendanceStatisticsResponse(BaseModel):
    total_sessions: int
    absences: int
    justified_absences: int
    unjustified_absences: int
    lates: int
    attendance_rate: float | None
