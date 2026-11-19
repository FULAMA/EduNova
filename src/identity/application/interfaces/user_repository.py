from abc import ABC, abstractmethod
from uuid import UUID

from src.identity.domain.entities.user import User


class UserRepository(ABC):

    @abstractmethod
    def save(self, user: User) -> None:
        pass

    @abstractmethod
    def find_by_id(self, user_id: UUID) -> User | None:
        pass

    @abstractmethod
    def find_by_email(self, email: str) -> User | None:
        pass

    def find_by_login_identifier(self, identifier: str) -> User | None:
        """Look up a school-issued identifier without email semantics."""
        return None
