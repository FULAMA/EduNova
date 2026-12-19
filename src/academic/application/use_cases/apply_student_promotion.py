from uuid import UUID, uuid4
from datetime import datetime, timezone

from src.academic.application.interfaces.academic_class_repository import AcademicClassRepository
from src.academic.application.use_cases.manage_annual_reviews import ManageAnnualReviews
from src.academic.application.interfaces.academic_year_repository import AcademicYearRepository
from src.academic.application.interfaces.student_assignment_repository import StudentAssignmentRepository
from src.academic.domain.entities.academic_year import AcademicYearStatus
from src.academic.domain.entities.deliberation import DeliberationDecision
from src.academic.domain.entities.student_assignment import StudentAssignment, StudentAssignmentStatus


class ApplyStudentPromotion:
    def __init__(
        self,
        assignments: StudentAssignmentRepository,
        years: AcademicYearRepository,
        classes: AcademicClassRepository,
        annual_reviews: ManageAnnualReviews,
    ):
        self._assignments = assignments
        self._years = years
        self._classes = classes
        self._annual_reviews = annual_reviews

    def execute(
        self, tenant_id: UUID, source_assignment_id: UUID, annual_review_id: UUID,
        target_year_id: UUID, target_class_id: UUID, actor_id: UUID,
    ) -> StudentAssignment:
        source = self._assignments.find_by_id(source_assignment_id, tenant_id)
        if source is None:
            raise ValueError("Affectation source introuvable.")
        if source.status is not StudentAssignmentStatus.ACTIVE:
            raise ValueError("Seule une affectation active peut etre promue.")
        if getattr(source, "academic_year_id", None) == target_year_id:
            raise ValueError("L annee cible doit etre differente de l annee source.")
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
        existing = [item for item in self._assignments.list_by_student(source.student_id, tenant_id) if item.academic_year_id == target_year_id and item.status is StudentAssignmentStatus.ACTIVE]
        if existing:
            if existing[0].academic_class_id != target_class_id:
                raise ValueError("Une affectation existe déjà dans une autre classe pour cette année.")
            return existing[0]
        now = datetime.now(timezone.utc)
        assignment = StudentAssignment(uuid4(), tenant_id, source.student_id, target_year_id, target_class_id, None, StudentAssignmentStatus.DRAFT, actor_id, now, now)
        save_active = getattr(self._assignments, "save_active", None)
        if save_active is not None:
            return save_active(assignment.activate())
        self._assignments.save(assignment)
        return self._assignments.update(assignment.activate(), StudentAssignmentStatus.DRAFT.value)
