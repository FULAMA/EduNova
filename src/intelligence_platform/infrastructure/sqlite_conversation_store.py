from datetime import datetime, timezone
from sqlite3 import IntegrityError
from uuid import uuid4

from src.infrastructure.persistence.database import SQLiteDatabase


class SQLiteConversationStore:
    """Persistence adapter for the intelligence platform's own data only."""

    def __init__(self, database: SQLiteDatabase):
        self._database = database

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _audit(connection, tenant_uid, actor_id, action, resource_id, correlation_id, outcome):
        connection.execute(
            """INSERT INTO intelligence_audit_events
               (id, tenant_uid, actor_id, action, resource_id, correlation_id, outcome, occurred_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (str(uuid4()), tenant_uid, actor_id, action, resource_id, correlation_id, outcome,
             datetime.now(timezone.utc).isoformat()),
        )

    def create(self, *, tenant_uid: str, actor_id: str, title: str, correlation_id: str) -> dict:
        conversation_id = str(uuid4())
        now = self._now()
        with self._database.connect() as connection:
            connection.execute(
                """INSERT INTO intelligence_conversations
                   (id, tenant_uid, actor_id, title, status, created_at, updated_at)
                   VALUES (?, ?, ?, ?, 'OPEN', ?, ?)""",
                (conversation_id, tenant_uid, actor_id, title, now, now),
            )
            self._audit(connection, tenant_uid, actor_id, "conversation.create",
                        conversation_id, correlation_id, "SUCCESS")
        return {
            "id": conversation_id, "tenant_uid": tenant_uid, "actor_id": actor_id,
            "title": title, "status": "OPEN", "created_at": now, "updated_at": now,
            "messages": [],
        }

    def list_for_actor(self, *, tenant_uid: str, actor_id: str, limit: int, correlation_id: str) -> list[dict]:
        with self._database.connect() as connection:
            rows = connection.execute(
                """SELECT id, tenant_uid, actor_id, title, status, created_at, updated_at
                   FROM intelligence_conversations
                   WHERE tenant_uid = ? AND actor_id = ?
                   ORDER BY updated_at DESC, id DESC LIMIT ?""",
                (tenant_uid, actor_id, limit),
            ).fetchall()
            self._audit(connection, tenant_uid, actor_id, "conversation.list",
                        None, correlation_id, "SUCCESS")
        return [dict(row) for row in rows]

    def get(self, *, tenant_uid: str, actor_id: str, conversation_id: str, correlation_id: str) -> dict | None:
        with self._database.connect() as connection:
            row = connection.execute(
                """SELECT id, tenant_uid, actor_id, title, status, created_at, updated_at
                   FROM intelligence_conversations
                   WHERE id = ? AND tenant_uid = ? AND actor_id = ?""",
                (conversation_id, tenant_uid, actor_id),
            ).fetchone()
            outcome = "SUCCESS" if row is not None else "NOT_FOUND_OR_FORBIDDEN"
            self._audit(connection, tenant_uid, actor_id, "conversation.read",
                        conversation_id, correlation_id, outcome)
            if row is None:
                return None
            messages = connection.execute(
                """SELECT id, role, content, classification, created_at
                   FROM intelligence_messages
                   WHERE conversation_id = ? AND tenant_uid = ? AND actor_id = ?
                   ORDER BY created_at, id""",
                (conversation_id, tenant_uid, actor_id),
            ).fetchall()
        result = dict(row)
        result["messages"] = [dict(message) for message in messages]
        return result

    def append_user_message(
        self, *, tenant_uid: str, actor_id: str, conversation_id: str,
        content: str, classification: str, idempotency_key: str | None, correlation_id: str,
    ) -> dict | None:
        now = self._now()
        message_id = str(uuid4())
        with self._database.connect() as connection:
            owner = connection.execute(
                """SELECT 1 FROM intelligence_conversations
                   WHERE id = ? AND tenant_uid = ? AND actor_id = ? AND status = 'OPEN'""",
                (conversation_id, tenant_uid, actor_id),
            ).fetchone()
            if owner is None:
                self._audit(connection, tenant_uid, actor_id, "message.append",
                            conversation_id, correlation_id, "NOT_FOUND_OR_FORBIDDEN")
                return None

            if idempotency_key is not None:
                previous = connection.execute(
                    """SELECT id, conversation_id, role, content, classification, created_at
                       FROM intelligence_messages
                       WHERE tenant_uid = ? AND actor_id = ? AND idempotency_key = ?""",
                    (tenant_uid, actor_id, idempotency_key),
                ).fetchone()
                if previous is not None:
                    if previous["conversation_id"] != conversation_id:
                        self._audit(connection, tenant_uid, actor_id, "message.append",
                                    conversation_id, correlation_id, "IDEMPOTENCY_CONFLICT")
                        raise ValueError("Cette clé d'idempotence est déjà utilisée pour une autre conversation.")
                    self._audit(connection, tenant_uid, actor_id, "message.append",
                                conversation_id, correlation_id, "IDEMPOTENT_REPLAY")
                    return dict(previous)

            try:
                connection.execute(
                    """INSERT INTO intelligence_messages
                       (id, conversation_id, tenant_uid, actor_id, role, content,
                        classification, idempotency_key, created_at)
                       VALUES (?, ?, ?, ?, 'user', ?, ?, ?, ?)""",
                    (message_id, conversation_id, tenant_uid, actor_id, content, classification, idempotency_key, now),
                )
                connection.execute(
                    """UPDATE intelligence_conversations SET updated_at = ?
                       WHERE id = ? AND tenant_uid = ? AND actor_id = ?""",
                    (now, conversation_id, tenant_uid, actor_id),
                )
                self._audit(connection, tenant_uid, actor_id, "message.append",
                            conversation_id, correlation_id, "SUCCESS")
            except IntegrityError:
                if idempotency_key is None:
                    raise
                previous = connection.execute(
                    """SELECT id, conversation_id, role, content, classification, created_at
                       FROM intelligence_messages
                       WHERE tenant_uid = ? AND actor_id = ? AND idempotency_key = ?""",
                    (tenant_uid, actor_id, idempotency_key),
                ).fetchone()
                if previous is None or previous["conversation_id"] != conversation_id:
                    raise ValueError("Conflit de clé d'idempotence.") from None
                self._audit(connection, tenant_uid, actor_id, "message.append",
                            conversation_id, correlation_id, "IDEMPOTENT_REPLAY")
                return dict(previous)

        return {
            "id": message_id,
            "conversation_id": conversation_id,
            "role": "user",
            "content": content,
            "classification": classification,
            "created_at": now,
        }

    def delete(self, *, tenant_uid: str, actor_id: str, conversation_id: str, correlation_id: str) -> bool:
        with self._database.connect() as connection:
            owner = connection.execute(
                """SELECT 1 FROM intelligence_conversations
                   WHERE id = ? AND tenant_uid = ? AND actor_id = ?""",
                (conversation_id, tenant_uid, actor_id),
            ).fetchone()
            if owner is None:
                self._audit(connection, tenant_uid, actor_id, "conversation.delete",
                            conversation_id, correlation_id, "NOT_FOUND_OR_FORBIDDEN")
                return False
            self._audit(connection, tenant_uid, actor_id, "conversation.delete",
                        conversation_id, correlation_id, "SUCCESS")
            connection.execute(
                """DELETE FROM intelligence_conversations
                   WHERE id = ? AND tenant_uid = ? AND actor_id = ?""",
                (conversation_id, tenant_uid, actor_id),
            )
            return True


    def append_assistant_message(
        self, *, tenant_uid: str, actor_id: str, conversation_id: str,
        content: str, correlation_id: str,
    ) -> dict | None:
        now = self._now()
        message_id = str(uuid4())
        with self._database.connect() as connection:
            owner = connection.execute(
                """SELECT 1 FROM intelligence_conversations
                   WHERE id = ? AND tenant_uid = ? AND actor_id = ? AND status = 'OPEN'""",
                (conversation_id, tenant_uid, actor_id),
            ).fetchone()
            if owner is None:
                self._audit(connection, tenant_uid, actor_id, "assistant.message.append",
                            conversation_id, correlation_id, "NOT_FOUND_OR_FORBIDDEN")
                return None
            connection.execute(
                """INSERT INTO intelligence_messages
                   (id, conversation_id, tenant_uid, actor_id, role, content,
                    classification, idempotency_key, created_at)
                   VALUES (?, ?, ?, ?, 'assistant', ?, 'confidential', NULL, ?)""",
                (message_id, conversation_id, tenant_uid, actor_id, content, now),
            )
            connection.execute(
                """UPDATE intelligence_conversations SET updated_at = ?
                   WHERE id = ? AND tenant_uid = ? AND actor_id = ?""",
                (now, conversation_id, tenant_uid, actor_id),
            )
            self._audit(connection, tenant_uid, actor_id, "assistant.message.append",
                        conversation_id, correlation_id, "SUCCESS")
        return {
            "id": message_id, "conversation_id": conversation_id,
            "role": "assistant", "content": content,
            "classification": "confidential", "created_at": now,
        }

    def record_tool_event(
        self, *, tenant_uid: str, actor_id: str, tool_name: str,
        correlation_id: str, outcome: str,
    ) -> None:
        with self._database.connect() as connection:
            self._audit(
                connection, tenant_uid, actor_id, "business_tool.execute",
                tool_name, correlation_id, outcome,
            )
