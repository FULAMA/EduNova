import json
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from uuid import UUID, uuid4

from src.shared.domain.events.domain_event import DomainEvent
from src.infrastructure.persistence.database import SQLiteDatabase


@dataclass(frozen=True)
class OutboxRecord:
    id: UUID
    tenant_id: UUID | None
    event_type: str
    payload: dict
    occurred_at: datetime


class SQLiteOutbox:
    def __init__(self, database: SQLiteDatabase):
        self._database = database

    def append(self, event: DomainEvent, tenant_id: UUID | None = None) -> OutboxRecord:
        record = OutboxRecord(
            id=getattr(event, "event_id", uuid4()),
            tenant_id=tenant_id,
            event_type=type(event).__name__,
            payload={
                key: (
                    str(value)
                    if isinstance(value, (UUID, Enum))
                    else value.isoformat()
                    if isinstance(value, datetime)
                    else value
                )
                for key, value in vars(event).items()
            },
            occurred_at=getattr(event, "occurred_at", datetime.now(timezone.utc)),
        )
        with self._database.connect() as connection:
            connection.execute(
                """
                INSERT INTO domain_outbox (
                    id, tenant_id, event_type, payload, occurred_at
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    str(record.id),
                    str(record.tenant_id) if record.tenant_id else None,
                    record.event_type,
                    json.dumps(record.payload, sort_keys=True),
                    record.occurred_at.isoformat(),
                ),
            )
        return record

    def pending(self, limit: int = 100) -> tuple[OutboxRecord, ...]:
        with self._database.connect() as connection:
            rows = connection.execute(
                """
                SELECT id, tenant_id, event_type, payload, occurred_at
                FROM domain_outbox
                WHERE processed_at IS NULL
                ORDER BY occurred_at LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return tuple(
            OutboxRecord(
                id=UUID(row["id"]),
                tenant_id=UUID(row["tenant_id"]) if row["tenant_id"] else None,
                event_type=row["event_type"],
                payload=json.loads(row["payload"]),
                occurred_at=datetime.fromisoformat(row["occurred_at"]),
            )
            for row in rows
        )

    def mark_processed(self, record_id: UUID) -> None:
        with self._database.connect() as connection:
            connection.execute(
                "UPDATE domain_outbox SET processed_at = ? WHERE id = ?",
                (datetime.now(timezone.utc).isoformat(), str(record_id)),
            )
