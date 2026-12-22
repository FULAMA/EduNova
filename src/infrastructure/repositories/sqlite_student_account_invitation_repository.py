import hashlib
from datetime import datetime
from uuid import UUID, uuid4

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

    def is_pending(self, token: str, now: datetime) -> bool:
        if not token or len(token) > 256:
            return False
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        with self._database.connect() as connection:
            row = connection.execute(
                """
                SELECT 1 FROM student_account_invitations
                WHERE token_hash = ? AND status = 'PENDING' AND expires_at > ?
                """,
                (token_hash, now.isoformat()),
            ).fetchone()
        return row is not None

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

    def activate_account(
        self,
        token: str,
        email: str,
        user_id: UUID,
        password_hash: str,
        *,
        create_user: bool,
        now: datetime,
    ) -> UUID:
        if not token or len(token) > 256:
            raise ValueError("Invitation élève invalide.")
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        normalized_email = email.strip().lower()

        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            invitation = connection.execute(
                """
                SELECT invitation.id, invitation.tenant_id, invitation.student_id,
                       invitation.enrollment_id, invitation.expires_at, tenant.active
                FROM student_account_invitations invitation
                JOIN tenants tenant ON tenant.id = invitation.tenant_id
                WHERE invitation.token_hash = ? AND invitation.status = 'PENDING'
                """,
                (token_hash,),
            ).fetchone()
            if invitation is None:
                raise ValueError("Invitation invalide, expirée, révoquée ou déjà utilisée.")
            if not invitation["active"]:
                raise PermissionError("L’établissement associé à cette invitation est désactivé.")
            if datetime.fromisoformat(invitation["expires_at"]) <= now:
                connection.execute(
                    "UPDATE student_account_invitations SET status = 'EXPIRED' WHERE id = ?",
                    (invitation["id"],),
                )
                connection.commit()
                raise ValueError("Invitation élève expirée.")

            enrollment = connection.execute(
                """
                SELECT 1
                FROM enrollments enrollment
                JOIN academic_years academic_year
                  ON academic_year.tenant_id = enrollment.tenant_id
                 AND academic_year.id = enrollment.academic_year_id
                JOIN students student
                  ON student.tenant_id = enrollment.tenant_id
                 AND student.id = enrollment.student_id
                WHERE enrollment.tenant_id = ? AND enrollment.student_id = ?
                  AND enrollment.id = ? AND enrollment.status = 'ACTIVE'
                  AND enrollment.end_date IS NULL AND academic_year.status = 'ACTIVE'
                  AND student.active = 1 AND student.lifecycle_status = 'ENROLLED'
                """,
                (
                    invitation["tenant_id"], invitation["student_id"],
                    invitation["enrollment_id"],
                ),
            ).fetchone()
            if enrollment is None:
                raise ValueError("L'inscription associée à cette invitation n'est plus active.")

            existing_email = connection.execute(
                "SELECT id FROM users WHERE lower(email) = ?",
                (normalized_email,),
            ).fetchone()
            if create_user:
                if existing_email is not None:
                    raise PermissionError("Adresse e-mail ou mot de passe invalide.")
                connection.execute(
                    """
                    INSERT INTO users (
                        id, email, password_hash, role, is_active, lifecycle_status,
                        two_factor_enabled, two_factor_secret
                    ) VALUES (?, ?, ?, 'STUDENT', 1, 'ACTIVE', 0, NULL)
                    """,
                    (str(user_id), normalized_email, password_hash),
                )
            else:
                account = connection.execute(
                    """
                    SELECT id, email, is_active, lifecycle_status
                    FROM users WHERE id = ?
                    """,
                    (str(user_id),),
                ).fetchone()
                if (
                    account is None
                    or account["email"].strip().lower() != normalized_email
                    or not account["is_active"]
                    or account["lifecycle_status"] != "ACTIVE"
                    or existing_email is None
                    or existing_email["id"] != str(user_id)
                ):
                    raise PermissionError("Adresse e-mail ou mot de passe invalide.")

            membership = connection.execute(
                """
                SELECT role, active, lifecycle_status
                FROM memberships WHERE user_id = ? AND tenant_id = ?
                """,
                (str(user_id), invitation["tenant_id"]),
            ).fetchone()
            if membership is None:
                connection.execute(
                    """
                    INSERT INTO memberships (
                        id, user_id, tenant_id, role, active, lifecycle_status
                    ) VALUES (?, ?, ?, 'STUDENT', 1, 'ACTIVE')
                    """,
                    (str(uuid4()), str(user_id), invitation["tenant_id"]),
                )
            elif (
                membership["role"].strip().upper() != "STUDENT"
                or not membership["active"]
                or membership["lifecycle_status"] != "ACTIVE"
            ):
                raise PermissionError("Ce compte ne peut pas être associé comme élève dans cet établissement.")

            existing_link = connection.execute(
                """
                SELECT 1 FROM student_user_links
                WHERE tenant_id = ? AND (student_id = ? OR user_id = ?)
                LIMIT 1
                """,
                (invitation["tenant_id"], invitation["student_id"], str(user_id)),
            ).fetchone()
            if existing_link is not None:
                raise ValueError("Ce compte ou cet élève est déjà associé.")

            connection.execute(
                """
                INSERT INTO student_user_links (
                    tenant_id, user_id, student_id, created_by, created_at
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    invitation["tenant_id"], str(user_id), invitation["student_id"],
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
                raise ValueError("Invitation élève déjà consommée.")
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
