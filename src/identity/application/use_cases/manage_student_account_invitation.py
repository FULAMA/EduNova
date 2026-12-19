import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from src.academic.application.interfaces.student_repository import StudentRepository
from src.identity.application.interfaces.student_account_invitation_repository import (
    StudentAccountInvitationRepository,
)
from src.identity.domain.entities.student_account_invitation import (
    StudentAccountInvitation,
)


@dataclass(frozen=True)
class StudentAccountInvitationStatus:
    status: str
    login_identifier: str | None
    expires_at: datetime | None


@dataclass(frozen=True)
class IssuedStudentAccountInvitation:
    token: str
    expires_at: datetime


class ManageStudentAccountInvitation:
    def __init__(
        self,
        invitations: StudentAccountInvitationRepository,
        students: StudentRepository,
    ):
        self._invitations = invitations
        self._students = students

    def get_status(
        self, tenant_id: UUID, student_id: UUID
    ) -> StudentAccountInvitationStatus:
        student = self._students.get_by_id_and_tenant(student_id, tenant_id)
        if student is None:
            raise ValueError("Eleve introuvable dans cet etablissement.")
        if self._invitations.has_active_account(tenant_id, student_id):
            return StudentAccountInvitationStatus(
                "ACTIVE",
                self._invitations.linked_login_identifier(tenant_id, student_id),
                None,
            )
        now = datetime.now(timezone.utc)
        invitation = self._invitations.find_current(tenant_id, student_id, now)
        if invitation is None:
            return StudentAccountInvitationStatus("NONE", None, None)
        status = invitation.status
        if status == "PENDING" and invitation.expires_at <= now:
            status = "EXPIRED"
        return StudentAccountInvitationStatus(
            status, None, invitation.expires_at
        )

    def issue(
        self, tenant_id: UUID, student_id: UUID, actor_id: UUID
    ) -> IssuedStudentAccountInvitation:
        student = self._students.get_by_id_and_tenant(student_id, tenant_id)
        if student is None or not student.active:
            raise ValueError("La fiche eleve est introuvable ou inactive.")
        if self._invitations.has_active_account(tenant_id, student_id):
            raise ValueError("Cet eleve possede deja un compte actif.")
        enrollment_id = self._invitations.find_active_enrollment_id(
            tenant_id, student_id
        )
        if enrollment_id is None:
            raise ValueError(
                "L eleve doit posseder une inscription active dans l annee scolaire en cours."
            )
        now = datetime.now(timezone.utc)
        token = secrets.token_urlsafe(32)
        expires_at = now + timedelta(hours=24)
        invitation = StudentAccountInvitation(
            id=uuid4(),
            tenant_id=tenant_id,
            student_id=student_id,
            enrollment_id=enrollment_id,
            token_hash=hashlib.sha256(token.encode("utf-8")).hexdigest(),
            status="PENDING",
            created_by=actor_id,
            created_at=now,
            expires_at=expires_at,
        )
        self._invitations.issue(invitation, now)
        return IssuedStudentAccountInvitation(token, expires_at)

    def revoke(
        self, tenant_id: UUID, student_id: UUID
    ) -> bool:
        student = self._students.get_by_id_and_tenant(student_id, tenant_id)
        if student is None:
            raise ValueError("Eleve introuvable dans cet etablissement.")
        return self._invitations.revoke_pending(
            tenant_id, student_id, datetime.now(timezone.utc)
        )
