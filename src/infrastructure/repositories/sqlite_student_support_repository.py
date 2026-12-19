import json
from datetime import date, datetime, timezone
from uuid import UUID, uuid4


class SQLiteStudentSupportRepository:
    def __init__(self, database):
        self._database = database

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _event(conn, tenant_id, intervention_id, actor_id, event_type, details=None):
        conn.execute(
            """INSERT INTO student_support_intervention_events
               (id,tenant_id,intervention_id,actor_user_id,event_type,details_json,occurred_at)
               VALUES (?,?,?,?,?,?,?)""",
            (str(uuid4()), str(tenant_id), str(intervention_id), str(actor_id), event_type,
             json.dumps(details or {}, ensure_ascii=False), SQLiteStudentSupportRepository._now()),
        )

    def create(self, tenant_id: UUID, actor_id: UUID, data: dict) -> dict:
        intervention_id = uuid4()
        now = self._now()
        try:
            follow_up = date.fromisoformat(str(data["follow_up_date"]))
        except (KeyError, ValueError) as exc:
            raise ValueError("La date de suivi est obligatoire et doit être valide.") from exc
        if follow_up < datetime.now(timezone.utc).date():
            raise ValueError("La date de suivi ne peut pas être dans le passé.")
        plan = data.get("action_plan")
        if not isinstance(plan, list) or not 1 <= len(plan) <= 10:
            raise ValueError("Le plan doit contenir entre une et dix actions.")
        clean_plan = []
        for action in plan:
            if not isinstance(action, str) or not action.strip() or len(action.strip()) > 500:
                raise ValueError("Chaque action doit contenir entre 1 et 500 caractères.")
            clean_plan.append(action.strip())
        objective = str(data.get("objective") or "").strip()
        if not objective or len(objective) > 1000:
            raise ValueError("L'objectif est obligatoire et limité à 1000 caractères.")
        intervention_type = data.get("intervention_type", "ACADEMIC")
        priority = data.get("priority", "MEDIUM")
        if intervention_type not in {"ACADEMIC", "ATTENDANCE", "FAMILY_SUPPORT", "WELLBEING", "OTHER"}:
            raise ValueError("Type d'intervention invalide.")
        if priority not in {"LOW", "MEDIUM", "HIGH", "URGENT"}:
            raise ValueError("Priorité invalide.")
        risk_level = data.get("source_risk_level")
        risk_score = data.get("source_risk_score")
        if risk_level is not None and risk_level not in {"LOW", "MEDIUM", "HIGH"}:
            raise ValueError("Niveau de risque invalide.")
        if risk_score is not None and (not isinstance(risk_score, int) or not 0 <= risk_score <= 100):
            raise ValueError("Score de risque invalide.")

        with self._database.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                if conn.execute(
                    "SELECT 1 FROM students WHERE tenant_id=? AND id=?",
                    (str(tenant_id), str(data["student_id"])),
                ).fetchone() is None:
                    raise LookupError("Élève introuvable dans cet établissement.")
                if conn.execute(
                    "SELECT 1 FROM academic_periods WHERE tenant_id=? AND id=?",
                    (str(tenant_id), str(data["academic_period_id"])),
                ).fetchone() is None:
                    raise LookupError("Période scolaire introuvable dans cet établissement.")
                member = conn.execute(
                    """SELECT role FROM memberships WHERE tenant_id=? AND user_id=? AND active=1
                       AND lifecycle_status='ACTIVE'
                       AND role IN ('ADMIN','DIRECTION','PROF','TEACHER')""",
                    (str(tenant_id), str(data["assigned_to"])),
                ).fetchone()
                if member is None:
                    raise LookupError("Le responsable doit être un enseignant ou un membre de direction actif.")
                conn.execute(
                    """INSERT INTO student_support_interventions
                       (id,tenant_id,student_id,academic_period_id,assigned_to,created_by,
                        intervention_type,priority,objective,action_plan_json,source_risk_level,
                        source_risk_score,follow_up_date,status,created_at,updated_at)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,'PLANNED',?,?)""",
                    (str(intervention_id), str(tenant_id), str(data["student_id"]),
                     str(data["academic_period_id"]), str(data["assigned_to"]), str(actor_id),
                     intervention_type, priority, objective, json.dumps(clean_plan, ensure_ascii=False),
                     risk_level, risk_score, follow_up.isoformat(), now, now),
                )
                self._event(conn, tenant_id, intervention_id, actor_id, "CREATED",
                            {"assigned_to": str(data["assigned_to"]), "follow_up_date": follow_up.isoformat()})
                conn.commit()
            except Exception:
                conn.rollback()
                raise
        return self.get(tenant_id, intervention_id)

    def list_interventions(self, tenant_id: UUID, assigned_to: UUID | None = None,
             status: str | None = None, limit: int = 100, offset: int = 0) -> list[dict]:
        if status and status not in {"PLANNED", "IN_PROGRESS", "COMPLETED", "CANCELLED"}:
            raise ValueError("Filtre de statut invalide.")
        if not 1 <= limit <= 200 or offset < 0:
            raise ValueError("Pagination invalide.")
        query = """SELECT i.*,s.first_name AS student_first_name,s.last_name AS student_last_name,
                          u.email AS assigned_email,p.name AS academic_period_name
                   FROM student_support_interventions i
                   JOIN students s ON s.id=i.student_id AND s.tenant_id=i.tenant_id
                   JOIN users u ON u.id=i.assigned_to
                   JOIN academic_periods p ON p.id=i.academic_period_id AND p.tenant_id=i.tenant_id
                   WHERE i.tenant_id=?"""
        params: list[object] = [str(tenant_id)]
        if assigned_to:
            query += " AND i.assigned_to=?"
            params.append(str(assigned_to))
        if status:
            query += " AND i.status=?"
            params.append(status)
        query += " ORDER BY CASE WHEN i.status IN ('COMPLETED','CANCELLED') THEN 1 ELSE 0 END,i.follow_up_date,i.created_at DESC LIMIT ? OFFSET ?"
        params.extend((limit, offset))
        with self._database.connect() as conn:
            return [self._serialize(row) for row in conn.execute(query, params).fetchall()]

    def get(self, tenant_id: UUID, intervention_id: UUID) -> dict:
        with self._database.connect() as conn:
            row = conn.execute(
                """SELECT i.*,s.first_name AS student_first_name,s.last_name AS student_last_name,
                          u.email AS assigned_email,p.name AS academic_period_name
                   FROM student_support_interventions i
                   JOIN students s ON s.id=i.student_id AND s.tenant_id=i.tenant_id
                   JOIN users u ON u.id=i.assigned_to
                   JOIN academic_periods p ON p.id=i.academic_period_id AND p.tenant_id=i.tenant_id
                   WHERE i.tenant_id=? AND i.id=?""",
                (str(tenant_id), str(intervention_id)),
            ).fetchone()
        if row is None:
            raise LookupError("Plan de suivi introuvable.")
        return self._serialize(row)

    def update_status(self, tenant_id: UUID, intervention_id: UUID, actor_id: UUID,
                      actor_role: str, status: str, outcome: str | None = None) -> dict:
        if status not in {"IN_PROGRESS", "COMPLETED", "CANCELLED"}:
            raise ValueError("Statut de suivi invalide.")
        if status == "COMPLETED" and not (outcome or "").strip():
            raise ValueError("Un bilan est obligatoire pour clôturer un suivi.")
        if outcome is not None and len(outcome.strip()) > 2000:
            raise ValueError("Le bilan est limité à 2000 caractères.")
        now = self._now()
        with self._database.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute(
                    "SELECT assigned_to,status FROM student_support_interventions WHERE tenant_id=? AND id=?",
                    (str(tenant_id), str(intervention_id)),
                ).fetchone()
                if row is None:
                    raise LookupError("Plan de suivi introuvable.")
                if str(row["assigned_to"]) != str(actor_id) and actor_role not in {"ADMIN", "DIRECTION"}:
                    raise PermissionError("Seul l'enseignant responsable ou la direction peut modifier ce suivi.")
                transitions = {
                    "PLANNED": {"IN_PROGRESS", "CANCELLED"},
                    "IN_PROGRESS": {"COMPLETED", "CANCELLED"},
                    "COMPLETED": set(),
                    "CANCELLED": set(),
                }
                if status not in transitions[row["status"]]:
                    raise ValueError("Transition de suivi non autorisée.")
                conn.execute(
                    """UPDATE student_support_interventions SET status=?,outcome=?,updated_at=?
                       WHERE tenant_id=? AND id=?""",
                    (status, outcome.strip() if outcome else None, now, str(tenant_id), str(intervention_id)),
                )
                self._event(conn, tenant_id, intervention_id, actor_id, "STATUS_CHANGED",
                            {"from": row["status"], "to": status, "outcome_recorded": bool(outcome)})
                conn.commit()
            except Exception:
                conn.rollback()
                raise
        return self.get(tenant_id, intervention_id)

    @staticmethod
    def _serialize(row) -> dict:
        result = dict(row)
        result["action_plan"] = json.loads(result.pop("action_plan_json"))
        return result

    def teacher_summary(self, tenant_id: UUID) -> list[dict]:
        with self._database.connect() as conn:
            rows = conn.execute(
                """SELECT i.assigned_to,u.email,
                          SUM(CASE WHEN i.status='PLANNED' THEN 1 ELSE 0 END) AS planned,
                          SUM(CASE WHEN i.status='IN_PROGRESS' THEN 1 ELSE 0 END) AS in_progress,
                          SUM(CASE WHEN i.status='COMPLETED' THEN 1 ELSE 0 END) AS completed,
                          SUM(CASE WHEN i.status IN ('PLANNED','IN_PROGRESS') AND i.follow_up_date<date('now') THEN 1 ELSE 0 END) AS overdue_followups
                   FROM student_support_interventions i JOIN users u ON u.id=i.assigned_to
                   WHERE i.tenant_id=? GROUP BY i.assigned_to,u.email ORDER BY u.email""",
                (str(tenant_id),),
            ).fetchall()
        return [dict(row) for row in rows]
