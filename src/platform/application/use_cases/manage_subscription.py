from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID, uuid4

from src.platform.application.interfaces.subscription_repository import SubscriptionRepository
from src.platform.domain.entities.subscription import (
    BillingCycle,
    Subscription,
    SubscriptionPlan,
    SubscriptionStatus,
)


@dataclass
class CreateSubscriptionRequest:
    tenant_id: UUID
    plan: str
    billing_cycle: str
    max_students: int
    max_users: int
    price_cents: int
    currency: str = "XAF"


class ManageSubscription:
    def __init__(self, subscriptions: SubscriptionRepository):
        self._subscriptions = subscriptions

    def create(self, request: CreateSubscriptionRequest) -> Subscription:
        now = datetime.now(timezone.utc).isoformat()
        sub = Subscription(
            id=uuid4(),
            tenant_id=request.tenant_id,
            plan=SubscriptionPlan(request.plan),
            status=SubscriptionStatus.ACTIVE,
            billing_cycle=BillingCycle(request.billing_cycle),
            max_students=request.max_students,
            max_users=request.max_users,
            price_cents=request.price_cents,
            currency=request.currency,
            started_at=now,
            created_at=now,
            updated_at=now,
        )
        self._subscriptions.save(sub)
        return sub

    def get_by_tenant(self, tenant_id: UUID) -> Subscription | None:
        return self._subscriptions.get_by_tenant(tenant_id)
