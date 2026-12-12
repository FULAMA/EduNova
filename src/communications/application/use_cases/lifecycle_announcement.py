from datetime import datetime, timezone
from uuid import UUID

from src.communications.application.interfaces.announcement_repository import AnnouncementRepository


class PublishAnnouncement:
    def __init__(self, announcement_repository: AnnouncementRepository):
        self._announcements = announcement_repository

    def execute(self, tenant_id: UUID, announcement_id: UUID, actor_id: UUID):
        announcement = self._announcements.find_by_id(tenant_id, announcement_id)
        if announcement is None:
            raise ValueError("Annonce introuvable dans cet établissement.")
        published = announcement.publish(actor_id, datetime.now(timezone.utc))
        return self._announcements.save(published)


class ArchiveAnnouncement:
    def __init__(self, announcement_repository: AnnouncementRepository):
        self._announcements = announcement_repository

    def execute(self, tenant_id: UUID, announcement_id: UUID, actor_id: UUID):
        announcement = self._announcements.find_by_id(tenant_id, announcement_id)
        if announcement is None:
            raise ValueError("Annonce introuvable dans cet établissement.")
        archived = announcement.archive(actor_id, datetime.now(timezone.utc))
        return self._announcements.save(archived)
