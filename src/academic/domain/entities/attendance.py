from dataclasses import dataclass
from datetime import date
from enum import Enum
from uuid import UUID


class AttendanceStatus(str, Enum):
    PRESENT = "PRESENT"
    ABSENT = "ABSENT"
    LATE = "LATE"


class AbsenceJustificationStatus(str, Enum):
    NOT_APPLICABLE = "NOT_APPLICABLE"
    PENDING = "PENDING"
    JUSTIFIED = "JUSTIFIED"
    UNJUSTIFIED = "UNJUSTIFIED"


class MakeUpStatus(str, Enum):
    NOT_REQUIRED = "NOT_REQUIRED"
    PENDING = "PENDING"
    SCHEDULED = "SCHEDULED"
    COMPLETED = "COMPLETED"
    REJECTED = "REJECTED"


@dataclass(frozen=True)
class Attendance:
    id: UUID
    tenant_id: UUID
    student_id: UUID
    academic_class_id: UUID
    academic_year_id: UUID
    academic_period_id: UUID
    attendance_date: date
    status: AttendanceStatus
    justified: bool = False
    recorded_by: UUID | None = None
    version: int = 1
    justification_status: AbsenceJustificationStatus = AbsenceJustificationStatus.NOT_APPLICABLE
    justification_reason: str | None = None
    make_up_status: MakeUpStatus = MakeUpStatus.NOT_REQUIRED
    make_up_due_date: date | None = None

    def __post_init__(self):
        identifiers = (self.id, self.tenant_id, self.student_id,
                       self.academic_class_id, self.academic_year_id,
                       self.academic_period_id)
        if not all(isinstance(identifier, UUID) for identifier in identifiers):
            raise TypeError("Les identifiants du relevé doivent etre des UUID.")
        if self.recorded_by is not None and not isinstance(self.recorded_by, UUID):
            raise TypeError("L'identifiant de l'auteur doit etre un UUID.")
        if self.version <= 0:
            raise ValueError("La version du releve doit etre superieure a zero.")
        if not isinstance(self.attendance_date, date):
            raise TypeError("La date du relevé doit etre une date.")
        if not isinstance(self.status, AttendanceStatus):
            raise TypeError("Le statut de présence est invalide.")
        if self.status == AttendanceStatus.PRESENT and self.justified:
            raise ValueError(
                "Une présence ne peut pas être justifiée."
            )
        if (
            self.status != AttendanceStatus.PRESENT
            and self.justified
            and self.justification_status
            in (
                AbsenceJustificationStatus.NOT_APPLICABLE,
                AbsenceJustificationStatus.UNJUSTIFIED,
            )
        ):
            object.__setattr__(
                self,
                "justification_status",
                AbsenceJustificationStatus.JUSTIFIED,
            )
        if not isinstance(self.justification_status, AbsenceJustificationStatus):
            raise TypeError("Le statut de justification est invalide.")
        if not isinstance(self.make_up_status, MakeUpStatus):
            raise TypeError("Le statut de rattrapage est invalide.")
        if self.status == AttendanceStatus.PRESENT and (
            self.justification_status != AbsenceJustificationStatus.NOT_APPLICABLE
            or self.make_up_status != MakeUpStatus.NOT_REQUIRED
        ):
            raise ValueError("Une presence ne peut pas avoir une absence ou un rattrapage.")
        if self.status != AttendanceStatus.PRESENT and self.justified:
            if self.justification_status != AbsenceJustificationStatus.JUSTIFIED:
                raise ValueError("Une absence justifiee doit avoir le statut JUSTIFIED.")
        if self.make_up_due_date is not None and not isinstance(self.make_up_due_date, date):
            raise TypeError("La date de rattrapage doit etre une date.")

    @property
    def is_absent(self) -> bool:
        return self.status == AttendanceStatus.ABSENT

    @property
    def is_late(self) -> bool:
        return self.status == AttendanceStatus.LATE

    def corrected(
        self,
        status: AttendanceStatus,
        justified: bool,
        justification_status: AbsenceJustificationStatus | None = None,
        justification_reason: str | None = None,
        make_up_status: MakeUpStatus | None = None,
        make_up_due_date: date | None = None,
    ) -> "Attendance":
        resolved_status = justification_status
        if justified and status != AttendanceStatus.PRESENT:
            resolved_status = AbsenceJustificationStatus.JUSTIFIED
        elif status == AttendanceStatus.PRESENT:
            resolved_status = AbsenceJustificationStatus.NOT_APPLICABLE
        elif justification_status in (None, AbsenceJustificationStatus.NOT_APPLICABLE):
            resolved_status = AbsenceJustificationStatus.UNJUSTIFIED

        return Attendance(
            id=self.id,
            tenant_id=self.tenant_id,
            student_id=self.student_id,
            academic_class_id=self.academic_class_id,
            academic_year_id=self.academic_year_id,
            academic_period_id=self.academic_period_id,
            attendance_date=self.attendance_date,
            status=status,
            justified=justified,
            recorded_by=self.recorded_by,
            version=self.version + 1,
            justification_status=resolved_status,
            justification_reason=justification_reason,
            make_up_status=make_up_status or MakeUpStatus.NOT_REQUIRED,
            make_up_due_date=make_up_due_date,
        )
