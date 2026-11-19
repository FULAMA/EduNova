import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from uuid import UUID

from src.identity.application.interfaces.password_hasher import PasswordHasher
from src.identity.application.interfaces.student_account_lifecycle_repository import StudentAccountLifecycleRepository


class StudentAccountLifecycle:
    """Issues supervised, single-use activations for an exact student record."""

    def __init__(self, repository: StudentAccountLifecycleRepository, password_hasher: PasswordHasher):
        self._repository = repository
        self._password_hasher = password_hasher

    def issue(self, tenant_id: UUID, student_id: UUID, admin_id: UUID) -> dict:
        token = secrets.token_urlsafe(32)
        expires_at = datetime.now(timezone.utc) + timedelta(hours=24)
        self._repository.issue(tenant_id, student_id, admin_id, self._digest(token), expires_at)
        return {"token": token, "expires_at": expires_at.isoformat()}

    def status(self, tenant_id: UUID, student_id: UUID) -> dict | None:
        return self._repository.status(tenant_id, student_id)

    def revoke(self, tenant_id: UUID, student_id: UUID) -> bool:
        return self._repository.revoke(tenant_id, student_id, datetime.now(timezone.utc))

    def activate(self, token: str, password: str) -> dict:
        if len(password) < 8:
            raise ValueError("Le mot de passe doit contenir au moins 8 caractères.")
        if not token or len(token) > 256:
            raise ValueError("Invitation invalide ou expirée.")
        now = datetime.now(timezone.utc)
        token_hash = self._digest(token)
        self._repository.ensure_valid(token_hash, now)
        identifier = self._repository.activate(token_hash, self._password_hasher.hash(password), now)
        return {"login_identifier": identifier}

    @staticmethod
    def _digest(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()
