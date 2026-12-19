import json
from datetime import datetime
from uuid import UUID, uuid4

from src.identity.application.interfaces.parent_student_link_repository import (
    ParentStudentLinkRepository,
)
from src.identity.domain.entities.parent_student_link import (
    ParentStudentLink,
    RelationshipType,
)
from src.infrastructure.persistence.database import SQLiteDatabase


class SQLiteParentStudentLinkRepository(ParentStudentLinkRepository):
    def __init__(self, database: SQLiteDatabase):
        self._database = database

    def save(self, link: ParentStudentLink) -> None:
        now = link.created_at.isoformat()
        with self._database.connect() as connection:
            tenant_id = str(link.tenant_id)
            parent_user_id = str(link.parent_user_id)
            student_id = str(link.student_id)
            actor_user_id = str(link.created_by)
            existing = connection.execute(
                """
                SELECT relationship_type, status, guardian_relationship_id,
                       created_by, created_at
                FROM parent_student_links
                WHERE tenant_id = ? AND parent_user_id = ? AND student_id = ?
                """,
                (tenant_id, parent_user_id, student_id),
            ).fetchone()

            action = "CREATED" if existing is None else "ADMIN_REAPPROVED"
            before_state = (
                {
                    "relationship_type": existing["relationship_type"],
                    "status": existing["status"],
                    "guardian_relationship_id": existing["guardian_relationship_id"],
                    "created_by": existing["created_by"],
                    "created_at": existing["created_at"],
                }
                if existing is not None else None
            )
            after_state = {
                "relationship_type": link.relationship_type.value,
                "status": "ACTIVE",
                "guardian_relationship_id": None,
                "created_by": actor_user_id,
                "created_at": now,
            }

            connection.execute(
                """
                INSERT INTO parent_student_links (
                    tenant_id, parent_user_id, student_id, relationship_type, created_by, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT (tenant_id, parent_user_id, student_id) DO UPDATE SET
                    relationship_type = excluded.relationship_type,
                    created_by = excluded.created_by,
                    created_at = excluded.created_at,
                    status = 'ACTIVE',
                    guardian_relationship_id = NULL
                """,
                (
                    tenant_id,
                    parent_user_id,
                    student_id,
                    link.relationship_type.value,
                    actor_user_id,
                    now,
                ),
            )
            connection.execute(
                """
                INSERT INTO parent_student_link_audit (
                    id, tenant_id, parent_user_id, student_id, actor_user_id,
                    action, before_state, after_state, occurred_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(uuid4()),
                    tenant_id,
                    parent_user_id,
                    student_id,
                    actor_user_id,
                    action,
                    json.dumps(before_state, ensure_ascii=False) if before_state is not None else None,
                    json.dumps(after_state, ensure_ascii=False),
                    now,
                ),
            )

    def list_by_parent(self, tenant_id: UUID, parent_user_id: UUID) -> tuple[ParentStudentLink, ...]:
        with self._database.connect() as connection:
            rows = connection.execute(
                """
                SELECT tenant_id, parent_user_id, student_id, relationship_type, created_by, created_at
                FROM parent_student_links
                WHERE tenant_id = ? AND parent_user_id = ? AND status = 'ACTIVE'
                ORDER BY created_at
                """,
                (str(tenant_id), str(parent_user_id)),
            ).fetchall()
        return tuple(self._map_row(r) for r in rows)

    def list_by_student(self, tenant_id: UUID, student_id: UUID) -> tuple[ParentStudentLink, ...]:
        with self._database.connect() as connection:
            rows = connection.execute(
                """
                SELECT tenant_id, parent_user_id, student_id, relationship_type, created_by, created_at
                FROM parent_student_links
                WHERE tenant_id = ? AND student_id = ? AND status = 'ACTIVE'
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
                WHERE tenant_id = ? AND parent_user_id = ? AND student_id = ?
                  AND status = 'ACTIVE'
                """,
                (str(tenant_id), str(parent_user_id), str(student_id)),
            ).fetchone()
        return row is not None

    @staticmethod
    def _map_row(row) -> ParentStudentLink:
        return ParentStudentLink(
            tenant_id=UUID(row["tenant_id"]),
            parent_user_id=UUID(row["parent_user_id"]),
            student_id=UUID(row["student_id"]),
            relationship_type=RelationshipType(row["relationship_type"]),
            created_by=UUID(row["created_by"]),
            created_at=datetime.fromisoformat(row["created_at"]),
        )
