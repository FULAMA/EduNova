from uuid import UUID

from src.communications.application.interfaces.announcement_repository import AnnouncementRepository
from src.communications.domain.entities.announcement import AnnouncementAudience

_ROLE_AUDIENCES: dict[str, tuple[AnnouncementAudience, ...]] = {
    "ADMIN": (AnnouncementAudience.ALL, AnnouncementAudience.PARENTS,
              AnnouncementAudience.TEACHERS, AnnouncementAudience.STUDENTS),
    "DIRECTION": (AnnouncementAudience.ALL, AnnouncementAudience.PARENTS,
                  AnnouncementAudience.TEACHERS, AnnouncementAudience.STUDENTS),
    "PARENT": (AnnouncementAudience.ALL, AnnouncementAudience.PARENTS),
    "PROF": (AnnouncementAudience.ALL, AnnouncementAudience.TEACHERS),
    "STUDENT": (AnnouncementAudience.ALL, AnnouncementAudience.STUDENTS),
    "ACCOUNTANT": (AnnouncementAudience.ALL,),
    "CASHIER": (AnnouncementAudience.ALL,),
}


def audiences_for_role(role: str) -> tuple[AnnouncementAudience, ...]:
    normalized_role = role.strip().upper()
    if normalized_role == "TEACHER":
        normalized_role = "PROF"
    return _ROLE_AUDIENCES.get(normalized_role, ())


class ListPublishedAnnouncements:
    """Liste les annonces publiées visibles pour le rôle demandé (RB-PORT-001/003)."""

    def __init__(self, announcement_repository: AnnouncementRepository):
        self._announcements = announcement_repository

    def execute(self, tenant_id: UUID, role: str) -> tuple:
        audiences = audiences_for_role(role)
        if not audiences:
            return ()
        return self._announcements.list_published_for_audiences(tenant_id, audiences)


class ListAllAnnouncements:
    """Liste toutes les annonces du tenant pour la gestion ADMIN/DIRECTION."""

    def __init__(self, announcement_repository: AnnouncementRepository):
        self._announcements = announcement_repository

    def execute(self, tenant_id: UUID) -> tuple:
        return self._announcements.list_by_tenant(tenant_id)
