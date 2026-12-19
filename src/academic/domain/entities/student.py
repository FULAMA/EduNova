from dataclasses import dataclass, field, replace
from datetime import datetime
from enum import Enum
from uuid import UUID

from src.academic.domain.entities.student_personal_details import StudentPersonalDetails

from src.shared.domain.lifecycle import (
    LifecycleAuditEvent,
    create_lifecycle_event,
)


class StudentStatus(str, Enum):
    ENROLLED = "ENROLLED"
    SUSPENDED = "SUSPENDED"
    GRADUATED = "GRADUATED"
    WITHDRAWN = "WITHDRAWN"


@dataclass(frozen=True)
class Student:
    id: UUID
    tenant_id: UUID
    first_name: str
    last_name: str
    email: str | None = None
    phone: str | None = None
    registration_number: str | None = None
    active: bool = True
    status: StudentStatus | None = None
    lifecycle_event: LifecycleAuditEvent | None = field(
        default=None,
        compare=False,
        repr=False,
    )
    personal_details: StudentPersonalDetails = field(default_factory=StudentPersonalDetails)

    def __post_init__(self):
        if self.status is None:
            object.__setattr__(
                self,
                "status",
                StudentStatus.ENROLLED if self.active else StudentStatus.SUSPENDED,
            )
        elif not isinstance(self.status, StudentStatus):
            raise TypeError("Le statut de l'élève est invalide.")
        object.__setattr__(
            self,
            "active",
            self.status is StudentStatus.ENROLLED,
        )

        if not self.first_name.strip():
            raise ValueError("Le prenom ne peut pas etre vide.")

        if not self.last_name.strip():
            raise ValueError("Le nom ne peut pas etre vide.")

    def suspend(
        self,
        actor_id: UUID,
        actor_role: str,
        reason: str,
        *,
        occurred_at: datetime | None = None,
    ) -> "Student":
        return self._transition(
            StudentStatus.SUSPENDED,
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
    ) -> "Student":
        return self._transition(
            StudentStatus.ENROLLED,
            actor_id,
            actor_role,
            occurred_at=occurred_at,
        )

    def graduate(
        self,
        actor_id: UUID,
        actor_role: str,
        *,
        occurred_at: datetime | None = None,
    ) -> "Student":
        return self._transition(
            StudentStatus.GRADUATED,
            actor_id,
            actor_role,
            occurred_at=occurred_at,
        )

    def withdraw(
        self,
        actor_id: UUID,
        actor_role: str,
        *,
        occurred_at: datetime | None = None,
    ) -> "Student":
        return self._transition(
            StudentStatus.WITHDRAWN,
            actor_id,
            actor_role,
            occurred_at=occurred_at,
        )

    def _transition(
        self,
        target: StudentStatus,
        actor_id: UUID,
        actor_role: str,
        *,
        reason: str | None = None,
        reason_required: bool = False,
        occurred_at: datetime | None = None,
    ) -> "Student":
        current = self.status
        if current is None:
            raise RuntimeError("Le statut de l'élève n'a pas été initialisé.")
        transitions = {
            StudentStatus.ENROLLED: {
                StudentStatus.SUSPENDED,
                StudentStatus.GRADUATED,
                StudentStatus.WITHDRAWN,
            },
            StudentStatus.SUSPENDED: {
                StudentStatus.ENROLLED,
                StudentStatus.GRADUATED,
                StudentStatus.WITHDRAWN,
            },
            StudentStatus.GRADUATED: set(),
            StudentStatus.WITHDRAWN: set(),
        }
        if target not in transitions[current]:
            raise ValueError(
                f"Transition interdite: {current.value} -> {target.value}."
            )
        event = create_lifecycle_event(
            aggregate_type="STUDENT",
            aggregate_id=self.id,
            tenant_id=self.tenant_id,
            from_status=current.value,
            to_status=target.value,
            actor_id=actor_id,
            actor_role=actor_role,
            allowed_roles=frozenset({"ADMIN", "DIRECTION"}),
            reason=reason,
            reason_required=reason_required,
            occurred_at=occurred_at,
        )
        return replace(
            self,
            active=target is StudentStatus.ENROLLED,
            status=target,
            lifecycle_event=event,
        )
