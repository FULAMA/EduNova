from abc import ABC, abstractmethod
from datetime import datetime
from uuid import UUID

from src.identity.domain.entities.student_account_invitation import (
    StudentAccountInvitation,
)


class StudentAccountInvitationRepository(ABC):
    @abstractmethod
    def is_pending(self, token: str, now: datetime) -> bool:
        raise NotImplementedError

    @abstractmethod
    def find_active_enrollment_id(
        self, tenant_id: UUID, student_id: UUID
    ) -> UUID | None:
        raise NotImplementedError

    @abstractmethod
    def issue(self, invitation: StudentAccountInvitation, now: datetime) -> None:
        raise NotImplementedError

    def consume(
        self, tenant_id: UUID, token: str, user_id: UUID, now: datetime
    ) -> UUID:
        raise NotImplementedError

    @abstractmethod
    def activate_account(
        self,
        token: str,
        email: str,
        user_id: UUID,
        password_hash: str,
        *,
        create_user: bool,
        now: datetime,
    ) -> UUID:
        """Atomically create or attach the student account and consume its invite."""
        raise NotImplementedError

    @abstractmethod
    def find_current(
        self, tenant_id: UUID, student_id: UUID, now: datetime
    ) -> StudentAccountInvitation | None:
        raise NotImplementedError

    @abstractmethod
    def revoke_pending(
        self, tenant_id: UUID, student_id: UUID, now: datetime
    ) -> bool:
        raise NotImplementedError

    @abstractmethod
    def has_active_account(self, tenant_id: UUID, student_id: UUID) -> bool:
        raise NotImplementedError

    @abstractmethod
    def linked_login_identifier(
        self, tenant_id: UUID, student_id: UUID
    ) -> str | None:
        raise NotImplementedError
