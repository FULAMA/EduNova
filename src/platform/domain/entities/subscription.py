from dataclasses import dataclass
from enum import Enum
from uuid import UUID


class SubscriptionPlan(str, Enum):
    FREE = "FREE"
    STARTER = "STARTER"
    PROFESSIONAL = "PROFESSIONAL"
    ENTERPRISE = "ENTERPRISE"


class SubscriptionStatus(str, Enum):
    ACTIVE = "ACTIVE"
    TRIAL = "TRIAL"
    SUSPENDED = "SUSPENDED"
    CANCELLED = "CANCELLED"


class BillingCycle(str, Enum):
    MONTHLY = "MONTHLY"
    YEARLY = "YEARLY"


@dataclass(frozen=True)
class Subscription:
    id: UUID
    tenant_id: UUID
    plan: SubscriptionPlan
    status: SubscriptionStatus
    billing_cycle: BillingCycle
    max_students: int
    max_users: int
    price_cents: int
    currency: str = "XAF"
    started_at: str = ""
    expires_at: str | None = None
    created_at: str = ""
    updated_at: str = ""

    def __post_init__(self):
        if self.max_students < 0:
            raise ValueError("max_students doit être positif.")
        if self.price_cents < 0:
            raise ValueError("Le prix ne peut pas être négatif.")

    @property
    def is_active(self) -> bool:
        return self.status in (SubscriptionStatus.ACTIVE, SubscriptionStatus.TRIAL)
