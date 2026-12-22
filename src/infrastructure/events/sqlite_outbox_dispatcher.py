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
        from src.academic.domain.events.subject_result_consolidated import SubjectResultConsolidated
        from src.school_documents.domain.events.school_document_request_resolved import SchoolDocumentRequestResolved
        if event_type is SubjectResultAdded:
            return "academic.subject_result_added"
        if event_type is SubjectResultConsolidated:
            return "academic.subject_result_consolidated"
        if event_type is SchoolDocumentRequestResolved:
            return "documents.school_request_resolved"
        raise ValueError(f"Unsupported integration event type: {event_type.__name__}")

    def dispatch_one(self) -> bool:
        keys = tuple(self._handlers)
        event_id: str | None = None
        try:
            with self._database.connect() as connection:
                connection.execute("BEGIN IMMEDIATE")
                now = datetime.now(timezone.utc).isoformat()
                registered_events = ""
                parameters: tuple[object, ...] = (now,)
                if keys:
                    placeholders = ",".join("?" for _ in keys)
                    registered_events = (
                        f" OR (status IN ('NO_CONSUMER','UNKNOWN_TYPE') "
                        f"AND event_type IN ({placeholders}))"
                    )
                    parameters += keys
                row = connection.execute(
                    f"""SELECT event_id, tenant_id, event_type, schema_version, payload_json
                        FROM integration_outbox
                        WHERE ((status IN ('PENDING','RETRY') AND available_at<=?)
                               {registered_events})
                        ORDER BY created_at, event_id LIMIT 1""",
                    parameters,
                ).fetchone()
                if row is None:
                    connection.rollback()
                    return False
                event_id = str(row["event_id"])
                registrations = self._handlers.get(str(row["event_type"]), ())
                if not registrations:
                    from src.academic.domain.events.subject_result_added import SubjectResultAdded
                    from src.academic.domain.events.subject_result_consolidated import SubjectResultConsolidated
                    from src.school_documents.domain.events.school_document_request_resolved import SchoolDocumentRequestResolved

                    known_types = {
                        self._event_key(SubjectResultAdded),
                        self._event_key(SubjectResultConsolidated),
                        self._event_key(SchoolDocumentRequestResolved),
                    }
                    status = "NO_CONSUMER" if str(row["event_type"]) in known_types else "UNKNOWN_TYPE"
                    reason = (
                        f"Aucun consommateur activé pour {row['event_type']}"
                        if status == "NO_CONSUMER"
                        else f"Type d’événement inconnu : {row['event_type']}"
                    )
                    connection.execute(
                        """UPDATE integration_outbox
                           SET status=?, last_error=?
                           WHERE event_id=? AND status IN ('PENDING','RETRY')""",
                        (status, reason, event_id),
                    )
                    connection.commit()
                    return True
                event = decode_integration_event(
                    str(row["event_type"]), int(row["schema_version"]),
                    str(row["tenant_id"]), str(row["payload_json"]),
                )
                for registration in registrations:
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
                       WHERE event_id=? AND status IN (
                           'PENDING','RETRY','NO_CONSUMER','UNKNOWN_TYPE'
                       )""",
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
                "SELECT attempt_count FROM integration_outbox WHERE event_id=? "
                "AND status IN ('PENDING','RETRY','NO_CONSUMER','UNKNOWN_TYPE')",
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
                   WHERE event_id=? AND status IN (
                       'PENDING','RETRY','NO_CONSUMER','UNKNOWN_TYPE'
                   )""",
                (attempts, "DEAD" if dead else "RETRY", available_at,
                 type(error).__name__[:120], event_id),
            )
