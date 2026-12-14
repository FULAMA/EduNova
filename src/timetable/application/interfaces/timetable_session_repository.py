from abc import ABC, abstractmethod
from datetime import date, datetime
from uuid import UUID

from src.timetable.application.dto.timetable_class_option import TimetableClassOption
from src.timetable.domain.entities.timetable_session import TimetableSession


class TimetableSessionRepository(ABC):
    @abstractmethod
    def create_draft(self, session: TimetableSession) -> TimetableSession:
        ...

    @abstractmethod
    def find_by_id(self, tenant_id: UUID, session_id: UUID) -> TimetableSession | None:
        ...

    @abstractmethod
    def list_sessions(
        self,
        tenant_id: UUID,
        date_from: date | None = None,
        date_to: date | None = None,
        academic_class_id: UUID | None = None,
        teacher_user_id: UUID | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[TimetableSession, ...]:
        ...

    @abstractmethod
    def list_class_options(
        self, tenant_id: UUID, academic_class_id: UUID
    ) -> tuple[TimetableClassOption, ...]:
        ...

    @abstractmethod
    def publish(
        self, tenant_id: UUID, session_id: UUID, actor_id: UUID, occurred_at: datetime
    ) -> tuple[TimetableSession | None, tuple[str, ...]]:
        """Atomically publishes a draft, or returns the conflicting session IDs."""
        ...
