from uuid import UUID, uuid4
from datetime import date, datetime, timezone

from src.academic.application.interfaces.academic_class_repository import AcademicClassRepository
from src.academic.application.interfaces.academic_option_repository import AcademicOptionRepository
from src.academic.application.interfaces.class_option_repository import ClassOptionRepository
from src.academic.application.interfaces.enrollment_repository import EnrollmentRepository
from src.academic.application.use_cases.manage_annual_reviews import ManageAnnualReviews
from src.academic.application.interfaces.academic_year_repository import AcademicYearRepository
from src.academic.application.interfaces.student_assignment_repository import StudentAssignmentRepository
from src.academic.application.exceptions.enrollment_conflict import EnrollmentConflictError
from src.academic.domain.entities.enrollment import Enrollment
from src.academic.domain.entities.academic_year import AcademicYearStatus
from src.academic.domain.entities.deliberation import DeliberationDecision
from src.academic.domain.entities.student_assignment import StudentAssignment, StudentAssignmentStatus


class ApplyStudentPromotion:
    def __init__(
        self,
        assignments: StudentAssignmentRepository,
        enrollments: EnrollmentRepository,
        years: AcademicYearRepository,
        classes: AcademicClassRepository,
        annual_reviews: ManageAnnualReviews,
        options: AcademicOptionRepository,
        class_options: ClassOptionRepository,
    ):
        self._assignments = assignments
        self._enrollments = enrollments
        self._years = years
        self._classes = classes
        self._annual_reviews = annual_reviews
        self._options = options
        self._class_options = class_options

    def execute(
        self, tenant_id: UUID, source_assignment_id: UUID, annual_review_id: UUID,
        target_year_id: UUID, target_class_id: UUID, actor_id: UUID,
        target_option_id: UUID | None = None,
    ) -> StudentAssignment:
        source = self._assignments.find_by_id(source_assignment_id, tenant_id)
        if source is None:
            raise ValueError("Affectation source introuvable.")
        if source.status not in {StudentAssignmentStatus.ACTIVE, StudentAssignmentStatus.CLOSED}:
            raise ValueError("Seule une affectation active ou déjà promue peut etre traitée.")
        if getattr(source, "academic_year_id", None) == target_year_id:
            raise ValueError("L annee cible doit etre differente de l annee source.")
        source_enrollment = self._enrollments.find_active_by_student(
            source.student_id, tenant_id, source.academic_year_id,
        )
        if (
            source_enrollment is None
            or source_enrollment.academic_class_id != source.academic_class_id
        ):
            raise ValueError(
                "L'inscription et l'affectation source doivent être actives et cohérentes."
            )
        review = self._annual_reviews.require_validated(
            tenant_id, annual_review_id, source.student_id, source.academic_year_id,
        )
        if review.decision is not DeliberationDecision.ADMITTED:
            raise ValueError("La décision annuelle ne permet pas ce passage.")
        year = self._years.find_by_id(target_year_id, tenant_id)
        if year is None or year.status is not AcademicYearStatus.ACTIVE:
            raise ValueError("L annee cible doit etre active.")
        source_year = self._years.find_by_id(source.academic_year_id, tenant_id)
        if source_year is None or year.start_date <= source_year.start_date:
            raise ValueError("L’année cible doit être ultérieure à l’année source.")
        target_class = self._classes.find_by_id(target_class_id, tenant_id)
        if target_class is None:
            raise ValueError("Classe cible introuvable dans cet etablissement.")
        if not target_class.active:
            raise ValueError("La classe cible est inactive.")
        active_class_options = tuple(
            option for option in self._class_options.list_by_class(target_class_id, tenant_id)
            if option.active
        )
        if target_option_id is None and active_class_options:
            raise ValueError("Une option scolaire cible doit être choisie pour cette classe.")
        if target_option_id is not None:
            option = self._options.find_by_id(target_option_id, tenant_id)
            class_option = self._class_options.find_by_class_and_option(
                target_class_id, target_option_id, tenant_id,
            )
            if option is None or not option.active or class_option is None or not class_option.active:
                raise ValueError("L'option cible doit être active et associée à la classe cible.")
        now = datetime.now(timezone.utc)
        enrollment = Enrollment(
            id=uuid4(), tenant_id=tenant_id, student_id=source.student_id,
            academic_year_id=target_year_id, academic_class_id=target_class_id,
            enrollment_date=date.today(),
        )
        assignment = StudentAssignment(
            id=uuid4(), tenant_id=tenant_id, student_id=source.student_id,
            academic_year_id=target_year_id, academic_class_id=target_class_id,
            academic_option_id=target_option_id, status=StudentAssignmentStatus.ACTIVE,
            created_by=actor_id, created_at=now, updated_at=now,
        )
        try:
            _, promoted_assignment = self._enrollments.promote_with_assignment_atomically(
                source_enrollment, source, enrollment, assignment,
                annual_review_id, actor_id, now,
            )
        except EnrollmentConflictError as exc:
            raise ValueError(str(exc)) from exc
        return promoted_assignment
