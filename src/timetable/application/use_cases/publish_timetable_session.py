from datetime import datetime, timezone
from uuid import UUID

from src.timetable.application.interfaces.timetable_session_repository import (
    TimetableSessionRepository,
)
from src.timetable.domain.entities.timetable_session import TimetableSession


class TimetableSessionConflictError(ValueError):
    def __init__(self, session_ids: tuple[str, ...]):
        self.session_ids = session_ids
        super().__init__("Publication impossible : un conflit de classe, d'enseignant ou de salle existe.")


class PublishTimetableSession:
    def __init__(self, repository: TimetableSessionRepository):
        self._repository = repository

    def execute(
        self, tenant_id: UUID, session_id: UUID, actor_id: UUID
    ) -> TimetableSession:
        published, conflicts = self._repository.publish(
            tenant_id, session_id, actor_id, datetime.now(timezone.utc)
        )
        if conflicts:
            raise TimetableSessionConflictError(conflicts)
        if published is None:
            raise ValueError("La séance n'a pas pu être publiée.")
        return published
