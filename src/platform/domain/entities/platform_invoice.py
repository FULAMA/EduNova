from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class PlatformInvoice:
    """Facture B2B append-only pour abonnement SaaS."""
    id: UUID
    tenant_id: UUID
    subscription_id: UUID
    amount_cents: int
    currency: str
    period_start: str
    period_end: str
    status: str  # DRAFT, SENT, PAID, OVERDUE
    issued_at: str
    paid_at: str | None = None
