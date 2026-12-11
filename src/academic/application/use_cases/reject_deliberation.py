from uuid import UUID

from src.academic.application.exceptions import DeliberationConcurrencyError
from src.academic.application.interfaces.deliberation_repository import (
    DeliberationRepository,
)
from src.academic.domain.entities.deliberation import Deliberation, DeliberationStatus


class RejectDeliberation:
    """Reject a prepared deliberation with explicit justification and optimistic lock (DM-030)."""

    def __init__(self, deliberations: DeliberationRepository):
        self._deliberations = deliberations

    def execute(
        self,
        tenant_id: UUID,
        deliberation_id: UUID,
        expected_version: int,
        actor_id: UUID,
        reason: str,
        actor_role: str = "ADMIN",
    ) -> Deliberation:
        deliberation = self._deliberations.find_by_id(deliberation_id, tenant_id)
        if deliberation is None:
            raise ValueError("Délibération introuvable.")
        if deliberation.status is not DeliberationStatus.PREPARED:
            raise ValueError("Seule une délibération préparée peut être rejetée.")
        if deliberation.version != expected_version:
            raise DeliberationConcurrencyError(
                "La délibération a changé depuis son chargement."
            )
        return self._deliberations.reject(
            deliberation_id,
            tenant_id,
            expected_version,
            actor_id,
            reason,
            actor_role,
        )
