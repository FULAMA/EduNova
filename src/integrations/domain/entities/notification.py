"""
Notification Domain Entities

Represents notifications to be sent via external providers.
"""

from dataclasses import dataclass, field, replace
from datetime import datetime
from enum import Enum
from uuid import UUID

from src.shared.domain.lifecycle import (
    LifecycleAuditEvent,
    create_lifecycle_event,
)


class NotificationChannel(Enum):
    """Notification delivery channels."""
    
    EMAIL = "email"
    SMS = "sms"
    PUSH = "push"
    IN_APP = "in_app"


class NotificationPriority(Enum):
    """Notification priority levels."""
    
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class NotificationStatus(str, Enum):
    """Notification delivery status."""
    
    PENDING = "PENDING"
    SENT = "SENT"
    DELIVERED = "DELIVERED"
    FAILED = "FAILED"
    RETRYING = "RETRYING"


@dataclass(frozen=True)
class Notification:
    """
    Represents a notification to be sent.
    
    Attributes:
        id: Unique identifier
        tenant_id: Tenant that owns this notification
        recipient_id: User ID of the recipient
        recipient_email: Email of the recipient (for email notifications)
        recipient_phone: Phone number (for SMS notifications)
        recipient_device_token: Device token (for push notifications)
        channel: Delivery channel
        priority: Priority level
        title: Notification title
        body: Notification body/content
        data: Additional data payload
        status: Current delivery status
        provider: Provider to use (optional)
        scheduled_at: When to send (None = immediate)
        created_at: When notification was created
        updated_at: When notification was last updated
    """
    
    id: UUID
    tenant_id: UUID
    channel: NotificationChannel
    title: str
    body: str
    recipient_id: UUID | None = None
    recipient_email: str | None = None
    recipient_phone: str | None = None
    recipient_device_token: str | None = None
    priority: NotificationPriority = NotificationPriority.NORMAL
    data: dict | None = None
    status: NotificationStatus = NotificationStatus.PENDING
    provider: str | None = None
    scheduled_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    retry_count: int = 0
    max_retries: int = 3
    lifecycle_event: LifecycleAuditEvent | None = field(
        default=None,
        compare=False,
        repr=False,
    )
    
    def __post_init__(self) -> None:
        if not self.title.strip():
            raise ValueError("Notification title cannot be empty.")
        if not self.body.strip():
            raise ValueError("Notification body cannot be empty.")
        if self.data is None:
            object.__setattr__(self, 'data', {})
        if self.created_at is None:
            object.__setattr__(self, 'created_at', datetime.now())
        if self.updated_at is None:
            object.__setattr__(self, 'updated_at', datetime.now())
        if self.retry_count < 0 or self.max_retries < 0:
            raise ValueError("Le nombre de tentatives ne peut pas être négatif.")

    def send(self, actor_id: UUID, *, at: datetime | None = None) -> "Notification":
        if self.status not in {
            NotificationStatus.PENDING,
            NotificationStatus.RETRYING,
        }:
            raise ValueError("Seule une notification en attente peut être envoyée.")
        return self._transition(
            NotificationStatus.SENT,
            actor_id,
            "SYSTEM",
            occurred_at=at,
        )

    def deliver(
        self,
        actor_id: UUID,
        *,
        at: datetime | None = None,
    ) -> "Notification":
        if self.status is not NotificationStatus.SENT:
            raise ValueError("Seule une notification envoyée peut être délivrée.")
        return self._transition(
            NotificationStatus.DELIVERED,
            actor_id,
            "SYSTEM",
            occurred_at=at,
        )

    def retry(
        self,
        actor_id: UUID,
        *,
        at: datetime | None = None,
    ) -> "Notification":
        if self.status is not NotificationStatus.PENDING:
            raise ValueError("Seule une notification en attente peut être retentée.")
        if self.retry_count >= self.max_retries:
            raise ValueError("Le nombre maximal de tentatives est atteint.")
        event = self._event(
            NotificationStatus.RETRYING,
            actor_id,
            "SYSTEM",
            occurred_at=at,
        )
        return replace(
            self,
            status=NotificationStatus.RETRYING,
            retry_count=self.retry_count + 1,
            updated_at=at or datetime.now(),
            lifecycle_event=event,
        )

    def fail(
        self,
        actor_id: UUID,
        reason: str,
        *,
        at: datetime | None = None,
    ) -> "Notification":
        if self.status not in {
            NotificationStatus.PENDING,
            NotificationStatus.SENT,
            NotificationStatus.RETRYING,
        }:
            raise ValueError("Cette notification ne peut plus échouer.")
        return self._transition(
            NotificationStatus.FAILED,
            actor_id,
            "SYSTEM",
            reason=reason,
            reason_required=True,
            occurred_at=at,
        )

    def _transition(
        self,
        target: NotificationStatus,
        actor_id: UUID,
        actor_role: str,
        *,
        reason: str | None = None,
        reason_required: bool = False,
        occurred_at: datetime | None = None,
    ) -> "Notification":
        event = self._event(
            target,
            actor_id,
            actor_role,
            reason=reason,
            reason_required=reason_required,
            occurred_at=occurred_at,
        )
        return replace(
            self,
            status=target,
            updated_at=occurred_at or datetime.now(),
            lifecycle_event=event,
        )

    def _event(
        self,
        target: NotificationStatus,
        actor_id: UUID,
        actor_role: str,
        *,
        reason: str | None = None,
        reason_required: bool = False,
        occurred_at: datetime | None = None,
    ) -> LifecycleAuditEvent:
        return create_lifecycle_event(
            aggregate_type="NOTIFICATION",
            aggregate_id=self.id,
            tenant_id=self.tenant_id,
            from_status=self.status.value,
            to_status=target.value,
            actor_id=actor_id,
            actor_role=actor_role,
            allowed_roles=frozenset({"SYSTEM"}),
            reason=reason,
            reason_required=reason_required,
            occurred_at=occurred_at,
        )
