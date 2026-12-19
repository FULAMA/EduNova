from abc import ABC, abstractmethod
from uuid import UUID


class GuardianAccountInvitationRepository(ABC):
    @abstractmethod
    def issue(
        self, tenant_id: UUID, student_id: UUID, relationship_id: UUID, actor_id: UUID
    ) -> dict:
        raise NotImplementedError

    @abstractmethod
    def consume(self, tenant_id: UUID, token: str, parent_user_id: UUID) -> dict:
        raise NotImplementedError

    @abstractmethod
    def revoke(
        self, tenant_id: UUID, student_id: UUID, relationship_id: UUID
    ) -> bool:
        raise NotImplementedError
