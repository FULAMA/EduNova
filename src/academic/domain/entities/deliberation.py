from dataclasses import dataclass, field, replace
from enum import Enum
import math
from uuid import UUID
from datetime import datetime
from typing import Self

from src.shared.domain.lifecycle import (
    LifecycleAuditEvent,
    create_lifecycle_event,
)


class DeliberationDecision(str, Enum):
    ADMITTED = "ADMITTED"
    CONDITIONAL = "CONDITIONAL"
    FAILED = "FAILED"


class DeliberationScope(str, Enum):
    PERIOD = "PERIOD"
    SEMESTER = "SEMESTER"
    ANNUAL = "ANNUAL"


class DeliberationStatus(str, Enum):
    PREPARED = "PREPARED"
    VALIDATED = "VALIDATED"
    ISSUED = "ISSUED"
    REJECTED = "REJECTED"


@dataclass(frozen=True)
class Deliberation:
    student_id: UUID
    average: float
    failed_subjects: int
    decision: DeliberationDecision
    tenant_id: UUID | None = None
    academic_period_id: UUID | None = None
    record_version: int | None = None
    id: UUID | None = None
    status: DeliberationStatus = DeliberationStatus.PREPARED
    version: int = 1
    created_by: UUID | None = None
    created_at: datetime | None = None
    validated_by: UUID | None = None
    validated_at: datetime | None = None
    rejected_by: UUID | None = None
    rejected_at: datetime | None = None
    rejection_reason: str | None = None
    report_card_id: UUID | None = None
    previous_version_id: UUID | None = None
    grading_scale: float = 20.0
    policy_profile_id: UUID | None = None
    policy_version: int | None = None
    policy_snapshot_json: str | None = None
    scope: DeliberationScope = DeliberationScope.PERIOD
    lifecycle_event: LifecycleAuditEvent | None = field(
        default=None,
        compare=False,
        repr=False,
    )

    def __post_init__(self):
        if isinstance(self.scope, str):
            try:
                object.__setattr__(self, "scope", DeliberationScope(self.scope))
            except ValueError as exc:
                raise ValueError("La portée de la délibération est invalide.") from exc
        if not isinstance(self.scope, DeliberationScope):
            raise TypeError("La portée de la délibération est invalide.")
        if isinstance(self.status, str):
            try:
                object.__setattr__(
                    self,
                    "status",
                    DeliberationStatus(self.status),
                )
            except ValueError as exc:
                raise ValueError("Le statut de la deliberation est invalide.") from exc
        if not math.isfinite(self.grading_scale) or self.grading_scale <= 0:
            raise ValueError("L'échelle de notation de la délibération est invalide.")
        if not math.isfinite(self.average) or not 0 <= self.average <= self.grading_scale:
            raise ValueError(
                "La moyenne de délibération ne peut pas être négative."
            )

        if self.failed_subjects < 0:
            raise ValueError(
                "Le nombre de matières échouées ne peut pas être négatif."
            )
        if self.tenant_id is not None and not isinstance(self.tenant_id, UUID):
            raise TypeError("Le tenant de la deliberation doit etre un UUID.")
        if self.academic_period_id is not None and not isinstance(self.academic_period_id, UUID):
            raise TypeError("La periode de la deliberation doit etre un UUID.")
        if self.policy_version is not None and self.policy_version <= 0:
            raise ValueError("La version de politique de la délibération est invalide.")
        if self.record_version is not None and self.record_version <= 0:
            raise ValueError("La version du dossier doit etre superieure a zero.")
        if self.version <= 0:
            raise ValueError("La version de la deliberation doit etre superieure a zero.")
        if not isinstance(self.status, DeliberationStatus):
            raise TypeError("Le statut de la deliberation est invalide.")
        if self.status is DeliberationStatus.VALIDATED and (
            self.validated_by is None or self.validated_at is None
        ):
            raise ValueError("Une deliberation validee doit etre datee et signee.")
        if self.status is DeliberationStatus.ISSUED and self.report_card_id is None:
            raise ValueError("Une deliberation emise doit etre liee a un bulletin.")
        if self.status is DeliberationStatus.REJECTED and (
            self.rejected_by is None
            or self.rejected_at is None
            or not self.rejection_reason
        ):
            raise ValueError("Une deliberation rejetee doit avoir un motif trace.")

    def validate(
        self,
        actor_id: UUID,
        actor_role: str,
        validated_at: datetime,
    ) -> Self:
        if self.status is not DeliberationStatus.PREPARED:
            raise ValueError("Seule une deliberation preparee peut etre validee.")
        event = self._event(
            DeliberationStatus.VALIDATED,
            actor_id,
            actor_role,
            occurred_at=validated_at,
        )
        return replace(
            self,
            status=DeliberationStatus.VALIDATED,
            validated_by=actor_id,
            validated_at=validated_at,
            lifecycle_event=event,
        )

    def reject(
        self,
        actor_id: UUID,
        actor_role: str,
        reason: str,
        rejected_at: datetime,
    ) -> Self:
        if self.status is not DeliberationStatus.PREPARED:
            raise ValueError("Seule une deliberation preparee peut etre rejetee.")
        event = self._event(
            DeliberationStatus.REJECTED,
            actor_id,
            actor_role,
            reason=reason,
            reason_required=True,
            occurred_at=rejected_at,
        )
        return replace(
            self,
            status=DeliberationStatus.REJECTED,
            rejected_by=actor_id,
            rejected_at=rejected_at,
            rejection_reason=reason.strip(),
            lifecycle_event=event,
        )

    def issue(
        self,
        report_card_id: UUID,
        actor_id: UUID,
        actor_role: str,
        issued_at: datetime,
    ) -> Self:
        if self.status is not DeliberationStatus.VALIDATED:
            raise ValueError("Seule une deliberation validee peut etre emise.")
        event = self._event(
            DeliberationStatus.ISSUED,
            actor_id,
            actor_role,
            occurred_at=issued_at,
        )
        return replace(
            self,
            status=DeliberationStatus.ISSUED,
            report_card_id=report_card_id,
            lifecycle_event=event,
        )

    def _event(
        self,
        target: DeliberationStatus,
        actor_id: UUID,
        actor_role: str,
        *,
        reason: str | None = None,
        reason_required: bool = False,
        occurred_at: datetime,
    ) -> LifecycleAuditEvent:
        return create_lifecycle_event(
            aggregate_type="DELIBERATION",
            aggregate_id=self.id or self.student_id,
            tenant_id=self.tenant_id,
            from_status=self.status.value,
            to_status=target.value,
            actor_id=actor_id,
            actor_role=actor_role,
            allowed_roles=frozenset({"ADMIN", "DIRECTION"}),
            reason=reason,
            reason_required=reason_required,
            occurred_at=occurred_at,
        )
