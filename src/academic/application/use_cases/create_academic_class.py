from uuid import UUID, uuid4

from src.academic.application.interfaces.academic_class_repository import (
    AcademicClassRepository,
)
from src.academic.domain.entities.academic_class import AcademicClass


class CreateAcademicClass:
    def __init__(self, repository: AcademicClassRepository):
        self._repository = repository

    def execute(self, tenant_id: UUID, name: str) -> AcademicClass:
        normalized_name = name.strip()
        if not normalized_name:
            raise ValueError("Le nom de la classe est obligatoire.")

        existing_names = {
            item.name.casefold()
            for item in self._repository.list_by_tenant(tenant_id)
        }
        if normalized_name.casefold() in existing_names:
            raise ValueError("Une classe portant ce nom existe déjà.")

        academic_class = AcademicClass(
            id=uuid4(),
            tenant_id=tenant_id,
            name=normalized_name,
        )
        self._repository.save(academic_class)
        return academic_class
