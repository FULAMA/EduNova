from datetime import datetime, timezone
from uuid import UUID, uuid4

from src.infrastructure.persistence.database import SQLiteDatabase
from src.infrastructure.repositories.secretariat_notifications import enqueue_secretariat_notification
from src.infrastructure.events.sqlite_outbox_repository import SQLiteOutboxRepository
from src.school_documents.domain.events.school_document_request_resolved import SchoolDocumentRequestResolved


class SQLiteSchoolDocumentRequestRepository:
    def __init__(self, database: SQLiteDatabase) -> None:
        self._database = database

    @staticmethod
    def _audit(connection, tenant_id: UUID, request_id: UUID, action: str,
               actor_id: UUID, actor_role: str, details: str | None = None) -> None:
        connection.execute(
            """
            INSERT INTO school_document_request_audit
                (id, tenant_id, request_id, action, actor_user_id, actor_role, details, occurred_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (str(uuid4()), str(tenant_id), str(request_id), action, str(actor_id),
             actor_role, details, datetime.now(timezone.utc).isoformat()),
        )

    def create(self, tenant_id: UUID, student_id: UUID, requester_id: UUID,
               requester_role: str, document_type: str, purpose: str | None) -> dict:
        if requester_role not in {"PARENT", "STUDENT"}:
            raise PermissionError("Seuls les parents et les élèves peuvent soumettre une demande.")
        if document_type not in {"ENROLLMENT_CERTIFICATE", "SCHOOLING_CERTIFICATE"}:
            raise ValueError("Type de document non pris en charge.")
        request_id = uuid4()
        created_at = datetime.now(timezone.utc).isoformat()
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                if connection.execute(
                    "SELECT 1 FROM students WHERE tenant_id = ? AND id = ?",
                    (str(tenant_id), str(student_id)),
                ).fetchone() is None:
                    raise LookupError("Dossier élève introuvable.")
                pending = connection.execute(
                    """
                    SELECT id FROM school_document_requests
                    WHERE tenant_id = ? AND student_id = ? AND requester_user_id = ?
                      AND document_type = ? AND status IN ('PENDING', 'APPROVED')
                    LIMIT 1
                    """,
                    (str(tenant_id), str(student_id), str(requester_id), document_type),
                ).fetchone()
                if pending:
                    raise ValueError("Une demande de ce type est déjà en cours de traitement.")
                connection.execute(
                    """
                    INSERT INTO school_document_requests
                        (id, tenant_id, student_id, requester_user_id, requester_role,
                         document_type, purpose, status, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, 'PENDING', ?)
                    """,
                    (str(request_id), str(tenant_id), str(student_id), str(requester_id),
                     requester_role, document_type, purpose, created_at),
                )
                self._audit(connection, tenant_id, request_id, "SUBMITTED",
                            requester_id, requester_role, purpose)
                staff = connection.execute(
                    """SELECT user_id FROM memberships
                       WHERE tenant_id=? AND active=1 AND lifecycle_status='ACTIVE' AND role IN ('ADMIN','DIRECTION')""",
                    (str(tenant_id),),
                ).fetchall()
                for member in staff:
                    recipient_id = UUID(member["user_id"])
                    enqueue_secretariat_notification(
                        connection, tenant_id, recipient_id, request_id,
                        f"{request_id}:SUBMITTED:{recipient_id}",
                        "Nouvelle demande administrative",
                        f"Une nouvelle demande de document ({document_type}) attend un traitement.",
                        created_at,
                    )
                connection.commit()
            except Exception:
                connection.rollback()
                raise
        return self.get(tenant_id, request_id)

    def get(self, tenant_id: UUID, request_id: UUID) -> dict:
        with self._database.connect() as connection:
            row = connection.execute(
                """
                SELECT r.*, s.first_name AS student_first_name, s.last_name AS student_last_name,
                       u.email AS requester_email
                FROM school_document_requests r
                JOIN students s ON s.id = r.student_id AND s.tenant_id = r.tenant_id
                JOIN users u ON u.id = r.requester_user_id
                WHERE r.tenant_id = ? AND r.id = ?
                """, (str(tenant_id), str(request_id)),
            ).fetchone()
        if row is None:
            raise LookupError("Demande introuvable.")
        return dict(row)

    def list_for_requester(
        self, tenant_id: UUID, requester_id: UUID,
        student_ids: tuple[UUID, ...] | None = None,
    ) -> list[dict]:
        if student_ids is not None and not student_ids:
            return []
        query = """
            SELECT r.*, s.first_name AS student_first_name, s.last_name AS student_last_name
            FROM school_document_requests r
            JOIN students s ON s.id = r.student_id AND s.tenant_id = r.tenant_id
            WHERE r.tenant_id = ? AND r.requester_user_id = ?
        """
        params: list[str] = [str(tenant_id), str(requester_id)]
        if student_ids is not None:
            placeholders = ", ".join("?" for _ in student_ids)
            query += f" AND r.student_id IN ({placeholders})"
            params.extend(str(item) for item in student_ids)
        query += " ORDER BY r.created_at DESC"
        with self._database.connect() as connection:
            rows = connection.execute(query, params).fetchall()
        return [dict(row) for row in rows]

    def list_for_student(self, tenant_id: UUID, student_id: UUID) -> list[dict]:
        with self._database.connect() as connection:
            if connection.execute(
                "SELECT 1 FROM students WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(student_id)),
            ).fetchone() is None:
                raise LookupError("Dossier élève introuvable.")
            rows = connection.execute(
                """
                SELECT r.*, s.first_name AS student_first_name, s.last_name AS student_last_name,
                       u.email AS requester_email
                FROM school_document_requests r
                JOIN students s ON s.id = r.student_id AND s.tenant_id = r.tenant_id
                JOIN users u ON u.id = r.requester_user_id
                WHERE r.tenant_id = ? AND r.student_id = ?
                ORDER BY CASE r.status WHEN 'PENDING' THEN 0 WHEN 'APPROVED' THEN 1 ELSE 2 END,
                         r.created_at DESC
                """, (str(tenant_id), str(student_id)),
            ).fetchall()
        return [dict(row) for row in rows]

    def list_queue(
        self, tenant_id: UUID, status: str | None = None,
        document_type: str | None = None, search: str | None = None,
        created_from: str | None = None, created_to: str | None = None,
        limit: int = 100, offset: int = 0,
    ) -> list[dict]:
        if status is not None and status not in {"PENDING", "APPROVED", "REJECTED", "ISSUED"}:
            raise ValueError("Filtre de statut invalide.")
        if document_type is not None and document_type not in {"ENROLLMENT_CERTIFICATE", "SCHOOLING_CERTIFICATE"}:
            raise ValueError("Filtre de type de document invalide.")
        if not 1 <= limit <= 200 or offset < 0:
            raise ValueError("Paramètres de pagination invalides.")
        with self._database.connect() as connection:
            query = """
                SELECT r.*, s.first_name AS student_first_name, s.last_name AS student_last_name,
                       u.email AS requester_email
                FROM school_document_requests r
                JOIN students s ON s.id = r.student_id AND s.tenant_id = r.tenant_id
                JOIN users u ON u.id = r.requester_user_id
                WHERE r.tenant_id = ?
            """
            params: list[object] = [str(tenant_id)]
            if status:
                query += " AND r.status = ?"
                params.append(status)
            if document_type:
                query += " AND r.document_type = ?"
                params.append(document_type)
            if search and search.strip():
                query += " AND (LOWER(s.first_name || ' ' || s.last_name) LIKE ? OR LOWER(COALESCE(u.email, '')) LIKE ? OR LOWER(COALESCE(r.purpose, '')) LIKE ?)"
                term = f"%{search.strip().lower()}%"
                params.extend((term, term, term))
            if created_from:
                query += " AND r.created_at >= ?"
                params.append(created_from)
            if created_to:
                query += " AND r.created_at <= ?"
                params.append(created_to)
            query += " ORDER BY CASE r.status WHEN 'PENDING' THEN 0 WHEN 'APPROVED' THEN 1 ELSE 2 END, r.created_at ASC LIMIT ? OFFSET ?"
            params.extend((limit, offset))
            rows = connection.execute(query, params).fetchall()
        return [dict(row) for row in rows]

    def decide(self, tenant_id: UUID, request_id: UUID, actor_id: UUID,
               actor_role: str, decision: str, reason: str | None) -> dict:
        if actor_role not in {"ADMIN", "DIRECTION"}:
            raise PermissionError("Seule l'administration autorisée peut traiter les demandes.")
        if decision not in {"APPROVED", "REJECTED"}:
            raise ValueError("Décision invalide.")
        if decision == "REJECTED" and not (reason and reason.strip()):
            raise ValueError("Un motif est obligatoire pour refuser une demande.")
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                row = connection.execute(
                    "SELECT status, requester_user_id, document_type FROM school_document_requests WHERE tenant_id = ? AND id = ?",
                    (str(tenant_id), str(request_id)),
                ).fetchone()
                if row is None:
                    raise LookupError("Demande introuvable.")
                if row["status"] != "PENDING":
                    raise ValueError("Seules les demandes en attente peuvent être traitées.")
                reviewed_at = datetime.now(timezone.utc).isoformat()
                connection.execute(
                    """
                    UPDATE school_document_requests
                    SET status = ?, reviewed_by = ?, reviewed_at = ?, decision_reason = ?
                    WHERE tenant_id = ? AND id = ? AND status = 'PENDING'
                    """,
                    (decision, str(actor_id), reviewed_at, reason, str(tenant_id), str(request_id)),
                )
                self._audit(connection, tenant_id, request_id, decision,
                            actor_id, actor_role, reason)
                enqueue_secretariat_notification(
                    connection, tenant_id, UUID(row["requester_user_id"]), request_id,
                    f"{request_id}:DECIDED:{decision}", "Mise à jour de votre demande",
                    "Votre demande administrative a été approuvée." if decision == "APPROVED"
                    else "Votre demande administrative a été refusée.",
                    reviewed_at,
                )
                if decision == "REJECTED":
                    SQLiteOutboxRepository.enqueue(connection, SchoolDocumentRequestResolved.create(
                        occurred_at=datetime.fromisoformat(reviewed_at), tenant_id=tenant_id,
                        request_id=request_id, outcome="REJECTED", actor_id=actor_id,
                    ))
                connection.commit()
            except Exception:
                connection.rollback()
                raise
        return self.get(tenant_id, request_id)

    def mark_issued(self, connection, tenant_id: UUID, request_id: UUID,
                    document_id: UUID, actor_id: UUID, actor_role: str) -> None:
        row = connection.execute(
            "SELECT status, requester_user_id FROM school_document_requests WHERE tenant_id = ? AND id = ?",
            (str(tenant_id), str(request_id)),
        ).fetchone()
        if row is None:
            raise LookupError("Demande introuvable.")
        if row["status"] != "APPROVED":
            raise ValueError("La demande doit être approuvée avant l'émission.")
        connection.execute(
            """
            UPDATE school_document_requests
            SET status = 'ISSUED', issued_document_id = ?
            WHERE tenant_id = ? AND id = ? AND status = 'APPROVED'
            """, (str(document_id), str(tenant_id), str(request_id)),
        )
        self._audit(connection, tenant_id, request_id, "ISSUED",
                    actor_id, actor_role, str(document_id))
        issued_at = datetime.now(timezone.utc)
        enqueue_secretariat_notification(
            connection, tenant_id, UUID(row["requester_user_id"]), request_id,
            f"{request_id}:ISSUED", "Votre document est disponible",
            "Le document officiel demandé a été émis. Vous pouvez le télécharger depuis votre portail.",
            issued_at.isoformat(),
        )
        SQLiteOutboxRepository.enqueue(connection, SchoolDocumentRequestResolved.create(
            occurred_at=issued_at, tenant_id=tenant_id, request_id=request_id,
            outcome="ISSUED", actor_id=actor_id,
        ))
