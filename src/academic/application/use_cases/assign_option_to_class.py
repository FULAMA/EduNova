from uuid import UUID, uuid4

from src.academic.application.interfaces.academic_class_repository import (
    AcademicClassRepository,
)
from src.academic.application.interfaces.academic_option_repository import (
    AcademicOptionRepository,
)
from src.academic.application.interfaces.class_option_repository import (
    ClassOptionRepository,
)
from src.academic.domain.entities.class_option import ClassOption


class AssignOptionToClass:
    def __init__(
        self,
        class_repository: AcademicClassRepository,
        option_repository: AcademicOptionRepository,
        class_option_repository: ClassOptionRepository,
    ):
        self._class_repository = class_repository
        self._option_repository = option_repository
        self._class_option_repository = class_option_repository

    def execute(
        self,
        tenant_id: UUID,
        academic_class_id: UUID,
        academic_option_id: UUID,
    ) -> ClassOption:
        academic_class = self._class_repository.find_by_id(
            academic_class_id, tenant_id
        )
        if academic_class is None:
            raise LookupError("Classe introuvable dans cet établissement.")

        academic_option = self._option_repository.find_by_id(
            academic_option_id, tenant_id
        )
        if academic_option is None:
            raise LookupError("Option introuvable dans cet établissement.")
        if not academic_option.active:
            raise ValueError("Une option inactive ne peut pas être affectée.")

        existing = self._class_option_repository.find_by_class_and_option(
            academic_class_id, academic_option_id, tenant_id
        )
        if existing is not None:
            raise ValueError("Cette option est déjà associée à cette classe.")

        association = ClassOption(
            id=uuid4(),
            tenant_id=tenant_id,
            academic_class_id=academic_class_id,
            academic_option_id=academic_option_id,
        )
        self._class_option_repository.save(association)
        return association
