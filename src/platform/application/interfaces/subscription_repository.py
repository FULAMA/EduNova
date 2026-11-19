from abc import ABC, abstractmethod
from uuid import UUID

from src.platform.domain.entities.subscription import Subscription
from src.platform.domain.entities.usage_metrics import UsageMetrics
from src.platform.domain.entities.platform_invoice import PlatformInvoice


class SubscriptionRepository(ABC):
    @abstractmethod
    def get_by_tenant(self, tenant_id: UUID) -> Subscription | None: ...

    @abstractmethod
    def list_all(self) -> list[Subscription]: ...

    @abstractmethod
    def save(self, subscription: Subscription) -> None: ...

    @abstractmethod
    def get_usage_metrics(self, tenant_id: UUID) -> UsageMetrics | None: ...

    @abstractmethod
    def save_usage_metrics(self, metrics: UsageMetrics) -> None: ...

    @abstractmethod
    def list_invoices(self, tenant_id: UUID) -> list[PlatformInvoice]: ...

    @abstractmethod
    def save_invoice(self, invoice: PlatformInvoice) -> None: ...
