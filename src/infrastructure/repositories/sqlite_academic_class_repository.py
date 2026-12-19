import sqlite3
from uuid import UUID

from src.academic.application.interfaces.academic_class_repository import (
    AcademicClassRepository,
)
from src.academic.domain.entities.academic_class import AcademicClass
from src.infrastructure.persistence.database import SQLiteDatabase


class SQLiteAcademicClassRepository(AcademicClassRepository):

    def __init__(self, database: SQLiteDatabase):
        self._database = database

    def save(self, academic_class: AcademicClass) -> None:
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            duplicate = connection.execute(
                """
                SELECT 1
                FROM academic_classes
                WHERE tenant_id = ?
                  AND lower(name) = lower(?)
                  AND id <> ?
                LIMIT 1
                """,
                (
                    str(academic_class.tenant_id),
                    academic_class.name,
                    str(academic_class.id),
                ),
            ).fetchone()
            if duplicate is not None:
                raise sqlite3.IntegrityError(
                    "Une classe portant ce nom existe déjà dans cet établissement."
                )

            connection.execute(
                """
                INSERT INTO academic_classes (id, tenant_id, name, active)
                VALUES (?, ?, ?, ?)
                """,
                (
                    str(academic_class.id),
                    str(academic_class.tenant_id),
                    academic_class.name,
                    int(academic_class.active),
                ),
            )

    def list_by_tenant(self, tenant_id: UUID) -> tuple[AcademicClass, ...]:
        with self._database.connect() as connection:
            rows = connection.execute(
                """
                SELECT id, tenant_id, name, active
                FROM academic_classes
                WHERE tenant_id = ?
                ORDER BY name, id
                """,
                (str(tenant_id),),
            ).fetchall()

        return tuple(
            AcademicClass(
                id=UUID(row["id"]),
                tenant_id=UUID(row["tenant_id"]),
                name=row["name"],
                active=bool(row["active"]),
            )
            for row in rows
        )

    def find_by_id(
        self,
        academic_class_id: UUID,
        tenant_id: UUID,
    ) -> AcademicClass | None:
        with self._database.connect() as connection:
            row = connection.execute(
                """
                SELECT id, tenant_id, name, active
                FROM academic_classes
                WHERE id = ? AND tenant_id = ?
                """,
                (str(academic_class_id), str(tenant_id)),
            ).fetchone()

        if row is None:
            return None

        return AcademicClass(
            id=UUID(row["id"]),
            tenant_id=UUID(row["tenant_id"]),
            name=row["name"],
            active=bool(row["active"]),
        )
