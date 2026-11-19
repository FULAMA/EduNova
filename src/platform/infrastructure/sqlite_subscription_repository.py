from uuid import UUID

from src.infrastructure.persistence.database import SQLiteDatabase
from src.platform.application.interfaces.subscription_repository import SubscriptionRepository
from src.platform.domain.entities.platform_invoice import PlatformInvoice
from src.platform.domain.entities.subscription import (
    BillingCycle,
    Subscription,
    SubscriptionPlan,
    SubscriptionStatus,
)
from src.platform.domain.entities.usage_metrics import UsageMetrics


class SQLiteSubscriptionRepository(SubscriptionRepository):
    def __init__(self, database: SQLiteDatabase):
        self._db = database

    def get_by_tenant(self, tenant_id: UUID) -> Subscription | None:
        row = self._db.fetch_one(
            "SELECT * FROM platform_subscriptions WHERE tenant_id = ? ORDER BY created_at DESC LIMIT 1",
            (str(tenant_id),),
        )
        if row is None:
            return None
        return self._to_entity(row)

    def list_all(self) -> list[Subscription]:
        rows = self._db.fetch_all("SELECT * FROM platform_subscriptions ORDER BY created_at DESC")
        seen: dict[str, Subscription] = {}
        for row in rows:
            tid = row["tenant_id"]
            if tid not in seen:
                seen[tid] = self._to_entity(row)
        return list(seen.values())

    def save(self, subscription: Subscription) -> None:
        self._db.execute(
            """INSERT OR REPLACE INTO platform_subscriptions
            (id, tenant_id, plan, status, billing_cycle, max_students, max_users,
             price_cents, currency, started_at, expires_at, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                str(subscription.id), str(subscription.tenant_id),
                subscription.plan.value, subscription.status.value,
                subscription.billing_cycle.value,
                subscription.max_students, subscription.max_users,
                subscription.price_cents, subscription.currency,
                subscription.started_at, subscription.expires_at,
                subscription.created_at, subscription.updated_at,
            ),
        )

    def get_usage_metrics(self, tenant_id: UUID) -> UsageMetrics | None:
        row = self._db.fetch_one(
            "SELECT * FROM platform_usage_metrics WHERE tenant_id = ? ORDER BY collected_at DESC LIMIT 1",
            (str(tenant_id),),
        )
        if row is None:
            return None
        return UsageMetrics(
            tenant_id=UUID(row["tenant_id"]),
            student_count=row["student_count"],
            user_count=row["user_count"],
            ai_requests_month=row["ai_requests_month"],
            storage_mb=row["storage_mb"],
            collected_at=row["collected_at"],
        )

    def save_usage_metrics(self, metrics: UsageMetrics) -> None:
        self._db.execute(
            """INSERT INTO platform_usage_metrics
            (tenant_id, student_count, user_count, ai_requests_month, storage_mb, collected_at)
            VALUES (?, ?, ?, ?, ?, ?)""",
            (
                str(metrics.tenant_id), metrics.student_count,
                metrics.user_count, metrics.ai_requests_month,
                metrics.storage_mb, metrics.collected_at,
            ),
        )

    def list_invoices(self, tenant_id: UUID) -> list[PlatformInvoice]:
        rows = self._db.fetch_all(
            "SELECT * FROM platform_invoices WHERE tenant_id = ? ORDER BY issued_at DESC",
            (str(tenant_id),),
        )
        return [
            PlatformInvoice(
                id=UUID(r["id"]),
                tenant_id=UUID(r["tenant_id"]),
                subscription_id=UUID(r["subscription_id"]),
                amount_cents=r["amount_cents"],
                currency=r["currency"],
                period_start=r["period_start"],
                period_end=r["period_end"],
                status=r["status"],
                issued_at=r["issued_at"],
                paid_at=r.get("paid_at"),
            )
            for r in rows
        ]

    def save_invoice(self, invoice: PlatformInvoice) -> None:
        self._db.execute(
            """INSERT INTO platform_invoices
            (id, tenant_id, subscription_id, amount_cents, currency,
             period_start, period_end, status, issued_at, paid_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                str(invoice.id), str(invoice.tenant_id),
                str(invoice.subscription_id), invoice.amount_cents,
                invoice.currency, invoice.period_start, invoice.period_end,
                invoice.status, invoice.issued_at, invoice.paid_at,
            ),
        )

    def _to_entity(self, row) -> Subscription:
        return Subscription(
            id=UUID(row["id"]),
            tenant_id=UUID(row["tenant_id"]),
            plan=SubscriptionPlan(row["plan"]),
            status=SubscriptionStatus(row["status"]),
            billing_cycle=BillingCycle(row["billing_cycle"]),
            max_students=row["max_students"],
            max_users=row["max_users"],
            price_cents=row["price_cents"],
            currency=row["currency"],
            started_at=row["started_at"],
            expires_at=row.get("expires_at"),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )
