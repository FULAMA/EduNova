from uuid import UUID

from src.academic.application.interfaces.academic_class_repository import (
    AcademicClassRepository,
)
from src.academic.application.interfaces.class_option_repository import (
    ClassOptionRepository,
)
from src.academic.domain.entities.class_option import ClassOption


class ListClassOptions:
    def __init__(
        self,
        class_repository: AcademicClassRepository,
        option_repository: ClassOptionRepository,
    ):
        self._class_repository = class_repository
        self._option_repository = option_repository

    def execute(
        self,
        academic_class_id: UUID,
        tenant_id: UUID,
    ) -> tuple[ClassOption, ...]:
        academic_class = self._class_repository.find_by_id(
            academic_class_id, tenant_id
        )
        if academic_class is None:
            raise LookupError("Classe introuvable dans cet établissement.")
        return self._option_repository.list_by_class(
            academic_class_id, tenant_id
        )
