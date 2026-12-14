from uuid import UUID

from src.timetable.application.dto.timetable_class_option import TimetableClassOption
from src.timetable.application.interfaces.timetable_session_repository import TimetableSessionRepository


class ListTimetableClassOptions:
    def __init__(self, repository: TimetableSessionRepository):
        self._repository = repository

    def execute(self, tenant_id: UUID, academic_class_id: UUID) -> tuple[TimetableClassOption, ...]:
        return self._repository.list_class_options(tenant_id, academic_class_id)
