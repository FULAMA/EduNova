import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from src.infrastructure.persistence.database import SQLiteDatabase


class SQLiteStaffHRRepository:
    def __init__(self, database: SQLiteDatabase):
        self._database = database

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _audit(conn, tenant_id, actor_id, action, aggregate_type, aggregate_id, details=None):
        conn.execute(
            """INSERT INTO staff_hr_audit
               (id, tenant_id, actor_user_id, action, aggregate_type, aggregate_id, details_json, occurred_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (str(uuid4()), str(tenant_id), str(actor_id), action, aggregate_type,
             str(aggregate_id), json.dumps(details or {}, ensure_ascii=False), SQLiteStaffHRRepository._now()),
        )

    def upsert_profile(self, tenant_id: UUID, user_id: UUID, actor_id: UUID, data: dict) -> dict:
        first = data["first_name"].strip()
        last = data["last_name"].strip()
        position = data["position"].strip()
        if not first or not last or not position:
            raise ValueError("Prénom, nom et fonction sont obligatoires.")
        profile_id = uuid4()
        now = self._now()
        with self._database.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                member = conn.execute(
                    "SELECT role FROM memberships WHERE tenant_id = ? AND user_id = ? AND active = 1 AND lifecycle_status = 'ACTIVE'",
                    (str(tenant_id), str(user_id)),
                ).fetchone()
                if member is None:
                    raise LookupError("Le compte ne possède pas d'accès actif à cet établissement.")
                if member["role"] not in {"ADMIN", "DIRECTION", "PROF", "ACCOUNTANT", "CASHIER"}:
                    raise ValueError("Seul un membre du personnel peut posséder un dossier RH.")
                row = conn.execute(
                    "SELECT id FROM staff_profiles WHERE tenant_id = ? AND user_id = ?",
                    (str(tenant_id), str(user_id)),
                ).fetchone()
                if row:
                    profile_id = UUID(row["id"])
                    conn.execute(
                        """UPDATE staff_profiles SET first_name=?, last_name=?, professional_phone=?,
                           staff_code=?, position=?, department=?, hire_date=?, employment_status=?, updated_at=?
                           WHERE tenant_id=? AND id=?""",
                        (first, last, data.get("professional_phone"), data.get("staff_code"), position,
                         data.get("department"), data.get("hire_date"), data.get("employment_status", "ACTIVE"),
                         now, str(tenant_id), str(profile_id)),
                    )
                    action = "PROFILE_UPDATED"
                else:
                    conn.execute(
                        """INSERT INTO staff_profiles
                           (id, tenant_id, user_id, first_name, last_name, professional_phone, staff_code,
                            position, department, hire_date, employment_status, created_at, updated_at)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (str(profile_id), str(tenant_id), str(user_id), first, last,
                         data.get("professional_phone"), data.get("staff_code"), position,
                         data.get("department"), data.get("hire_date"), data.get("employment_status", "ACTIVE"),
                         now, now),
                    )
                    action = "PROFILE_CREATED"
                self._audit(conn, tenant_id, actor_id, action, "STAFF_PROFILE", profile_id,
                            {"user_id": str(user_id), "position": position})
                conn.commit()
            except Exception:
                conn.rollback()
                raise
        return self.get_profile(tenant_id, profile_id)

    def intelligence_summary(self, tenant_id: UUID) -> dict[str, object]:
        """Return tenant-scoped HR counters only; never expose staff identities or leave reasons."""
        with self._database.connect() as conn:
            profile_rows = conn.execute(
                "SELECT employment_status, COUNT(*) AS total FROM staff_profiles WHERE tenant_id=? GROUP BY employment_status",
                (str(tenant_id),),
            ).fetchall()
            leave_rows = conn.execute(
                "SELECT status, COUNT(*) AS total FROM staff_leave_requests WHERE tenant_id=? GROUP BY status",
                (str(tenant_id),),
            ).fetchall()
            invitation_rows = conn.execute(
                "SELECT status, COUNT(*) AS total FROM staff_invitations WHERE tenant_id=? GROUP BY status",
                (str(tenant_id),),
            ).fetchall()
        return {
            "staff_by_status": {str(row["employment_status"]): int(row["total"]) for row in profile_rows},
            "leave_requests_by_status": {str(row["status"]): int(row["total"]) for row in leave_rows},
            "invitations_by_status": {str(row["status"]): int(row["total"]) for row in invitation_rows},
        }

    def get_profile(self, tenant_id: UUID, profile_id: UUID) -> dict:
        with self._database.connect() as conn:
            row = conn.execute(
                """SELECT p.*, u.email FROM staff_profiles p JOIN users u ON u.id=p.user_id
                   WHERE p.tenant_id=? AND p.id=?""", (str(tenant_id), str(profile_id))
            ).fetchone()
        if row is None:
            raise LookupError("Dossier professionnel introuvable.")
        return dict(row)

    def get_profile_for_user(self, tenant_id: UUID, user_id: UUID) -> dict:
        with self._database.connect() as conn:
            row = conn.execute(
                """SELECT p.*, u.email FROM staff_profiles p JOIN users u ON u.id=p.user_id
                   WHERE p.tenant_id=? AND p.user_id=?""", (str(tenant_id), str(user_id))
            ).fetchone()
        if row is None:
            raise LookupError("Votre dossier professionnel n'est pas encore créé.")
        return dict(row)

    def list_my_leaves(self, tenant_id: UUID, user_id: UUID) -> list[dict]:
        profile = self.get_profile_for_user(tenant_id, user_id)
        with self._database.connect() as conn:
            rows = conn.execute(
                """SELECT id, leave_type, start_date, end_date, reason, status,
                          decision_reason, requested_at, reviewed_at
                   FROM staff_leave_requests
                   WHERE tenant_id=? AND staff_profile_id=?
                   ORDER BY requested_at DESC LIMIT 100""",
                (str(tenant_id), profile["id"]),
            ).fetchall()
        return [dict(row) for row in rows]

    def list_profiles(self, tenant_id: UUID, status: str | None = None, search: str | None = None,
                      limit: int = 50, offset: int = 0) -> list[dict]:
        if status and status not in {"ACTIVE", "ON_LEAVE", "SUSPENDED", "ENDED"}:
            raise ValueError("Filtre de statut RH invalide.")
        if not 1 <= limit <= 100 or offset < 0:
            raise ValueError("Pagination invalide.")
        query = """SELECT p.*, u.email FROM staff_profiles p JOIN users u ON u.id=p.user_id
                   WHERE p.tenant_id=?"""
        params: list[object] = [str(tenant_id)]
        if status:
            query += " AND p.employment_status=?"
            params.append(status)
        if search and search.strip():
            term = f"%{search.strip().lower()}%"
            query += " AND (LOWER(p.first_name || ' ' || p.last_name) LIKE ? OR LOWER(u.email) LIKE ? OR LOWER(COALESCE(p.staff_code,'')) LIKE ?)"
            params.extend((term, term, term))
        query += " ORDER BY p.last_name, p.first_name LIMIT ? OFFSET ?"
        params.extend((limit, offset))
        with self._database.connect() as conn:
            return [dict(row) for row in conn.execute(query, params).fetchall()]

    def create_contract(self, tenant_id: UUID, profile_id: UUID, actor_id: UUID, data: dict) -> dict:
        contract_id = uuid4()
        with self._database.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                if not conn.execute("SELECT 1 FROM staff_profiles WHERE tenant_id=? AND id=?",
                                    (str(tenant_id), str(profile_id))).fetchone():
                    raise LookupError("Dossier professionnel introuvable.")
                if data.get("end_date") and data["end_date"] < data["start_date"]:
                    raise ValueError("La fin du contrat précède son début.")
                conn.execute(
                    """INSERT INTO staff_contracts
                       (id,tenant_id,staff_profile_id,contract_type,reference,start_date,end_date,status,notes,created_by,created_at)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                    (str(contract_id), str(tenant_id), str(profile_id), data["contract_type"],
                     data.get("reference"), data["start_date"], data.get("end_date"),
                     data.get("status", "DRAFT"), data.get("notes"), str(actor_id), self._now()),
                )
                self._audit(conn, tenant_id, actor_id, "CONTRACT_CREATED", "STAFF_CONTRACT", contract_id,
                            {"contract_type": data["contract_type"], "status": data.get("status", "DRAFT")})
                conn.commit()
            except Exception:
                conn.rollback()
                raise
        return self.get_contract(tenant_id, contract_id)

    def get_contract(self, tenant_id: UUID, contract_id: UUID) -> dict:
        with self._database.connect() as conn:
            row = conn.execute("SELECT * FROM staff_contracts WHERE tenant_id=? AND id=?",
                               (str(tenant_id), str(contract_id))).fetchone()
        if row is None:
            raise LookupError("Contrat introuvable.")
        return dict(row)

    def list_contracts(self, tenant_id: UUID, profile_id: UUID) -> list[dict]:
        with self._database.connect() as conn:
            return [dict(r) for r in conn.execute(
                "SELECT * FROM staff_contracts WHERE tenant_id=? AND staff_profile_id=? ORDER BY start_date DESC",
                (str(tenant_id), str(profile_id))).fetchall()]

    def create_assignment(self, tenant_id: UUID, profile_id: UUID, actor_id: UUID, data: dict) -> dict:
        assignment_id = uuid4()
        with self._database.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                if not conn.execute("SELECT 1 FROM staff_profiles WHERE tenant_id=? AND id=?",
                                    (str(tenant_id), str(profile_id))).fetchone():
                    raise LookupError("Dossier professionnel introuvable.")
                if data.get("end_date") and data["end_date"] < data["start_date"]:
                    raise ValueError("La fin de l'affectation précède son début.")
                assignment_type = data["assignment_type"]
                target_id = data.get("target_id")
                target_tables = {"CLASS": "academic_classes", "SUBJECT": "subjects"}
                if assignment_type in target_tables:
                    if target_id is None:
                        raise ValueError("Une cible est obligatoire pour cette affectation.")
                    target_table = target_tables[assignment_type]
                    target = conn.execute(
                        f"SELECT active FROM {target_table} WHERE tenant_id=? AND id=?",
                        (str(tenant_id), str(target_id)),
                    ).fetchone()
                    if target is None:
                        raise LookupError("La cible de l'affectation est introuvable dans cet établissement.")
                    if not bool(target["active"]):
                        raise ValueError("Une cible inactive ne peut pas recevoir une nouvelle affectation.")
                elif target_id is not None:
                    raise ValueError("Cette catégorie d'affectation ne doit pas référencer une cible.")
                conn.execute(
                    """INSERT INTO staff_assignments
                       (id,tenant_id,staff_profile_id,assignment_type,target_id,label,start_date,end_date,status,assigned_by,created_at)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                    (str(assignment_id), str(tenant_id), str(profile_id), data["assignment_type"],
                     str(data["target_id"]) if data.get("target_id") else None, data["label"],
                     data["start_date"], data.get("end_date"), data.get("status", "ACTIVE"),
                     str(actor_id), self._now()),
                )
                self._audit(conn, tenant_id, actor_id, "ASSIGNMENT_CREATED", "STAFF_ASSIGNMENT", assignment_id,
                            {"type": data["assignment_type"], "label": data["label"]})
                conn.commit()
            except Exception:
                conn.rollback()
                raise
        with self._database.connect() as conn:
            row = conn.execute("SELECT * FROM staff_assignments WHERE tenant_id=? AND id=?",
                               (str(tenant_id), str(assignment_id))).fetchone()
        return dict(row)

    def list_assignments(self, tenant_id: UUID, profile_id: UUID) -> list[dict]:
        with self._database.connect() as conn:
            return [dict(r) for r in conn.execute(
                "SELECT * FROM staff_assignments WHERE tenant_id=? AND staff_profile_id=? ORDER BY start_date DESC",
                (str(tenant_id), str(profile_id))).fetchall()]

    def request_leave(self, tenant_id: UUID, profile_id: UUID, actor_id: UUID, data: dict) -> dict:
        leave_id = uuid4()
        if data["end_date"] < data["start_date"]:
            raise ValueError("La fin du congé précède son début.")
        with self._database.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                profile = conn.execute("SELECT user_id FROM staff_profiles WHERE tenant_id=? AND id=?",
                                       (str(tenant_id), str(profile_id))).fetchone()
                if profile is None:
                    raise LookupError("Dossier professionnel introuvable.")
                if str(profile["user_id"]) != str(actor_id):
                    raise PermissionError("Un membre ne peut soumettre que sa propre demande de congé.")
                overlap = conn.execute(
                    """SELECT 1 FROM staff_leave_requests
                       WHERE tenant_id=? AND staff_profile_id=? AND status IN ('PENDING','APPROVED')
                         AND start_date <= ? AND end_date >= ? LIMIT 1""",
                    (str(tenant_id), str(profile_id), data["end_date"], data["start_date"]),
                ).fetchone()
                if overlap:
                    raise ValueError("Une demande en attente ou approuvée chevauche déjà cette période.")
                conn.execute(
                    """INSERT INTO staff_leave_requests
                       (id,tenant_id,staff_profile_id,leave_type,start_date,end_date,reason,status,requested_at)
                       VALUES (?,?,?,?,?,?,?,'PENDING',?)""",
                    (str(leave_id), str(tenant_id), str(profile_id), data["leave_type"],
                     data["start_date"], data["end_date"], data.get("reason"), self._now()),
                )
                self._audit(conn, tenant_id, actor_id, "LEAVE_REQUESTED", "STAFF_LEAVE", leave_id,
                            {"leave_type": data["leave_type"], "start_date": data["start_date"], "end_date": data["end_date"]})
                conn.commit()
            except Exception:
                conn.rollback()
                raise
        return self.get_leave(tenant_id, leave_id)

    def get_leave(self, tenant_id: UUID, leave_id: UUID) -> dict:
        with self._database.connect() as conn:
            row = conn.execute("SELECT * FROM staff_leave_requests WHERE tenant_id=? AND id=?",
                               (str(tenant_id), str(leave_id))).fetchone()
        if row is None:
            raise LookupError("Demande de congé introuvable.")
        return dict(row)

    def list_leaves(self, tenant_id: UUID, status: str | None = None, profile_id: UUID | None = None) -> list[dict]:
        if status and status not in {"PENDING", "APPROVED", "REJECTED", "CANCELLED"}:
            raise ValueError("Filtre de statut invalide.")
        query = "SELECT * FROM staff_leave_requests WHERE tenant_id=?"
        params: list[object] = [str(tenant_id)]
        if status:
            query += " AND status=?"
            params.append(status)
        if profile_id:
            query += " AND staff_profile_id=?"
            params.append(str(profile_id))
        query += " ORDER BY requested_at DESC LIMIT 200"
        with self._database.connect() as conn:
            return [dict(r) for r in conn.execute(query, params).fetchall()]

    def decide_leave(self, tenant_id: UUID, leave_id: UUID, actor_id: UUID, decision: str,
                     reason: str | None = None) -> dict:
        if decision not in {"APPROVED", "REJECTED"}:
            raise ValueError("Décision invalide.")
        if decision == "REJECTED" and not (reason and reason.strip()):
            raise ValueError("Un motif est obligatoire pour refuser un congé.")
        with self._database.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute("SELECT status, staff_profile_id FROM staff_leave_requests WHERE tenant_id=? AND id=?",
                                   (str(tenant_id), str(leave_id))).fetchone()
                if row is None:
                    raise LookupError("Demande de congé introuvable.")
                if row["status"] != "PENDING":
                    raise ValueError("Cette demande a déjà été traitée.")
                if decision == "APPROVED":
                    conflict = conn.execute(
                        """SELECT 1 FROM staff_leave_requests
                           WHERE tenant_id=? AND staff_profile_id=? AND id<>? AND status='APPROVED'
                             AND start_date <= (SELECT end_date FROM staff_leave_requests WHERE id=?)
                             AND end_date >= (SELECT start_date FROM staff_leave_requests WHERE id=?)
                           LIMIT 1""",
                        (str(tenant_id), row["staff_profile_id"], str(leave_id), str(leave_id), str(leave_id)),
                    ).fetchone()
                    if conflict:
                        raise ValueError("Une absence approuvée chevauche déjà cette période.")
                now = self._now()
                conn.execute(
                    """UPDATE staff_leave_requests SET status=?, decision_reason=?, reviewed_by=?, reviewed_at=?
                       WHERE tenant_id=? AND id=? AND status='PENDING'""",
                    (decision, reason, str(actor_id), now, str(tenant_id), str(leave_id)),
                )
                self._audit(conn, tenant_id, actor_id, "LEAVE_" + decision, "STAFF_LEAVE", leave_id,
                            {"decision": decision})
                conn.commit()
            except Exception:
                conn.rollback()
                raise
        return self.get_leave(tenant_id, leave_id)

    def create_invitation(self, tenant_id: UUID, actor_id: UUID, actor_role: str,
                          email: str, role: str, expires_in_hours: int = 72) -> tuple[dict, str]:
        email = email.strip().lower()
        role = role.strip().upper()
        allowed = {"ADMIN", "DIRECTION", "PROF", "ACCOUNTANT", "CASHIER", "SECRETARIAT"}
        if role not in allowed:
            raise ValueError("Rôle d'invitation non autorisé.")
        if actor_role != "ADMIN" and role != "PROF":
            raise PermissionError("Seul un administrateur peut inviter un administrateur ou un membre de direction.")
        if not email or "@" not in email or not 1 <= expires_in_hours <= 168:
            raise ValueError("Adresse e-mail ou durée d'invitation invalide.")
        token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        invitation_id = uuid4()
        now = datetime.now(timezone.utc)
        with self._database.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                existing_member = conn.execute(
                    """SELECT m.id FROM memberships m
                       JOIN users u ON u.id=m.user_id
                       WHERE m.tenant_id=? AND LOWER(u.email)=? LIMIT 1""",
                    (str(tenant_id), email),
                ).fetchone()
                if existing_member:
                    raise ValueError("Ce compte possède déjà un rattachement à cet établissement.")
                pending = conn.execute(
                    "SELECT id FROM staff_invitations WHERE tenant_id=? AND LOWER(email)=? AND status='PENDING'",
                    (str(tenant_id), email),
                ).fetchone()
                if pending:
                    raise ValueError("Une invitation est déjà en attente pour cette adresse.")
                conn.execute(
                    """INSERT INTO staff_invitations
                       (id,tenant_id,email,role,token_hash,status,expires_at,created_by,created_at)
                       VALUES (?,?,?,?,?,'PENDING',?,?,?)""",
                    (str(invitation_id), str(tenant_id), email, role, token_hash,
                     (now + timedelta(hours=expires_in_hours)).isoformat(), str(actor_id), now.isoformat()),
                )
                self._audit(conn, tenant_id, actor_id, "INVITATION_CREATED", "STAFF_INVITATION", invitation_id,
                            {"email": email, "role": role})
                conn.commit()
            except Exception:
                conn.rollback()
                raise
        return ({"id": invitation_id, "email": email, "role": role, "status": "PENDING",
                 "expires_at": (now + timedelta(hours=expires_in_hours)).isoformat()}, token)

    def list_invitations(self, tenant_id: UUID) -> list[dict]:
        with self._database.connect() as conn:
            rows = conn.execute(
                """SELECT id,email,role,status,expires_at,created_by,created_at,accepted_at,revoked_at
                   FROM staff_invitations WHERE tenant_id=? ORDER BY created_at DESC LIMIT 200""",
                (str(tenant_id),),
            ).fetchall()
        return [dict(r) for r in rows]

    def revoke_invitation(self, tenant_id: UUID, invitation_id: UUID, actor_id: UUID) -> None:
        with self._database.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                updated = conn.execute(
                    "UPDATE staff_invitations SET status='REVOKED',revoked_at=? WHERE tenant_id=? AND id=? AND status='PENDING'",
                    (self._now(), str(tenant_id), str(invitation_id)),
                )
                if updated.rowcount != 1:
                    raise LookupError("Invitation active introuvable.")
                self._audit(conn, tenant_id, actor_id, "INVITATION_REVOKED", "STAFF_INVITATION", invitation_id)
                conn.commit()
            except Exception:
                conn.rollback()
                raise

    def accept_invitation(self, token: str, user_id: UUID, email: str) -> dict:
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        with self._database.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute("SELECT * FROM staff_invitations WHERE token_hash=?",
                                   (token_hash,)).fetchone()
                if row is None or row["status"] != "PENDING":
                    raise LookupError("Invitation invalide, expirée ou déjà utilisée.")
                if datetime.fromisoformat(row["expires_at"]) <= datetime.now(timezone.utc):
                    conn.execute(
                        "UPDATE staff_invitations SET status='EXPIRED' WHERE id=? AND status='PENDING'",
                        (row["id"],),
                    )
                    self._audit(
                        conn, UUID(row["tenant_id"]), UUID(row["created_by"]),
                        "INVITATION_EXPIRED", "STAFF_INVITATION", row["id"],
                        {"detected_during_acceptance_by": str(user_id)},
                    )
                    conn.commit()
                    raise LookupError("Cette invitation a expiré.")
                if row["email"].lower() != email.strip().lower():
                    raise PermissionError("Cette invitation ne correspond pas à votre adresse e-mail.")
                existing = conn.execute(
                    "SELECT id FROM memberships WHERE user_id=? AND tenant_id=?",
                    (str(user_id), row["tenant_id"]),
                ).fetchone()
                if existing:
                    raise ValueError("Ce compte possède déjà un rattachement à cet établissement.")
                membership_id = str(uuid4())
                conn.execute(
                    """INSERT INTO memberships(id,user_id,tenant_id,role,active,lifecycle_status)
                       VALUES (?,?,?,?,1,'ACTIVE')""",
                    (membership_id, str(user_id), row["tenant_id"], row["role"]),
                )
                conn.execute(
                    """UPDATE staff_invitations SET status='ACCEPTED',accepted_by=?,accepted_at=?
                       WHERE id=? AND status='PENDING'""",
                    (str(user_id), self._now(), row["id"]),
                )
                self._audit(conn, UUID(row["tenant_id"]), user_id, "INVITATION_ACCEPTED",
                            "STAFF_INVITATION", row["id"], {"role": row["role"]})
                conn.commit()
                return {"tenant_id": row["tenant_id"], "membership_id": membership_id, "role": row["role"]}
            except Exception:
                if conn.in_transaction:
                    conn.rollback()
                raise
