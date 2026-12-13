from datetime import datetime, timezone
from uuid import UUID, uuid4

from src.communications.application.interfaces.announcement_repository import AnnouncementRepository
from src.communications.domain.entities.announcement import (
    Announcement,
    AnnouncementAudience,
    AnnouncementStatus,
)


class CreateAnnouncement:
    def __init__(self, announcement_repository: AnnouncementRepository):
        self._announcements = announcement_repository

    def execute(self, tenant_id: UUID, title: str, body: str,
                audience: AnnouncementAudience, author_id: UUID) -> Announcement:
        announcement = Announcement(
            id=uuid4(),
            tenant_id=tenant_id,
            title=title,
            body=body,
            audience=audience,
            status=AnnouncementStatus.DRAFT,
            created_by=author_id,
            created_at=datetime.now(timezone.utc),
        )
        return self._announcements.save(announcement)
