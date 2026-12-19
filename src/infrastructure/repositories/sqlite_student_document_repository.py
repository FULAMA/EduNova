import base64
import hashlib
import json
import os
from datetime import datetime, timezone
from uuid import UUID, uuid4

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from src.infrastructure.persistence.database import SQLiteDatabase


class SQLiteStudentDocumentRepository:
    def __init__(self, database: SQLiteDatabase):
        self._database = database

    @staticmethod
    def _metadata(row) -> dict:
        return {
            "id": UUID(row["id"]), "student_id": UUID(row["student_id"]),
            "document_type": row["document_type"], "title": row["title"],
            "filename": row["original_filename"], "mime_type": row["mime_type"],
            "file_size": row["file_size"], "sha256": row["sha256"],
            "issued_on": row["issued_on"], "expires_on": row["expires_on"],
            "description": row["description"], "status": row["status"],
            "uploaded_at": row["uploaded_at"], "archived_at": row["archived_at"],
        }

    @staticmethod
    def _audit(connection, tenant_id, student_id, document_id, actor_id, action, details, now):
        connection.execute("""
            INSERT INTO student_document_audit
                (id, tenant_id, student_id, document_id, actor_user_id, action, details, occurred_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (str(uuid4()), str(tenant_id), str(student_id), str(document_id),
              str(actor_id), action, json.dumps(details, ensure_ascii=False), now))

    @staticmethod
    def _cipher() -> AESGCM:
        encoded_key = os.environ.get("EDUNOVA_DOCUMENT_ENCRYPTION_KEY", "")
        try:
            key = base64.b64decode(encoded_key.encode("ascii"), altchars=b"-_", validate=True)
        except (ValueError, UnicodeEncodeError) as exc:
            raise RuntimeError("Clé de chiffrement documentaire invalide.") from exc
        if len(key) != 32:
            raise RuntimeError("EDUNOVA_DOCUMENT_ENCRYPTION_KEY doit contenir une clé base64 de 32 octets.")
        return AESGCM(key)

    def add(self, tenant_id: UUID, student_id: UUID, actor_id: UUID, payload: dict) -> dict:
        now = datetime.now(timezone.utc).isoformat()
        document_id = uuid4()
        nonce = os.urandom(12)
        aad = f"{tenant_id}:{student_id}:{document_id}:v1".encode("ascii")
        encrypted_content = self._cipher().encrypt(nonce, payload["content"], aad)
        with self._database.connect() as connection:
            student = connection.execute(
                "SELECT 1 FROM students WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(student_id)),
            ).fetchone()
            if student is None:
                raise LookupError("Élève introuvable dans cet établissement.")
            usage = connection.execute("""
                SELECT COUNT(*) AS document_count, COALESCE(SUM(file_size), 0) AS total_bytes
                FROM student_documents WHERE tenant_id = ? AND student_id = ?
            """, (str(tenant_id), str(student_id))).fetchone()
            if usage["document_count"] >= 100 or usage["total_bytes"] + payload["file_size"] > 50 * 1024 * 1024:
                raise OverflowError("Le dossier a atteint sa limite de 100 pièces ou 50 Mo.")
            connection.execute("""
                INSERT INTO student_documents (
                    id, tenant_id, student_id, document_type, title, original_filename,
                    mime_type, file_size, sha256, content, content_nonce, encryption_key_version,
                    issued_on, expires_on, description, status, uploaded_by, uploaded_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'v1', ?, ?, ?, 'ACTIVE', ?, ?)
            """, (str(document_id), str(tenant_id), str(student_id), payload["document_type"],
                  payload["title"], payload["filename"], payload["mime_type"],
                  payload["file_size"], payload["sha256"], encrypted_content, nonce,
                  payload.get("issued_on"), payload.get("expires_on"), payload.get("description"),
                  str(actor_id), now))
            self._audit(connection, tenant_id, student_id, document_id, actor_id, "UPLOADED",
                        {"filename": payload["filename"], "type": payload["document_type"],
                         "sha256": payload["sha256"], "file_size": payload["file_size"]}, now)
            row = connection.execute(
                "SELECT * FROM student_documents WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(document_id)),
            ).fetchone()
        return self._metadata(row)

    def list_by_student(self, tenant_id: UUID, student_id: UUID, include_archived: bool = True) -> list[dict]:
        with self._database.connect() as connection:
            student = connection.execute(
                "SELECT 1 FROM students WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(student_id)),
            ).fetchone()
            if student is None:
                raise LookupError("Élève introuvable dans cet établissement.")
            query = "SELECT * FROM student_documents WHERE tenant_id = ? AND student_id = ?"
            params: list[str] = [str(tenant_id), str(student_id)]
            if not include_archived:
                query += " AND status = 'ACTIVE'"
            query += " ORDER BY uploaded_at DESC, id DESC"
            rows = connection.execute(query, params).fetchall()
        return [self._metadata(row) for row in rows]

    def get_content(self, tenant_id: UUID, student_id: UUID, document_id: UUID, actor_id: UUID) -> tuple[dict, bytes]:
        now = datetime.now(timezone.utc).isoformat()
        with self._database.connect() as connection:
            row = connection.execute("""
                SELECT * FROM student_documents
                WHERE tenant_id = ? AND student_id = ? AND id = ? AND status = 'ACTIVE'
            """, (str(tenant_id), str(student_id), str(document_id))).fetchone()
            if row is None:
                raise LookupError("Document introuvable ou archivé.")
            aad = f"{tenant_id}:{student_id}:{document_id}:{row['encryption_key_version']}".encode("ascii")
            try:
                content = self._cipher().decrypt(bytes(row["content_nonce"]), bytes(row["content"]), aad)
            except Exception as exc:
                raise RuntimeError("Déchiffrement du document impossible : clé ou intégrité invalide.") from exc
            if hashlib.sha256(content).hexdigest() != row["sha256"]:
                raise RuntimeError("L'intégrité du document ne peut pas être confirmée.")
            self._audit(connection, tenant_id, student_id, document_id, actor_id, "DOWNLOADED",
                        {"filename": row["original_filename"]}, now)
            return self._metadata(row), content

    def archive(self, tenant_id: UUID, student_id: UUID, document_id: UUID, actor_id: UUID) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._database.connect() as connection:
            row = connection.execute("""
                SELECT original_filename FROM student_documents
                WHERE tenant_id = ? AND student_id = ? AND id = ? AND status = 'ACTIVE'
            """, (str(tenant_id), str(student_id), str(document_id))).fetchone()
            if row is None:
                raise LookupError("Document introuvable ou déjà archivé.")
            connection.execute("""
                UPDATE student_documents SET status = 'ARCHIVED', archived_by = ?, archived_at = ?
                WHERE tenant_id = ? AND student_id = ? AND id = ?
            """, (str(actor_id), now, str(tenant_id), str(student_id), str(document_id)))
            self._audit(connection, tenant_id, student_id, document_id, actor_id, "ARCHIVED",
                        {"filename": row["original_filename"]}, now)

    def list_timeline(self, tenant_id: UUID, student_id: UUID) -> list[dict]:
        with self._database.connect() as connection:
            student = connection.execute(
                "SELECT 1 FROM students WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(student_id)),
            ).fetchone()
            if student is None:
                raise LookupError("Élève introuvable dans cet établissement.")
            rows = connection.execute("""
                SELECT event_id AS id, 'LIFECYCLE' AS category, 'STATUS_CHANGED' AS action,
                       json_object('from_status', from_status, 'to_status', to_status, 'reason', reason) AS details,
                       actor_id, actor_role, occurred_at
                FROM lifecycle_audit_events
                WHERE tenant_id = ? AND aggregate_type = 'STUDENT' AND aggregate_id = ?
                UNION ALL
                SELECT id, 'GUARDIAN' AS category, action, COALESCE(after_state, '{}'),
                       actor_user_id, NULL, occurred_at
                FROM student_guardian_audit
                WHERE tenant_id = ? AND student_id = ?
                UNION ALL
                SELECT id, 'DOCUMENT' AS category, action, details,
                       actor_user_id, NULL, occurred_at
                FROM student_document_audit
                WHERE tenant_id = ? AND student_id = ?
                UNION ALL
                SELECT id, 'OFFICIAL_DOCUMENT' AS category, 'ISSUED' AS action,
                       json_object('document_type', document_type, 'document_number', document_number,
                                   'template_version', template_version, 'pdf_sha256', pdf_sha256),
                       issued_by, NULL, issued_at
                FROM issued_school_documents
                WHERE tenant_id = ? AND student_id = ?
                UNION ALL
                SELECT a.id, 'DOCUMENT_REQUEST' AS category, a.action,
                       json_object('document_type', r.document_type, 'purpose', r.purpose,
                                   'event_details', a.details),
                       a.actor_user_id, a.actor_role, a.occurred_at
                FROM school_document_request_audit a
                JOIN school_document_requests r
                  ON r.tenant_id = a.tenant_id AND r.id = a.request_id
                WHERE a.tenant_id = ? AND r.student_id = ?
                ORDER BY occurred_at DESC, id DESC
            """, (str(tenant_id), str(student_id), str(tenant_id), str(student_id),
                  str(tenant_id), str(student_id), str(tenant_id), str(student_id),
                  str(tenant_id), str(student_id))).fetchall()
        return [{
            "id": UUID(row["id"]), "category": row["category"],
            "action": row["action"], "details": row["details"],
            "actor_id": UUID(row["actor_id"]), "actor_role": row["actor_role"],
            "occurred_at": row["occurred_at"],
        } for row in rows]
