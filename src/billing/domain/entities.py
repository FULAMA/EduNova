from dataclasses import dataclass, field, replace
from datetime import date, datetime
from enum import Enum
from uuid import UUID

from src.billing.domain.money import Money
from src.shared.domain.lifecycle import (
    LifecycleAuditEvent,
    create_lifecycle_event,
)


class ChargeStatus(str, Enum):
    OPEN = "OPEN"
    PARTIALLY_PAID = "PARTIALLY_PAID"
    SETTLED = "SETTLED"
    CANCELLED = "CANCELLED"
    WRITTEN_OFF = "WRITTEN_OFF"


class PaymentStatus(str, Enum):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    CORRECTED = "CORRECTED"
    REJECTED = "REJECTED"


class FeeTypeStatus(str, Enum):
    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"
    SUPERSEDED = "SUPERSEDED"
    INACTIVE = "INACTIVE"


class ReceiptStatus(str, Enum):
    ISSUED = "ISSUED"
    AMENDED = "AMENDED"


@dataclass(frozen=True)
class Charge:
    id: UUID
    tenant_id: UUID
    student_id: UUID
    description: str
    amount: Money
    due_date: date | None
    status: ChargeStatus = ChargeStatus.OPEN
    lifecycle_event: LifecycleAuditEvent | None = field(
        default=None,
        compare=False,
        repr=False,
    )

    def __post_init__(self) -> None:
        if not isinstance(self.status, ChargeStatus):
            aliases = {"OPEN": "OPEN", "CANCELLED": "CANCELLED"}
            normalized = aliases.get(str(self.status), str(self.status))
            object.__setattr__(self, "status", ChargeStatus(normalized))

    def apply_payment(
        self,
        total_paid: Money,
        actor_id: UUID,
        actor_role: str,
        *,
        occurred_at: datetime | None = None,
    ) -> "Charge":
        if self.status not in {ChargeStatus.OPEN, ChargeStatus.PARTIALLY_PAID}:
            raise ValueError("Seule une obligation ouverte peut recevoir un paiement.")
        if total_paid.currency is not self.amount.currency:
            raise ValueError("La devise du paiement ne correspond pas à l'obligation.")
        if total_paid.amount <= 0 or total_paid.amount > self.amount.amount:
            raise ValueError("Le montant payé doit être positif et ne pas dépasser l'obligation.")
        status = (
            ChargeStatus.SETTLED
            if total_paid.amount == self.amount.amount
            else ChargeStatus.PARTIALLY_PAID
        )
        if status is self.status:
            return self
        event = create_lifecycle_event(
            aggregate_type="CHARGE",
            aggregate_id=self.id,
            tenant_id=self.tenant_id,
            from_status=self.status.value,
            to_status=status.value,
            actor_id=actor_id,
            actor_role=actor_role,
            allowed_roles=frozenset(
                {"ADMIN", "DIRECTION", "ACCOUNTANT", "CASHIER"}
            ),
            occurred_at=occurred_at,
        )
        return replace(self, status=status, lifecycle_event=event)

    def cancel(
        self,
        actor_id: UUID,
        actor_role: str,
        reason: str,
        *,
        occurred_at: datetime | None = None,
    ) -> "Charge":
        return self._close(
            ChargeStatus.CANCELLED, actor_id, actor_role, reason, occurred_at
        )

    def write_off(
        self,
        actor_id: UUID,
        actor_role: str,
        reason: str,
        *,
        occurred_at: datetime | None = None,
    ) -> "Charge":
        return self._close(
            ChargeStatus.WRITTEN_OFF, actor_id, actor_role, reason, occurred_at
        )

    def _close(
        self,
        target: ChargeStatus,
        actor_id: UUID,
        actor_role: str,
        reason: str,
        occurred_at: datetime | None,
    ) -> "Charge":
        if self.status is not ChargeStatus.OPEN:
            raise ValueError("Seule une obligation sans paiement peut être clôturée.")
        event = create_lifecycle_event(
            aggregate_type="CHARGE",
            aggregate_id=self.id,
            tenant_id=self.tenant_id,
            from_status=self.status.value,
            to_status=target.value,
            actor_id=actor_id,
            actor_role=actor_role,
            allowed_roles=frozenset({"ADMIN", "DIRECTION"}),
            reason=reason,
            reason_required=True,
            occurred_at=occurred_at,
        )
        return replace(self, status=target, lifecycle_event=event)


