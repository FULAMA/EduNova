from pydantic import BaseModel


class CreateSubscriptionRequest(BaseModel):
    plan: str = "STARTER"
    billing_cycle: str = "MONTHLY"
    max_students: int = 100
    max_users: int = 20
    price_cents: int = 0
    currency: str = "XAF"


class SubscriptionResponse(BaseModel):
    id: str
    tenant_id: str
    plan: str
    status: str
    billing_cycle: str
    max_students: int
    max_users: int
    price_cents: int
    currency: str
    started_at: str
    created_at: str


class TenantUsageResponse(BaseModel):
    tenant_id: str
    tenant_name: str
    plan: str
    status: str
    student_count: int
    user_count: int
    price_cents: int
    currency: str


class PlatformDashboardResponse(BaseModel):
    total_tenants: int
    active_tenants: int
    suspended_tenants: int
    total_students: int
    total_revenue_cents: int
    tenants: list[TenantUsageResponse]
