from datetime import date, datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest

from src.academic.application.use_cases.apply_student_promotion import ApplyStudentPromotion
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


def promotion_fixture(*, decision=DeliberationDecision.ADMITTED, target_active=True):
    source_year_id, target_year_id = uuid4(), uuid4()
    student_id, source_id, review_id = uuid4(), uuid4(), uuid4()
    now = datetime.now(timezone.utc)
    source = StudentAssignment(
        source_id, TENANT_ID, student_id, source_year_id, uuid4(), None,
        StudentAssignmentStatus.ACTIVE, ACTOR_ID, now, now,
    )
    assignments = FakeAssignments(source)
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
    use_case = ApplyStudentPromotion(assignments, years, classes, reviews)
    return use_case, assignments, reviews, source, source_year_id, target_year_id, review_id


def test_promotion_requires_a_validated_admitted_annual_review():
    use_case, _, reviews, source, source_year_id, target_year_id, review_id = promotion_fixture()

    promoted = use_case.execute(
        TENANT_ID, source.id, review_id, target_year_id, uuid4(), ACTOR_ID,
    )

    assert promoted.status is StudentAssignmentStatus.ACTIVE
    assert promoted.student_id == source.student_id
    assert promoted.academic_year_id == target_year_id
    assert reviews.calls == [(TENANT_ID, review_id, source.student_id, source_year_id)]


def test_promotion_rejects_a_non_admission_annual_decision():
    use_case, _, _, source, _, target_year_id, review_id = promotion_fixture(
        decision=DeliberationDecision.FAILED,
    )

    with pytest.raises(ValueError, match="ne permet pas"):
        use_case.execute(TENANT_ID, source.id, review_id, target_year_id, uuid4(), ACTOR_ID)


def test_promotion_rejects_an_inactive_target_class():
    use_case, _, _, source, _, target_year_id, review_id = promotion_fixture(target_active=False)

    with pytest.raises(ValueError, match="inactive"):
        use_case.execute(TENANT_ID, source.id, review_id, target_year_id, uuid4(), ACTOR_ID)


def test_promotion_rejects_a_stale_annual_review():
    use_case, _, _, source, _, target_year_id, _ = promotion_fixture()
    use_case._annual_reviews = FakeAnnualReviews(error="Préparez une nouvelle décision annuelle.")

    with pytest.raises(ValueError, match="nouvelle décision"):
        use_case.execute(TENANT_ID, source.id, uuid4(), target_year_id, uuid4(), ACTOR_ID)
