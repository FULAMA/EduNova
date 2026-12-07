from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID, uuid4


@dataclass(frozen=True)
class LifecycleAuditEvent:
    event_id: UUID
    aggregate_type: str
    aggregate_id: UUID
    tenant_id: UUID | None
    from_status: str
    to_status: str
    actor_id: UUID
    actor_role: str
    reason: str | None
    occurred_at: datetime


def create_lifecycle_event(
    *,
    aggregate_type: str,
    aggregate_id: UUID,
    tenant_id: UUID | None,
    from_status: str,
    to_status: str,
    actor_id: UUID,
    actor_role: str,
    allowed_roles: frozenset[str],
    reason: str | None = None,
    reason_required: bool = False,
    occurred_at: datetime | None = None,
) -> LifecycleAuditEvent:
    normalized_role = actor_role.strip().upper()
    if normalized_role not in allowed_roles:
        raise PermissionError("L'acteur n'est pas autorisé pour cette transition.")
    if reason_required and not (reason and reason.strip()):
        raise ValueError("Le motif de transition est obligatoire.")
    if not isinstance(actor_id, UUID):
        raise TypeError("L'identifiant de l'acteur doit être un UUID.")

    return LifecycleAuditEvent(
        event_id=uuid4(),
        aggregate_type=aggregate_type,
        aggregate_id=aggregate_id,
        tenant_id=tenant_id,
        from_status=from_status,
        to_status=to_status,
        actor_id=actor_id,
        actor_role=normalized_role,
        reason=reason.strip() if reason and reason.strip() else None,
        occurred_at=occurred_at or datetime.now(timezone.utc),
    )
