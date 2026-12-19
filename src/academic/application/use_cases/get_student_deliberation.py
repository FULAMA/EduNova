from uuid import UUID

from src.academic.application.interfaces.deliberation_repository import DeliberationRepository
from src.academic.application.interfaces.student_academic_record_repository import StudentAcademicRecordRepository
from src.academic.domain.entities.deliberation import Deliberation
from src.academic.domain.entities.student_academic_record import AcademicRecordStatus


class GetStudentDeliberation:
    """Read an already prepared deliberation without creating or mutating one."""

    def __init__(
        self,
        records: StudentAcademicRecordRepository,
        deliberations: DeliberationRepository,
    ) -> None:
        self._records = records
        self._deliberations = deliberations

    def execute(
        self, tenant_id: UUID, student_id: UUID, academic_period_id: UUID,
    ) -> Deliberation:
        record = self._records.find_by_student_and_period(
            student_id, academic_period_id, tenant_id,
        )
        if record is None:
            raise ValueError("Aucun dossier academique trouve pour cette periode.")
        if record.status is not AcademicRecordStatus.VALIDATED:
            raise ValueError("Le dossier académique doit être validé avant consultation de la délibération.")
        deliberation = self._deliberations.find_for_record(
            tenant_id, student_id, academic_period_id, record.version,
        )
        if deliberation is None:
            raise ValueError("Aucune délibération n'a encore été préparée pour cette version du dossier.")
        return deliberation
