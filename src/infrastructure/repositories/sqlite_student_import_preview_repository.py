import json
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from src.academic.application.interfaces.student_import_preview_repository import (
    StudentImportPreviewRepository,
)
from src.infrastructure.persistence.database import SQLiteDatabase


class SQLiteStudentImportPreviewRepository(StudentImportPreviewRepository):
    """Short-lived server-side snapshots for two-step student imports."""

    TTL = timedelta(minutes=30)

    def __init__(self, database: SQLiteDatabase):
        self._database = database

    def create(
        self,
        tenant_id: UUID,
        actor_id: UUID,
        rows: list[dict],
    ) -> str:
        now = datetime.now(timezone.utc)
        preview_id = str(uuid4())
        payload = json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "DELETE FROM student_import_previews WHERE expires_at <= ?",
                (now.isoformat(),),
            )
            connection.execute(
                """
                INSERT INTO student_import_previews (
                    preview_id, tenant_id, actor_id, payload_json,
                    created_at, expires_at, consumed_at
                ) VALUES (?, ?, ?, ?, ?, ?, NULL)
                """,
                (
                    preview_id,
                    str(tenant_id),
                    str(actor_id),
                    payload,
                    now.isoformat(),
                    (now + self.TTL).isoformat(),
                ),
            )
        return preview_id

    def consume(
        self,
        preview_id: UUID,
        tenant_id: UUID,
        actor_id: UUID,
    ) -> tuple[dict, ...]:
        now = datetime.now(timezone.utc).isoformat()
        error: str | None = None
        payload_json: str | None = None
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                """
                SELECT payload_json, expires_at, consumed_at
                FROM student_import_previews
                WHERE preview_id = ? AND tenant_id = ? AND actor_id = ?
                """,
                (str(preview_id), str(tenant_id), str(actor_id)),
            ).fetchone()
            if row is None:
                error = (
                    "Prévisualisation introuvable pour cet établissement ou cet utilisateur."
                )
            elif row["expires_at"] <= now:
                connection.execute(
                    "DELETE FROM student_import_previews WHERE preview_id = ?",
                    (str(preview_id),),
                )
                error = "La prévisualisation a expiré. Relancez l'analyse du fichier."
            elif row["consumed_at"] is not None:
                error = "Cette prévisualisation a déjà été utilisée."
            else:
                cursor = connection.execute(
                    """
                    UPDATE student_import_previews
                    SET consumed_at = ?, payload_json = '[]'
                    WHERE preview_id = ? AND tenant_id = ? AND actor_id = ?
                      AND consumed_at IS NULL AND expires_at > ?
                    """,
                    (
                        now,
                        str(preview_id),
                        str(tenant_id),
                        str(actor_id),
                        now,
                    ),
                )
                if cursor.rowcount != 1:
                    error = "Cette prévisualisation n'est plus disponible."
                else:
                    payload_json = row["payload_json"]

        if error is not None:
            raise ValueError(error)
        try:
            payload = json.loads(payload_json or "null")
        except (TypeError, json.JSONDecodeError) as exc:
            raise RuntimeError("Le contenu de la prévisualisation est illisible.") from exc
        if not isinstance(payload, list):
            raise RuntimeError("Le contenu de la prévisualisation est invalide.")
        return tuple(payload)
