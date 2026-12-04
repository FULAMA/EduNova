import sqlite3
from datetime import datetime
from uuid import UUID

from src.shared.domain.lifecycle import LifecycleAuditEvent
from src.infrastructure.persistence.database import SQLiteDatabase


class SQLiteLifecycleAuditRepository:
    def __init__(self, database: SQLiteDatabase):
        self._database = database

    @staticmethod
    def save_event(
        event: LifecycleAuditEvent,
        connection: sqlite3.Connection,
    ) -> None:
        connection.execute(
            """
            INSERT INTO lifecycle_audit_events (
                event_id, aggregate_type, aggregate_id, tenant_id,
                from_status, to_status, actor_id, actor_role, reason, occurred_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(event.event_id),
                event.aggregate_type,
                str(event.aggregate_id),
                str(event.tenant_id) if event.tenant_id else None,
                event.from_status,
                event.to_status,
                str(event.actor_id),
                event.actor_role,
                event.reason,
                event.occurred_at.isoformat(),
            ),
        )

    def list_for_aggregate(
        self,
        aggregate_type: str,
        aggregate_id: UUID,
        tenant_id: UUID | None = None,
    ) -> tuple[LifecycleAuditEvent, ...]:
        query = """
            SELECT event_id, aggregate_type, aggregate_id, tenant_id,
                   from_status, to_status, actor_id, actor_role, reason, occurred_at
            FROM lifecycle_audit_events
            WHERE aggregate_type = ? AND aggregate_id = ?
        """
        params: list[str] = [aggregate_type, str(aggregate_id)]
        if tenant_id is not None:
            query += " AND tenant_id = ?"
            params.append(str(tenant_id))
        query += " ORDER BY occurred_at, event_id"

        with self._database.connect() as connection:
            rows = connection.execute(query, params).fetchall()
        return tuple(
            LifecycleAuditEvent(
                event_id=UUID(row["event_id"]),
                aggregate_type=row["aggregate_type"],
                aggregate_id=UUID(row["aggregate_id"]),
                tenant_id=UUID(row["tenant_id"]) if row["tenant_id"] else None,
                from_status=row["from_status"],
                to_status=row["to_status"],
                actor_id=UUID(row["actor_id"]),
                actor_role=row["actor_role"],
                reason=row["reason"],
                occurred_at=datetime.fromisoformat(row["occurred_at"]),
            )
            for row in rows
        )
