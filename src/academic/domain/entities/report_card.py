from dataclasses import dataclass, field, replace
from datetime import datetime
from enum import Enum
import hashlib
import json
from typing import Any
from uuid import UUID

from src.shared.domain.lifecycle import (
    LifecycleAuditEvent,
    create_lifecycle_event,
)


class ReportCardStatus(str, Enum):
    DRAFT = "DRAFT"
    ISSUED = "ISSUED"
    SUPERSEDED = "SUPERSEDED"


@dataclass(frozen=True)
class ReportCard:
    tenant_id: UUID
    student_id: UUID
    academic_period_id: UUID
    deliberation_id: UUID
    deliberation_version: int
    record_version: int
    report_version: int
    snapshot: dict[str, Any]
    snapshot_hash: str
    status: ReportCardStatus = ReportCardStatus.DRAFT
    id: UUID | None = None
    created_at: datetime | None = None
    issued_at: datetime | None = None
    issued_by: UUID | None = None
    previous_report_card_id: UUID | None = None
    lifecycle_event: LifecycleAuditEvent | None = field(
        default=None,
        compare=False,
        repr=False,
    )

    def __post_init__(self) -> None:
        for value, label in (
            (self.tenant_id, "tenant"),
            (self.student_id, "eleve"),
            (self.academic_period_id, "periode"),
            (self.deliberation_id, "deliberation"),
        ):
            if not isinstance(value, UUID):
                raise TypeError(f"L identifiant {label} doit etre un UUID.")
        if self.deliberation_version <= 0 or self.record_version <= 0:
            raise ValueError("Les versions sources doivent etre positives.")
        if self.report_version <= 0:
            raise ValueError("La version du bulletin doit etre positive.")
        if not self.snapshot:
            raise ValueError("Le snapshot du bulletin ne peut pas etre vide.")
        if not self.snapshot_hash:
            raise ValueError("Le hash du snapshot est obligatoire.")
        if self.status is ReportCardStatus.ISSUED and (
            self.issued_at is None or self.issued_by is None
        ):
            raise ValueError("Un bulletin emis doit avoir un auteur et une date.")

    def publish(
        self,
        actor_id: UUID,
        published_at: datetime,
        actor_role: str = "ADMIN",
    ) -> "ReportCard":
        if self.status is not ReportCardStatus.DRAFT:
            raise ValueError("Seul un bulletin prepare peut etre emis.")
        event = create_lifecycle_event(
            aggregate_type="REPORT_CARD",
            aggregate_id=self.id or self.deliberation_id,
            tenant_id=self.tenant_id,
            from_status=self.status.value,
            to_status=ReportCardStatus.ISSUED.value,
            actor_id=actor_id,
            actor_role=actor_role,
            allowed_roles=frozenset({"ADMIN", "DIRECTION"}),
            occurred_at=published_at,
        )
        return replace(
            self,
            status=ReportCardStatus.ISSUED,
            issued_at=published_at,
            issued_by=actor_id,
            lifecycle_event=event,
        )

    def supersede(
        self,
        actor_id: UUID,
        actor_role: str,
        superseded_at: datetime,
    ) -> "ReportCard":
        if self.status is not ReportCardStatus.ISSUED:
            raise ValueError("Seul un bulletin emis peut etre remplace.")
        event = create_lifecycle_event(
            aggregate_type="REPORT_CARD",
            aggregate_id=self.id or self.deliberation_id,
            tenant_id=self.tenant_id,
            from_status=self.status.value,
            to_status=ReportCardStatus.SUPERSEDED.value,
            actor_id=actor_id,
            actor_role=actor_role,
            allowed_roles=frozenset({"ADMIN", "DIRECTION"}),
            occurred_at=superseded_at,
        )
        return replace(
            self,
            status=ReportCardStatus.SUPERSEDED,
            lifecycle_event=event,
        )

    @staticmethod
    def calculate_snapshot_hash(snapshot: dict[str, Any]) -> str:
        canonical = json.dumps(snapshot, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
