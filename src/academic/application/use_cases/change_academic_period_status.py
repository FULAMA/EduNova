from uuid import UUID

from src.academic.application.interfaces.academic_period_repository import (
    AcademicPeriodRepository,
)
from src.academic.domain.entities.academic_period import AcademicPeriod


class ChangeAcademicPeriodStatus:
    def __init__(self, repository: AcademicPeriodRepository):
        self._repository = repository

    def activate(
        self,
        period_id: UUID,
        tenant_id: UUID,
        actor_id: UUID,
        actor_role: str,
    ) -> AcademicPeriod:
        period = self._get(period_id, tenant_id)
        activated = period.activate(actor_id, actor_role)
        self._repository.save(activated)
        return activated

    def close(
        self,
        period_id: UUID,
        tenant_id: UUID,
        actor_id: UUID,
        actor_role: str,
    ) -> AcademicPeriod:
        period = self._get(period_id, tenant_id)
        closed = period.close(actor_id, actor_role)
        self._repository.save(closed)
        return closed

    def _get(self, period_id: UUID, tenant_id: UUID) -> AcademicPeriod:
        period = self._repository.find_by_id(period_id, tenant_id)
        if period is None:
            raise LookupError("Periode academique introuvable.")
        return period
