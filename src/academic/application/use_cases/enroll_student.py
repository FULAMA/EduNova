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
from src.academic.application.exceptions import TransferConflictError
from src.academic.application.interfaces.student_assignment_repository import StudentAssignmentRepository
from src.academic.application.interfaces.class_option_repository import ClassOptionRepository
from src.academic.application.interfaces.academic_option_repository import AcademicOptionRepository
from src.academic.domain.entities.academic_year import AcademicYearStatus
from src.academic.domain.entities.enrollment import Enrollment, EnrollmentStatus
from src.academic.domain.entities.student_assignment import StudentAssignment, StudentAssignmentStatus
from datetime import datetime, timezone


class EnrollStudent:
    """Create an admission and its active operational assignment atomically."""

    def __init__(
        self,
        enrollments: EnrollmentRepository,
        students: StudentRepository,
        years: AcademicYearRepository,
        classes: AcademicClassRepository,
        options: AcademicOptionRepository,
        class_options: ClassOptionRepository,
    ):
        self._enrollments = enrollments
        self._students = students
        self._years = years
        self._classes = classes
        self._options = options
        self._class_options = class_options

    def execute(
        self,
        tenant_id: UUID,
        student_id: UUID,
        academic_year_id: UUID,
        academic_class_id: UUID,
        actor_id: UUID,
        enrollment_date: date | None = None,
        previous_establishment: str | None = None,
        previous_class: str | None = None,
        transfer_reason: str | None = None,
        academic_option_id: UUID | None = None,
    ) -> Enrollment:
        student = self._students.get_by_id_and_tenant(student_id, tenant_id)
        if student is None:
            raise LookupError("Élève introuvable dans cet établissement.")
        if not student.active:
            raise ValueError("Un élève suspendu ou sorti ne peut pas être inscrit.")
        if not isinstance(actor_id, UUID):
            raise ValueError("L’auteur de l’admission est obligatoire.")

        year = self._years.find_by_id(academic_year_id, tenant_id)
        if year is None:
            raise LookupError("Année scolaire introuvable dans cet établissement.")
        if year.status is not AcademicYearStatus.ACTIVE:
            raise ValueError("L’admission opérationnelle exige une année scolaire active.")

        academic_class = self._classes.find_by_id(academic_class_id, tenant_id)
        if academic_class is None:
            raise LookupError("Classe introuvable dans cet établissement.")
        if not academic_class.active:
            raise ValueError("Une classe inactive ne peut pas recevoir de nouvel élève.")

        if academic_option_id is not None:
            option = self._options.find_by_id(academic_option_id, tenant_id)
            if option is None:
                raise LookupError("Option introuvable dans cet établissement.")
            if not option.active:
                raise ValueError("Une option inactive ne peut pas être affectée.")
            class_option = self._class_options.find_by_class_and_option(
                academic_class_id, academic_option_id, tenant_id
            )
            if class_option is None or not class_option.active:
                raise ValueError("L’option sélectionnée n’est pas active pour cette classe.")

        clean_prev_est = previous_establishment.strip() if previous_establishment and previous_establishment.strip() else None
        clean_prev_class = previous_class.strip() if previous_class and previous_class.strip() else None
        clean_reason = transfer_reason.strip() if transfer_reason and transfer_reason.strip() else None
        now = datetime.now(timezone.utc)
        enrollment = Enrollment(
            id=uuid4(), tenant_id=tenant_id, student_id=student_id,
            academic_year_id=academic_year_id, academic_class_id=academic_class_id,
            enrollment_date=enrollment_date or date.today(), status=EnrollmentStatus.ACTIVE,
            previous_establishment=clean_prev_est, previous_class=clean_prev_class,
            transfer_reason=clean_reason,
        )
        assignment = StudentAssignment(
            id=uuid4(), tenant_id=tenant_id, student_id=student_id,
            academic_year_id=academic_year_id, academic_class_id=academic_class_id,
            academic_option_id=academic_option_id, status=StudentAssignmentStatus.ACTIVE,
            created_by=actor_id, created_at=now, updated_at=now,
        )
        return self._enrollments.enroll_with_assignment_atomically(enrollment, assignment)


