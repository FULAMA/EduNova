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

    def list_staff_by_tenant(
        self,
        tenant_id: UUID,
        *,
        role: str | None = None,
        status: str | None = None,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict]:
        staff_roles = ("ADMIN", "DIRECTION", "PROF", "ACCOUNTANT", "CASHIER", "SECRETARIAT")
        if role is not None and role not in staff_roles:
            raise ValueError("Filtre de rôle invalide.")
        if status is not None and status not in {
            "PENDING", "ACTIVE", "SUSPENDED", "REVOKED"
        }:
            raise ValueError("Filtre de statut invalide.")
        if not 1 <= limit <= 100 or offset < 0:
            raise ValueError("Paramètres de pagination invalides.")

        query = """
            SELECT
                m.id AS membership_id,
                m.user_id,
                m.tenant_id,
                m.role,
                m.lifecycle_status AS membership_status,
                u.email,
                u.lifecycle_status AS account_status,
                u.is_active AS account_active,
                u.two_factor_enabled
            FROM memberships m
            JOIN users u ON u.id = m.user_id
            WHERE m.tenant_id = ?
              AND m.role IN ('ADMIN', 'DIRECTION', 'PROF', 'ACCOUNTANT', 'CASHIER', 'SECRETARIAT')
        """
        params: list[object] = [str(tenant_id)]
        if role:
            query += " AND m.role = ?"
            params.append(role)
        if status:
            query += " AND m.lifecycle_status = ?"
            params.append(status)
        if search and search.strip():
            query += " AND LOWER(u.email) LIKE ?"
            params.append(f"%{search.strip().lower()}%")
        query += " ORDER BY CASE m.role WHEN 'ADMIN' THEN 0 WHEN 'DIRECTION' THEN 1 WHEN 'SECRETARIAT' THEN 2 WHEN 'PROF' THEN 3 WHEN 'ACCOUNTANT' THEN 4 WHEN 'CASHIER' THEN 5 ELSE 6 END, LOWER(u.email) LIMIT ? OFFSET ?"
        params.extend((limit, offset))
        with self._database.connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]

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
