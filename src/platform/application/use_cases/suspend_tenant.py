from datetime import datetime, timezone
from uuid import UUID

from src.platform.application.interfaces.subscription_repository import SubscriptionRepository
from src.platform.domain.entities.subscription import Subscription, SubscriptionStatus


class TenantNotFound(Exception):
    pass


class SuspendTenant:
    def __init__(self, subscriptions: SubscriptionRepository):
        self._subscriptions = subscriptions

    def suspend(self, tenant_id: UUID) -> Subscription:
        sub = self._subscriptions.get_by_tenant(tenant_id)
        if sub is None:
            raise TenantNotFound(f"Aucun abonnement trouvé pour le tenant {tenant_id}")

        now = datetime.now(timezone.utc).isoformat()
        updated = Subscription(
            id=sub.id,
            tenant_id=sub.tenant_id,
            plan=sub.plan,
            status=SubscriptionStatus.SUSPENDED,
            billing_cycle=sub.billing_cycle,
            max_students=sub.max_students,
            max_users=sub.max_users,
            price_cents=sub.price_cents,
            currency=sub.currency,
            started_at=sub.started_at,
            expires_at=sub.expires_at,
            created_at=sub.created_at,
            updated_at=now,
        )
        self._subscriptions.save(updated)
        return updated

    def activate(self, tenant_id: UUID) -> Subscription:
        sub = self._subscriptions.get_by_tenant(tenant_id)
        if sub is None:
            raise TenantNotFound(f"Aucun abonnement trouvé pour le tenant {tenant_id}")

        now = datetime.now(timezone.utc).isoformat()
        updated = Subscription(
            id=sub.id,
            tenant_id=sub.tenant_id,
            plan=sub.plan,
            status=SubscriptionStatus.ACTIVE,
            billing_cycle=sub.billing_cycle,
            max_students=sub.max_students,
            max_users=sub.max_users,
            price_cents=sub.price_cents,
            currency=sub.currency,
            started_at=sub.started_at,
            expires_at=sub.expires_at,
            created_at=sub.created_at,
            updated_at=now,
        )
        self._subscriptions.save(updated)
        return updated
