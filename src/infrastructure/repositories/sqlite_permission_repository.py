import json
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from src.infrastructure.persistence.database import SQLiteDatabase


ROLE_DEFAULTS: dict[str, frozenset[str]] = {
    "ADMIN": frozenset({
        "intelligence.conversation.use", "intelligence.ai.consent.manage",
        "hr.directory.read", "hr.profile.write", "hr.contract.read", "hr.contract.write",
        "hr.assignment.write", "hr.leave.review", "hr.invitation.manage",
        "hr.self.read", "hr.leave.request", "permissions.manage", "permissions.delegate",
        "direction.dashboard.read", "direction.alerts.read", "finance.analytics.read", "finance.reconciliation.read", "finance.reconciliation.import",
        "secretariat.queue.read", "secretariat.workflow.manage", "secretariat.work_item.update",
        "admission.policy.read", "admission.policy.manage",
        "admission.application.create", "admission.application.read", "admission.application.update",
        "admission.documents.upload", "admission.documents.read", "admission.documents.verify",
        "admission.complement.request", "admission.application.submit",
        "admission.application.prepare_decision", "admission.application.accept",
        "admission.application.refuse", "admission.application.convert",
        "admission.application.expire",
        "pedagogy.intervention.manage", "pedagogy.intervention.update", "pedagogy.teacher.coaching.read",
    }),
    "DIRECTION": frozenset({
        "intelligence.conversation.use",
        "hr.directory.read", "hr.profile.write", "hr.contract.read", "hr.contract.write",
        "hr.assignment.write", "hr.leave.review", "hr.invitation.manage",
        "hr.self.read", "hr.leave.request", "permissions.delegate",
        "direction.dashboard.read", "direction.alerts.read", "finance.analytics.read", "finance.reconciliation.read", "finance.reconciliation.import", "secretariat.queue.read",
        "secretariat.workflow.manage", "secretariat.work_item.update",
        "admission.policy.read", "admission.policy.manage",
        "admission.application.create", "admission.application.read", "admission.application.update",
        "admission.documents.upload", "admission.documents.read", "admission.documents.verify",
        "admission.complement.request", "admission.application.submit",
        "admission.application.prepare_decision", "admission.application.accept",
        "admission.application.refuse", "admission.application.convert",
        "admission.application.expire",
        "pedagogy.intervention.manage", "pedagogy.intervention.update", "pedagogy.teacher.coaching.read",
    }),
    "SECRETARIAT": frozenset({
        "admission.policy.read", "admission.application.create", "admission.application.read",
        "admission.application.update", "admission.documents.upload", "admission.documents.read",
        "admission.documents.verify", "admission.complement.request",
        "admission.application.submit", "admission.application.prepare_decision",
    }),
    "PROF": frozenset({"intelligence.conversation.use", "hr.self.read", "hr.leave.request", "secretariat.work_item.update", "pedagogy.intervention.update"}),
    "TEACHER": frozenset({"intelligence.conversation.use", "hr.self.read", "hr.leave.request", "secretariat.work_item.update", "pedagogy.intervention.update"}),
    "ACCOUNTANT": frozenset({"intelligence.conversation.use", "hr.self.read", "hr.leave.request", "finance.analytics.read", "finance.reconciliation.read", "finance.reconciliation.import", "secretariat.work_item.update"}),
    "CASHIER": frozenset({"intelligence.conversation.use", "hr.self.read", "hr.leave.request", "secretariat.work_item.update"}),
    "PARENT": frozenset({"intelligence.conversation.use"}),
    "STUDENT": frozenset({"intelligence.conversation.use"}),
}

PERMISSION_KEYS = tuple(sorted({key for permissions in ROLE_DEFAULTS.values() for key in permissions}))


