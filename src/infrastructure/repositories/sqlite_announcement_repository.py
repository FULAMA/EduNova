from datetime import datetime, timezone
from uuid import UUID

from src.communications.application.interfaces.announcement_repository import AnnouncementRepository
from src.communications.domain.entities.announcement import (
    Announcement,
    AnnouncementAudience,
    AnnouncementStatus,
)
from src.infrastructure.persistence.database import SQLiteDatabase


class SQLiteAnnouncementRepository(AnnouncementRepository):
    def __init__(self, database: SQLiteDatabase):
        self._database = database

    def save(self, announcement: Announcement) -> Announcement:
        with self._database.connect() as connection:
            connection.execute(
                """
                INSERT INTO announcements (
                    id, tenant_id, title, body, audience, status,
                    created_by, created_at, published_by, published_at,
                    archived_by, archived_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (tenant_id, id) DO UPDATE SET
                    title = excluded.title,
                    body = excluded.body,
                    audience = excluded.audience,
                    status = excluded.status,
                    published_by = excluded.published_by,
                    published_at = excluded.published_at,
                    archived_by = excluded.archived_by,
                    archived_at = excluded.archived_at
                """,
                (
                    str(announcement.id),
                    str(announcement.tenant_id),
                    announcement.title,
                    announcement.body,
                    announcement.audience.value,
                    announcement.status.value,
                    str(announcement.created_by),
                    announcement.created_at.isoformat(),
                    str(announcement.published_by) if announcement.published_by else None,
                    announcement.published_at.isoformat() if announcement.published_at else None,
                    str(announcement.archived_by) if announcement.archived_by else None,
                    announcement.archived_at.isoformat() if announcement.archived_at else None,
                ),
            )
        return announcement

    def find_by_id(self, tenant_id: UUID, announcement_id: UUID) -> Announcement | None:
        with self._database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM announcements WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(announcement_id)),
            ).fetchone()
        return self._to_entity(row) if row else None

    def list_by_tenant(self, tenant_id: UUID) -> tuple[Announcement, ...]:
        with self._database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM announcements WHERE tenant_id = ? ORDER BY created_at DESC",
                (str(tenant_id),),
            ).fetchall()
        return tuple(self._to_entity(row) for row in rows)

    def list_published_for_audiences(
        self, tenant_id: UUID, audiences: tuple[AnnouncementAudience, ...]
    ) -> tuple[Announcement, ...]:
        if not audiences:
            return ()
        # Requête entièrement statique : un emplacement de paramètre par
        # valeur d'audience existante, les slots inutilisés recevant une
        # sentinelle vide qui ne correspond à aucune audience. Aucune
        # construction dynamique de SQL, donc aucun risque d'injection.
        _AUDIENCE_SLOT_COUNT = 4
        if len(AnnouncementAudience) != _AUDIENCE_SLOT_COUNT:
            raise RuntimeError(
                "Le nombre de valeurs d'AnnouncementAudience a changé : "
                "mettre à jour la requête statique de list_published_for_audiences."
            )
        audience_values = list(dict.fromkeys(audience.value for audience in audiences))
        parameters = audience_values + [""] * (_AUDIENCE_SLOT_COUNT - len(audience_values))
        query = """
            SELECT * FROM announcements
            WHERE tenant_id = ? AND status = 'PUBLISHED'
              AND audience IN (?, ?, ?, ?)
            ORDER BY published_at DESC
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                query,
                (str(tenant_id), *parameters),
            ).fetchall()
        return tuple(self._to_entity(row) for row in rows)

    @staticmethod
    def _to_entity(row) -> Announcement:
        return Announcement(
            id=UUID(row["id"]),
            tenant_id=UUID(row["tenant_id"]),
            title=row["title"],
            body=row["body"],
            audience=AnnouncementAudience(row["audience"]),
            status=AnnouncementStatus(row["status"]),
            created_by=UUID(row["created_by"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            published_by=UUID(row["published_by"]) if row["published_by"] else None,
            published_at=(
                datetime.fromisoformat(row["published_at"]).replace(tzinfo=timezone.utc)
                if row["published_at"] else None
            ),
            archived_by=UUID(row["archived_by"]) if row["archived_by"] else None,
            archived_at=(
                datetime.fromisoformat(row["archived_at"]).replace(tzinfo=timezone.utc)
                if row["archived_at"] else None
            ),
        )
