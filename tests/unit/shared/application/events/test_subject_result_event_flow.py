from datetime import datetime, timezone
from uuid import UUID, uuid4

from src.academic.application.dto.add_subject_result_request import AddSubjectResultRequest
from src.academic.application.interfaces.student_academic_record_repository import StudentAcademicRecordRepository
from src.academic.application.use_cases.add_subject_result import AddSubjectResult
from src.academic.domain.entities.student_academic_record import StudentAcademicRecord
from src.academic.domain.events.subject_result_added import SubjectResultAdded
from src.shared.domain.events.domain_event import DomainEvent
from src.shared.application.events.in_memory_event_dispatcher import InMemoryEventDispatcher
from tests.support.academic_eligibility import eligible_result_repositories


class FakeAcademicRecordRepository(StudentAcademicRecordRepository):
    def __init__(self) -> None:
        self.records: dict[tuple[UUID, UUID, UUID], StudentAcademicRecord] = {}
        self.events: list[DomainEvent] = []

    def save(self, record, *, expected_version=None, operation="SAVE", actor_id=None, reason=None, events=()):
        key = (record.tenant_id, record.student_id, record.academic_period_id)
        self.records[key] = record
        self.events.extend(events)

    def find_by_student(self, student_id, tenant_id):
        return next((item for item in self.records.values()
                     if item.student_id == student_id and item.tenant_id == tenant_id), None)

    def find_by_student_and_period(self, student_id, academic_period_id, tenant_id):
        return self.records.get((tenant_id, student_id, academic_period_id))


def create_record() -> StudentAcademicRecord:
    return StudentAcademicRecord(
        tenant_id=uuid4(), student_id=uuid4(), academic_period_id=uuid4(),
        subject_results=(), general_average=0, failed_subjects=0,
        credits_obtained=0, total_credits=30,
    )


def test_subject_result_event_is_staged_with_the_aggregate_write():
    repository = FakeAcademicRecordRepository()
    record = create_record()
    repository.save(record)
    subject_id = uuid4()
    use_case = AddSubjectResult(repository, **eligible_result_repositories([subject_id]))

    response = use_case.execute(AddSubjectResultRequest(
        tenant_id=record.tenant_id, student_id=record.student_id,
        academic_period_id=record.academic_period_id, subject_id=subject_id,
        average=15.0, coefficient=2.0,
    ))

    assert response.subject_id == subject_id
    assert len(repository.events) == 1
    event = repository.events[0]
    assert isinstance(event, SubjectResultAdded)
    assert event.tenant_id == record.tenant_id
    assert event.student_id == record.student_id
    assert event.academic_period_id == record.academic_period_id
    assert event.subject_id == subject_id
    assert event.average == 15.0
    assert event.coefficient == 2.0
    assert event.record_version == 2


def test_in_memory_dispatcher_without_handlers_remains_a_noop():
    dispatcher = InMemoryEventDispatcher()
    dispatcher.dispatch(SubjectResultAdded.create(
        occurred_at=datetime.now(timezone.utc), tenant_id=uuid4(), student_id=uuid4(),
        academic_period_id=uuid4(), subject_id=uuid4(), average=15.0,
        coefficient=2.0, record_version=2,
    ))
