from src.academic.application.use_cases.add_subject_result import AddSubjectResult
from src.infrastructure.events.sqlite_outbox_dispatcher import SQLiteOutboxDispatcher
from src.infrastructure.persistence.database import SQLiteDatabase
from src.presentation.api.container import ApplicationContainer
from src.infrastructure.repositories.sqlite_student_academic_record_repository import SQLiteStudentAcademicRecordRepository


def test_container_wires_transactional_outbox_dispatcher_for_subject_events():
    container = ApplicationContainer(database=SQLiteDatabase(":memory:"))
    use_case = container.add_subject_result()

    assert isinstance(use_case, AddSubjectResult)
    assert isinstance(use_case._repository, SQLiteStudentAcademicRecordRepository)
    assert isinstance(container._integration_event_dispatcher, SQLiteOutboxDispatcher)
