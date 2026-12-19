from uuid import UUID
import json

from src.academic.application.interfaces.student_academic_record_repository import (
    StudentAcademicRecordRepository,
)
from src.academic.domain.entities.deliberation import Deliberation, DeliberationScope, DeliberationStatus
from src.academic.domain.entities.student_academic_record import AcademicRecordStatus
from src.academic.domain.services.deliberation_engine import DeliberationEngine
from src.academic.domain.policies.academic_policy import AcademicPolicy
from src.academic.domain.services.academic_average_calculator import (
    AcademicAverageCalculator,
)


class PrepareDeliberation:
    """Prepare an auditable period deliberation from a validated record version."""

    def __init__(
        self,
        records: StudentAcademicRecordRepository,
        policy: AcademicPolicy | None = None,
        deliberations=None,
    ):
        self._records = records
        self._fallback_policy = policy or AcademicPolicy()
        self._deliberations = deliberations

    def execute(
        self, tenant_id: UUID, student_id: UUID, academic_period_id: UUID, actor_id: UUID | None = None
    ) -> Deliberation:
        record = self._records.find_by_student_and_period(
            student_id, academic_period_id, tenant_id
        )
        if record is None:
            raise ValueError("Aucun dossier academique trouve pour cette periode.")
        if record.status is not AcademicRecordStatus.VALIDATED:
            raise ValueError("La deliberation exige un dossier academique valide.")

        if not record.subject_results and record.general_average == 0:
            raise ValueError("Le dossier validé ne contient aucun résultat de matière ; la délibération est bloquée.")
        snapshot = json.loads(record.policy_snapshot_json) if record.policy_snapshot_json else None
        if snapshot and snapshot.get("evaluation_mode") == "COMPETENCY":
            raise ValueError("La délibération par compétences sera disponible avec le registre de compétences.")
        effective_policy = (
            AcademicPolicy(
                grading_scale=record.grading_scale,
                passing_average=float(snapshot["passing_average"]),
                minimum_subject_average=float(snapshot["minimum_subject_average"]),
                max_failed_subjects=int(snapshot["max_failed_subjects"]),
                rounding_precision=int(snapshot["rounding_precision"]),
            ) if snapshot else self._fallback_policy
        )
        engine = DeliberationEngine(effective_policy)

        if record.subject_results:
            average, failed_subjects = record.calculate_aggregates(
                record.subject_results,
                policy=engine.policy,
                average_calculator=AcademicAverageCalculator(),
            )
        else:
            average = record.general_average
            failed_subjects = record.failed_subjects

        if self._deliberations is not None:
            existing = self._deliberations.find_for_record(
                tenant_id, student_id, academic_period_id, record.version
            )
            if existing is not None:
                if existing.status is DeliberationStatus.REJECTED:
                    raise ValueError(
                        "La deliberation de cette version du dossier a ete rejetee; "
                        "corrigez le dossier pour en produire une nouvelle version."
                    )
                return existing

        result = engine.deliberate(
            student_id=record.student_id,
            average=average,
            failed_subjects=failed_subjects,
        )
        deliberation = Deliberation(
            student_id=result.student_id,
            average=result.average,
            failed_subjects=result.failed_subjects,
            decision=result.decision,
            tenant_id=tenant_id,
            academic_period_id=academic_period_id,
            scope=DeliberationScope.PERIOD,
            record_version=record.version,
            created_by=actor_id,
            grading_scale=record.grading_scale,
            policy_profile_id=record.policy_profile_id,
            policy_version=record.policy_version,
            policy_snapshot_json=record.policy_snapshot_json,
        )
        if self._deliberations is not None:
            return self._deliberations.save(deliberation)
        return deliberation
