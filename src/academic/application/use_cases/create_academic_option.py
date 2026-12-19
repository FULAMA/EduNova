from uuid import UUID, uuid4

from src.academic.application.interfaces.academic_option_repository import (
    AcademicOptionRepository,
)
from src.academic.domain.entities.academic_option import AcademicOption


class CreateAcademicOption:
    def __init__(self, repository: AcademicOptionRepository):
        self._repository = repository

    def execute(self, tenant_id: UUID, name: str, code: str) -> AcademicOption:
        normalized_name = name.strip()
        normalized_code = code.strip().upper()
        if not normalized_name:
            raise ValueError("Le nom de l'option est obligatoire.")
        if not normalized_code:
            raise ValueError("Le code de l'option est obligatoire.")

        academic_option = AcademicOption(
            id=uuid4(),
            tenant_id=tenant_id,
            name=normalized_name,
            code=normalized_code,
        )
        self._repository.save(academic_option)
        return academic_option
