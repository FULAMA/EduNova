from datetime import datetime, timedelta, timezone
from uuid import UUID

from src.academic.application.interfaces.grade_dispute_repository import GradeDisputeRepository
from src.academic.application.interfaces.student_academic_record_repository import (
    StudentAcademicRecordRepository,
)
from src.academic.domain.entities.grade_dispute import GradeDispute, GradeDisputeStatus


class ResolveGradeDispute:
    def __init__(
        self,
        dispute_repository: GradeDisputeRepository,
        record_repository: StudentAcademicRecordRepository | None = None,
    ):
        self._dispute_repository = dispute_repository
        self._record_repository = record_repository

    def execute(
        self,
        tenant_id: UUID,
        dispute_id: UUID,
        decision: GradeDisputeStatus,
        resolution_notes: str,
        reviewer_id: UUID,
        corrected_subject_average: float | None = None,
        expected_record_version: int | None = None,
    ) -> GradeDispute:
        dispute = self._dispute_repository.find_by_id(dispute_id, tenant_id)
        if dispute is None:
            raise LookupError("Contestation introuvable dans cet etablissement.")
        if dispute.submitted_at.tzinfo is None:
            submitted_at = dispute.submitted_at.replace(tzinfo=timezone.utc)
        else:
            submitted_at = dispute.submitted_at
        if datetime.now(timezone.utc) > submitted_at + timedelta(days=7):
            raise ValueError("Le delai de 7 jours pour contester est expire.")

        corrected_record_version: int | None = None
        if (
            decision == GradeDisputeStatus.ACCEPTED
            and corrected_subject_average is not None
        ):
            if self._record_repository is None:
                raise ValueError("La correction du dossier académique n est pas disponible.")
            if expected_record_version is None:
                raise ValueError("La version attendue du dossier académique est obligatoire.")
            record = self._record_repository.find_by_student_and_period(
                dispute.student_id,
                dispute.academic_period_id,
                tenant_id,
            )
            if record is None:
                raise LookupError("Dossier académique introuvable.")
            if record.version != expected_record_version:
                raise ValueError("Le dossier académique a changé. Rechargez les données.")
            updated_record = record.replace_subject_result(
                dispute.subject_id,
                corrected_subject_average,
            )
            self._record_repository.save(
                updated_record,
                expected_version=record.version,
                operation="GRADE_DISPUTE_CORRECTED",
                actor_id=reviewer_id,
                reason=resolution_notes,
            )
            corrected_record_version = updated_record.version

        updated = dispute.resolve(
            decision=decision,
            resolution_notes=resolution_notes,
            reviewer_id=reviewer_id,
            corrected_record_version=corrected_record_version,
        )
        self._dispute_repository.save(updated)
        return updated
