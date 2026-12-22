import sqlite3
from datetime import datetime, timezone

from src.shared.domain.events.domain_event import DomainEvent
from src.infrastructure.events.codec import encode_integration_event


class SQLiteOutboxRepository:
    """Writes versioned integration events using the caller's transaction."""

    @staticmethod
    def enqueue(connection: sqlite3.Connection, event: DomainEvent) -> None:
        encoded = encode_integration_event(event)
        now = datetime.now(timezone.utc).isoformat()
        connection.execute(
            """INSERT INTO integration_outbox (
                event_id, tenant_id, event_type, schema_version,
                aggregate_type, aggregate_id, occurred_at, payload_json,
                correlation_id, causation_id, actor_id,
                status, attempt_count, available_at, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING', 0, ?, ?)""",
            (
                encoded.event_id, encoded.tenant_id, encoded.event_type,
                encoded.schema_version, encoded.aggregate_type,
                encoded.aggregate_id, encoded.occurred_at,
                encoded.payload_json, encoded.correlation_id,
                encoded.causation_id, encoded.actor_id, now, now,
            ),
        )
