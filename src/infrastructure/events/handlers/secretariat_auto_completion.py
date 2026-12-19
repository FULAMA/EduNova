import json
import sqlite3
from datetime import datetime, timezone
from uuid import uuid4

from src.school_documents.domain.events.school_document_request_resolved import SchoolDocumentRequestResolved


class SecretariatAutoCompletionHandler:
    """Completes secretariat work when its source document request is terminal."""

    def handle(self, event, connection: sqlite3.Connection) -> None:
        if not isinstance(event, SchoolDocumentRequestResolved):
            raise TypeError("Unsupported event for secretariat auto-completion.")
        row = connection.execute(
            """SELECT w.id,w.status,r.status AS request_status
               FROM secretariat_work_items w
               JOIN school_document_requests r
                 ON r.tenant_id=w.tenant_id AND r.id=w.request_id
               WHERE w.tenant_id=? AND w.request_id=?""",
            (str(event.tenant_id), str(event.request_id)),
        ).fetchone()
        if row is None:
            return
        if row["request_status"] != event.outcome or event.outcome not in {"ISSUED", "REJECTED"}:
            raise ValueError("Document request status does not match its resolution event.")
        if row["status"] == "COMPLETED":
            return
        now = datetime.now(timezone.utc).isoformat()
        updated = connection.execute(
            """UPDATE secretariat_work_items SET status='COMPLETED',updated_at=?
               WHERE tenant_id=? AND request_id=? AND status IN ('OPEN','IN_PROGRESS')""",
            (now, str(event.tenant_id), str(event.request_id)),
        )
        if updated.rowcount == 1:
            connection.execute(
                """INSERT INTO secretariat_work_item_events
                   (id,tenant_id,work_item_id,actor_user_id,event_type,details_json,occurred_at)
                   VALUES (?,?,?,?,?,?,?)""",
                (str(uuid4()), str(event.tenant_id), str(row["id"]), str(event.actor_id),
                 "SOURCE_REQUEST_RESOLVED",
                 json.dumps({"source_status": event.outcome, "source_event_id": str(event.event_id)}), now),
            )
