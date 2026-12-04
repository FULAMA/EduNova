from datetime import date
from uuid import uuid4

import pytest

from src.academic.domain.entities.enrollment import (
    Enrollment,
    EnrollmentStatus,
)


def make_enrollment() -> Enrollment:
    return Enrollment(
        id=uuid4(),
        tenant_id=uuid4(),
        student_id=uuid4(),
        academic_year_id=uuid4(),
        academic_class_id=uuid4(),
        enrollment_date=date(2026, 9, 1),
        status=EnrollmentStatus.ACTIVE,
    )


def test_transfer_creates_a_distinct_active_enrollment() -> None:
    current = make_enrollment()
    new_class_id = uuid4()

    transferred = current.transfer(
        new_class_id,
        end_date=date(2026, 10, 1),
        reason="Changement d'option",
    )

    assert transferred.id != current.id
    assert transferred.academic_class_id == new_class_id
    assert transferred.status is EnrollmentStatus.ACTIVE
    assert transferred.previous_class == str(current.academic_class_id)
    assert transferred.transfer_reason == "Changement d'option"


def test_close_as_transferred_preserves_the_old_enrollment() -> None:
    current = make_enrollment()

    closed = current.close_as_transferred(
        end_date=date(2026, 10, 1),
        reason="Transfert inter-etablissements",
        new_establishment="Ecole Saint-Paul",
    )

    assert closed.id == current.id
    assert closed.status is EnrollmentStatus.TRANSFERRED
    assert closed.end_date == date(2026, 10, 1)
    assert closed.previous_establishment == "Ecole Saint-Paul"
    assert closed.transfer_reason == "Transfert inter-etablissements"


def test_transfer_rejects_a_date_before_enrollment() -> None:
    current = make_enrollment()

    with pytest.raises(ValueError, match="ne peut pas preceder"):
        current.transfer(
            uuid4(),
            end_date=date(2026, 8, 31),
        )


def test_close_as_transferred_requires_an_active_enrollment() -> None:
    current = make_enrollment().withdraw(date(2026, 10, 1))

    with pytest.raises(ValueError, match="actives"):
        current.close_as_transferred(date(2026, 10, 2))
