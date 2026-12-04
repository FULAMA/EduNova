from datetime import datetime
from uuid import UUID

from src.identity.application.interfaces.parent_student_link_repository import (
    ParentStudentLinkRepository,
)
from src.identity.domain.entities.parent_student_link import (
    ParentStudentLink,
    RelationshipType,
    ParentStudentLinkStatus,
)
from src.infrastructure.persistence.database import SQLiteDatabase


class SQLiteParentStudentLinkRepository(ParentStudentLinkRepository):
    def __init__(self, database: SQLiteDatabase):
        self._database = database

    def save(self, link: ParentStudentLink) -> None:
        with self._database.connect() as connection:
            columns = {row[1] for row in connection.execute("PRAGMA table_info(parent_student_links)")}
            if "status" not in columns:
                return
            if link.is_primary:
                connection.execute(
                    """
                    UPDATE parent_student_links
                    SET is_primary = 0
                    WHERE tenant_id = ? AND student_id = ?
                      AND NOT (parent_user_id = ?)
                    """,
                    (str(link.tenant_id), str(link.student_id), str(link.parent_user_id)),
                )
            connection.execute(
                """
                INSERT INTO parent_student_links (
                    tenant_id, parent_user_id, student_id, relationship_type,
                    created_by, created_at, status, is_primary
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (tenant_id, parent_user_id, student_id) DO UPDATE SET
                    relationship_type = excluded.relationship_type,
                    created_by = excluded.created_by,
                    created_at = excluded.created_at,
                    is_primary = CASE
                        WHEN excluded.is_primary = 1 THEN 1
                        ELSE parent_student_links.is_primary
                    END,
                    status = CASE
                        WHEN parent_student_links.status = 'REVOKED' THEN 'PENDING'
                        ELSE parent_student_links.status
                    END
                """,
                (
                    str(link.tenant_id),
                    str(link.parent_user_id),
                    str(link.student_id),
                    link.relationship_type.value,
                    str(link.created_by),
                    link.created_at.isoformat(),
                    link.status.value,
                    int(link.is_primary),
                ),
            )

    def list_by_parent(self, tenant_id: UUID, parent_user_id: UUID) -> tuple[ParentStudentLink, ...]:
        with self._database.connect() as connection:
            rows = connection.execute(
                """
                SELECT tenant_id, parent_user_id, student_id, relationship_type,
                       created_by, created_at, status, verified_by, verified_at,
                       revoked_by, revoked_at, rejection_reason, is_primary
                FROM parent_student_links
                WHERE tenant_id = ? AND parent_user_id = ? AND status = 'VERIFIED'
                ORDER BY created_at
                """,
                (str(tenant_id), str(parent_user_id)),
            ).fetchall()
        return tuple(self._map_row(r) for r in rows)

    def list_by_student(self, tenant_id: UUID, student_id: UUID) -> tuple[ParentStudentLink, ...]:
        with self._database.connect() as connection:
            rows = connection.execute(
                """
                SELECT tenant_id, parent_user_id, student_id, relationship_type,
                       created_by, created_at, status, verified_by, verified_at,
                       revoked_by, revoked_at, rejection_reason, is_primary
                FROM parent_student_links
                WHERE tenant_id = ? AND student_id = ? AND status != 'REVOKED'
                ORDER BY created_at
                """,
                (str(tenant_id), str(student_id)),
            ).fetchall()
        return tuple(self._map_row(r) for r in rows)

    def is_parent_of(self, tenant_id: UUID, parent_user_id: UUID, student_id: UUID) -> bool:
        with self._database.connect() as connection:
            row = connection.execute(
                """
                SELECT 1 FROM parent_student_links
                WHERE tenant_id = ? AND parent_user_id = ? AND student_id = ? AND status = 'VERIFIED'
                """,
                (str(tenant_id), str(parent_user_id), str(student_id)),
            ).fetchone()
        return row is not None

    def verify(
        self,
        tenant_id: UUID,
        parent_user_id: UUID,
        student_id: UUID,
        actor_id: UUID,
        verified_at,
    ) -> ParentStudentLink:
        with self._database.connect() as connection:
            connection.execute(
                """
                UPDATE parent_student_links
                SET status = 'VERIFIED',
                    verified_by = ?,
                    verified_at = ?,
                    revoked_by = NULL,
                    revoked_at = NULL,
                    rejection_reason = NULL
                WHERE tenant_id = ? AND parent_user_id = ? AND student_id = ?
                  AND status != 'REVOKED'
                """,
                (
                    str(actor_id),
                    verified_at.isoformat(),
                    str(tenant_id),
                    str(parent_user_id),
                    str(student_id),
                ),
            )
            row = connection.execute(
                """
                SELECT tenant_id, parent_user_id, student_id, relationship_type,
                       created_by, created_at, status, verified_by, verified_at,
                       revoked_by, revoked_at, rejection_reason, is_primary
                FROM parent_student_links
                WHERE tenant_id = ? AND parent_user_id = ? AND student_id = ?
                """,
                (str(tenant_id), str(parent_user_id), str(student_id)),
            ).fetchone()
        if row is None:
            raise LookupError("Lien parent-eleve introuvable.")
        return self._map_row(row)

    def revoke(
        self,
        tenant_id: UUID,
        parent_user_id: UUID,
        student_id: UUID,
        actor_id: UUID,
        revoked_at,
    ) -> ParentStudentLink:
        with self._database.connect() as connection:
            connection.execute(
                """
                UPDATE parent_student_links
                SET status = 'REVOKED',
                    revoked_by = ?,
                    revoked_at = ?
                WHERE tenant_id = ? AND parent_user_id = ? AND student_id = ?
                  AND status != 'REVOKED'
                """,
                (
                    str(actor_id),
                    revoked_at.isoformat(),
                    str(tenant_id),
                    str(parent_user_id),
                    str(student_id),
                ),
            )
            row = connection.execute(
                """
                SELECT tenant_id, parent_user_id, student_id, relationship_type,
                       created_by, created_at, status, verified_by, verified_at,
                       revoked_by, revoked_at, rejection_reason, is_primary
                FROM parent_student_links
                WHERE tenant_id = ? AND parent_user_id = ? AND student_id = ?
                """,
                (str(tenant_id), str(parent_user_id), str(student_id)),
            ).fetchone()
        if row is None:
            raise LookupError("Lien parent-eleve introuvable.")
        return self._map_row(row)

    @staticmethod
    def _map_row(row) -> ParentStudentLink:
        return ParentStudentLink(
            tenant_id=UUID(row["tenant_id"]),
            parent_user_id=UUID(row["parent_user_id"]),
            student_id=UUID(row["student_id"]),
            relationship_type=RelationshipType(row["relationship_type"]),
            created_by=UUID(row["created_by"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            status=ParentStudentLinkStatus(row["status"]),
            verified_by=UUID(row["verified_by"]) if row["verified_by"] else None,
            verified_at=datetime.fromisoformat(row["verified_at"]) if row["verified_at"] else None,
            revoked_by=UUID(row["revoked_by"]) if row["revoked_by"] else None,
            revoked_at=datetime.fromisoformat(row["revoked_at"]) if row["revoked_at"] else None,
            rejection_reason=row["rejection_reason"],
            is_primary=bool(row["is_primary"]),
        )
