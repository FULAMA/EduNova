from datetime import datetime, timedelta, timezone
from uuid import uuid4

from src.infrastructure.persistence.database import SQLiteDatabase


class SQLiteActorMemoryStore:
    """Private, tenant-and-actor scoped memory persistence adapter."""

    MAX_ITEMS = 30

    def __init__(self, database: SQLiteDatabase):
        self._database = database

    @staticmethod
    def _now() -> datetime:
        return datetime.now(timezone.utc)

    @staticmethod
    def _audit(connection, tenant_uid, actor_id, action, resource_id, correlation_id, outcome):
        connection.execute(
            """INSERT INTO intelligence_audit_events
               (id, tenant_uid, actor_id, action, resource_id, correlation_id, outcome, occurred_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                str(uuid4()), tenant_uid, actor_id, action, resource_id,
                correlation_id, outcome, datetime.now(timezone.utc).isoformat(),
            ),
        )

    def save(
        self, *, tenant_uid: str, actor_id: str, memory_key: str,
        content: str, correlation_id: str, ttl_days: int = 90,
    ) -> dict[str, object]:
        now = self._now()
        now_text = now.isoformat()
        expires_at = (now + timedelta(days=ttl_days)).isoformat()
        memory_id = str(uuid4())
        with self._database.connect() as connection:
            connection.execute(
                "DELETE FROM intelligence_actor_memories WHERE tenant_uid = ? AND actor_id = ? AND expires_at <= ?",
                (tenant_uid, actor_id, now_text),
            )
            existing = connection.execute(
                """SELECT id FROM intelligence_actor_memories
                   WHERE tenant_uid = ? AND actor_id = ? AND memory_key = ?""",
                (tenant_uid, actor_id, memory_key),
            ).fetchone()
            if existing is None:
                count = connection.execute(
                    """SELECT COUNT(*) FROM intelligence_actor_memories
                       WHERE tenant_uid = ? AND actor_id = ? AND expires_at > ?""",
                    (tenant_uid, actor_id, now_text),
                ).fetchone()[0]
                if count >= self.MAX_ITEMS:
                    self._audit(connection, tenant_uid, actor_id, "memory.save",
                                None, correlation_id, "LIMIT_REACHED")
                    raise ValueError("La limite de 30 mémoires actives par utilisateur est atteinte.")
            connection.execute(
                """INSERT INTO intelligence_actor_memories
                   (id, tenant_uid, actor_id, memory_key, content, classification,
                    created_at, updated_at, expires_at)
                   VALUES (?, ?, ?, ?, ?, 'confidential', ?, ?, ?)
                   ON CONFLICT(tenant_uid, actor_id, memory_key) DO UPDATE SET
                     content = excluded.content,
                     updated_at = excluded.updated_at,
                     expires_at = excluded.expires_at""",
                (memory_id, tenant_uid, actor_id, memory_key, content,
                 now_text, now_text, expires_at),
            )
            row = connection.execute(
                """SELECT id, memory_key, content, classification, created_at, updated_at, expires_at
                   FROM intelligence_actor_memories
                   WHERE tenant_uid = ? AND actor_id = ? AND memory_key = ?""",
                (tenant_uid, actor_id, memory_key),
            ).fetchone()
            self._audit(connection, tenant_uid, actor_id, "memory.save",
                        row["id"], correlation_id, "SUCCESS")
        return dict(row)

    def list_for_actor(
        self, *, tenant_uid: str, actor_id: str, correlation_id: str,
    ) -> list[dict[str, object]]:
        now = self._now().isoformat()
        with self._database.connect() as connection:
            connection.execute(
                "DELETE FROM intelligence_actor_memories WHERE tenant_uid = ? AND actor_id = ? AND expires_at <= ?",
                (tenant_uid, actor_id, now),
            )
            rows = connection.execute(
                """SELECT id, memory_key, content, classification, created_at, updated_at, expires_at
                   FROM intelligence_actor_memories
                   WHERE tenant_uid = ? AND actor_id = ? AND expires_at > ?
                   ORDER BY updated_at DESC, id DESC""",
                (tenant_uid, actor_id, now),
            ).fetchall()
            self._audit(connection, tenant_uid, actor_id, "memory.list",
                        None, correlation_id, "SUCCESS")
        return [dict(row) for row in rows]

    def delete(
        self, *, tenant_uid: str, actor_id: str, memory_id: str, correlation_id: str,
    ) -> bool:
        with self._database.connect() as connection:
            cursor = connection.execute(
                """DELETE FROM intelligence_actor_memories
                   WHERE id = ? AND tenant_uid = ? AND actor_id = ?""",
                (memory_id, tenant_uid, actor_id),
            )
            deleted = cursor.rowcount == 1
            self._audit(
                connection, tenant_uid, actor_id, "memory.delete", memory_id,
                correlation_id, "SUCCESS" if deleted else "NOT_FOUND_OR_FORBIDDEN",
            )
        return deleted
