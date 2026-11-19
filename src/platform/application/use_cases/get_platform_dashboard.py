from dataclasses import dataclass
from typing import Any

from src.platform.application.interfaces.subscription_repository import SubscriptionRepository
from src.tenancy.application.interfaces.tenant_repository import TenantRepository


@dataclass
class PlatformDashboardResult:
    total_tenants: int
    active_tenants: int
    suspended_tenants: int
    total_students: int
    total_revenue_cents: int
    tenants: list[dict[str, Any]]


class GetPlatformDashboard:
    def __init__(
        self,
        subscriptions: SubscriptionRepository,
        tenants: TenantRepository,
    ):
        self._subscriptions = subscriptions
        self._tenants = tenants

    def execute(self) -> PlatformDashboardResult:
        all_subs = self._subscriptions.list_all()
        all_tenants = self._tenants.list_all()

        tenant_map = {t.id: t for t in all_tenants}
        tenant_list = []
        total_students = 0
        total_revenue = 0
        active_count = 0
        suspended_count = 0

        for sub in all_subs:
            tenant = tenant_map.get(sub.tenant_id)
            metrics = self._subscriptions.get_usage_metrics(sub.tenant_id)

            students = metrics.student_count if metrics else 0
            total_students += students
            total_revenue += sub.price_cents

            if sub.is_active:
                active_count += 1
            else:
                suspended_count += 1

            tenant_list.append({
                "tenant_id": str(sub.tenant_id),
                "tenant_name": tenant.name if tenant else "Inconnu",
                "plan": sub.plan.value,
                "status": sub.status.value,
                "student_count": students,
                "user_count": metrics.user_count if metrics else 0,
                "price_cents": sub.price_cents,
                "currency": sub.currency,
            })

        return PlatformDashboardResult(
            total_tenants=len(all_tenants),
            active_tenants=active_count,
            suspended_tenants=suspended_count,
            total_students=total_students,
            total_revenue_cents=total_revenue,
            tenants=tenant_list,
        )
