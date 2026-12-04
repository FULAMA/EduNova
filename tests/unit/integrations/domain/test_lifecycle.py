from uuid import uuid4

import pytest

from src.integrations.domain.entities.integration_provider import (
    IntegrationProvider,
    ProviderStatus,
    ProviderType,
)
from src.integrations.domain.entities.notification import (
    Notification,
    NotificationChannel,
    NotificationStatus,
)


def test_integration_provider_lifecycle_rejects_external_payment_provider():
    actor_id, tenant_id = uuid4(), uuid4()
    provider = IntegrationProvider(
        id=uuid4(),
        tenant_id=tenant_id,
        provider_type=ProviderType.NOTIFICATION,
        provider_name="brevo",
    )

    enabled = provider.enable(actor_id, "ADMIN")
    suspended = enabled.suspend(actor_id, "ADMIN", "maintenance")
    assert suspended.status is ProviderStatus.SUSPENDED
    assert suspended.lifecycle_event.reason == "maintenance"

    payment_provider = IntegrationProvider(
        id=uuid4(),
        tenant_id=tenant_id,
        provider_type=ProviderType.PAYMENT,
        provider_name="stripe",
    )
    with pytest.raises(ValueError, match="désactivés"):
        payment_provider.enable(actor_id, "ADMIN")


def test_notification_retry_and_delivery_transitions_are_terminal():
    actor_id = uuid4()
    notification = Notification(
        id=uuid4(),
        tenant_id=uuid4(),
        channel=NotificationChannel.EMAIL,
        title="Bulletin publié",
        body="Votre bulletin est disponible.",
        max_retries=1,
    )

    retrying = notification.retry(actor_id)
    assert retrying.status is NotificationStatus.RETRYING
    assert retrying.retry_count == 1

    sent = retrying.send(actor_id)
    delivered = sent.deliver(actor_id)
    assert delivered.status is NotificationStatus.DELIVERED
    with pytest.raises(ValueError, match="retentée"):
        delivered.retry(actor_id)
