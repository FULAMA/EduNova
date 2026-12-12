from datetime import date
from uuid import UUID, uuid4

from src.academic.application.dto.attendance_roster_entry import AttendanceRosterEntry
from src.academic.application.interfaces.academic_period_repository import AcademicPeriodRepository
from src.academic.application.interfaces.attendance_repository import AttendanceRepository
from src.academic.application.interfaces.teacher_assignment_repository import TeacherAssignmentRepository
from src.academic.domain.entities.academic_year import AcademicYearStatus
from src.academic.domain.entities.attendance import Attendance, AttendanceStatus


class TeacherNotAssignedError(PermissionError):
    """L'enseignant n'a pas d'affectation active sur cette classe (DM-043)."""


def _assert_teacher_assigned(
    assignments: TeacherAssignmentRepository | None,
    tenant_id: UUID, teacher_user_id: UUID,
    academic_class_id: UUID, academic_year_id: UUID,
) -> None:
    if assignments is None:
        raise TeacherNotAssignedError("Accès enseignant non configurable.")
    active = tuple(
        assignment for assignment in assignments.list_by_teacher(tenant_id, teacher_user_id, academic_year_id)
        if assignment.revoked_at is None
    )
    if not any(assignment.academic_class_id == academic_class_id for assignment in active):
        raise TeacherNotAssignedError("Accès refusé : vous n'êtes pas affecté à cette classe pour cette année.")


class GetAttendanceRoster:
    """Roster de classe pour un relevé — ADMIN et enseignants affectés (DM-043, RB-PORT-003)."""

    ADMIN_ROLES = ("ADMIN", "DIRECTION")

    def __init__(self, repository: AttendanceRepository,
                 periods: AcademicPeriodRepository,
                 teacher_assignments: TeacherAssignmentRepository | None = None):
        self._repository = repository
        self._periods = periods
        self._teacher_assignments = teacher_assignments

    def execute(self, tenant_id: UUID, academic_class_id: UUID,
                academic_period_id: UUID, attendance_date: date,
                actor_role: str, actor_id: UUID | None = None) -> tuple[AttendanceRosterEntry, ...]:
        period = self._periods.find_by_id(academic_period_id, tenant_id)
        if period is None:
            raise ValueError("Période introuvable dans cet établissement.")
        if period.academic_year_id is None:
            raise ValueError("La période n'est liée à aucune année scolaire.")
        if not period.contains(attendance_date):
            raise ValueError("La date doit appartenir à la période sélectionnée.")

        if actor_role not in self.ADMIN_ROLES:
            if actor_role != "TEACHER" or actor_id is None:
                raise PermissionError("Accès refusé au relevé de présence.")
            _assert_teacher_assigned(
                self._teacher_assignments, tenant_id, actor_id,
                academic_class_id, period.academic_year_id,
            )

        records = self._repository.list_by_class_date(
            tenant_id, academic_class_id, academic_period_id, attendance_date
        )
        marked = {record.student_id: record for record in records}
        return tuple(
            AttendanceRosterEntry(
                student_id, first_name, last_name,
                marked[student_id].status if student_id in marked else None,
                marked[student_id].justified if student_id in marked else False,
            )
            for student_id, first_name, last_name in self._repository.list_active_roster(
                tenant_id, academic_class_id, period.academic_year_id
            )
        )


class RecordClassAttendance:
    """Pointage collectif d'une classe (E2) — ADMIN, ou enseignant affecté (DM-043)."""

    ADMIN_ROLES = ("ADMIN", "DIRECTION")

    def __init__(self, attendance_repository: AttendanceRepository,
                 student_repository,
                 year_repository,
                 period_repository: AcademicPeriodRepository,
                 teacher_assignments: TeacherAssignmentRepository | None = None):
        self._attendance = attendance_repository
        self._students = student_repository
        self._years = year_repository
        self._periods = period_repository
        self._teacher_assignments = teacher_assignments

    def execute(self, tenant_id: UUID, academic_class_id: UUID,
                academic_year_id: UUID, academic_period_id: UUID,
                attendance_date: date, entries: tuple[tuple[UUID, object, bool], ...],
                actor_role: str, actor_id: UUID):
        from src.academic.domain.entities.academic_year import AcademicYearStatus
        from src.academic.domain.entities.attendance import Attendance, AttendanceStatus
        from uuid import uuid4

        if not entries:
            raise ValueError("Le pointage collectif exige au moins un élève.")
        if actor_role not in self.ADMIN_ROLES:
            if actor_role != "TEACHER":
                raise PermissionError("Accès refusé au pointage de présence.")
            _assert_teacher_assigned(
                self._teacher_assignments, tenant_id, actor_id,
                academic_class_id, academic_year_id,
            )

        year = self._years.find_by_id(academic_year_id, tenant_id)
        if year is None:
            raise ValueError("Année scolaire introuvable dans cet établissement.")
        period = self._periods.find_by_id(academic_period_id, tenant_id)
        if period is None:
            raise ValueError("Période introuvable dans cet établissement.")
        if not year.start_date <= attendance_date <= year.end_date:
            raise ValueError("La date doit appartenir à l'année scolaire sélectionnée.")
        if not period.contains(attendance_date):
            raise ValueError("La date doit appartenir à la période sélectionnée.")
        if period.academic_year_id != academic_year_id:
            raise ValueError("La période ne correspond pas à l'année scolaire sélectionnée.")
        if year.status is AcademicYearStatus.DRAFT:
            raise ValueError("Les présences ne peuvent être saisies dans une année brouillon.")

        seen: set[UUID] = set()
        prepared: list[Attendance] = []
        for student_id, entry_status, justified in entries:
            if student_id in seen:
                raise ValueError("Un élève figure deux fois dans le pointage collectif.")
            seen.add(student_id)
            if not self._attendance.has_active_assignment(
                tenant_id, student_id, academic_class_id, academic_year_id
            ):
                raise ValueError(
                    "L'élève ne possède pas d'affectation active dans cette classe et cette année."
                )
            prepared.append(Attendance(
                id=uuid4(), tenant_id=tenant_id, student_id=student_id,
                academic_class_id=academic_class_id, academic_year_id=academic_year_id,
                academic_period_id=academic_period_id, attendance_date=attendance_date,
                status=AttendanceStatus(entry_status), justified=justified, recorded_by=actor_id,
            ))
        return self._attendance.record_many(tuple(prepared))
