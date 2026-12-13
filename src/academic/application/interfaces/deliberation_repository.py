from abc import ABC, abstractmethod
from src.academic.domain.entities.deliberation import Deliberation


class DeliberationRepository(ABC):
    @abstractmethod
    def save(self, deliberation: Deliberation) -> Deliberation:
        raise NotImplementedError

    @abstractmethod
    def find_by_id(self, deliberation_id, tenant_id):
        raise NotImplementedError

    def find_for_record(
        self,
        tenant_id,
        student_id,
        academic_period_id,
        record_version: int,
    ):
        """Return the deliberation prepared for this record version, if any.

        The default (None) keeps existing fakes working; persistent
        implementations must honour the UNIQUE constraint
        (tenant_id, student_id, academic_period_id, record_version, version).
        """
        return None

    @abstractmethod
    def validate(
        self,
        deliberation_id,
        tenant_id,
        expected_version,
        actor_id,
        actor_role: str = "ADMIN",
    ):
        raise NotImplementedError

    def reject(
        self,
        deliberation_id,
        tenant_id,
        expected_version,
        actor_id,
        reason: str,
        actor_role: str = "ADMIN",
    ):
        raise NotImplementedError
