from datetime import date
from uuid import UUID

from src.timetable.application.interfaces.timetable_session_repository import (
    TimetableSessionRepository,
)
from src.timetable.domain.entities.timetable_session import TimetableSession


class ListTimetableSessions:
    def __init__(self, repository: TimetableSessionRepository):
        self._repository = repository

    def execute(
        self,
        tenant_id: UUID,
        date_from: date | None = None,
        date_to: date | None = None,
        academic_class_id: UUID | None = None,
        teacher_user_id: UUID | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[TimetableSession, ...]:
        if date_from is not None and date_to is not None and date_to < date_from:
            raise ValueError("date_to doit être supérieure ou égale à date_from.")
        if not 1 <= limit <= 200:
            raise ValueError("limit doit être compris entre 1 et 200.")
        if offset < 0:
            raise ValueError("offset ne peut pas être négatif.")
        return self._repository.list_sessions(
            tenant_id, date_from, date_to, academic_class_id, teacher_user_id, limit, offset
        )
