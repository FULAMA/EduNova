from abc import ABC, abstractmethod
from uuid import UUID

from src.academic.domain.entities.academic_option import AcademicOption


class AcademicOptionRepository(ABC):

    def list_by_tenant(self, tenant_id: UUID) -> tuple[AcademicOption, ...]:
        raise NotImplementedError

    @abstractmethod
    def save(
        self,
        academic_option: AcademicOption,
    ) -> None:
        raise NotImplementedError

    @abstractmethod
    def find_by_id(
        self,
        academic_option_id: UUID,
        tenant_id: UUID,
    ) -> AcademicOption | None:
        raise NotImplementedError
