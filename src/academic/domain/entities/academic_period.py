from dataclasses import dataclass, field, replace
from datetime import date
from enum import Enum
from uuid import UUID

from src.shared.domain.lifecycle import (
    LifecycleAuditEvent,
    create_lifecycle_event,
)


class AcademicPeriodStatus(str, Enum):
    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"
    CLOSED = "CLOSED"


@dataclass(frozen=True)
class AcademicPeriod:
    id: UUID
    tenant_id: UUID
    name: str
    start_date: date
    end_date: date
    academic_year_id: UUID | None = None
    status: AcademicPeriodStatus = AcademicPeriodStatus.DRAFT
    academic_calendar_id: UUID | None = None
    lifecycle_event: LifecycleAuditEvent | None = field(
        default=None,
        compare=False,
        repr=False,
    )

    def __post_init__(self):
        if self.tenant_id is None:
            raise ValueError("Le tenant est obligatoire.")
        if self.academic_year_id is not None and not isinstance(self.academic_year_id, UUID):
            raise TypeError("L'identifiant de l'annee scolaire doit etre un UUID.")
        if self.academic_calendar_id is not None and not isinstance(self.academic_calendar_id, UUID):
            raise TypeError("L'identifiant du calendrier doit etre un UUID.")
        if not isinstance(self.status, AcademicPeriodStatus):
            raise TypeError("Le statut de la période académique est invalide.")

        if not self.name.strip():
            raise ValueError(
                "Le nom de la période académique ne peut pas être vide."
            )

        if self.end_date <= self.start_date:
            raise ValueError(
                "La date de fin doit être postérieure "
                "à la date de début."
            )

    def contains(self, target_date: date) -> bool:
        return self.start_date <= target_date <= self.end_date

    def activate(
        self,
        actor_id: UUID,
        actor_role: str,
    ) -> "AcademicPeriod":
        return self._transition(AcademicPeriodStatus.ACTIVE, actor_id, actor_role)

    def close(
        self,
        actor_id: UUID,
        actor_role: str,
    ) -> "AcademicPeriod":
        return self._transition(AcademicPeriodStatus.CLOSED, actor_id, actor_role)

    def _transition(
        self,
        target: AcademicPeriodStatus,
        actor_id: UUID,
        actor_role: str,
    ) -> "AcademicPeriod":
        allowed = {
            AcademicPeriodStatus.DRAFT: {AcademicPeriodStatus.ACTIVE},
            AcademicPeriodStatus.ACTIVE: {AcademicPeriodStatus.CLOSED},
            AcademicPeriodStatus.CLOSED: set(),
        }
        if target not in allowed[self.status]:
            raise ValueError(
                f"Transition interdite: {self.status.value} -> {target.value}."
            )
        event = create_lifecycle_event(
            aggregate_type="ACADEMIC_PERIOD",
            aggregate_id=self.id,
            tenant_id=self.tenant_id,
            from_status=self.status.value,
            to_status=target.value,
            actor_id=actor_id,
            actor_role=actor_role,
            allowed_roles=frozenset({"ADMIN", "DIRECTION"}),
        )
        return replace(self, status=target, lifecycle_event=event)
