"""
Integration Provider Entity

Represents an external service provider with configuration.
"""

from dataclasses import dataclass, field, replace
from enum import Enum
from datetime import datetime
from uuid import UUID

from src.shared.domain.lifecycle import (
    LifecycleAuditEvent,
    create_lifecycle_event,
)


class ProviderName(Enum):
    """Supported integration provider names."""
    
    BREVO = "brevo"
    COURIER = "courier"
    FIREBASE = "firebase"
    STRIPE = "stripe"
    FLUTTERWAVE = "flutterwave"
    GOOGLE_CLASSROOM = "google_classroom"
    GOOGLE_CALENDAR = "google_calendar"
    MOODLE = "moodle"
    JITSI = "jitsi"
    POSTHOG = "posthog"


class ProviderType(Enum):
    """Supported integration provider types."""
    
    NOTIFICATION = "notification"  # Email/SMS providers (Brevo, Courier)
    PUSH = "push"  # Push notification providers (Firebase FCM)
    CALENDAR = "calendar"  # Calendar providers (Google Calendar)
    LMS = "lms"  # Learning Management Systems (Google Classroom, Moodle)
    VIRTUAL_CLASSROOM = "virtual_classroom"  # Virtual classroom (Jitsi)
    PAYMENT = "payment"  # Payment gateways (Stripe, Flutterwave)
    ANALYTICS = "analytics"  # Analytics (PostHog)


class ProviderStatus(str, Enum):
    """Status of an integration provider."""
    
    DISABLED = "DISABLED"
    ENABLED = "ENABLED"
    SUSPENDED = "SUSPENDED"
    ERROR = "ERROR"


@dataclass(frozen=True)
class IntegrationProvider:
    """
    Represents an external service provider configuration.
    
    Attributes:
        id: Unique identifier
        tenant_id: Tenant that owns this configuration
        provider_type: Type of provider (notification, payment, etc.)
        provider_name: Name of the provider (brevo, stripe, etc.)
        status: Current status
        config: Provider-specific configuration (encrypted)
        webhook_url: URL for receiving webhooks (optional)
        webhook_secret: Secret for verifying webhooks (optional)
    """
    
    id: UUID
    tenant_id: UUID
    provider_type: ProviderType
    provider_name: str
    status: ProviderStatus = ProviderStatus.DISABLED
    config: dict | None = None
    webhook_url: str | None = None
    webhook_secret: str | None = None
    lifecycle_event: LifecycleAuditEvent | None = field(
        default=None,
        compare=False,
        repr=False,
    )
    
    def __post_init__(self) -> None:
        if not self.provider_name.strip():
            raise ValueError("Provider name cannot be empty.")
        if self.config is None:
            object.__setattr__(self, 'config', {})

    def enable(
        self,
        actor_id: UUID,
        actor_role: str,
        *,
        occurred_at: datetime | None = None,
    ) -> "IntegrationProvider":
        if self.provider_type is ProviderType.PAYMENT:
            raise ValueError("Les fournisseurs de paiement externes sont désactivés en V1.")
        if self.status not in {ProviderStatus.DISABLED, ProviderStatus.ERROR}:
            raise ValueError("Seul un fournisseur désactivé ou en erreur peut être activé.")
        return self._transition(
            ProviderStatus.ENABLED,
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
    ) -> "IntegrationProvider":
        if self.status is not ProviderStatus.ENABLED:
            raise ValueError("Seul un fournisseur activé peut être suspendu.")
        return self._transition(
            ProviderStatus.SUSPENDED,
            actor_id,
            actor_role,
            reason=reason,
            reason_required=True,
            occurred_at=occurred_at,
        )

    def disable(
        self,
        actor_id: UUID,
        actor_role: str,
        *,
        occurred_at: datetime | None = None,
    ) -> "IntegrationProvider":
        if self.status not in {
            ProviderStatus.ENABLED,
            ProviderStatus.SUSPENDED,
            ProviderStatus.ERROR,
        }:
            raise ValueError("Le fournisseur est déjà désactivé.")
        return self._transition(
            ProviderStatus.DISABLED,
            actor_id,
            actor_role,
            occurred_at=occurred_at,
        )

    def mark_error(
        self,
        system_actor_id: UUID,
        reason: str,
        *,
        occurred_at: datetime | None = None,
    ) -> "IntegrationProvider":
        if self.status is not ProviderStatus.ENABLED:
            raise ValueError("Seul un fournisseur activé peut passer en erreur.")
        return self._transition(
            ProviderStatus.ERROR,
            system_actor_id,
            "SYSTEM",
            reason=reason,
            reason_required=True,
            allowed_roles=frozenset({"SYSTEM"}),
            occurred_at=occurred_at,
        )

    def _transition(
        self,
        target: ProviderStatus,
        actor_id: UUID,
        actor_role: str,
        *,
        reason: str | None = None,
        reason_required: bool = False,
        allowed_roles: frozenset[str] = frozenset({"ADMIN"}),
        occurred_at: datetime | None = None,
    ) -> "IntegrationProvider":
        event = create_lifecycle_event(
            aggregate_type="INTEGRATION_PROVIDER",
            aggregate_id=self.id,
            tenant_id=self.tenant_id,
            from_status=self.status.value,
            to_status=target.value,
            actor_id=actor_id,
            actor_role=actor_role,
            allowed_roles=allowed_roles,
            reason=reason,
            reason_required=reason_required,
            occurred_at=occurred_at,
        )
        return replace(self, status=target, lifecycle_event=event)
