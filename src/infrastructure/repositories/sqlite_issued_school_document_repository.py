import base64
import hashlib
import json
import os
from datetime import datetime, timezone
from uuid import UUID, uuid4

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from src.infrastructure.persistence.database import SQLiteDatabase
from src.infrastructure.rendering.official_school_document_renderer import OfficialSchoolDocumentRenderer
from src.infrastructure.repositories.sqlite_school_document_request_repository import SQLiteSchoolDocumentRequestRepository
from src.infrastructure.events.sqlite_outbox_repository import SQLiteOutboxRepository
from src.school_documents.domain.events.school_document_request_resolved import SchoolDocumentRequestResolved


class SQLiteIssuedSchoolDocumentRepository:
    def __init__(self, database: SQLiteDatabase) -> None:
        self._database = database
        self._renderer = OfficialSchoolDocumentRenderer()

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

    def issue(self, tenant_id: UUID, student_id: UUID, document_type: str, actor_id: UUID,
              request_id: UUID | None = None, actor_role: str = "ADMIN") -> dict:
        if document_type not in {"ENROLLMENT_CERTIFICATE", "SCHOOLING_CERTIFICATE"}:
            raise ValueError("Type de document officiel non pris en charge.")
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                if request_id is not None:
                    request = connection.execute(
                        "SELECT student_id, document_type, status FROM school_document_requests WHERE tenant_id = ? AND id = ?",
                        (str(tenant_id), str(request_id)),
                    ).fetchone()
                    if request is None:
                        raise LookupError("Demande introuvable.")
                    if request["student_id"] != str(student_id) or request["document_type"] != document_type:
                        raise ValueError("La demande ne correspond pas au dossier et au type de document.")
                    if request["status"] == "ISSUED":
                        existing = connection.execute(
                            "SELECT id, student_id, document_type, document_number, issued_at, pdf_sha256, template_version FROM issued_school_documents WHERE tenant_id = ? AND request_id = ?",
                            (str(tenant_id), str(request_id)),
                        ).fetchone()
                        if existing:
                            return dict(existing)
                    if request["status"] != "APPROVED":
                        raise ValueError("La demande doit être approuvée avant l'émission.")
                row = connection.execute(
                    """
                    SELECT s.id AS student_id, s.first_name AS student_first_name,
                           s.last_name AS student_last_name, s.registration_number,
                           e.id AS enrollment_id, e.enrollment_date,
                           ay.id AS academic_year_id, ay.label AS academic_year_label,
                           ac.name AS class_name, sp.legal_name AS school_legal_name,
                           sp.address AS school_address, sp.phone AS school_phone
                    FROM students s
                    JOIN enrollments e ON e.student_id = s.id AND e.tenant_id = s.tenant_id
                    JOIN academic_years ay ON ay.id = e.academic_year_id AND ay.tenant_id = e.tenant_id
                    JOIN academic_classes ac ON ac.id = e.academic_class_id AND ac.tenant_id = e.tenant_id
                    JOIN school_profiles sp ON sp.tenant_id = s.tenant_id
                    WHERE s.tenant_id = ? AND s.id = ? AND e.status = 'ACTIVE'
                    ORDER BY e.enrollment_date DESC LIMIT 1
                    """,
                    (str(tenant_id), str(student_id)),
                ).fetchone()
                if row is None:
                    exists = connection.execute(
                        "SELECT 1 FROM students WHERE tenant_id = ? AND id = ?",
                        (str(tenant_id), str(student_id)),
                    ).fetchone()
                    if exists is None:
                        raise LookupError("Eleve introuvable.")
                    profile = connection.execute("SELECT 1 FROM school_profiles WHERE tenant_id = ?", (str(tenant_id),)).fetchone()
                    if profile is None:
                        raise ValueError("Le profil de l'etablissement doit etre configure avant toute emission.")
                    raise ValueError("Aucune inscription active n'est disponible pour cet eleve.")
                required = ("school_legal_name", "student_first_name", "student_last_name", "class_name", "academic_year_label", "enrollment_date")
                snapshot = {key: row[key] for key in row.keys()}
                if any(not snapshot.get(key) for key in required):
                    raise ValueError("Des informations obligatoires sont absentes du dossier scolaire.")
                year_id = row["academic_year_id"]
                last = connection.execute(
                    "SELECT COALESCE(MAX(sequence_number), 0) AS last_number FROM issued_school_documents WHERE tenant_id = ? AND academic_year_id = ?",
                    (str(tenant_id), year_id),
                ).fetchone()
                sequence = int(last["last_number"]) + 1
                prefix = "AI" if document_type == "ENROLLMENT_CERTIFICATE" else "CS"
                number = f"{prefix}-{row['academic_year_label'].replace('/', '-')}-{sequence:05d}"
                issued_at = datetime.now(timezone.utc).isoformat()
                snapshot.update({
                    "student_id": str(student_id), "enrollment_id": row["enrollment_id"],
                    "academic_year_id": year_id, "document_type": document_type,
                    "document_number": number, "issued_at": issued_at, "issued_by": str(actor_id),
                })
                content = self._renderer.render(snapshot, document_type, number, issued_at)
                digest = hashlib.sha256(content).hexdigest()
                document_id = uuid4()
                nonce = os.urandom(12)
                snapshot_nonce = os.urandom(12)
                cipher = self._cipher()
                aad = f"{tenant_id}:{student_id}:{document_id}:v1".encode("ascii")
                encrypted_content = cipher.encrypt(nonce, content, aad)
                snapshot_bytes = json.dumps(snapshot, ensure_ascii=False, sort_keys=True).encode("utf-8")
                snapshot_aad = f"{tenant_id}:{student_id}:{document_id}:v1:snapshot".encode("ascii")
                encrypted_snapshot = cipher.encrypt(snapshot_nonce, snapshot_bytes, snapshot_aad)
                connection.execute(
                    """
                    INSERT INTO issued_school_documents (
                        id, tenant_id, student_id, enrollment_id, academic_year_id,
                        document_type, sequence_number, document_number, issued_at,
                        issued_by, template_version, snapshot_json, snapshot_nonce,
                        pdf_content, pdf_nonce, encryption_key_version, pdf_sha256, request_id
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (str(document_id), str(tenant_id), str(student_id), row["enrollment_id"],
                     year_id, document_type, sequence, number, issued_at, str(actor_id),
                     self._renderer.TEMPLATE_VERSION, encrypted_snapshot, snapshot_nonce,
                     encrypted_content, nonce, "v1", digest, str(request_id) if request_id else None),
                )
                if request_id is not None:
                    SQLiteSchoolDocumentRequestRepository._audit(
                        connection, tenant_id, request_id, "ISSUED", actor_id, actor_role, str(document_id)
                    )
                    connection.execute(
                        "UPDATE school_document_requests SET status = 'ISSUED', issued_document_id = ? WHERE tenant_id = ? AND id = ? AND status = 'APPROVED'",
                        (str(document_id), str(tenant_id), str(request_id)),
                    )
                    SQLiteOutboxRepository.enqueue(connection, SchoolDocumentRequestResolved.create(
                        occurred_at=datetime.fromisoformat(issued_at), tenant_id=tenant_id,
                        request_id=request_id, outcome="ISSUED", actor_id=actor_id,
                    ))
                connection.commit()
            except Exception:
                connection.rollback()
                raise
        return {"id": document_id, "student_id": student_id, "document_type": document_type,
                "document_number": number, "issued_at": issued_at, "pdf_sha256": digest,
                "template_version": self._renderer.TEMPLATE_VERSION}

    def list_for_student(self, tenant_id: UUID, student_id: UUID) -> list[dict]:
        with self._database.connect() as connection:
            if connection.execute("SELECT 1 FROM students WHERE tenant_id = ? AND id = ?", (str(tenant_id), str(student_id))).fetchone() is None:
                raise LookupError("Eleve introuvable.")
            rows = connection.execute(
                """
                SELECT id, student_id, document_type, document_number, issued_at,
                       issued_by, template_version, pdf_sha256
                FROM issued_school_documents
                WHERE tenant_id = ? AND student_id = ?
                ORDER BY issued_at DESC, sequence_number DESC
                """, (str(tenant_id), str(student_id)),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_pdf(self, tenant_id: UUID, student_id: UUID, document_id: UUID) -> tuple[bytes, str] | None:
        with self._database.connect() as connection:
            row = connection.execute(
                "SELECT pdf_content, pdf_nonce, encryption_key_version, pdf_sha256 FROM issued_school_documents WHERE tenant_id = ? AND student_id = ? AND id = ?",
                (str(tenant_id), str(student_id), str(document_id)),
            ).fetchone()
        if row is None:
            return None
        version = row["encryption_key_version"]
        aad = f"{tenant_id}:{student_id}:{document_id}:{version}".encode("ascii")
        try:
            content = self._cipher().decrypt(bytes(row["pdf_nonce"]), bytes(row["pdf_content"]), aad)
        except Exception as exc:
            raise RuntimeError("Déchiffrement du document officiel impossible : clé ou intégrité invalide.") from exc
        if hashlib.sha256(content).hexdigest() != row["pdf_sha256"]:
            raise RuntimeError("L'intégrité du document émis n'a pas pu être vérifiée.")
        return content, row["pdf_sha256"]
