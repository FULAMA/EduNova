from abc import ABC, abstractmethod
from uuid import UUID

from src.identity.domain.entities.student_guardian import StudentGuardian


class StudentGuardianRepository(ABC):
    @abstractmethod
    def list_by_student(self, tenant_id: UUID, student_id: UUID) -> tuple[StudentGuardian, ...]:
        raise NotImplementedError

    @abstractmethod
    def create_link(
        self, tenant_id: UUID, student_id: UUID, full_name: str, phone: str | None,
        email: str | None, relationship_type: str, is_emergency_contact: bool,
        can_pick_up: bool, actor_id: UUID, guardian_id: UUID | None = None,
    ) -> StudentGuardian:
        raise NotImplementedError

    @abstractmethod
    def update_contact(
        self, tenant_id: UUID, student_id: UUID, relationship_id: UUID,
        full_name: str, phone: str | None, email: str | None, actor_id: UUID,
    ) -> StudentGuardian:
        raise NotImplementedError

    @abstractmethod
    def end_link(
        self, tenant_id: UUID, student_id: UUID, relationship_id: UUID, actor_id: UUID,
    ) -> None:
        raise NotImplementedError
