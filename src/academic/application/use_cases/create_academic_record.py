from src.academic.application.dto.create_academic_record_request import (
    CreateAcademicRecordRequest,
)
from src.academic.application.dto.create_academic_record_response import (
    CreateAcademicRecordResponse,
)
from src.academic.application.dto.subject_result_response import (
    SubjectResultResponse,
)
from src.academic.application.interfaces.student_academic_record_repository import (
    StudentAcademicRecordRepository,
)
from src.academic.application.interfaces.academic_period_repository import AcademicPeriodRepository
from src.academic.application.interfaces.student_assignment_repository import StudentAssignmentRepository
from src.academic.application.interfaces.student_repository import StudentRepository
from src.academic.application.interfaces.academic_policy_repository import AcademicPolicyRepository
from uuid import UUID
import json
from src.academic.domain.entities.academic_period import AcademicPeriodStatus
from src.academic.domain.entities.student_assignment import StudentAssignmentStatus
from src.academic.domain.entities.student_academic_record import StudentAcademicRecord


class CreateAcademicRecord:
    def __init__(
        self,
        repository: StudentAcademicRecordRepository,
        *,
        assignments: StudentAssignmentRepository | None = None,
        periods: AcademicPeriodRepository | None = None,
        students: StudentRepository | None = None,
        policies: AcademicPolicyRepository | None = None,
    ):
        self._repository = repository
        self._assignments = assignments
        self._periods = periods
        self._students = students
        self._policies = policies

    def execute(
        self,
        request: CreateAcademicRecordRequest,
    ) -> CreateAcademicRecordResponse:

        if (
            self._assignments is None
            or self._periods is None
            or self._students is None
        ):
            raise RuntimeError("Les repositories d'eligibilite academique ne sont pas configures.")

        period = self._periods.find_by_id(request.academic_period_id, request.tenant_id)
        if period is None or period.academic_year_id is None:
            raise ValueError("Cette periode historique ne peut pas recevoir un nouveau dossier.")
        if period.status is not AcademicPeriodStatus.ACTIVE:
            raise ValueError("Cette periode n'est pas active et ne peut pas recevoir un nouveau dossier.")
        student = self._students.get_by_id_and_tenant(
            request.student_id,
            request.tenant_id,
        )
        if student is None or not student.active:
            raise ValueError("Un eleve inactif ne peut pas recevoir un nouveau dossier.")
        has_active_assignment = any(
            assignment.status is StudentAssignmentStatus.ACTIVE
            and assignment.academic_year_id == period.academic_year_id
            for assignment in self._assignments.list_by_student(request.student_id, request.tenant_id)
        )
        if not has_active_assignment:
            raise ValueError("Aucune affectation active ne correspond a cette periode.")

        existing_record = self._repository.find_by_student_and_period(
            request.student_id,
            request.academic_period_id,
            request.tenant_id,
        )

        if existing_record is not None:
            raise ValueError(
                "Academic record already exists"
            )

        active_assignment = next(
            assignment for assignment in self._assignments.list_by_student(request.student_id, request.tenant_id)
            if assignment.status is StudentAssignmentStatus.ACTIVE
            and assignment.academic_year_id == period.academic_year_id
        )
        selected_policy = (
            self._policies.resolve_effective_policy(
                request.tenant_id, active_assignment.academic_class_id,
                period.academic_year_id, period.start_date.isoformat(),
            ) if self._policies is not None else None
        )
        policy_snapshot = {
            "id": selected_policy["id"] if selected_policy else None,
            "version": selected_policy["version"] if selected_policy else None,
            "source": "CONFIGURED" if selected_policy else "LEGACY_DEFAULT",
            "evaluation_mode": selected_policy["evaluation_mode"] if selected_policy else "NUMERIC",
            "grading_scale": selected_policy["grading_scale"] if selected_policy else 20.0,
            "passing_average": selected_policy["passing_average"] if selected_policy else 10.0,
            "minimum_subject_average": selected_policy["minimum_subject_average"] if selected_policy else 8.0,
            "max_failed_subjects": selected_policy["max_failed_subjects"] if selected_policy else 2,
            "rounding_precision": selected_policy["rounding_precision"] if selected_policy else 2,
            "competency_levels": selected_policy["competency_levels"] if selected_policy else [],
            "scope_type": selected_policy["scope_type"] if selected_policy else "LEGACY_DEFAULT",
            "scope_id": selected_policy["scope_id"] if selected_policy else None,
            "effective_date": period.start_date.isoformat(),
        }
        record = StudentAcademicRecord(
            tenant_id=request.tenant_id,
            student_id=request.student_id,
            academic_period_id=request.academic_period_id,
            subject_results=(),
            general_average=0,
            failed_subjects=0,
            credits_obtained=0,
            total_credits=request.total_credits,
            grading_scale=float(policy_snapshot["grading_scale"] or 20.0),
            policy_profile_id=UUID(selected_policy["id"]) if selected_policy else None,
            policy_version=selected_policy["version"] if selected_policy else None,
            policy_snapshot_json=json.dumps(policy_snapshot, sort_keys=True, ensure_ascii=False),
        )

        self._repository.save(record, operation="CREATED")

        subject_results = tuple(
            SubjectResultResponse(
                subject_id=result.subject_id,
                average=result.average,
                coefficient=result.coefficient,
            )
            for result in record.subject_results
        )

        return CreateAcademicRecordResponse(
            student_id=record.student_id,
            academic_period_id=record.academic_period_id,
            subject_results=subject_results,
            general_average=record.general_average,
            failed_subjects=record.failed_subjects,
            credits_obtained=record.credits_obtained,
            total_credits=record.total_credits,
        )
