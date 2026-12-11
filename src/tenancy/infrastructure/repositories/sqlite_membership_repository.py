import sqlite3
from uuid import UUID

from src.infrastructure.persistence.database import SQLiteDatabase
from src.tenancy.application.interfaces.membership_repository import MembershipRepository
from src.tenancy.domain.entities.membership import Membership
from src.tenancy.domain.entities.membership import MembershipRole, MembershipStatus
from src.infrastructure.repositories.sqlite_lifecycle_audit_repository import (
    SQLiteLifecycleAuditRepository,
)


class SQLiteMembershipRepository(MembershipRepository):
    def __init__(self, database: SQLiteDatabase):
        self._database = database

    def save(
        self,
        membership: Membership,
        connection: sqlite3.Connection | None = None,
    ) -> None:
        if connection is not None:
            self._save(membership, connection)
            return

        with self._database.connect() as conn:
            self._save(membership, conn)

    @staticmethod
    def _save(membership: Membership, connection: sqlite3.Connection) -> None:
        status = membership.status
        if status is None:
            raise RuntimeError("Le statut de membership n'a pas été initialisé.")
        role = (
            membership.role.value
            if isinstance(membership.role, MembershipRole)
            else str(membership.role)
        )
        if membership.lifecycle_event is None:
            connection.execute(
                "INSERT INTO memberships "
                "(id, user_id, tenant_id, role, active, lifecycle_status) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    str(membership.id),
                    str(membership.user_id),
                    str(membership.tenant_id),
                    role,
                    int(membership.active),
                    status.value,
                ),
            )
        else:
            updated = connection.execute(
                "UPDATE memberships SET role = ?, active = ?, lifecycle_status = ? "
                "WHERE id = ? AND tenant_id = ?",
                (
                    role,
                    int(membership.active),
                    status.value,
                    str(membership.id),
                    str(membership.tenant_id),
                ),
            )
            if updated.rowcount != 1:
                raise LookupError("Membership introuvable dans cet établissement.")
            SQLiteLifecycleAuditRepository.save_event(
                membership.lifecycle_event,
                connection,
            )

    def find_by_id(
        self,
        membership_id: UUID,
        connection: sqlite3.Connection | None = None,
    ) -> Membership | None:
        query = (
            "SELECT id, user_id, tenant_id, role, active, lifecycle_status "
            "FROM memberships WHERE id = ?"
        )
        params = (str(membership_id),)

        if connection is not None:
            row = connection.execute(query, params).fetchone()
        else:
            with self._database.connect() as conn:
                row = conn.execute(query, params).fetchone()

        if row is None:
            return None

        return self._to_entity(row)

    def find_by_user(
        self,
        user_id: UUID,
        connection: sqlite3.Connection | None = None,
    ) -> list[Membership]:
        query = (
            "SELECT id, user_id, tenant_id, role, active, lifecycle_status "
            "FROM memberships WHERE user_id = ?"
        )
        params = (str(user_id),)

        if connection is not None:
            rows = connection.execute(query, params).fetchall()
        else:
            with self._database.connect() as conn:
                rows = conn.execute(query, params).fetchall()

        return [self._to_entity(row) for row in rows]

    def find_by_user_and_tenant(
        self,
        user_id: UUID,
        tenant_id: UUID,
        connection: sqlite3.Connection | None = None,
    ) -> Membership | None:
        query = (
            "SELECT id, user_id, tenant_id, role, active, lifecycle_status "
            "FROM memberships "
            "WHERE user_id = ? AND tenant_id = ?"
        )
        params = (str(user_id), str(tenant_id))

        if connection is not None:
            row = connection.execute(query, params).fetchone()
        else:
            with self._database.connect() as conn:
                row = conn.execute(query, params).fetchone()

        if row is None:
            return None

        return self._to_entity(row)

    def find_by_tenant(self, tenant_id: UUID) -> list[Membership]:
        with self._database.connect() as conn:
            rows = conn.execute(
                "SELECT id, user_id, tenant_id, role, active, lifecycle_status "
                "FROM memberships WHERE tenant_id = ? ORDER BY role, id",
                (str(tenant_id),),
            ).fetchall()
        return [self._to_entity(row) for row in rows]

    @staticmethod
    def _to_entity(row) -> Membership:
        status = MembershipStatus(row["lifecycle_status"])
        if not row["active"] and status is MembershipStatus.ACTIVE:
            status = MembershipStatus.SUSPENDED
        return Membership(
            UUID(row["id"]),
            UUID(row["user_id"]),
            UUID(row["tenant_id"]),
            MembershipRole.parse(row["role"]),
            status.grants_access,
            status,
        )
