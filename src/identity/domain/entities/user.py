from dataclasses import dataclass, field, replace
from datetime import datetime
from enum import Enum
from uuid import UUID

from src.shared.domain.lifecycle import (
    LifecycleAuditEvent,
    create_lifecycle_event,
)


class UserStatus(str, Enum):
    PENDING = "PENDING"
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    DEACTIVATED = "DEACTIVATED"

    @property
    def can_login(self) -> bool:
        return self is UserStatus.ACTIVE


@dataclass
class User:
    id: UUID
    email: str
    password_hash: str
    role: str
    is_active: bool = True
    two_factor_enabled: bool = False
    two_factor_secret: str | None = None
    status: UserStatus | None = None
    lifecycle_event: LifecycleAuditEvent | None = field(
        default=None,
        compare=False,
        repr=False,
    )

    def __post_init__(self):
        if self.status is None:
            self.status = (
                UserStatus.ACTIVE if self.is_active else UserStatus.SUSPENDED
            )
        elif not isinstance(self.status, UserStatus):
            raise TypeError("Le statut du compte est invalide.")
        self.is_active = self.is_active and self.status.can_login

        if not self.email.strip():
            raise ValueError(
                "L email ne peut pas etre vide."
            )

        if not self.password_hash.strip():
            raise ValueError(
                "Le hash du mot de passe ne peut pas etre vide."
            )

        if not self.role.strip():
            raise ValueError(
                "Le role ne peut pas etre vide."
            )

    def activate(
        self,
        actor_id: UUID,
        actor_role: str,
        *,
        occurred_at: datetime | None = None,
    ) -> "User":
        return self._transition(
            UserStatus.ACTIVE,
            actor_id,
            actor_role,
            occurred_at=occurred_at,
        )

    def suspend(
        self,
        actor_id: UUID,
        actor_role: str,
        reason: str,
        *,
        occurred_at: datetime | None = None,
    ) -> "User":
        return self._transition(
            UserStatus.SUSPENDED,
            actor_id,
            actor_role,
            reason=reason,
            reason_required=True,
            occurred_at=occurred_at,
        )

    def reactivate(
        self,
        actor_id: UUID,
        actor_role: str,
        *,
        occurred_at: datetime | None = None,
    ) -> "User":
        return self._transition(
            UserStatus.ACTIVE,
            actor_id,
            actor_role,
            occurred_at=occurred_at,
        )

    def deactivate(
        self,
        actor_id: UUID,
        actor_role: str,
        reason: str,
        *,
        occurred_at: datetime | None = None,
    ) -> "User":
        return self._transition(
            UserStatus.DEACTIVATED,
            actor_id,
            actor_role,
            reason=reason,
            reason_required=True,
            occurred_at=occurred_at,
        )

    def _transition(
        self,
        target: UserStatus,
        actor_id: UUID,
        actor_role: str,
        *,
        reason: str | None = None,
        reason_required: bool = False,
        occurred_at: datetime | None = None,
    ) -> "User":
        current = self.status
        if current is None:
            raise RuntimeError("Le statut du compte n'a pas été initialisé.")
        allowed = {
            UserStatus.PENDING: {UserStatus.ACTIVE},
            UserStatus.ACTIVE: {UserStatus.SUSPENDED, UserStatus.DEACTIVATED},
            UserStatus.SUSPENDED: {UserStatus.ACTIVE, UserStatus.DEACTIVATED},
            UserStatus.DEACTIVATED: set(),
        }
        if target not in allowed[current]:
            raise ValueError(
                f"Transition interdite: {current.value} -> {target.value}."
            )
        event = create_lifecycle_event(
            aggregate_type="USER",
            aggregate_id=self.id,
            tenant_id=None,
            from_status=current.value,
            to_status=target.value,
            actor_id=actor_id,
            actor_role=actor_role,
            allowed_roles=frozenset({"ADMIN"}),
            reason=reason,
            reason_required=reason_required,
            occurred_at=occurred_at,
        )
        return replace(
            self,
            status=target,
            is_active=target.can_login,
            lifecycle_event=event,
        )
