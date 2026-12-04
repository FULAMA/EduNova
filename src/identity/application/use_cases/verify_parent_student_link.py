from datetime import datetime, timezone
from uuid import UUID

from src.identity.application.interfaces.parent_student_link_repository import ParentStudentLinkRepository
from src.identity.domain.entities.parent_student_link import ParentStudentLink


class VerifyParentStudentLink:
    def __init__(self, repository: ParentStudentLinkRepository):
        self._repository = repository

    def execute(self, tenant_id: UUID, parent_user_id: UUID, student_id: UUID, actor_id: UUID) -> ParentStudentLink:
        return self._repository.verify(
            tenant_id,
            parent_user_id,
            student_id,
            actor_id,
            datetime.now(timezone.utc),
        )
