from datetime import date
from types import SimpleNamespace
from uuid import uuid4

import pytest

from src.academic.application.use_cases.apply_student_promotion import ApplyStudentPromotion
from src.academic.application.exceptions.enrollment_conflict import EnrollmentConflictError
from src.academic.domain.entities.enrollment import Enrollment
from src.academic.domain.entities.academic_year import AcademicYearStatus
from src.academic.domain.entities.deliberation import DeliberationDecision
from src.academic.domain.entities.student_assignment import StudentAssignmentStatus


def promotion_fixture(*, target_active=True, existing_class=None, target_start=None):
    tenant, student, source_year, target_year, target_class = (uuid4() for _ in range(5))
    source = SimpleNamespace(
        id=uuid4(), tenant_id=tenant, student_id=student,
        academic_year_id=source_year, academic_class_id=uuid4(),
        academic_option_id=None, status=StudentAssignmentStatus.ACTIVE,
        closed_at=None,
    )
    source_enrollment = Enrollment(
        uuid4(), tenant, student, source_year, source.academic_class_id,
        date(2025, 9, 1),
    )
    years = {
        source_year: SimpleNamespace(start_date=date(2025, 9, 1), status=AcademicYearStatus.CLOSED),
        target_year: SimpleNamespace(start_date=target_start or date(2026, 9, 1), status=AcademicYearStatus.ACTIVE),
    }
    existing = [] if existing_class is None else [SimpleNamespace(
        academic_year_id=target_year, academic_class_id=existing_class,
        status=StudentAssignmentStatus.ACTIVE,
    )]
    assignments = SimpleNamespace(
        find_by_id=lambda *_: source,
    )
    def promote(_source_enrollment, _source_assignment, target_enrollment, target, *_):
        if existing_class is not None:
            raise EnrollmentConflictError("Une inscription cible existe dans une autre classe.")
        return target_enrollment, target

    enrollments = SimpleNamespace(
        find_active_by_student=lambda *_: source_enrollment,
        promote_with_assignment_atomically=promote,
    )
    reviews = SimpleNamespace(require_validated=lambda *_: SimpleNamespace(
        decision=DeliberationDecision.ADMITTED,
    ))
    classes = SimpleNamespace(find_by_id=lambda class_id, _: SimpleNamespace(
        active=target_active,
    ))
    use_case = ApplyStudentPromotion(
        assignments, enrollments,
        SimpleNamespace(find_by_id=lambda year, _: years.get(year)),
        classes, reviews,
        SimpleNamespace(find_by_id=lambda *_: None),
        SimpleNamespace(list_by_class=lambda *_: (), find_by_class_and_option=lambda *_: None),
    )
    return lambda: use_case.execute(tenant, source.id, uuid4(), target_year, target_class, uuid4())


@pytest.mark.parametrize(
    ("options", "message"),
    [
        ({"target_active": False}, "inactive"),
        ({"existing_class": "different-class"}, "autre classe"),
        ({"target_start": date(2024, 9, 1)}, "ultérieure"),
    ],
)
def test_promotion_rejects_inconsistent_destination_or_source(options, message):
    with pytest.raises(ValueError, match=message):
        promotion_fixture(**options)()
