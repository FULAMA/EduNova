import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Protocol

from src.infrastructure.events.codec import decode_integration_event
from src.infrastructure.persistence.database import SQLiteDatabase
from src.shared.domain.events.domain_event import DomainEvent


class TransactionalIntegrationHandler(Protocol):
    def handle(self, event: DomainEvent, connection: sqlite3.Connection) -> None: ...


@dataclass(frozen=True)
class _HandlerRegistration:
    event_type: type[DomainEvent]
    consumer_name: str
    handler: TransactionalIntegrationHandler


class SQLiteOutboxDispatcher:
    """At-least-once transport with exactly-once local DB effects via inbox dedupe.

    Handlers must perform database work through the supplied connection. Network
    side effects belong in a subsequent outbox, never inside this transaction.
    """

    def __init__(
        self,
        database: SQLiteDatabase,
        *,
        max_attempts: int = 10,
        retry_delay_seconds: int = 2,
    ) -> None:
        if max_attempts < 1 or retry_delay_seconds < 0:
            raise ValueError("Outbox retry settings are invalid.")
        self._database = database
        self._max_attempts = max_attempts
        self._retry_delay_seconds = retry_delay_seconds
        self._handlers: dict[str, list[_HandlerRegistration]] = {}

    def register(
        self,
        event_type: type[DomainEvent],
        consumer_name: str,
        handler: TransactionalIntegrationHandler,
    ) -> None:
        normalized = consumer_name.strip()
        if not normalized or len(normalized) > 120:
            raise ValueError("Consumer name must contain 1 to 120 characters.")
        event_key = self._event_key(event_type)
        registrations = self._handlers.setdefault(event_key, [])
        if any(item.consumer_name == normalized for item in registrations):
            raise ValueError("Consumer is already registered for this event type.")
        registrations.append(_HandlerRegistration(event_type, normalized, handler))

    @staticmethod
    def _event_key(event_type: type[DomainEvent]) -> str:
        from src.academic.domain.events.subject_result_added import SubjectResultAdded
        from src.school_documents.domain.events.school_document_request_resolved import SchoolDocumentRequestResolved
        if event_type is SubjectResultAdded:
            return "academic.subject_result_added"
        if event_type is SchoolDocumentRequestResolved:
            return "documents.school_request_resolved"
        raise ValueError(f"Unsupported integration event type: {event_type.__name__}")

    def dispatch_one(self) -> bool:
        if not self._handlers:
            return False
        keys = tuple(self._handlers)
        placeholders = ",".join("?" for _ in keys)
        event_id: str | None = None
        try:
            with self._database.connect() as connection:
                connection.execute("BEGIN IMMEDIATE")
                now = datetime.now(timezone.utc).isoformat()
                row = connection.execute(
                    f"""SELECT event_id, tenant_id, event_type, schema_version, payload_json
                        FROM integration_outbox
                        WHERE status='PENDING' AND available_at<=?
                          AND event_type IN ({placeholders})
                        ORDER BY created_at, event_id LIMIT 1""",
                    (now, *keys),
                ).fetchone()
                if row is None:
                    connection.rollback()
                    return False
                event_id = str(row["event_id"])
                event = decode_integration_event(
                    str(row["event_type"]), int(row["schema_version"]),
                    str(row["tenant_id"]), str(row["payload_json"]),
                )
                for registration in self._handlers[str(row["event_type"])]:
                    already_processed = connection.execute(
                        """SELECT 1 FROM integration_inbox
                           WHERE tenant_id=? AND consumer_name=? AND event_id=?""",
                        (str(row["tenant_id"]), registration.consumer_name, event_id),
                    ).fetchone()
                    if already_processed:
                        continue
                    registration.handler.handle(event, connection)
                    connection.execute(
                        """INSERT INTO integration_inbox
                           (tenant_id, consumer_name, event_id, processed_at)
                           VALUES (?, ?, ?, ?)""",
                        (str(row["tenant_id"]), registration.consumer_name, event_id, now),
                    )
                connection.execute(
                    """UPDATE integration_outbox
                       SET status='DELIVERED', delivered_at=?, last_error=NULL
                       WHERE event_id=? AND status='PENDING'""",
                    (now, event_id),
                )
                connection.commit()
            return True
        except Exception as exc:
            if event_id is not None:
                self._record_failure(event_id, exc)
                return True
            raise

    def dispatch_pending(self, limit: int = 100) -> int:
        if not 1 <= limit <= 1000:
            raise ValueError("Dispatch limit must be between 1 and 1000.")
        processed = 0
        while processed < limit and self.dispatch_one():
            processed += 1
        return processed

    def _record_failure(self, event_id: str, error: Exception) -> None:
        now = datetime.now(timezone.utc)
        with self._database.connect() as connection:
            row = connection.execute(
                "SELECT attempt_count FROM integration_outbox WHERE event_id=? AND status='PENDING'",
                (event_id,),
            ).fetchone()
            if row is None:
                return
            attempts = int(row["attempt_count"]) + 1
            dead = attempts >= self._max_attempts
            delay = min(self._retry_delay_seconds * (2 ** (attempts - 1)), 3600)
            available_at = (now + timedelta(seconds=delay)).isoformat()
            connection.execute(
                """UPDATE integration_outbox
                   SET attempt_count=?, status=?, available_at=?, last_error=?
                   WHERE event_id=? AND status='PENDING'""",
                (attempts, "DEAD" if dead else "PENDING", available_at,
                 type(error).__name__[:120], event_id),
            )