class TransferEnrollment:
    """Transfer an active enrollment to another class or external establishment (DM-014, DM-015)."""

    def __init__(
        self,
        enrollments: EnrollmentRepository,
        classes: AcademicClassRepository,
        assignments: StudentAssignmentRepository,
        class_options: ClassOptionRepository,
        options: AcademicOptionRepository,
    ):
        self._enrollments = enrollments
        self._classes = classes
        self._assignments = assignments
        self._class_options = class_options
        self._options = options

    def execute(
        self,
        tenant_id: UUID,
        enrollment_id: UUID,
        new_class_id: UUID | None = None,
        transfer_date: date | None = None,
        external_destination: str | None = None,
        reason: str | None = None,
        actor_id: UUID | None = None,
        new_option_id: UUID | None = None,
    ) -> Enrollment:
        current = self._enrollments.find_by_id(enrollment_id, tenant_id)
        if current is None:
            raise LookupError("Inscription introuvable dans cet etablissement.")
        if current.status != EnrollmentStatus.ACTIVE:
            raise ValueError("Seules les inscriptions actives peuvent etre transferees.")

        effective_date = transfer_date or date.today()
        clean_reason = reason.strip() if reason and reason.strip() else None

        if external_destination is not None and external_destination.strip():
            active_assignments = [
                assignment
                for assignment in self._assignments.list_by_student(current.student_id, tenant_id)
                if assignment.academic_year_id == current.academic_year_id
                and assignment.status is StudentAssignmentStatus.ACTIVE
            ]
            if len(active_assignments) != 1:
                raise TransferConflictError(
                    "Le transfert externe exige une affectation opérationnelle active unique."
                )
            source_assignment = active_assignments[0]
            if source_assignment.academic_class_id != current.academic_class_id:
                raise TransferConflictError(
                    "Le dossier d'inscription et l'affectation active indiquent des classes différentes. "
                    "Une réconciliation est nécessaire avant le transfert externe."
                )
            if actor_id is None:
                raise ValueError("L'auteur du transfert est obligatoire.")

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
            return self._enrollments.transfer_out_with_assignment_atomically(
                transferred_out,
                source_assignment.close(),
            )

        if new_class_id is None:
            raise ValueError("Une classe de destination ou un etablissement externe est obligatoire.")
        if new_class_id == current.academic_class_id:
            raise ValueError("La classe de destination doit etre differente de la classe actuelle.")
        target_class = self._classes.find_by_id(new_class_id, tenant_id)
        if target_class is None:
            raise LookupError("Classe cible introuvable dans cet etablissement.")
        if not target_class.active:
            raise ValueError("Une classe inactive ne peut pas recevoir un transfert.")

        active_assignments = [
            assignment
            for assignment in self._assignments.list_by_student(current.student_id, tenant_id)
            if assignment.academic_year_id == current.academic_year_id
            and assignment.status is StudentAssignmentStatus.ACTIVE
        ]
        if len(active_assignments) != 1:
            raise TransferConflictError(
                "Le transfert est impossible : une affectation opérationnelle active unique est requise."
            )
        source_assignment = active_assignments[0]
        if source_assignment.academic_class_id != current.academic_class_id:
            raise TransferConflictError(
                "Le dossier d'inscription et l'affectation active indiquent des classes différentes. "
                "Une réconciliation est nécessaire avant le transfert."
            )
        if actor_id is None:
            raise ValueError("L'auteur du transfert est obligatoire.")
        target_option_id = (
            new_option_id
            if new_option_id is not None
            else source_assignment.academic_option_id
        )
        if target_option_id is not None:
            target_option = self._options.find_by_id(target_option_id, tenant_id)
            if target_option is None:
                raise LookupError("Option cible introuvable dans cet établissement.")
            if not target_option.active:
                raise ValueError("Une option inactive ne peut pas être affectée.")
            class_option = self._class_options.find_by_class_and_option(
                new_class_id, target_option_id, tenant_id
            )
            if class_option is None:
                raise ValueError(
                    "L'option sélectionnée n'existe pas dans la classe cible."
                )
            if not class_option.active:
                raise ValueError(
                    "L'option sélectionnée n'est pas active pour cette classe."
                )

        closed_previous = Enrollment(
            id=current.id,
            tenant_id=current.tenant_id,
            student_id=current.student_id,
            academic_year_id=current.academic_year_id,
            academic_class_id=current.academic_class_id,
            enrollment_date=current.enrollment_date,
            end_date=effective_date,
            status=EnrollmentStatus.INTERNAL_TRANSFER,
            previous_establishment=current.previous_establishment,
            previous_class=current.previous_class,
            transfer_reason=clean_reason or current.transfer_reason,
        )
        next_enrollment = current.transfer(
            new_class_id=new_class_id,
            end_date=effective_date,
            new_establishment=current.previous_establishment,
            reason=clean_reason,
        )
        now = datetime.now(timezone.utc)
        closed_assignment = source_assignment.close()
        next_assignment = StudentAssignment(
            id=uuid4(),
            tenant_id=tenant_id,
            student_id=current.student_id,
            academic_year_id=current.academic_year_id,
            academic_class_id=new_class_id,
            academic_option_id=target_option_id,
            status=StudentAssignmentStatus.ACTIVE,
            created_by=actor_id,
            created_at=now,
            updated_at=now,
        )
        return self._enrollments.transfer_with_assignment_atomically(
            closed_previous,
            next_enrollment,
            closed_assignment,
            next_assignment,
        )


