from abc import ABC, abstractmethod
from uuid import UUID

from src.communications.domain.entities.announcement import Announcement, AnnouncementAudience


class AnnouncementRepository(ABC):
    @abstractmethod
    def save(self, announcement: Announcement) -> Announcement:
        raise NotImplementedError

    @abstractmethod
    def find_by_id(self, tenant_id: UUID, announcement_id: UUID) -> Announcement | None:
        raise NotImplementedError

    @abstractmethod
    def list_by_tenant(self, tenant_id: UUID) -> tuple[Announcement, ...]:
        raise NotImplementedError

    @abstractmethod
    def list_published_for_audiences(
        self, tenant_id: UUID, audiences: tuple[AnnouncementAudience, ...]
    ) -> tuple[Announcement, ...]:
        raise NotImplementedError
