from dataclasses import dataclass, field, replace
from datetime import datetime
from enum import Enum
from uuid import UUID

from src.shared.domain.lifecycle import (
    LifecycleAuditEvent,
    create_lifecycle_event,
)


class MembershipStatus(str, Enum):
    PENDING = "PENDING"
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    REVOKED = "REVOKED"

    @property
    def grants_access(self) -> bool:
        return self is MembershipStatus.ACTIVE


class MembershipRole(str, Enum):
    ADMIN = "ADMIN"
    DIRECTION = "DIRECTION"
    PROF = "PROF"
    STUDENT = "STUDENT"
    PARENT = "PARENT"
    ACCOUNTANT = "ACCOUNTANT"
    CASHIER = "CASHIER"
    SECRETARIAT = "SECRETARIAT"

    @classmethod
    def parse(cls, value: str) -> "MembershipRole":
        normalized = value.strip().upper()
        if not normalized:
            raise ValueError("Le role ne peut pas etre vide.")
        if normalized == "TEACHER":
            normalized = "PROF"
        try:
            return cls(normalized)
        except ValueError as exc:
            raise ValueError("Le role de membership n'est pas canonique.") from exc


@dataclass(frozen=True)
class Membership:
    id: UUID
    user_id: UUID
    tenant_id: UUID
    role: MembershipRole | str
    active: bool = True
    status: MembershipStatus | None = None
    lifecycle_event: LifecycleAuditEvent | None = field(
        default=None,
        compare=False,
        repr=False,
    )

    def __post_init__(self):
        role = (
            self.role
            if isinstance(self.role, MembershipRole)
            else MembershipRole.parse(self.role)
        )
        object.__setattr__(self, "role", role)
        if self.status is None:
            status = (
                MembershipStatus.ACTIVE
                if self.active
                else MembershipStatus.SUSPENDED
            )
            object.__setattr__(self, "status", status)
        elif not isinstance(self.status, MembershipStatus):
            raise TypeError("Le statut de membership est invalide.")
        object.__setattr__(
            self,
            "active",
            self.status.grants_access,
        )
        if self.status is None:
            raise RuntimeError("Le statut de membership n'a pas été initialisé.")

    def approve(
        self,
        actor_id: UUID,
        actor_role: str,
        *,
        occurred_at: datetime | None = None,
    ) -> "Membership":
        return self._transition(
            MembershipStatus.ACTIVE,
            actor_id,
            actor_role,
            allowed_roles=frozenset({"ADMIN", "DIRECTION"}),
            occurred_at=occurred_at,
        )

    def suspend(
        self,
        actor_id: UUID,
        actor_role: str,
        reason: str,
        *,
        occurred_at: datetime | None = None,
    ) -> "Membership":
        return self._transition(
            MembershipStatus.SUSPENDED,
            actor_id,
            actor_role,
            allowed_roles=frozenset({"ADMIN"}),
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
    ) -> "Membership":
        return self._transition(
            MembershipStatus.ACTIVE,
            actor_id,
            actor_role,
            allowed_roles=frozenset({"ADMIN"}),
            occurred_at=occurred_at,
        )

    def revoke(
        self,
        actor_id: UUID,
        actor_role: str,
        reason: str,
        *,
        occurred_at: datetime | None = None,
    ) -> "Membership":
        return self._transition(
            MembershipStatus.REVOKED,
            actor_id,
            actor_role,
            allowed_roles=frozenset({"ADMIN"}),
            reason=reason,
            reason_required=True,
            occurred_at=occurred_at,
        )

    def assign_role(
        self,
        actor_id: UUID,
        actor_role: str,
        new_role: str,
        reason: str | None = None,
        *,
        occurred_at: datetime | None = None,
    ) -> "Membership":
        current = self.status
        if current is None:
            raise RuntimeError("Le statut de membership n'a pas été initialisé.")
        if self.user_id == actor_id:
            raise ValueError("Un utilisateur ne peut pas modifier son propre role.")
        target = MembershipRole.parse(new_role)
        if target not in (
            MembershipRole.ACCOUNTANT,
            MembershipRole.CASHIER,
            MembershipRole.SECRETARIAT,
        ):
            raise ValueError(
                "Seuls les rôles financiers et le rôle SECRETARIAT peuvent être attribués ici."
            )
        event = create_lifecycle_event(
            aggregate_type="MEMBERSHIP",
            aggregate_id=self.id,
            tenant_id=self.tenant_id,
            from_status=f"ROLE:{MembershipRole(self.role).value}",
            to_status=f"ROLE:{target.value}",
            actor_id=actor_id,
            actor_role=actor_role,
            allowed_roles=frozenset({"ADMIN", "DIRECTION"}),
            reason=reason,
            occurred_at=occurred_at,
        )
        return replace(self, role=target, lifecycle_event=event)

    def _transition(
        self,
        target: MembershipStatus,
        actor_id: UUID,
        actor_role: str,
        *,
        allowed_roles: frozenset[str],
        reason: str | None = None,
        reason_required: bool = False,
        occurred_at: datetime | None = None,
    ) -> "Membership":
        current = self.status
        if current is None:
            raise RuntimeError("Le statut de membership n'a pas été initialisé.")
        transitions = {
            MembershipStatus.PENDING: {MembershipStatus.ACTIVE},
            MembershipStatus.ACTIVE: {
                MembershipStatus.SUSPENDED,
                MembershipStatus.REVOKED,
            },
            MembershipStatus.SUSPENDED: {
                MembershipStatus.ACTIVE,
                MembershipStatus.REVOKED,
            },
            MembershipStatus.REVOKED: set(),
        }
        if target not in transitions[current]:
            raise ValueError(
                f"Transition interdite: {current.value} -> {target.value}."
            )
        event = create_lifecycle_event(
            aggregate_type="MEMBERSHIP",
            aggregate_id=self.id,
            tenant_id=self.tenant_id,
            from_status=current.value,
            to_status=target.value,
            actor_id=actor_id,
            actor_role=actor_role,
            allowed_roles=allowed_roles,
            reason=reason,
            reason_required=reason_required,
            occurred_at=occurred_at,
        )
        return replace(
            self,
            active=target.grants_access,
            status=target,
            lifecycle_event=event,
        )
