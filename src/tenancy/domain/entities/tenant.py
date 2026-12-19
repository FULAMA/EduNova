from dataclasses import dataclass, field, replace
from datetime import datetime
from enum import Enum
from uuid import UUID

from src.shared.domain.lifecycle import (
    LifecycleAuditEvent,
    create_lifecycle_event,
)


class TenantStatus(str, Enum):
    PROVISIONING = "PROVISIONING"
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    CLOSED = "CLOSED"

    @property
    def is_operational(self) -> bool:
        return self is TenantStatus.ACTIVE


@dataclass(frozen=True)
class Tenant:
    id: UUID
    name: str
    slug: str
    active: bool = True
    status: TenantStatus | None = None
    lifecycle_event: LifecycleAuditEvent | None = field(
        default=None,
        compare=False,
        repr=False,
    )

    @property
    def tenant_uid(self) -> UUID:
        """Stable establishment identity; canonical storage field is tenants.id."""
        return self.id

    def __post_init__(self):
        if self.status is None:
            object.__setattr__(
                self,
                "status",
                TenantStatus.ACTIVE if self.active else TenantStatus.SUSPENDED,
            )
        elif not isinstance(self.status, TenantStatus):
            raise TypeError("Le statut du tenant est invalide.")
        object.__setattr__(
            self,
            "active",
            self.status.is_operational,
        )

        if not self.name.strip():
            raise ValueError("Le nom du tenant ne peut pas être vide.")

        if not self.slug.strip():
            raise ValueError("Le slug du tenant ne peut pas être vide.")

    def activate(
        self,
        actor_id: UUID,
        actor_role: str,
        *,
        occurred_at: datetime | None = None,
    ) -> "Tenant":
        return self._transition(
            TenantStatus.ACTIVE,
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
    ) -> "Tenant":
        return self._transition(
            TenantStatus.SUSPENDED,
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
    ) -> "Tenant":
        return self._transition(
            TenantStatus.ACTIVE,
            actor_id,
            actor_role,
            occurred_at=occurred_at,
        )

    def close(
        self,
        actor_id: UUID,
        actor_role: str,
        reason: str,
        *,
        occurred_at: datetime | None = None,
    ) -> "Tenant":
        return self._transition(
            TenantStatus.CLOSED,
            actor_id,
            actor_role,
            reason=reason,
            reason_required=True,
            occurred_at=occurred_at,
        )

    def _transition(
        self,
        target: TenantStatus,
        actor_id: UUID,
        actor_role: str,
        *,
        reason: str | None = None,
        reason_required: bool = False,
        occurred_at: datetime | None = None,
    ) -> "Tenant":
        current = self.status
        if current is None:
            raise RuntimeError("Le statut du tenant n'a pas été initialisé.")
        transitions = {
            TenantStatus.PROVISIONING: {TenantStatus.ACTIVE},
            TenantStatus.ACTIVE: {TenantStatus.SUSPENDED, TenantStatus.CLOSED},
            TenantStatus.SUSPENDED: {TenantStatus.ACTIVE, TenantStatus.CLOSED},
            TenantStatus.CLOSED: set(),
        }
        if target not in transitions[current]:
            raise ValueError(
                f"Transition interdite: {current.value} -> {target.value}."
            )
        event = create_lifecycle_event(
            aggregate_type="TENANT",
            aggregate_id=self.id,
            tenant_id=self.id,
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
            active=target.is_operational,
            lifecycle_event=event,
        )
