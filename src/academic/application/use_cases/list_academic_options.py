from uuid import UUID

from src.academic.application.interfaces.academic_option_repository import (
    AcademicOptionRepository,
)
from src.academic.domain.entities.academic_option import AcademicOption


class ListAcademicOptions:
    def __init__(self, repository: AcademicOptionRepository):
        self._repository = repository

    def execute(self, tenant_id: UUID) -> tuple[AcademicOption, ...]:
        return self._repository.list_by_tenant(tenant_id)
