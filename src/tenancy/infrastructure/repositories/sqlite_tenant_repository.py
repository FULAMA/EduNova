import sqlite3
from uuid import UUID

from src.infrastructure.persistence.database import SQLiteDatabase
from src.tenancy.application.interfaces.tenant_repository import TenantRepository
from src.tenancy.domain.entities.tenant import Tenant
from src.tenancy.domain.entities.tenant import TenantStatus
from src.infrastructure.repositories.sqlite_lifecycle_audit_repository import (
    SQLiteLifecycleAuditRepository,
)


class SQLiteTenantRepository(TenantRepository):
    def __init__(self, database: SQLiteDatabase):
        self._database = database

    def save(
        self,
        tenant: Tenant,
        connection: sqlite3.Connection | None = None,
    ) -> None:
        if connection is not None:
            self._save(tenant, connection)
            return

        with self._database.connect() as conn:
            self._save(tenant, conn)

    @staticmethod
    def _save(tenant: Tenant, connection: sqlite3.Connection) -> None:
        lifecycle_status = tenant.status
        if lifecycle_status is None:
            raise RuntimeError("Le statut du tenant n'a pas été initialisé.")
        if tenant.lifecycle_event is None:
            connection.execute(
                "INSERT INTO tenants "
                "(id, name, slug, active, lifecycle_status) VALUES (?, ?, ?, ?, ?)",
                (
                    str(tenant.id),
                    tenant.name,
                    tenant.slug,
                    int(tenant.active),
                    lifecycle_status.value,
                ),
            )
        else:
            updated = connection.execute(
                "UPDATE tenants SET name = ?, slug = ?, active = ?, "
                "lifecycle_status = ? WHERE id = ?",
                (
                    tenant.name,
                    tenant.slug,
                    int(tenant.active),
                    lifecycle_status.value,
                    str(tenant.id),
                ),
            )
            if updated.rowcount != 1:
                raise LookupError("Tenant introuvable.")
            SQLiteLifecycleAuditRepository.save_event(
                tenant.lifecycle_event,
                connection,
            )

    def find_by_id(
        self,
        tenant_id: UUID,
        connection: sqlite3.Connection | None = None,
    ) -> Tenant | None:
        query = "SELECT id, name, slug, active, lifecycle_status FROM tenants WHERE id = ?"
        params = (str(tenant_id),)

        if connection is not None:
            row = connection.execute(query, params).fetchone()
        else:
            with self._database.connect() as conn:
                row = conn.execute(query, params).fetchone()

        if row is None:
            return None
        return self._to_entity(row)

    def find_by_slug(
        self,
        slug: str,
        connection: sqlite3.Connection | None = None,
    ) -> Tenant | None:
        normalized_slug = slug.strip().lower()
        query = "SELECT id, name, slug, active, lifecycle_status FROM tenants WHERE LOWER(slug) = ?"
        params = (normalized_slug,)

        if connection is not None:
            row = connection.execute(query, params).fetchone()
        else:
            with self._database.connect() as conn:
                row = conn.execute(query, params).fetchone()

        if row is None:
            return None
        return self._to_entity(row)

    @staticmethod
    def _to_entity(row) -> Tenant:
        status = TenantStatus(row["lifecycle_status"])
        if not row["active"] and status is TenantStatus.ACTIVE:
            status = TenantStatus.SUSPENDED
        return Tenant(
            UUID(row["id"]),
            row["name"],
            row["slug"],
            status.is_operational,
            status,
        )
