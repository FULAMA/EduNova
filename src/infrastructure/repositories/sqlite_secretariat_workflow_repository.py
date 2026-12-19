import json
from datetime import datetime, timezone
from uuid import UUID, uuid4

from src.infrastructure.repositories.secretariat_notifications import enqueue_secretariat_notification


class SQLiteSecretariatWorkflowRepository:
    def __init__(self, database):
        self._database = database

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _event(conn, tenant_id, item_id, actor_id, event_type, details=None):
        conn.execute(
            """INSERT INTO secretariat_work_item_events
               (id,tenant_id,work_item_id,actor_user_id,event_type,details_json,occurred_at)
               VALUES (?,?,?,?,?,?,?)""",
            (str(uuid4()), str(tenant_id), str(item_id), str(actor_id), event_type,
             json.dumps(details or {}, ensure_ascii=False), SQLiteSecretariatWorkflowRepository._now()),
        )

    def intelligence_summary(self, tenant_id: UUID) -> dict[str, object]:
        """Return aggregate queue metrics without student, requester, or assignee details."""
        now = self._now()
        with self._database.connect() as conn:
            rows = conn.execute(
                "SELECT status, COUNT(*) AS total FROM secretariat_work_items WHERE tenant_id=? GROUP BY status",
                (str(tenant_id),),
            ).fetchall()
            overdue = conn.execute(
                """SELECT COUNT(*) AS total FROM secretariat_work_items
                   WHERE tenant_id=? AND status<>'COMPLETED' AND due_at IS NOT NULL AND due_at < ?""",
                (str(tenant_id), now),
            ).fetchone()
            awaiting_assignment = conn.execute(
                """SELECT COUNT(*) AS total FROM school_document_requests r
                   LEFT JOIN secretariat_work_items w ON w.tenant_id=r.tenant_id AND w.request_id=r.id
                   WHERE r.tenant_id=? AND r.status IN ('PENDING','APPROVED') AND w.id IS NULL""",
                (str(tenant_id),),
            ).fetchone()
        return {
            "work_items_by_status": {str(row["status"]): int(row["total"]) for row in rows},
            "overdue_open_items": int(overdue["total"] if overdue else 0),
            "requests_awaiting_assignment": int(awaiting_assignment["total"] if awaiting_assignment else 0),
        }

    def list_items(self, tenant_id: UUID, status: str | None = None,
                   assigned_to: UUID | None = None, limit: int = 100, offset: int = 0) -> list[dict]:
        if status and status not in {"OPEN", "IN_PROGRESS", "COMPLETED"}:
            raise ValueError("Filtre de suivi invalide.")
        if not 1 <= limit <= 200 or offset < 0:
            raise ValueError("Pagination invalide.")
        query = """SELECT r.id AS request_id,r.document_type,r.status AS request_status,
                          r.created_at AS requested_at,r.purpose,
                          s.first_name AS student_first_name,s.last_name AS student_last_name,
                          w.id AS work_item_id,w.assigned_to,w.assigned_by,w.assigned_at,w.due_at,
                          w.status AS work_status,w.notes,
                          assignee.email AS assigned_email,assigner.email AS assigned_by_email
                   FROM school_document_requests r
                   JOIN students s ON s.tenant_id=r.tenant_id AND s.id=r.student_id
                   LEFT JOIN secretariat_work_items w ON w.tenant_id=r.tenant_id AND w.request_id=r.id
                   LEFT JOIN users assignee ON assignee.id=w.assigned_to
                   LEFT JOIN users assigner ON assigner.id=w.assigned_by
                   WHERE r.tenant_id=?"""
        params: list[object] = [str(tenant_id)]
        if status:
            query += " AND (w.status=? OR (w.id IS NULL AND ?='OPEN'))"
            params.extend((status, status))
        if assigned_to:
            query += " AND w.assigned_to=?"
            params.append(str(assigned_to))
        query += """ ORDER BY CASE WHEN w.due_at IS NULL THEN 1 ELSE 0 END,
                     w.due_at ASC,r.created_at ASC LIMIT ? OFFSET ?"""
        params.extend((limit, offset))
        with self._database.connect() as conn:
            return [dict(row) for row in conn.execute(query, params).fetchall()]

    def assign(self, tenant_id: UUID, request_id: UUID, actor_id: UUID,
               assignee_id: UUID, due_at: str | None = None, notes: str | None = None) -> dict:
        now = self._now()
        item_id = uuid4()
        with self._database.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                request = conn.execute(
                    "SELECT status,document_type FROM school_document_requests WHERE tenant_id=? AND id=?",
                    (str(tenant_id), str(request_id)),
                ).fetchone()
                if request is None:
                    raise LookupError("Demande administrative introuvable.")
                if request["status"] not in {"PENDING", "APPROVED"}:
                    raise ValueError("Une demande clôturée ne peut pas être affectée.")
                member = conn.execute(
                    """SELECT role FROM memberships WHERE tenant_id=? AND user_id=?
                       AND active=1 AND lifecycle_status='ACTIVE'
                       AND role IN ('ADMIN','DIRECTION','PROF','TEACHER','ACCOUNTANT','CASHIER')""",
                    (str(tenant_id), str(assignee_id)),
                ).fetchone()
                if member is None:
                    raise LookupError("Le destinataire n'est pas un membre du personnel actif de cet établissement.")
                if due_at:
                    parsed = datetime.fromisoformat(due_at.replace("Z", "+00:00"))
                    if parsed.tzinfo is None:
                        parsed = parsed.replace(tzinfo=timezone.utc)
                    if parsed <= datetime.now(timezone.utc):
                        raise ValueError("L'échéance doit être située dans le futur.")
                    due_at = parsed.isoformat()
                existing = conn.execute(
                    "SELECT id,assigned_to FROM secretariat_work_items WHERE tenant_id=? AND request_id=?",
                    (str(tenant_id), str(request_id)),
                ).fetchone()
                if existing:
                    item_id = UUID(existing["id"])
                    event_type = "REASSIGNED" if existing["assigned_to"] != str(assignee_id) else "UPDATED"
                    conn.execute(
                        """UPDATE secretariat_work_items SET assigned_to=?,assigned_by=?,assigned_at=?,
                           due_at=?,notes=?,status='OPEN',updated_at=? WHERE tenant_id=? AND id=?""",
                        (str(assignee_id), str(actor_id), now, due_at, notes, now,
                         str(tenant_id), str(item_id)),
                    )
                else:
                    event_type = "ASSIGNED"
                    conn.execute(
                        """INSERT INTO secretariat_work_items
                           (id,tenant_id,request_id,assigned_to,assigned_by,assigned_at,due_at,status,notes,updated_at)
                           VALUES (?,?,?,?,?,?,?,'OPEN',?,?)""",
                        (str(item_id), str(tenant_id), str(request_id), str(assignee_id),
                         str(actor_id), now, due_at, notes, now),
                    )
                self._event(conn, tenant_id, item_id, actor_id, event_type,
                            {"assigned_to": str(assignee_id), "due_at": due_at})
                enqueue_secretariat_notification(
                    conn, tenant_id, assignee_id, request_id,
                    f"{request_id}:{event_type}:{now}", "Nouveau dossier du secrétariat",
                    f"Un dossier administratif vous a été affecté ({request['document_type']}).",
                    now,
                )
                conn.commit()
            except Exception:
                conn.rollback()
                raise
        return self.get_item(tenant_id, request_id)

    def get_item(self, tenant_id: UUID, request_id: UUID) -> dict:
        with self._database.connect() as conn:
            row = conn.execute(
                """SELECT r.id AS request_id,r.document_type,r.status AS request_status,
                          r.created_at AS requested_at,r.purpose,
                          s.first_name AS student_first_name,s.last_name AS student_last_name,
                          w.id AS work_item_id,w.assigned_to,w.assigned_by,w.assigned_at,w.due_at,
                          w.status AS work_status,w.notes,
                          assignee.email AS assigned_email,assigner.email AS assigned_by_email
                   FROM school_document_requests r
                   JOIN students s ON s.tenant_id=r.tenant_id AND s.id=r.student_id
                   LEFT JOIN secretariat_work_items w ON w.tenant_id=r.tenant_id AND w.request_id=r.id
                   LEFT JOIN users assignee ON assignee.id=w.assigned_to
                   LEFT JOIN users assigner ON assigner.id=w.assigned_by
                   WHERE r.tenant_id=? AND r.id=?""",
                (str(tenant_id), str(request_id)),
            ).fetchone()
        if row is None or row["work_item_id"] is None:
            raise LookupError("Élément de suivi introuvable.")
        return dict(row)

    def update_status(self, tenant_id: UUID, request_id: UUID, actor_id: UUID,
                      status: str, notes: str | None = None, actor_role: str | None = None) -> dict:
        if status not in {"OPEN", "IN_PROGRESS", "COMPLETED"}:
            raise ValueError("Statut de suivi invalide.")
        now = self._now()
        with self._database.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute(
                    """SELECT w.*,r.status AS request_status FROM secretariat_work_items w
                       JOIN school_document_requests r ON r.tenant_id=w.tenant_id AND r.id=w.request_id
                       WHERE w.tenant_id=? AND w.request_id=?""",
                    (str(tenant_id), str(request_id)),
                ).fetchone()
                if row is None:
                    raise LookupError("Élément de suivi introuvable.")
                if str(row["assigned_to"]) != str(actor_id) and actor_role not in {"ADMIN", "DIRECTION"}:
                    raise PermissionError("Seul le responsable affecté ou la direction peut modifier ce suivi.")
                allowed = {
                    "OPEN": {"IN_PROGRESS"},
                    "IN_PROGRESS": {"OPEN", "COMPLETED"},
                    "COMPLETED": set(),
                }
                if status not in allowed[row["status"]]:
                    raise ValueError("Transition de suivi non autorisée.")
                if status == "COMPLETED" and row["request_status"] not in {"ISSUED", "REJECTED"}:
                    raise ValueError("Le suivi ne peut être clôturé avant la décision finale du dossier.")
                conn.execute(
                    """UPDATE secretariat_work_items SET status=?,notes=COALESCE(?,notes),updated_at=?
                       WHERE tenant_id=? AND request_id=?""",
                    (status, notes, now, str(tenant_id), str(request_id)),
                )
                self._event(conn, tenant_id, UUID(row["id"]), actor_id, "STATUS_CHANGED",
                            {"from": row["status"], "to": status})
                conn.commit()
            except Exception:
                conn.rollback()
                raise
        return self.get_item(tenant_id, request_id)

    def list_notifications(self, tenant_id: UUID, user_id: UUID, unread_only: bool = False,
                           limit: int = 100, offset: int = 0) -> list[dict]:
        if not 1 <= limit <= 200 or offset < 0:
            raise ValueError("Pagination invalide.")
        query = """SELECT id,request_id,event_key,title,body,created_at,read_at
                   FROM secretariat_notifications WHERE tenant_id=? AND recipient_user_id=?"""
        params: list[object] = [str(tenant_id), str(user_id)]
        if unread_only:
            query += " AND read_at IS NULL"
        query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
        params.extend((limit, offset))
        with self._database.connect() as conn:
            return [dict(row) for row in conn.execute(query, params).fetchall()]

    def mark_notification_read(self, tenant_id: UUID, user_id: UUID, notification_id: UUID) -> None:
        with self._database.connect() as conn:
            updated = conn.execute(
                """UPDATE secretariat_notifications SET read_at=?
                   WHERE tenant_id=? AND recipient_user_id=? AND id=? AND read_at IS NULL""",
                (self._now(), str(tenant_id), str(user_id), str(notification_id)),
            )
        if updated.rowcount != 1:
            raise LookupError("Notification non trouvée ou déjà lue.")
