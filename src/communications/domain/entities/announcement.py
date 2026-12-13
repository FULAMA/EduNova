from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from uuid import UUID


class AnnouncementStatus(str, Enum):
    DRAFT = "DRAFT"
    PUBLISHED = "PUBLISHED"
    ARCHIVED = "ARCHIVED"


class AnnouncementAudience(str, Enum):
    ALL = "ALL"
    PARENTS = "PARENTS"
    TEACHERS = "TEACHERS"
    STUDENTS = "STUDENTS"


@dataclass(frozen=True)
class Announcement:
    id: UUID
    tenant_id: UUID
    title: str
    body: str
    audience: AnnouncementAudience
    status: AnnouncementStatus
    created_by: UUID
    created_at: datetime
    published_by: UUID | None = None
    published_at: datetime | None = None
    archived_by: UUID | None = None
    archived_at: datetime | None = None

    def __post_init__(self):
        if not isinstance(self.id, UUID) or not isinstance(self.tenant_id, UUID):
            raise TypeError("Les identifiants de l'annonce doivent etre des UUID.")
        if not isinstance(self.created_by, UUID):
            raise TypeError("L'identifiant de l'auteur doit etre un UUID.")
        if not isinstance(self.created_at, datetime):
            raise TypeError("created_at doit etre une date/heure valide.")
        if not isinstance(self.audience, AnnouncementAudience):
            raise TypeError("L'audience de l'annonce est invalide.")
        if not isinstance(self.status, AnnouncementStatus):
            raise TypeError("Le statut de l'annonce est invalide.")
        if not self.title or not self.title.strip():
            raise ValueError("Le titre de l'annonce est obligatoire.")
        if not self.body or not self.body.strip():
            raise ValueError("Le corps de l'annonce est obligatoire.")
        if (self.published_at is None) != (self.published_by is None):
            raise ValueError("published_at et published_by doivent etre renseignes ensemble.")
        if (self.archived_at is None) != (self.archived_by is None):
            raise ValueError("archived_at et archived_by doivent etre renseignes ensemble.")
        if self.status is not AnnouncementStatus.DRAFT and self.published_at is None:
            raise ValueError("Une annonce publiee ou archivee doit avoir une date de publication.")
        if self.status is AnnouncementStatus.DRAFT and self.published_at is not None:
            raise ValueError("Une annonce brouillon ne peut pas etre deja publiee.")
        if self.status is AnnouncementStatus.ARCHIVED and self.archived_at is None:
            raise ValueError("Une annonce archivee doit avoir une date d'archivage.")

    @property
    def is_published(self) -> bool:
        return self.status is AnnouncementStatus.PUBLISHED

    def publish(self, actor_id: UUID, published_at: datetime) -> "Announcement":
        if self.status is not AnnouncementStatus.DRAFT:
            raise ValueError("Seule une annonce brouillon peut etre publiee.")
        return Announcement(
            id=self.id,
            tenant_id=self.tenant_id,
            title=self.title,
            body=self.body,
            audience=self.audience,
            status=AnnouncementStatus.PUBLISHED,
            created_by=self.created_by,
            created_at=self.created_at,
            published_by=actor_id,
            published_at=published_at,
        )

    def archive(self, actor_id: UUID, archived_at: datetime) -> "Announcement":
        if self.status is not AnnouncementStatus.PUBLISHED:
            raise ValueError("Seule une annonce publiee peut etre archivee.")
        return Announcement(
            id=self.id,
            tenant_id=self.tenant_id,
            title=self.title,
            body=self.body,
            audience=self.audience,
            status=AnnouncementStatus.ARCHIVED,
            created_by=self.created_by,
            created_at=self.created_at,
            published_by=self.published_by,
            published_at=self.published_at,
            archived_by=actor_id,
            archived_at=archived_at,
        )
