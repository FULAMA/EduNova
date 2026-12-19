import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from src.identity.application.interfaces.guardian_account_invitation_repository import (
    GuardianAccountInvitationRepository,
)
from src.infrastructure.persistence.database import SQLiteDatabase


class SQLiteGuardianAccountInvitationRepository(GuardianAccountInvitationRepository):
    def __init__(self, database: SQLiteDatabase):
        self._database = database

    def issue(
        self, tenant_id: UUID, student_id: UUID, relationship_id: UUID, actor_id: UUID
    ) -> dict:
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(hours=48)
        token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()

        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            relation = connection.execute(
                """
                SELECT rel.guardian_id, guardian.email
                FROM student_guardian_relationships rel
                JOIN student_guardians guardian
                  ON guardian.tenant_id = rel.tenant_id
                 AND guardian.id = rel.guardian_id
                WHERE rel.tenant_id = ? AND rel.student_id = ?
                  AND rel.id = ? AND rel.status = 'ACTIVE'
                """,
                (str(tenant_id), str(student_id), str(relationship_id)),
            ).fetchone()
            if relation is None:
                raise LookupError("Relation responsable-eleve active introuvable.")
            target_email = (relation["email"] or "").strip().lower()
            if not target_email:
                raise ValueError(
                    "Ce responsable ne possède pas d'adresse email enregistrée. "
                    "Une vérification assistée par l'établissement est nécessaire."
                )

            connection.execute(
                """
                UPDATE guardian_account_invitations
                SET status = 'EXPIRED'
                WHERE tenant_id = ? AND relationship_id = ?
                  AND status = 'PENDING' AND expires_at <= ?
                """,
                (str(tenant_id), str(relationship_id), now.isoformat()),
            )
            connection.execute(
                """
                UPDATE guardian_account_invitations
                SET status = 'REVOKED', revoked_at = ?
                WHERE tenant_id = ? AND relationship_id = ? AND status = 'PENDING'
                """,
                (now.isoformat(), str(tenant_id), str(relationship_id)),
            )
            invitation_id = uuid4()
            connection.execute(
                """
                INSERT INTO guardian_account_invitations (
                    id, tenant_id, student_id, guardian_id, relationship_id,
                    target_email, token_hash, status, created_by, created_at, expires_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'PENDING', ?, ?, ?)
                """,
                (
                    str(invitation_id), str(tenant_id), str(student_id),
                    relation["guardian_id"], str(relationship_id), target_email,
                    token_hash, str(actor_id), now.isoformat(), expires_at.isoformat(),
                ),
            )

        return {
            "invitation_id": invitation_id,
            "token": token,
            "target_email": target_email,
            "expires_at": expires_at,
        }

    def consume(self, tenant_id: UUID, token: str, parent_user_id: UUID) -> dict:
        if not token or len(token) > 256:
            raise ValueError("Invitation parent invalide.")
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        now = datetime.now(timezone.utc)

        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            invitation = connection.execute(
                """
                SELECT * FROM guardian_account_invitations
                WHERE tenant_id = ? AND token_hash = ? AND status = 'PENDING'
                """,
                (str(tenant_id), token_hash),
            ).fetchone()
            if invitation is None:
                raise ValueError("Invitation invalide, expirée ou déjà utilisée.")
            if datetime.fromisoformat(invitation["expires_at"]) <= now:
                connection.execute(
                    """
                    UPDATE guardian_account_invitations SET status = 'EXPIRED'
                    WHERE id = ? AND status = 'PENDING'
                    """,
                    (invitation["id"],),
                )
                connection.commit()
                raise ValueError("Invitation parent expirée.")

            parent = connection.execute(
                """
                SELECT u.email, u.is_active, u.lifecycle_status,
                       m.role, m.active, m.lifecycle_status AS membership_status,
                       t.active AS tenant_active
                FROM users u
                JOIN memberships m ON m.user_id = u.id AND m.tenant_id = ?
                JOIN tenants t ON t.id = m.tenant_id
                WHERE u.id = ?
                """,
                (str(tenant_id), str(parent_user_id)),
            ).fetchone()
            if (
                parent is None
                or not parent["is_active"]
                or parent["lifecycle_status"] != "ACTIVE"
                or not parent["active"]
                or parent["membership_status"] != "ACTIVE"
                or parent["tenant_active"] != 1
                or parent["role"].strip().upper() != "PARENT"
            ):
                raise PermissionError("Un compte parent actif dans cet établissement est requis.")
            if (parent["email"] or "").strip().lower() != invitation["target_email"]:
                raise PermissionError(
                    "L'adresse du compte parent ne correspond pas au contact enregistré par l'école."
                )

            relation = connection.execute(
                """
                SELECT rel.relationship_type, guardian.email
                FROM student_guardian_relationships rel
                JOIN student_guardians guardian
                  ON guardian.tenant_id = rel.tenant_id
                 AND guardian.id = rel.guardian_id
                WHERE rel.tenant_id = ? AND rel.student_id = ?
                  AND rel.guardian_id = ? AND rel.id = ? AND rel.status = 'ACTIVE'
                """,
                (
                    invitation["tenant_id"], invitation["student_id"],
                    invitation["guardian_id"], invitation["relationship_id"],
                ),
            ).fetchone()
            if (
                relation is None
                or (relation["email"] or "").strip().lower() != invitation["target_email"]
            ):
                raise ValueError("La relation familiale ou le contact a été modifié depuis l'invitation.")

            relationship_type = relation["relationship_type"]
            if relationship_type not in {"FATHER", "MOTHER"}:
                relationship_type = "LEGAL_GUARDIAN"

            connection.execute(
                """
                INSERT INTO parent_student_links (
                    tenant_id, parent_user_id, student_id, relationship_type,
                    created_by, created_at, status, guardian_relationship_id
                ) VALUES (?, ?, ?, ?, ?, ?, 'ACTIVE', ?)
                ON CONFLICT (tenant_id, parent_user_id, student_id) DO UPDATE SET
                    relationship_type = excluded.relationship_type,
                    created_by = excluded.created_by,
                    created_at = excluded.created_at,
                    status = 'ACTIVE',
                    guardian_relationship_id = excluded.guardian_relationship_id
                """,
                (
                    invitation["tenant_id"], str(parent_user_id),
                    invitation["student_id"], relationship_type,
                    invitation["created_by"], now.isoformat(),
                    invitation["relationship_id"],
                ),
            )
            updated = connection.execute(
                """
                UPDATE guardian_account_invitations
                SET status = 'CONSUMED', consumed_at = ?, consumed_by = ?
                WHERE id = ? AND status = 'PENDING'
                """,
                (now.isoformat(), str(parent_user_id), invitation["id"]),
            )
            if updated.rowcount != 1:
                raise ValueError("Invitation déjà consommée.")

        return {
            "student_id": UUID(invitation["student_id"]),
            "relationship_type": relationship_type,
        }

    def revoke(
        self, tenant_id: UUID, student_id: UUID, relationship_id: UUID
    ) -> bool:
        now = datetime.now(timezone.utc).isoformat()
        with self._database.connect() as connection:
            cursor = connection.execute(
                """
                UPDATE guardian_account_invitations
                SET status = 'REVOKED', revoked_at = ?
                WHERE tenant_id = ? AND student_id = ?
                  AND relationship_id = ? AND status = 'PENDING'
                """,
                (now, str(tenant_id), str(student_id), str(relationship_id)),
            )
        return cursor.rowcount > 0
