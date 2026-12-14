from datetime import date, datetime, time, timezone
from uuid import UUID, uuid4

from src.timetable.application.interfaces.timetable_session_repository import (
    TimetableSessionRepository,
)
from src.timetable.domain.entities.timetable_session import (
    TimetableSession,
    TimetableSessionStatus,
)


class CreateTimetableSession:
    def __init__(self, repository: TimetableSessionRepository):
        self._repository = repository

    def execute(
        self,
        tenant_id: UUID,
        academic_class_id: UUID,
        subject_id: UUID,
        teacher_user_id: UUID,
        academic_year_id: UUID,
        session_date: date,
        starts_at: time,
        ends_at: time,
        room: str | None,
        actor_id: UUID,
        academic_option_id: UUID | None = None,
    ) -> TimetableSession:
        now = datetime.now(timezone.utc)
        session = TimetableSession(
            id=uuid4(),
            tenant_id=tenant_id,
            academic_class_id=academic_class_id,
            subject_id=subject_id,
            teacher_user_id=teacher_user_id,
            academic_year_id=academic_year_id,
            session_date=session_date,
            starts_at=starts_at,
            ends_at=ends_at,
            room=room,
            status=TimetableSessionStatus.DRAFT,
            created_by=actor_id,
            created_at=now,
            updated_at=now,
            academic_option_id=academic_option_id,
        )
        return self._repository.create_draft(session)