class SQLitePermissionRepository:
    def __init__(self, database: SQLiteDatabase):
        self._database = database

    @staticmethod
    def _now() -> datetime:
        return datetime.now(timezone.utc)

    @staticmethod
    def _role(conn, tenant_id: UUID, user_id: UUID) -> str:
        row = conn.execute(
            """SELECT role FROM memberships
               WHERE tenant_id=? AND user_id=?
                 AND active=1 AND lifecycle_status='ACTIVE'""",
            (str(tenant_id), str(user_id)),
        ).fetchone()
        if row is None:
            raise LookupError("Membre actif introuvable dans cet établissement.")
        role = str(row["role"]).upper()
        return "PROF" if role == "TEACHER" else role

    @staticmethod
    def _audit(conn, tenant_id, actor_id, action, target_id, permission_key, details=None):
        conn.execute(
            """INSERT INTO permission_audit
               (id,tenant_id,actor_user_id,action,target_user_id,permission_key,details_json,occurred_at)
               VALUES (?,?,?,?,?,?,?,?)""",
            (str(uuid4()), str(tenant_id), str(actor_id), action,
             str(target_id) if target_id else None, permission_key,
             json.dumps(details or {}, ensure_ascii=False), SQLitePermissionRepository._now().isoformat()),
        )

    @staticmethod
    def _override(conn, tenant_id: UUID, user_id: UUID, permission_key: str):
        return conn.execute(
            """SELECT effect,expires_at FROM membership_permission_overrides
               WHERE tenant_id=? AND user_id=? AND permission_key=? AND revoked_at IS NULL
               ORDER BY created_at DESC LIMIT 1""",
            (str(tenant_id), str(user_id), permission_key),
        ).fetchone()

    def has_permission(self, tenant_id: UUID, user_id: UUID, permission_key: str) -> bool:
        if permission_key not in PERMISSION_KEYS:
            return False
        now = self._now()
        with self._database.connect() as conn:
            try:
                role = self._role(conn, tenant_id, user_id)
            except LookupError:
                return False
            override = self._override(conn, tenant_id, user_id, permission_key)
            if override and (not override["expires_at"] or datetime.fromisoformat(override["expires_at"]) > now):
                return override["effect"] == "ALLOW"
            if override and override["expires_at"] and datetime.fromisoformat(override["expires_at"]) <= now:
                pass
            if permission_key in ROLE_DEFAULTS.get(role, frozenset()):
                return True
            delegation = conn.execute(
                """SELECT d.grantor_user_id FROM membership_delegations d
                   WHERE d.tenant_id=? AND d.grantee_user_id=? AND d.permission_key=?
                     AND d.revoked_at IS NULL AND d.starts_at<=? AND d.expires_at>?
                   ORDER BY d.created_at DESC LIMIT 1""",
                (str(tenant_id), str(user_id), permission_key, now.isoformat(), now.isoformat()),
            ).fetchone()
            if not delegation:
                return False
            grantor_id = UUID(delegation["grantor_user_id"])
            try:
                grantor_role = self._role(conn, tenant_id, grantor_id)
            except LookupError:
                # A delegation loses effect immediately when its grantor is no longer
                # an active member of the tenant. Authorization must fail closed.
                return False
            grantor_override = self._override(conn, tenant_id, grantor_id, permission_key)
            if grantor_override:
                grantor_override_expires = grantor_override["expires_at"]
                grantor_override_is_active = (
                    not grantor_override_expires
                    or datetime.fromisoformat(grantor_override_expires) > now
                )
                if grantor_override_is_active and grantor_override["effect"] == "DENY":
                    return False
            return permission_key in ROLE_DEFAULTS.get(grantor_role, frozenset())

    def list_my_permissions(self, tenant_id: UUID, user_id: UUID) -> list[dict]:
        with self._database.connect() as conn:
            self._role(conn, tenant_id, user_id)
        return [{"permission_key": key, "allowed": self.has_permission(tenant_id, user_id, key)}
                for key in PERMISSION_KEYS]

    def set_override(self, tenant_id: UUID, actor_id: UUID, target_id: UUID,
                     permission_key: str, effect: str, reason: str,
                     expires_in_days: int | None = None) -> dict:
        if permission_key not in PERMISSION_KEYS or permission_key in {"permissions.manage", "permissions.delegate"}:
            raise ValueError("Permission inconnue ou non modifiable.")
        if effect not in {"ALLOW", "DENY"} or not reason.strip():
            raise ValueError("Effet et justification sont obligatoires.")
        if expires_in_days is not None and not 1 <= expires_in_days <= 365:
            raise ValueError("Une dérogation ne peut dépasser 365 jours.")
        now = self._now()
        expires = (now + timedelta(days=expires_in_days)).isoformat() if expires_in_days else None
        override_id = uuid4()
        with self._database.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                if self._role(conn, tenant_id, actor_id) != "ADMIN":
                    raise PermissionError("Seul l'administrateur peut modifier les habilitations.")
                self._role(conn, tenant_id, target_id)
                conn.execute(
                    """UPDATE membership_permission_overrides SET revoked_at=?
                       WHERE tenant_id=? AND user_id=? AND permission_key=? AND revoked_at IS NULL""",
                    (now.isoformat(), str(tenant_id), str(target_id), permission_key),
                )
                conn.execute(
                    """INSERT INTO membership_permission_overrides
                       (id,tenant_id,user_id,permission_key,effect,reason,created_by,created_at,expires_at)
                       VALUES (?,?,?,?,?,?,?,?,?)""",
                    (str(override_id), str(tenant_id), str(target_id), permission_key,
                     effect, reason.strip(), str(actor_id), now.isoformat(), expires),
                )
                self._audit(conn, tenant_id, actor_id, "OVERRIDE_SET", target_id, permission_key,
                            {"effect": effect, "expires_at": expires})
                conn.commit()
            except Exception:
                conn.rollback()
                raise
        return {"id": str(override_id), "user_id": str(target_id), "permission_key": permission_key,
                "effect": effect, "expires_at": expires}

    def revoke_override(self, tenant_id: UUID, actor_id: UUID, target_id: UUID,
                        permission_key: str) -> None:
        if permission_key not in PERMISSION_KEYS or permission_key in {"permissions.manage", "permissions.delegate"}:
            raise ValueError("Permission inconnue ou non modifiable.")
        now = self._now().isoformat()
        with self._database.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                if self._role(conn, tenant_id, actor_id) != "ADMIN":
                    raise PermissionError("Seul l'administrateur peut modifier les habilitations.")
                self._role(conn, tenant_id, target_id)
                updated = conn.execute(
                    """UPDATE membership_permission_overrides SET revoked_at=?
                       WHERE tenant_id=? AND user_id=? AND permission_key=? AND revoked_at IS NULL""",
                    (now, str(tenant_id), str(target_id), permission_key),
                )
                if updated.rowcount != 1:
                    raise LookupError("Aucune dérogation active pour cette permission.")
                self._audit(conn, tenant_id, actor_id, "OVERRIDE_REVOKED", target_id, permission_key)
                conn.commit()
            except Exception:
                conn.rollback()
                raise

    def create_delegation(self, tenant_id: UUID, actor_id: UUID, grantee_id: UUID,
                          permission_key: str, reason: str, expires_in_days: int) -> dict:
        if permission_key not in PERMISSION_KEYS or permission_key in {"permissions.manage", "permissions.delegate"}:
            raise ValueError("Cette permission ne peut pas être déléguée.")
        if not reason.strip() or not 1 <= expires_in_days <= 30:
            raise ValueError("La justification est obligatoire et la durée maximale est de 30 jours.")
        now = self._now()
        delegation_id = uuid4()
        with self._database.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                grantor_role = self._role(conn, tenant_id, actor_id)
                self._role(conn, tenant_id, grantee_id)
                if actor_id == grantee_id:
                    raise ValueError("Une délégation à soi-même est interdite.")
                if grantor_role not in {"ADMIN", "DIRECTION"}:
                    raise PermissionError("Votre rôle ne peut pas déléguer des habilitations.")
                if permission_key not in ROLE_DEFAULTS.get(grantor_role, frozenset()):
                    raise PermissionError("Vous ne pouvez déléguer une permission que vous détenez par défaut.")
                override = self._override(conn, tenant_id, actor_id, permission_key)
                if override:
                    override_expires = override["expires_at"]
                    override_is_active = (
                        not override_expires
                        or datetime.fromisoformat(override_expires) > now
                    )
                    if override_is_active and override["effect"] == "DENY":
                        raise PermissionError("Cette permission vous est explicitement refusée.")
                active = conn.execute(
                    """SELECT 1 FROM membership_delegations
                       WHERE tenant_id=? AND grantor_user_id=? AND grantee_user_id=?
                         AND permission_key=? AND revoked_at IS NULL AND expires_at>? LIMIT 1""",
                    (str(tenant_id), str(actor_id), str(grantee_id), permission_key, now.isoformat()),
                ).fetchone()
                if active:
                    raise ValueError("Une délégation active existe déjà pour ce membre et cette permission.")
                conn.execute(
                    """UPDATE membership_delegations SET revoked_at=?
                       WHERE tenant_id=? AND grantor_user_id=? AND grantee_user_id=?
                         AND permission_key=? AND revoked_at IS NULL AND expires_at<=?""",
                    (now.isoformat(), str(tenant_id), str(actor_id), str(grantee_id),
                     permission_key, now.isoformat()),
                )
                expires = (now + timedelta(days=expires_in_days)).isoformat()
                conn.execute(
                    """INSERT INTO membership_delegations
                       (id,tenant_id,grantor_user_id,grantee_user_id,permission_key,reason,created_at,starts_at,expires_at)
                       VALUES (?,?,?,?,?,?,?,?,?)""",
                    (str(delegation_id), str(tenant_id), str(actor_id), str(grantee_id),
                     permission_key, reason.strip(), now.isoformat(), now.isoformat(), expires),
                )
                self._audit(conn, tenant_id, actor_id, "DELEGATION_CREATED", grantee_id, permission_key,
                            {"delegation_id": str(delegation_id), "expires_at": expires})
                conn.commit()
            except Exception:
                conn.rollback()
                raise
        return {"id": str(delegation_id), "grantor_user_id": str(actor_id),
                "grantee_user_id": str(grantee_id), "permission_key": permission_key,
                "expires_at": expires, "status": "ACTIVE"}

    def revoke_delegation(self, tenant_id: UUID, actor_id: UUID, delegation_id: UUID) -> None:
        now = self._now().isoformat()
        with self._database.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute(
                    "SELECT grantor_user_id,grantee_user_id,permission_key FROM membership_delegations WHERE tenant_id=? AND id=? AND revoked_at IS NULL",
                    (str(tenant_id), str(delegation_id)),
                ).fetchone()
                if row is None:
                    raise LookupError("Délégation active introuvable.")
                actor_role = self._role(conn, tenant_id, actor_id)
                if str(row["grantor_user_id"]) != str(actor_id) and actor_role != "ADMIN":
                    raise PermissionError("Seul le délégant ou un administrateur peut révoquer cette délégation.")
                conn.execute("UPDATE membership_delegations SET revoked_at=? WHERE tenant_id=? AND id=?",
                             (now, str(tenant_id), str(delegation_id)))
                self._audit(conn, tenant_id, actor_id, "DELEGATION_REVOKED",
                            UUID(row["grantee_user_id"]), row["permission_key"],
                            {"delegation_id": str(delegation_id)})
                conn.commit()
            except Exception:
                conn.rollback()
                raise

    def list_delegations(self, tenant_id: UUID, user_id: UUID) -> list[dict]:
        with self._database.connect() as conn:
            rows = conn.execute(
                """SELECT id,grantor_user_id,grantee_user_id,permission_key,reason,created_at,starts_at,expires_at,revoked_at
                   FROM membership_delegations WHERE tenant_id=?
                     AND (grantor_user_id=? OR grantee_user_id=?)
                   ORDER BY created_at DESC LIMIT 200""",
                (str(tenant_id), str(user_id), str(user_id)),
            ).fetchall()
        return [dict(row) for row in rows]
