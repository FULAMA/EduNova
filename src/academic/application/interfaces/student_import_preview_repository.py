from abc import ABC, abstractmethod
from uuid import UUID


class StudentImportPreviewRepository(ABC):
    @abstractmethod
    def create(
        self,
        tenant_id: UUID,
        actor_id: UUID,
        rows: list[dict],
    ) -> str:
        raise NotImplementedError

    @abstractmethod
    def consume(
        self,
        preview_id: UUID,
        tenant_id: UUID,
        actor_id: UUID,
    ) -> tuple[dict, ...]:
        raise NotImplementedError
