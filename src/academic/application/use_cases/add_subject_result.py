from datetime import datetime, timezone
import json

from src.academic.application.dto.add_subject_result_request import (
    AddSubjectResultRequest,
)
from src.academic.application.dto.add_subject_result_response import (
    AddSubjectResultResponse,
)
from src.academic.application.interfaces.student_academic_record_repository import (
    StudentAcademicRecordRepository,
)
from src.academic.application.interfaces.academic_period_repository import AcademicPeriodRepository
from src.academic.application.interfaces.class_subject_repository import ClassSubjectRepository
from src.academic.application.interfaces.student_assignment_repository import StudentAssignmentRepository
from src.academic.application.interfaces.subject_repository import SubjectRepository
from src.academic.application.interfaces.student_repository import StudentRepository
from src.academic.application.interfaces.teacher_assignment_repository import TeacherAssignmentRepository
from src.academic.domain.entities.academic_period import AcademicPeriodStatus
from src.academic.domain.entities.student_assignment import StudentAssignmentStatus
from src.academic.domain.policies.academic_policy import AcademicPolicy
from src.academic.domain.events.subject_result_added import SubjectResultAdded
from src.academic.domain.value_objects.subject_result import SubjectResult


class AddSubjectResult:
    def __init__(
        self,
        repository: StudentAcademicRecordRepository,
        *,
        assignments: StudentAssignmentRepository,
        periods: AcademicPeriodRepository,
        class_subjects: ClassSubjectRepository,
        subjects: SubjectRepository,
        students: StudentRepository,
        teacher_assignments: TeacherAssignmentRepository | None = None,
        policy: AcademicPolicy | None = None,
    ):
        self._repository = repository
        self._assignments = assignments
        self._periods = periods
        self._class_subjects = class_subjects
        self._subjects = subjects
        self._students = students
        self._teacher_assignments = teacher_assignments
        self._policy = policy or AcademicPolicy()

    def execute(
        self,
        request: AddSubjectResultRequest,
    ) -> AddSubjectResultResponse:
        student = self._students.get_by_id_and_tenant(
            request.student_id,
            request.tenant_id,
        )
        if student is None or not student.active:
            raise ValueError("Un eleve inactif ne peut pas recevoir de nouvelles notes.")

        if request.teacher_user_id is not None:
            if self._teacher_assignments is None:
                raise RuntimeError("Le contrôle des affectations enseignants n'est pas configuré.")
            if not self._teacher_assignments.is_teacher_assigned_to_student_for_period(
                request.tenant_id,
                request.teacher_user_id,
                request.student_id,
                request.academic_period_id,
                request.subject_id,
            ):
                raise PermissionError("Vous n'êtes pas affecté à cette classe et à cette matière pour cette période.")

        record = self._repository.find_by_student_and_period(
            request.student_id,
            request.academic_period_id,
            request.tenant_id,
        )

        if record is None:
            raise LookupError(
                "Aucun dossier académique trouvé pour "
                "cet étudiant et cette période."
            )

        if request.average > record.grading_scale:
            raise ValueError(f"La moyenne doit être comprise entre 0 et {record.grading_scale:g}.")
        coefficient = self._resolve_coefficient(request)
        snapshot = json.loads(record.policy_snapshot_json) if record.policy_snapshot_json else None
        if snapshot and snapshot.get("evaluation_mode") == "COMPETENCY":
            raise ValueError("Ce dossier est évalué par compétences ; la saisie numérique est désactivée.")
        effective_policy = (
            AcademicPolicy(
                grading_scale=record.grading_scale,
                passing_average=float(snapshot["passing_average"]),
                minimum_subject_average=float(snapshot["minimum_subject_average"]),
                max_failed_subjects=int(snapshot["max_failed_subjects"]),
                rounding_precision=int(snapshot["rounding_precision"]),
            ) if snapshot else self._policy
        )
        subject_result = SubjectResult(
            subject_id=request.subject_id,
            average=request.average,
            coefficient=coefficient,
            grading_scale=record.grading_scale,
        )

        updated_record = record.with_subject_result(
            subject_result,
            policy=effective_policy,
        )

        event = SubjectResultAdded.create(
            occurred_at=datetime.now(timezone.utc),
            tenant_id=updated_record.tenant_id,
            student_id=updated_record.student_id,
            academic_period_id=updated_record.academic_period_id,
            subject_id=subject_result.subject_id,
            average=subject_result.average,
            coefficient=subject_result.coefficient,
            record_version=updated_record.version,
            actor_id=request.actor_id,
        )
        self._repository.save(
            updated_record,
            expected_version=record.version,
            operation="MANUAL_SUBJECT_RESULT_ADDED",
            actor_id=request.actor_id,
            reason=(
                f"Provenance: {request.provenance.strip()} | Motif: {request.reason.strip()}"
                if request.provenance and request.reason else None
            ),
            events=(event,),
        )

        return AddSubjectResultResponse(
            subject_id=subject_result.subject_id,
            average=subject_result.average,
            coefficient=subject_result.coefficient,
        )

    def _resolve_coefficient(self, request: AddSubjectResultRequest) -> float:
        period = self._periods.find_by_id(request.academic_period_id, request.tenant_id)
        if period is None or period.academic_year_id is None:
            raise ValueError("Cette periode historique n'est pas eligible a une nouvelle saisie.")
        if period.status is not AcademicPeriodStatus.ACTIVE:
            raise ValueError("Cette periode n'est pas active et ne peut pas recevoir de nouvelles notes.")

        assignment = next((
            item for item in self._assignments.list_by_student(request.student_id, request.tenant_id)
            if item.status is StudentAssignmentStatus.ACTIVE
            and item.academic_year_id == period.academic_year_id
        ), None)
        if assignment is None:
            raise ValueError("Aucune affectation active ne correspond a cette periode.")

        class_subject = next((
            item for item in self._class_subjects.find_by_class_and_option(
                assignment.academic_class_id, assignment.academic_option_id, request.tenant_id
            )
            if item.active and item.subject_id == request.subject_id
        ), None)
        subject = self._subjects.find_by_id(request.subject_id, request.tenant_id)
        if class_subject is None or subject is None or not subject.active:
            raise LookupError("Cette matiere n'est pas active et affectee a la classe de l'eleve.")
        return class_subject.coefficient