class ChangeEnrollmentStatus:
    """Close an enrollment and its operational assignment atomically."""

    def __init__(
        self,
        enrollments: EnrollmentRepository,
        assignments: StudentAssignmentRepository,
    ):
        self._enrollments = enrollments
        self._assignments = assignments

    def withdraw(
        self,
        tenant_id: UUID,
        enrollment_id: UUID,
        end_date: date | None = None,
        reason: str | None = None,
    ) -> Enrollment:
        current = self._get(tenant_id, enrollment_id)
        closed = current.withdraw(end_date=end_date, reason=reason)
        return self._close_with_assignment(current, closed, tenant_id)

    def graduate(
        self,
        tenant_id: UUID,
        enrollment_id: UUID,
        end_date: date | None = None,
    ) -> Enrollment:
        current = self._get(tenant_id, enrollment_id)
        closed = current.graduate(end_date=end_date)
        return self._close_with_assignment(current, closed, tenant_id)

    def _close_with_assignment(
        self,
        current: Enrollment,
        closed: Enrollment,
        tenant_id: UUID,
    ) -> Enrollment:
        active_assignments = [
            assignment
            for assignment in self._assignments.list_by_student(current.student_id, tenant_id)
            if assignment.academic_year_id == current.academic_year_id
            and assignment.status is StudentAssignmentStatus.ACTIVE
        ]
        if len(active_assignments) != 1:
            raise TransferConflictError(
                "La clôture exige une affectation opérationnelle active unique."
            )
        source_assignment = active_assignments[0]
        if source_assignment.academic_class_id != current.academic_class_id:
            raise TransferConflictError(
                "L'inscription et l'affectation active indiquent des classes différentes. "
                "Une réconciliation est nécessaire avant la clôture."
            )
        return self._enrollments.close_with_assignment_atomically(
            closed,
            source_assignment.close(),
        )

    def _get(self, tenant_id: UUID, enrollment_id: UUID) -> Enrollment:
        current = self._enrollments.find_by_id(enrollment_id, tenant_id)
        if current is None:
            raise LookupError("Inscription introuvable dans cet etablissement.")
        return current


class ListStudentEnrollments:
    def __init__(self, enrollments: EnrollmentRepository):
        self._enrollments = enrollments

    def execute(self, tenant_id: UUID, student_id: UUID) -> list[Enrollment]:
        return self._enrollments.find_by_student(student_id, tenant_id)
