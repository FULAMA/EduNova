import hashlib
from datetime import datetime
from uuid import UUID

from src.identity.application.interfaces.student_account_invitation_repository import (
    StudentAccountInvitationRepository,
)
from src.identity.domain.entities.student_account_invitation import (
    StudentAccountInvitation,
)
from src.infrastructure.persistence.database import SQLiteDatabase


class SQLiteStudentAccountInvitationRepository(StudentAccountInvitationRepository):
    def __init__(self, database: SQLiteDatabase):
        self._database = database

    def find_active_enrollment_id(
        self, tenant_id: UUID, student_id: UUID
    ) -> UUID | None:
        with self._database.connect() as connection:
            row = connection.execute(
                """
                SELECT e.id
                FROM enrollments e
                JOIN academic_years ay
                  ON ay.tenant_id = e.tenant_id
                 AND ay.id = e.academic_year_id
                JOIN students s
                  ON s.tenant_id = e.tenant_id
                 AND s.id = e.student_id
                WHERE e.tenant_id = ? AND e.student_id = ?
                  AND e.status = 'ACTIVE' AND e.end_date IS NULL
                  AND ay.status = 'ACTIVE'
                  AND s.lifecycle_status = 'ENROLLED'
                ORDER BY e.enrollment_date DESC
                LIMIT 1
                """,
                (str(tenant_id), str(student_id)),
            ).fetchone()
        return UUID(row["id"]) if row is not None else None

    def issue(self, invitation: StudentAccountInvitation, now: datetime) -> None:
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                """
                UPDATE student_account_invitations
                SET status = 'EXPIRED'
                WHERE tenant_id = ? AND student_id = ?
                  AND status = 'PENDING' AND expires_at <= ?
                """,
                (str(invitation.tenant_id), str(invitation.student_id), now.isoformat()),
            )
            connection.execute(
                """
                UPDATE student_account_invitations
                SET status = 'REVOKED', revoked_at = ?
                WHERE tenant_id = ? AND student_id = ? AND status = 'PENDING'
                """,
                (now.isoformat(), str(invitation.tenant_id), str(invitation.student_id)),
            )
            connection.execute(
                """
                INSERT INTO student_account_invitations (
                    id, tenant_id, student_id, enrollment_id, token_hash, status,
                    created_by, created_at, expires_at
                ) VALUES (?, ?, ?, ?, ?, 'PENDING', ?, ?, ?)
                """,
                (
                    str(invitation.id), str(invitation.tenant_id),
                    str(invitation.student_id), str(invitation.enrollment_id),
                    invitation.token_hash, str(invitation.created_by), invitation.created_at.isoformat(),
                    invitation.expires_at.isoformat(),
                ),
            )

    def consume(
        self, tenant_id: UUID, token: str, user_id: UUID, now: datetime
    ) -> UUID:
        if not token or len(token) > 256:
            raise ValueError("Invitation eleve invalide.")
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()

        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            invitation = connection.execute(
                """
                SELECT id, student_id, enrollment_id, expires_at
                FROM student_account_invitations
                WHERE tenant_id = ? AND token_hash = ? AND status = 'PENDING'
                """,
                (str(tenant_id), token_hash),
            ).fetchone()
            if invitation is None:
                raise ValueError("Invitation invalide, expiree, revoquee ou deja utilisee.")

            if datetime.fromisoformat(invitation["expires_at"]) <= now:
                connection.execute(
                    "UPDATE student_account_invitations SET status = 'EXPIRED' WHERE id = ?",
                    (invitation["id"],),
                )
                connection.commit()
                raise ValueError("Invitation eleve expiree.")

            account = connection.execute(
                """
                SELECT u.is_active, u.lifecycle_status, m.active,
                       m.lifecycle_status AS membership_status, m.role, t.active AS tenant_active
                FROM users u
                JOIN memberships m ON m.user_id = u.id AND m.tenant_id = ?
                JOIN tenants t ON t.id = m.tenant_id
                WHERE u.id = ?
                """,
                (str(tenant_id), str(user_id)),
            ).fetchone()
            if (
                account is None
                or not account["is_active"]
                or account["lifecycle_status"] != "ACTIVE"
                or not account["active"]
                or account["membership_status"] != "ACTIVE"
                or account["tenant_active"] != 1
                or account["role"].strip().upper() != "STUDENT"
            ):
                raise PermissionError("Un compte eleve actif dans cet etablissement est requis.")

            enrollment = connection.execute(
                """
                SELECT e.id
                FROM enrollments e
                JOIN academic_years ay
                  ON ay.tenant_id = e.tenant_id AND ay.id = e.academic_year_id
                JOIN students s
                  ON s.tenant_id = e.tenant_id AND s.id = e.student_id
                WHERE e.tenant_id = ? AND e.student_id = ?
                  AND e.id = ? AND e.status = 'ACTIVE' AND e.end_date IS NULL
                  AND ay.status = 'ACTIVE'
                  AND s.active = 1 AND s.lifecycle_status = 'ENROLLED'
                """,
                (str(tenant_id), invitation["student_id"], invitation["enrollment_id"]),
            ).fetchone()
            if enrollment is None:
                raise ValueError("L'inscription associee a cette invitation n'est plus active.")

            existing = connection.execute(
                """
                SELECT 1 FROM student_user_links
                WHERE tenant_id = ? AND (student_id = ? OR user_id = ?)
                LIMIT 1
                """,
                (str(tenant_id), invitation["student_id"], str(user_id)),
            ).fetchone()
            if existing is not None:
                raise ValueError("Ce compte ou cet eleve est deja associe.")

            connection.execute(
                """
                INSERT INTO student_user_links (
                    tenant_id, user_id, student_id, created_by, created_at
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    str(tenant_id), str(user_id), invitation["student_id"],
                    str(user_id), now.isoformat(),
                ),
            )
            updated = connection.execute(
                """
                UPDATE student_account_invitations
                SET status = 'CONSUMED', consumed_at = ?
                WHERE id = ? AND status = 'PENDING' AND expires_at > ?
                """,
                (now.isoformat(), invitation["id"], now.isoformat()),
            )
            if updated.rowcount != 1:
                raise ValueError("Invitation eleve deja consommee.")
            return UUID(invitation["student_id"])

    def find_current(
        self, tenant_id: UUID, student_id: UUID, now: datetime
    ) -> StudentAccountInvitation | None:
        with self._database.connect() as connection:
            row = connection.execute(
                """
                SELECT id, tenant_id, student_id, enrollment_id, token_hash, status,
                       created_by, created_at, expires_at, consumed_at, revoked_at
                FROM student_account_invitations
                WHERE tenant_id = ? AND student_id = ?
                ORDER BY created_at DESC LIMIT 1
                """,
                (str(tenant_id), str(student_id)),
            ).fetchone()
        if row is None:
            return None
        status = row["status"]
        if status == "PENDING" and datetime.fromisoformat(row["expires_at"]) <= now:
            status = "EXPIRED"
        return StudentAccountInvitation(
            id=UUID(row["id"]), tenant_id=UUID(row["tenant_id"]),
            student_id=UUID(row["student_id"]),
            enrollment_id=UUID(row["enrollment_id"]), token_hash=row["token_hash"],
            status=status, created_by=UUID(row["created_by"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            expires_at=datetime.fromisoformat(row["expires_at"]),
            consumed_at=datetime.fromisoformat(row["consumed_at"]) if row["consumed_at"] else None,
            revoked_at=datetime.fromisoformat(row["revoked_at"]) if row["revoked_at"] else None,
        )

    def revoke_pending(
        self, tenant_id: UUID, student_id: UUID, now: datetime
    ) -> bool:
        with self._database.connect() as connection:
            cursor = connection.execute(
                """
                UPDATE student_account_invitations
                SET status = 'REVOKED', revoked_at = ?
                WHERE tenant_id = ? AND student_id = ?
                  AND status = 'PENDING' AND expires_at > ?
                """,
                (now.isoformat(), str(tenant_id), str(student_id), now.isoformat()),
            )
            return cursor.rowcount > 0

    def has_active_account(self, tenant_id: UUID, student_id: UUID) -> bool:
        with self._database.connect() as connection:
            row = connection.execute(
                """
                SELECT 1 FROM student_user_links sul
                JOIN users u ON u.id = sul.user_id
                WHERE sul.tenant_id = ? AND sul.student_id = ?
                  AND u.is_active = 1
                LIMIT 1
                """,
                (str(tenant_id), str(student_id)),
            ).fetchone()
        return row is not None

    def linked_login_identifier(
        self, tenant_id: UUID, student_id: UUID
    ) -> str | None:
        with self._database.connect() as connection:
            row = connection.execute(
                """
                SELECT u.email FROM student_user_links sul
                JOIN users u ON u.id = sul.user_id
                WHERE sul.tenant_id = ? AND sul.student_id = ?
                  AND u.is_active = 1
                LIMIT 1
                """,
                (str(tenant_id), str(student_id)),
            ).fetchone()
        return row["email"] if row is not None else None
