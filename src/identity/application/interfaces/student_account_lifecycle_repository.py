from abc import ABC, abstractmethod
from datetime import datetime
from uuid import UUID


class StudentAccountLifecycleRepository(ABC):
    @abstractmethod
    def issue(self, tenant_id: UUID, student_id: UUID, admin_id: UUID, token_hash: str, expires_at: datetime) -> None: ...

    @abstractmethod
    def status(self, tenant_id: UUID, student_id: UUID) -> dict | None: ...

    @abstractmethod
    def revoke(self, tenant_id: UUID, student_id: UUID, revoked_at: datetime) -> bool: ...

    @abstractmethod
    def ensure_valid(self, token_hash: str, now: datetime) -> None: ...

    @abstractmethod
    def activate(self, token_hash: str, password_hash: str, now: datetime) -> str: ...
