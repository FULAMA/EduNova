from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class UsageMetrics:
    tenant_id: UUID
    student_count: int
    user_count: int
    ai_requests_month: int
    storage_mb: float
    collected_at: str
