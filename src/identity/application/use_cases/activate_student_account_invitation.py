import re
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID, uuid4

from src.identity.application.interfaces.password_hasher import PasswordHasher
from src.identity.application.interfaces.student_account_invitation_repository import (
    StudentAccountInvitationRepository,
)
from src.identity.application.interfaces.user_repository import UserRepository


@dataclass(frozen=True)
class ActivatedStudentAccount:
    student_id: UUID
    email: str


class ActivateStudentAccountInvitation:
    """Use a school's single-use invitation to provision a student login."""

    def __init__(
        self,
        invitations: StudentAccountInvitationRepository,
        users: UserRepository,
        password_hasher: PasswordHasher,
    ):
        self._invitations = invitations
        self._users = users
        self._password_hasher = password_hasher

    def execute(self, token: str, email: str, password: str) -> ActivatedStudentAccount:
        normalized_email = email.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", normalized_email):
            raise ValueError("Une adresse e-mail valide est requise.")
        if len(password) < 8 or len(password) > 128:
            raise ValueError("Le mot de passe doit contenir entre 8 et 128 caractères.")
        if not token or len(token) > 256:
            raise ValueError("Invitation élève invalide.")
        now = datetime.now(timezone.utc)
        if not self._invitations.is_pending(token, now):
            raise ValueError("Invitation invalide, expirée, révoquée ou déjà utilisée.")

        existing = self._users.find_by_email(normalized_email)
        if existing is not None:
            if not existing.is_active or not self._password_hasher.verify(
                password, existing.password_hash
            ):
                raise PermissionError("Adresse e-mail ou mot de passe invalide.")
            user_id = existing.id
            password_hash = existing.password_hash
            create_user = False
        else:
            user_id = uuid4()
            password_hash = self._password_hasher.hash(password)
            create_user = True

        student_id = self._invitations.activate_account(
            token,
            normalized_email,
            user_id,
            password_hash,
            create_user=create_user,
            now=now,
        )
        return ActivatedStudentAccount(student_id=student_id, email=normalized_email)
