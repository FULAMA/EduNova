from uuid import UUID, uuid4
import dataclasses
from datetime import datetime
import json

import pytest

from src.academic.application.use_cases.prepare_deliberation import PrepareDeliberation
from src.academic.domain.entities.deliberation import Deliberation, DeliberationStatus
from src.academic.domain.entities.student_academic_record import (
    AcademicRecordStatus,
    StudentAcademicRecord,
)
from src.academic.domain.value_objects.subject_result import SubjectResult


TENANT_ID = UUID("00000000-0000-0000-0000-000000000001")


class FakeRecordRepository:
    def __init__(self, record):
        self.record = record

    def find_by_student_and_period(self, student_id, academic_period_id, tenant_id):
        if tenant_id != TENANT_ID:
            return None
        return self.record


class FakeDeliberationRepository:
    def __init__(self):
        self.saved: list[Deliberation] = []

    def save(self, deliberation):
        persisted = (
            dataclasses.replace(deliberation, id=uuid4())
            if deliberation.id is None
            else deliberation
        )
        self.saved.append(persisted)
        return persisted

    def find_for_record(self, tenant_id, student_id, academic_period_id, record_version):
        for deliberation in reversed(self.saved):
            if (
                deliberation.tenant_id == tenant_id
                and deliberation.student_id == student_id
                and deliberation.academic_period_id == academic_period_id
                and deliberation.record_version == record_version
            ):
                return deliberation
        return None


def make_record(status=AcademicRecordStatus.VALIDATED, credits_obtained=0):
    return StudentAcademicRecord(
        tenant_id=TENANT_ID,
        student_id=uuid4(),
        academic_period_id=uuid4(),
        subject_results=(),
        general_average=12,
        failed_subjects=0,
        credits_obtained=credits_obtained,
        total_credits=30,
        status=status,
        version=3,
    )


def test_prepare_deliberation_uses_validated_record_and_captures_version():
    record = make_record()
    result = PrepareDeliberation(FakeRecordRepository(record)).execute(
        TENANT_ID, record.student_id, record.academic_period_id
    )

    assert result.decision.value == "ADMITTED"
    assert result.record_version == 3
    assert result.tenant_id == TENANT_ID


def test_prepare_deliberation_rejects_empty_validated_record():
    record = make_record()
    record = dataclasses.replace(record, general_average=0.0)
    with pytest.raises(ValueError, match="aucun résultat de matière"):
        PrepareDeliberation(FakeRecordRepository(record)).execute(
            TENANT_ID, record.student_id, record.academic_period_id
        )


def test_prepare_deliberation_rejects_draft_record():
    record = make_record(AcademicRecordStatus.DRAFT)

    with pytest.raises(ValueError, match="valide"):
        PrepareDeliberation(FakeRecordRepository(record)).execute(
            TENANT_ID, record.student_id, record.academic_period_id
        )


def test_prepare_deliberation_recomputes_aggregates_from_subject_results():
    record = StudentAcademicRecord(
        tenant_id=TENANT_ID,
        student_id=uuid4(),
        academic_period_id=uuid4(),
        subject_results=(
            SubjectResult(uuid4(), 14.0, 1.0),
            SubjectResult(uuid4(), 8.0, 1.0),
        ),
        general_average=20.0,
        failed_subjects=99,
        credits_obtained=0.0,
        total_credits=30.0,
        status=AcademicRecordStatus.VALIDATED,
        version=3,
    )

    result = PrepareDeliberation(FakeRecordRepository(record)).execute(
        TENANT_ID, record.student_id, record.academic_period_id
    )

    assert result.average == 11.0
    assert result.failed_subjects == 0


def test_prepare_deliberation_does_not_use_credits_for_the_decision():
    record_without_credits = make_record(credits_obtained=0)
    record_with_credits = make_record(credits_obtained=30)

    without_credits = PrepareDeliberation(
        FakeRecordRepository(record_without_credits)
    ).execute(
        TENANT_ID,
        record_without_credits.student_id,
        record_without_credits.academic_period_id,
    )
    with_credits = PrepareDeliberation(
        FakeRecordRepository(record_with_credits)
    ).execute(
        TENANT_ID,
        record_with_credits.student_id,
        record_with_credits.academic_period_id,
    )

    assert without_credits.decision == with_credits.decision


def test_prepare_deliberation_is_idempotent_for_same_record_version():
    record = make_record()
    deliberations = FakeDeliberationRepository()
    use_case = PrepareDeliberation(FakeRecordRepository(record), deliberations=deliberations)

    first = use_case.execute(TENANT_ID, record.student_id, record.academic_period_id)
    second = use_case.execute(TENANT_ID, record.student_id, record.academic_period_id)

    assert first.id == second.id
    assert len(deliberations.saved) == 1


def test_prepare_deliberation_creates_new_version_after_record_change():
    record = make_record()
    deliberations = FakeDeliberationRepository()
    use_case = PrepareDeliberation(FakeRecordRepository(record), deliberations=deliberations)

    first = use_case.execute(TENANT_ID, record.student_id, record.academic_period_id)

    updated_record = dataclasses.replace(
        record, version=4,
    )
    repo = FakeRecordRepository(updated_record)
    second = PrepareDeliberation(repo, deliberations=deliberations).execute(
        TENANT_ID, updated_record.student_id, updated_record.academic_period_id
    )

    assert first.id != second.id
    assert len(deliberations.saved) == 2


def test_prepare_deliberation_refuses_rejected_deliberation():
    record = make_record()
    deliberations = FakeDeliberationRepository()
    use_case = PrepareDeliberation(FakeRecordRepository(record), deliberations=deliberations)

    existing = use_case.execute(TENANT_ID, record.student_id, record.academic_period_id)
    rejected = dataclasses.replace(
        existing,
        status=DeliberationStatus.REJECTED,
        rejected_by=uuid4(),
        rejected_at=datetime.now(),
        rejection_reason="notes erronees",
    )
    deliberations.saved[-1] = rejected

    with pytest.raises(ValueError, match="rejetee"):
        use_case.execute(TENANT_ID, record.student_id, record.academic_period_id)


def test_prepare_deliberation_uses_immutable_record_policy_snapshot():
    record = dataclasses.replace(
        make_record(),
        general_average=55,
        grading_scale=100,
        policy_profile_id=uuid4(),
        policy_version=3,
        policy_snapshot_json=json.dumps({
            "source": "CONFIGURED", "evaluation_mode": "NUMERIC",
            "grading_scale": 100, "passing_average": 60,
            "minimum_subject_average": 40, "max_failed_subjects": 0,
            "rounding_precision": 1,
        }),
    )
    result = PrepareDeliberation(FakeRecordRepository(record)).execute(
        TENANT_ID, record.student_id, record.academic_period_id,
    )
    assert result.decision.value == "CONDITIONAL"
    assert result.grading_scale == 100
    assert result.policy_profile_id == record.policy_profile_id
    assert result.policy_version == 3
    assert result.policy_snapshot_json == record.policy_snapshot_json


def test_prepare_deliberation_rejects_unimplemented_competency_mode():
    record = dataclasses.replace(
        make_record(),
        policy_snapshot_json=json.dumps({"evaluation_mode": "COMPETENCY"}),
    )
    with pytest.raises(ValueError, match="compétences"):
        PrepareDeliberation(FakeRecordRepository(record)).execute(
            TENANT_ID, record.student_id, record.academic_period_id,
        )