@dataclass(frozen=True)
class FeeType:
    id: UUID
    tenant_id: UUID
    name: str
    description: str
    category: str
    amount: Money
    academic_period_id: UUID | None
    target_class_id: UUID | None
    applicability: str
    status: FeeTypeStatus | str
    version: int
    created_by: UUID
    created_at: datetime
    updated_at: datetime
    lifecycle_event: LifecycleAuditEvent | None = field(
        default=None,
        compare=False,
        repr=False,
    )
    due_date: date | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.status, FeeTypeStatus):
            legacy = {"PUBLISHED": "ACTIVE", "ARCHIVED": "SUPERSEDED"}
            object.__setattr__(
                self,
                "status",
                FeeTypeStatus(legacy.get(str(self.status), str(self.status))),
            )

    def activate(self, actor_id: UUID, actor_role: str) -> "FeeType":
        return self._transition(
            FeeTypeStatus.ACTIVE,
            actor_id,
            actor_role,
        )

    def deactivate(self, actor_id: UUID, actor_role: str) -> "FeeType":
        return self._transition(
            FeeTypeStatus.INACTIVE,
            actor_id,
            actor_role,
        )

    def reactivate(self, actor_id: UUID, actor_role: str) -> "FeeType":
        return self._transition(
            FeeTypeStatus.ACTIVE,
            actor_id,
            actor_role,
        )

    def supersede(
        self,
        actor_id: UUID,
        actor_role: str,
        reason: str | None = None,
    ) -> "FeeType":
        return self._transition(
            FeeTypeStatus.SUPERSEDED,
            actor_id,
            actor_role,
            reason=reason,
        )

    def _transition(
        self,
        target: FeeTypeStatus,
        actor_id: UUID,
        actor_role: str,
        *,
        reason: str | None = None,
        reason_required: bool = False,
    ) -> "FeeType":
        current = self.status
        if not isinstance(current, FeeTypeStatus):
            raise RuntimeError("Le statut du type de frais est invalide.")
        transitions = {
            FeeTypeStatus.DRAFT: {FeeTypeStatus.ACTIVE},
            FeeTypeStatus.ACTIVE: {
                FeeTypeStatus.INACTIVE,
                FeeTypeStatus.SUPERSEDED,
            },
            FeeTypeStatus.INACTIVE: {FeeTypeStatus.ACTIVE},
            FeeTypeStatus.SUPERSEDED: set(),
        }
        if target not in transitions[current]:
            raise ValueError(
                f"Transition interdite: {current.value} -> {target.value}."
            )
        event = create_lifecycle_event(
            aggregate_type="FEE_TYPE",
            aggregate_id=self.id,
            tenant_id=self.tenant_id,
            from_status=current.value,
            to_status=target.value,
            actor_id=actor_id,
            actor_role=actor_role,
            allowed_roles=frozenset({"ADMIN", "DIRECTION"}),
            reason=reason,
            reason_required=reason_required,
        )
        return replace(
            self,
            status=target,
            version=self.version + 1,
            lifecycle_event=event,
        )


@dataclass(frozen=True)
class FeeAssignment:
    id: UUID
    tenant_id: UUID
    fee_type_id: UUID
    fee_type_version: int
    student_id: UUID
    academic_period_id: UUID | None
    snapshot_class_id: UUID | None
    charge_id: UUID
    amount: Money
    created_by: UUID
    created_at: datetime


@dataclass(frozen=True)
class Payment:
    id: UUID
    tenant_id: UUID
    charge_id: UUID
    student_id: UUID
    amount: Money
    idempotency_key: str
    status: PaymentStatus | str
    recorded_by: UUID
    recorded_at: datetime
    receipt_number: str
    receipt_status: ReceiptStatus | str = ReceiptStatus.ISSUED
    payment_method: str = "UNSPECIFIED"

    def __post_init__(self) -> None:
        if not isinstance(self.status, PaymentStatus):
            legacy = {"CANCELLED": "CORRECTED"}
            object.__setattr__(
                self,
                "status",
                PaymentStatus(legacy.get(str(self.status), str(self.status))),
            )
        if not isinstance(self.receipt_status, ReceiptStatus):
            legacy_receipt = {"REVERSED": "AMENDED"}
            object.__setattr__(
                self,
                "receipt_status",
                ReceiptStatus(
                    legacy_receipt.get(
                        str(self.receipt_status),
                        str(self.receipt_status),
                    )
                ),
            )


@dataclass(frozen=True)
class CounterEntry:
    id: UUID
    tenant_id: UUID
    original_payment_id: UUID
    amount: Money
    reason: str
    recorded_by: UUID
    recorded_at: datetime


@dataclass(frozen=True)
class FeeReminder:
    id: UUID
    tenant_id: UUID
    charge_id: UUID
    student_id: UUID
    channel: str
    recipient: str
    notes: str | None
    sent_at: datetime
    sent_by: UUID
