from datetime import date
from uuid import UUID, uuid4

from src.academic.application.interfaces.academic_class_repository import (
    AcademicClassRepository,
)
from src.academic.application.interfaces.academic_year_repository import (
    AcademicYearRepository,
)
from src.academic.application.interfaces.enrollment_repository import (
    EnrollmentRepository,
)
from src.academic.application.interfaces.student_repository import StudentRepository
from src.academic.domain.entities.academic_year import AcademicYearStatus
from src.academic.domain.entities.enrollment import Enrollment, EnrollmentStatus


class EnrollStudent:
    """Create a tenant-scoped student enrollment for an academic year (DM-013, DM-015)."""

    def __init__(
        self,
        enrollments: EnrollmentRepository,
        students: StudentRepository,
        years: AcademicYearRepository,
        classes: AcademicClassRepository,
    ):
        self._enrollments = enrollments
        self._students = students
        self._years = years
        self._classes = classes

    def execute(
        self,
        tenant_id: UUID,
        student_id: UUID,
        academic_year_id: UUID,
        academic_class_id: UUID,
        enrollment_date: date | None = None,
        previous_establishment: str | None = None,
        previous_class: str | None = None,
        transfer_reason: str | None = None,
    ) -> Enrollment:
        student = self._students.get_by_id_and_tenant(student_id, tenant_id)
        if student is None:
            raise LookupError("Eleve introuvable dans cet etablissement.")
        if not student.active:
            raise ValueError("Un eleve suspendu ou sorti ne peut pas etre inscrit.")

        year = self._years.find_by_id(academic_year_id, tenant_id)
        if year is None:
            raise LookupError("Annee scolaire introuvable dans cet etablissement.")
        if year.status is AcademicYearStatus.CLOSED:
            raise ValueError("Impossible d'inscrire un eleve dans une annee scolaire cloturee.")

        academic_class = self._classes.find_by_id(academic_class_id, tenant_id)
        if academic_class is None:
            raise LookupError("Classe introuvable dans cet etablissement.")

        existing = self._enrollments.find_active_by_student(
            student_id, tenant_id, academic_year_id
        )
        if existing is not None:
            raise ValueError("Cet eleve possede deja une inscription active pour cette annee scolaire.")

        clean_prev_est = previous_establishment.strip() if previous_establishment and previous_establishment.strip() else None
        clean_prev_class = previous_class.strip() if previous_class and previous_class.strip() else None
        clean_reason = transfer_reason.strip() if transfer_reason and transfer_reason.strip() else None

        enrollment = Enrollment(
            id=uuid4(),
            tenant_id=tenant_id,
            student_id=student_id,
            academic_year_id=academic_year_id,
            academic_class_id=academic_class_id,
            enrollment_date=enrollment_date or date.today(),
            status=EnrollmentStatus.ACTIVE,
            previous_establishment=clean_prev_est,
            previous_class=clean_prev_class,
            transfer_reason=clean_reason,
        )
        return self._enrollments.save(enrollment)


class TransferEnrollment:
    """Transfer an active enrollment to another class or external establishment (DM-014, DM-015)."""

    def __init__(
        self,
        enrollments: EnrollmentRepository,
        classes: AcademicClassRepository,
    ):
        self._enrollments = enrollments
        self._classes = classes

    def execute(
        self,
        tenant_id: UUID,
        enrollment_id: UUID,
        new_class_id: UUID | None = None,
        transfer_date: date | None = None,
        external_destination: str | None = None,
        reason: str | None = None,
    ) -> Enrollment:
        current = self._enrollments.find_by_id(enrollment_id)
        if current is None or current.tenant_id != tenant_id:
            raise LookupError("Inscription introuvable dans cet etablissement.")
        if current.status != EnrollmentStatus.ACTIVE:
            raise ValueError("Seules les inscriptions actives peuvent etre transferees.")

        effective_date = transfer_date or date.today()
        clean_reason = reason.strip() if reason and reason.strip() else None

        if external_destination is not None and external_destination.strip():
            transferred_out = Enrollment(
                id=current.id,
                tenant_id=current.tenant_id,
                student_id=current.student_id,
                academic_year_id=current.academic_year_id,
                academic_class_id=current.academic_class_id,
                enrollment_date=current.enrollment_date,
                end_date=effective_date,
                status=EnrollmentStatus.TRANSFERRED,
                previous_establishment=external_destination.strip(),
                previous_class=str(current.academic_class_id),
                transfer_reason=clean_reason,
            )
            return self._enrollments.save(transferred_out)

        if new_class_id is None:
            raise ValueError("Une classe de destination ou un etablissement externe est obligatoire.")
        if new_class_id == current.academic_class_id:
            raise ValueError("La classe de destination doit etre differente de la classe actuelle.")
        target_class = self._classes.find_by_id(new_class_id, tenant_id)
        if target_class is None:
            raise LookupError("Classe cible introuvable dans cet etablissement.")

        closed_previous = Enrollment(
            id=current.id,
            tenant_id=current.tenant_id,
            student_id=current.student_id,
            academic_year_id=current.academic_year_id,
            academic_class_id=current.academic_class_id,
            enrollment_date=current.enrollment_date,
            end_date=effective_date,
            status=EnrollmentStatus.TRANSFERRED,
            previous_establishment=current.previous_establishment,
            previous_class=current.previous_class,
            transfer_reason=clean_reason or current.transfer_reason,
        )
        next_enrollment = current.transfer(
            new_class_id=new_class_id,
            end_date=effective_date,
            new_establishment=current.previous_establishment or "Interne",
            reason=clean_reason,
        )
        return self._enrollments.transfer_atomically(
            closed_previous, next_enrollment
        )


class ChangeEnrollmentStatus:
    """Close an active enrollment cleanly via withdraw or graduate (DM-016, DM-017)."""

    def __init__(self, enrollments: EnrollmentRepository):
        self._enrollments = enrollments

    def withdraw(
        self,
        tenant_id: UUID,
        enrollment_id: UUID,
        end_date: date | None = None,
        reason: str | None = None,
    ) -> Enrollment:
        current = self._get(tenant_id, enrollment_id)
        return self._enrollments.save(current.withdraw(end_date=end_date, reason=reason))

    def graduate(
        self,
        tenant_id: UUID,
        enrollment_id: UUID,
        end_date: date | None = None,
    ) -> Enrollment:
        current = self._get(tenant_id, enrollment_id)
        return self._enrollments.save(current.graduate(end_date=end_date))

    def _get(self, tenant_id: UUID, enrollment_id: UUID) -> Enrollment:
        current = self._enrollments.find_by_id(enrollment_id)
        if current is None or current.tenant_id != tenant_id:
            raise LookupError("Inscription introuvable dans cet etablissement.")
        return current


class ListStudentEnrollments:
    def __init__(self, enrollments: EnrollmentRepository):
        self._enrollments = enrollments

    def execute(self, tenant_id: UUID, student_id: UUID) -> list[Enrollment]:
        return self._enrollments.find_by_student(student_id, tenant_id)
