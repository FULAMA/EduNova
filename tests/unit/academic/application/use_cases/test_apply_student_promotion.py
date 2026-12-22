from datetime import date, datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest

from src.academic.application.use_cases.apply_student_promotion import ApplyStudentPromotion
from src.academic.domain.entities.enrollment import Enrollment
from src.academic.domain.entities.academic_year import AcademicYearStatus
from src.academic.domain.entities.deliberation import DeliberationDecision
from src.academic.domain.entities.student_assignment import (
    StudentAssignment,
    StudentAssignmentStatus,
)


TENANT_ID = uuid4()
ACTOR_ID = uuid4()


class FakeAssignments:
    def __init__(self, source):
        self.source = source
        self.items = [source]

    def find_by_id(self, assignment_id, tenant_id):
        return self.source if tenant_id == TENANT_ID and assignment_id == self.source.id else None

    def list_by_student(self, student_id, tenant_id):
        return self.items if tenant_id == TENANT_ID else []

    def save_active(self, assignment):
        self.items.append(assignment)
        return assignment


class FakeEnrollments:
    def __init__(self, source):
        self.source = source
        self.promotions = []

    def find_active_by_student(self, student_id, tenant_id, academic_year_id):
        if (tenant_id == TENANT_ID and student_id == self.source.student_id
                and academic_year_id == self.source.academic_year_id):
            return self.source
        return None

    def promote_with_assignment_atomically(
        self, source_enrollment, source_assignment, target_enrollment,
        target_assignment, annual_review_id, actor_id, occurred_at,
    ):
        self.promotions.append((target_enrollment, target_assignment, annual_review_id, actor_id))
        return target_enrollment, target_assignment


class FakeAnnualReviews:
    def __init__(self, review=None, error=None):
        self.review = review or SimpleNamespace(decision=DeliberationDecision.ADMITTED)
        self.error = error
        self.calls = []

    def require_validated(self, tenant_id, review_id, student_id, year_id):
        self.calls.append((tenant_id, review_id, student_id, year_id))
        if self.error:
            raise ValueError(self.error)
        return self.review


def promotion_fixture(*, decision=DeliberationDecision.ADMITTED, target_active=True,
                      target_option_id=None, class_options=()):
    source_year_id, target_year_id = uuid4(), uuid4()
    student_id, source_id, review_id = uuid4(), uuid4(), uuid4()
    now = datetime.now(timezone.utc)
    source = StudentAssignment(
        source_id, TENANT_ID, student_id, source_year_id, uuid4(), None,
        StudentAssignmentStatus.ACTIVE, ACTOR_ID, now, now,
    )
    source_enrollment = Enrollment(
        uuid4(), TENANT_ID, student_id, source_year_id, source.academic_class_id,
        date(2025, 9, 1),
    )
    assignments = FakeAssignments(source)
    enrollments = FakeEnrollments(source_enrollment)
    reviews = FakeAnnualReviews(SimpleNamespace(decision=decision))
    years = SimpleNamespace(find_by_id=lambda year_id, tenant_id: {
        source_year_id: SimpleNamespace(start_date=date(2025, 9, 1)),
        target_year_id: SimpleNamespace(
            status=AcademicYearStatus.ACTIVE,
            start_date=date(2026, 9, 1),
        ),
    }.get(year_id) if tenant_id == TENANT_ID else None)
    classes = SimpleNamespace(find_by_id=lambda class_id, tenant_id: (
        SimpleNamespace(active=target_active) if tenant_id == TENANT_ID else None
    ))
    options = SimpleNamespace(find_by_id=lambda option_id, tenant_id: (
        SimpleNamespace(active=True) if tenant_id == TENANT_ID and option_id == target_option_id else None
    ))
    class_option_repo = SimpleNamespace(
        list_by_class=lambda class_id, tenant_id: class_options if tenant_id == TENANT_ID else (),
        find_by_class_and_option=lambda class_id, option_id, tenant_id: (
            next((item for item in class_options if item.academic_option_id == option_id and item.active), None)
            if tenant_id == TENANT_ID else None
        ),
    )
    use_case = ApplyStudentPromotion(
        assignments, enrollments, years, classes, reviews, options, class_option_repo,
    )
    return use_case, assignments, enrollments, reviews, source, source_year_id, target_year_id, review_id


def test_promotion_requires_a_validated_admitted_annual_review():
    use_case, _, enrollments, reviews, source, source_year_id, target_year_id, review_id = promotion_fixture()

    promoted = use_case.execute(
        TENANT_ID, source.id, review_id, target_year_id, uuid4(), ACTOR_ID,
    )

    assert promoted.status is StudentAssignmentStatus.ACTIVE
    assert promoted.student_id == source.student_id
    assert promoted.academic_year_id == target_year_id
    assert len(enrollments.promotions) == 1
    assert enrollments.promotions[0][0].academic_year_id == target_year_id
    assert enrollments.promotions[0][0].academic_class_id == promoted.academic_class_id
    assert reviews.calls == [(TENANT_ID, review_id, source.student_id, source_year_id)]


def test_promotion_rejects_a_non_admission_annual_decision():
    use_case, _, _, _, source, _, target_year_id, review_id = promotion_fixture(
        decision=DeliberationDecision.FAILED,
    )

    with pytest.raises(ValueError, match="ne permet pas"):
        use_case.execute(TENANT_ID, source.id, review_id, target_year_id, uuid4(), ACTOR_ID)


def test_promotion_rejects_an_inactive_target_class():
    use_case, _, _, _, source, _, target_year_id, review_id = promotion_fixture(target_active=False)

    with pytest.raises(ValueError, match="inactive"):
        use_case.execute(TENANT_ID, source.id, review_id, target_year_id, uuid4(), ACTOR_ID)


def test_promotion_rejects_a_stale_annual_review():
    use_case, _, _, _, source, _, target_year_id, _ = promotion_fixture()
    use_case._annual_reviews = FakeAnnualReviews(error="Préparez une nouvelle décision annuelle.")

    with pytest.raises(ValueError, match="nouvelle décision"):
        use_case.execute(TENANT_ID, source.id, uuid4(), target_year_id, uuid4(), ACTOR_ID)


def test_promotion_requires_target_option_when_target_class_has_options():
    use_case, _, _, _, source, _, target_year_id, review_id = promotion_fixture(
        class_options=(SimpleNamespace(academic_option_id=uuid4(), active=True),),
    )

    with pytest.raises(ValueError, match="option scolaire cible doit être choisie"):
        use_case.execute(TENANT_ID, source.id, review_id, target_year_id, uuid4(), ACTOR_ID)


def test_promotion_preserves_explicitly_validated_target_option():
    option_id = uuid4()
    class_option = SimpleNamespace(academic_option_id=option_id, active=True)
    use_case, _, enrollments, _, source, _, target_year_id, review_id = promotion_fixture(
        target_option_id=option_id, class_options=(class_option,),
    )

    result = use_case.execute(
        TENANT_ID, source.id, review_id, target_year_id, uuid4(), ACTOR_ID, option_id,
    )

    assert result.academic_option_id == option_id
    assert enrollments.promotions[0][1].academic_option_id == option_id
