import json
import sqlite3
from datetime import datetime, timezone
from uuid import uuid4, UUID

from fastapi import APIRouter, Depends, HTTPException, status

from src.academic.domain.entities.assessment_definition import AssessmentDefinition
from src.academic.domain.entities.assessment_grade import AssessmentGrade
from src.academic.domain.entities.academic_period import AcademicPeriodStatus
from src.academic.domain.services.assessment_aggregation import aggregate_assessment_scores
from src.academic.application.interfaces.teacher_assignment_repository import TeacherAssignmentRepository
from src.academic.application.use_cases.manage_academic_policies import ManageAcademicPolicies
from src.academic.application.interfaces.student_repository import StudentRepository
from src.academic.application.use_cases.list_academic_periods import ListAcademicPeriods
from src.infrastructure.repositories.sqlite_assessment_repository import SQLiteAssessmentRepository
from src.infrastructure.repositories.sqlite_student_academic_record_repository import SQLiteStudentAcademicRecordRepository
from src.presentation.api.dependencies import (
    get_assessment_repository, get_list_academic_periods_use_case,
    get_teacher_assignment_repository, get_student_repository,
    get_manage_academic_policies_use_case, get_student_academic_record_repository,
)
from src.presentation.api.dependencies.auth import (
    get_active_membership_role, get_current_user, get_tenant_context, require_role,
)
from src.presentation.api.schemas.assessment import (
    AssessmentChangesRequest, AssessmentReviewRequest, CorrectAssessmentGradeRequest,
    CreateAssessmentRequest, RecordAssessmentGradeRequest,
    ConsolidateAssessmentGradebookRequest,
)
from src.identity.application.dto.authenticated_user import AuthenticatedUser
from src.shared.application.context.tenant_context import TenantContext

router = APIRouter(prefix="/assessments", tags=["Assessments"])
_teacher_roles = [Depends(require_role("ADMIN", "DIRECTION", "PROF", "TEACHER"))]


@router.post("/gradebook/consolidate")
def consolidate_gradebook_into_academic_records(
    data: ConsolidateAssessmentGradebookRequest,
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    actor_role: str = Depends(require_role("ADMIN", "DIRECTION")),
    repository: SQLiteStudentAcademicRecordRepository = Depends(get_student_academic_record_repository),
):
    try:
        return repository.consolidate_published_assessments(
            tenant_id=tenant.tenant_id, academic_class_id=data.academic_class_id,
            academic_year_id=data.academic_year_id, subject_id=data.subject_id,
            academic_period_id=data.academic_period_id, actor_id=current_user.id,
            occurred_at=datetime.now(timezone.utc),
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("",  status_code=status.HTTP_201_CREATED, dependencies=_teacher_roles)
def create_assessment(
    data: CreateAssessmentRequest,
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    actor_role: str = Depends(get_active_membership_role),
    assignments: TeacherAssignmentRepository = Depends(get_teacher_assignment_repository),
    periods: ListAcademicPeriods = Depends(get_list_academic_periods_use_case),
    policies: ManageAcademicPolicies = Depends(get_manage_academic_policies_use_case),
    repository: SQLiteAssessmentRepository = Depends(get_assessment_repository),
):
    period = next((p for p in periods.execute(tenant.tenant_id)
                   if p.id == data.academic_period_id
                   and p.academic_year_id == data.academic_year_id
                   and p.status is AcademicPeriodStatus.ACTIVE), None)
    if period is None:
        raise HTTPException(status_code=422, detail="La période doit être active et appartenir à l'année scolaire indiquée.")
    if not period.start_date <= data.assessment_date <= period.end_date:
        raise HTTPException(status_code=422, detail="La date de l'évaluation doit se situer dans la période scolaire.")
    effective_policy = policies.resolve_effective_policy(
        tenant.tenant_id, data.academic_class_id, data.academic_year_id,
        period.start_date.isoformat(),
    )
    policy_snapshot = {
        "id": effective_policy["id"] if effective_policy else None,
        "version": effective_policy["version"] if effective_policy else None,
        "source": "CONFIGURED" if effective_policy else "LEGACY_DEFAULT",
        "evaluation_mode": effective_policy["evaluation_mode"] if effective_policy else "NUMERIC",
        "grading_scale": effective_policy["grading_scale"] if effective_policy else 20.0,
        "passing_average": effective_policy["passing_average"] if effective_policy else 10.0,
        "minimum_subject_average": effective_policy["minimum_subject_average"] if effective_policy else 8.0,
        "max_failed_subjects": effective_policy["max_failed_subjects"] if effective_policy else 2,
        "rounding_precision": effective_policy["rounding_precision"] if effective_policy else 2,
        "competency_levels": effective_policy["competency_levels"] if effective_policy else [],
        "scope_type": effective_policy["scope_type"] if effective_policy else "LEGACY_DEFAULT",
        "scope_id": effective_policy["scope_id"] if effective_policy else None,
        "effective_date": period.start_date.isoformat(),
    }
    responsible_teacher_id = current_user.id if actor_role.upper() in {"PROF", "TEACHER"} else data.teacher_user_id
    if responsible_teacher_id is None or not assignments.is_teacher_assigned(
        tenant.tenant_id, responsible_teacher_id, data.academic_class_id,
        data.subject_id, data.academic_year_id,
    ):
        raise HTTPException(status_code=403, detail="Une affectation active du professeur responsable est obligatoire.")
    assessment = AssessmentDefinition(
        id=uuid4(), tenant_id=tenant.tenant_id, academic_year_id=data.academic_year_id,
        academic_period_id=data.academic_period_id, academic_class_id=data.academic_class_id,
        subject_id=data.subject_id, teacher_user_id=responsible_teacher_id, title=data.title,
        assessment_type=data.assessment_type, assessment_date=data.assessment_date,
        maximum_score=data.maximum_score, weight=data.weight,
        policy_profile_id=UUID(effective_policy["id"]) if effective_policy else None,
        policy_version=effective_policy["version"] if effective_policy else None,
        policy_snapshot_json=json.dumps(policy_snapshot, sort_keys=True, ensure_ascii=False),
    )
    try:
        repository.save_assessment(assessment, current_user.id, datetime.now(timezone.utc))
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="Une évaluation équivalente existe déjà ou une référence est invalide.") from exc
    return {"id": assessment.id, "status": assessment.status.value, "title": assessment.title}


@router.get("", dependencies=_teacher_roles)
def list_assessments(
    academic_class_id: UUID,
    academic_year_id: UUID,
    subject_id: UUID,
    academic_period_id: UUID,
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    actor_role: str = Depends(get_active_membership_role),
    assignments: TeacherAssignmentRepository = Depends(get_teacher_assignment_repository),
    periods: ListAcademicPeriods = Depends(get_list_academic_periods_use_case),
    repository: SQLiteAssessmentRepository = Depends(get_assessment_repository),
):
    period = next((item for item in periods.execute(tenant.tenant_id)
                   if item.id == academic_period_id and item.academic_year_id == academic_year_id
                   and item.status is AcademicPeriodStatus.ACTIVE), None)
    if period is None:
        raise HTTPException(status_code=404, detail="Période active introuvable.")
    if actor_role.upper() in {"PROF", "TEACHER"} and not assignments.is_teacher_assigned(
        tenant.tenant_id, current_user.id, academic_class_id, subject_id, academic_year_id,
    ):
        raise HTTPException(status_code=403, detail="Affectation enseignant requise.")
    return repository.list_assessments(
        tenant.tenant_id, academic_class_id, subject_id, academic_period_id,
        current_user.id if actor_role.upper() in {"PROF", "TEACHER"} else None,
    )


@router.post("/{assessment_id}/grades", status_code=status.HTTP_201_CREATED, dependencies=_teacher_roles)
def record_assessment_grade(
    assessment_id: UUID,
    data: RecordAssessmentGradeRequest,
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    actor_role: str = Depends(get_active_membership_role),
    assignments: TeacherAssignmentRepository = Depends(get_teacher_assignment_repository),
    students: StudentRepository = Depends(get_student_repository),
    repository: SQLiteAssessmentRepository = Depends(get_assessment_repository),
):
    assessment = repository.find_assessment(tenant.tenant_id, assessment_id)
    if assessment is None:
        raise HTTPException(status_code=404, detail="Évaluation introuvable.")
    if assessment.get("policy_snapshot_json"):
        try:
            assessment_policy = json.loads(assessment["policy_snapshot_json"])
        except (TypeError, json.JSONDecodeError) as exc:
            raise HTTPException(status_code=409, detail="L'instantané de politique de cette évaluation est illisible.") from exc
        if assessment_policy.get("evaluation_mode") == "COMPETENCY":
            raise HTTPException(status_code=422, detail="Cette évaluation est configurée par compétences ; la saisie numérique est désactivée.")
    if actor_role.upper() in {"PROF", "TEACHER"} and (
        assessment["teacher_user_id"] != str(current_user.id)
        or not assignments.is_teacher_assigned(
            tenant.tenant_id, current_user.id, UUID(assessment["academic_class_id"]),
            UUID(assessment["subject_id"]), UUID(assessment["academic_year_id"]),
        )
    ):
        raise HTTPException(status_code=403, detail="Cette évaluation ne relève pas de votre affectation.")
    roster = students.list_active_by_class_and_year(
        tenant.tenant_id, UUID(assessment["academic_class_id"]), UUID(assessment["academic_year_id"])
    )
    if not any(student.id == data.student_id for student in roster):
        raise HTTPException(status_code=403, detail="Cet élève n'appartient pas à la classe active de cette évaluation.")
    grade = AssessmentGrade(
        id=uuid4(), tenant_id=tenant.tenant_id, assessment_id=assessment_id,
        student_id=data.student_id, score=data.score, feedback=data.feedback,
        recorded_by=current_user.id, recorded_at=datetime.now(timezone.utc),
    )
    try:
        repository.save_grade(grade, float(assessment["maximum_score"]))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=409, detail="Une note existe déjà ou l'écriture a échoué.") from exc
    return {"id": grade.id, "student_id": grade.student_id, "score": grade.score, "maximum_score": assessment["maximum_score"]}


@router.get("/{assessment_id}/grades", dependencies=_teacher_roles)
def list_assessment_grades(
    assessment_id: UUID,
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    actor_role: str = Depends(get_active_membership_role),
    assignments: TeacherAssignmentRepository = Depends(get_teacher_assignment_repository),
    repository: SQLiteAssessmentRepository = Depends(get_assessment_repository),
):
    assessment = repository.find_assessment(tenant.tenant_id, assessment_id)
    if assessment is None:
        raise HTTPException(status_code=404, detail="Évaluation introuvable.")
    if actor_role.upper() in {"PROF", "TEACHER"} and (
        assessment["teacher_user_id"] != str(current_user.id)
        or not assignments.is_teacher_assigned(
            tenant.tenant_id, current_user.id, UUID(assessment["academic_class_id"]),
            UUID(assessment["subject_id"]), UUID(assessment["academic_year_id"]),
        )
    ):
        raise HTTPException(status_code=403, detail="Cette évaluation ne relève pas de votre affectation.")
    return repository.list_grades(tenant.tenant_id, assessment_id)


@router.get("/gradebook/summary", dependencies=_teacher_roles)
def get_assessment_gradebook_summary(
    academic_class_id: UUID,
    academic_year_id: UUID,
    subject_id: UUID,
    academic_period_id: UUID,
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    actor_role: str = Depends(get_active_membership_role),
    assignments: TeacherAssignmentRepository = Depends(get_teacher_assignment_repository),
    students: StudentRepository = Depends(get_student_repository),
    periods: ListAcademicPeriods = Depends(get_list_academic_periods_use_case),
    repository: SQLiteAssessmentRepository = Depends(get_assessment_repository),
    policies: ManageAcademicPolicies = Depends(get_manage_academic_policies_use_case),
):
    period = next((item for item in periods.execute(tenant.tenant_id)
                   if item.id == academic_period_id and item.academic_year_id == academic_year_id
                   and item.status is AcademicPeriodStatus.ACTIVE), None)
    if period is None:
        raise HTTPException(status_code=404, detail="Période active introuvable.")
    if actor_role.upper() in {"PROF", "TEACHER"} and not assignments.is_teacher_assigned(
        tenant.tenant_id, current_user.id, academic_class_id, subject_id, academic_year_id,
    ):
        raise HTTPException(status_code=403, detail="Affectation enseignant requise.")
    assessments = repository.list_assessments(
        tenant.tenant_id, academic_class_id, subject_id, academic_period_id,
        current_user.id if actor_role.upper() in {"PROF", "TEACHER"} else None,
    )
    snapshots = []
    for assessment in assessments:
        raw_snapshot = assessment.get("policy_snapshot_json")
        if raw_snapshot:
            try:
                snapshots.append(json.loads(raw_snapshot))
            except (TypeError, json.JSONDecodeError) as exc:
                raise HTTPException(status_code=409, detail="Une évaluation contient un instantané de politique illisible.") from exc
        else:
            snapshots.append(None)

    if assessments and any(snapshot is not None for snapshot in snapshots):
        if any(snapshot is None for snapshot in snapshots):
            raise HTTPException(status_code=409, detail="Les évaluations de cette période n'utilisent pas toutes le même instantané de politique.")
        policy_versions = {
            (snapshot.get("id"), snapshot.get("version"), snapshot.get("evaluation_mode"),
             snapshot.get("grading_scale"), snapshot.get("rounding_precision"))
            for snapshot in snapshots
        }
        if len(policy_versions) != 1:
            raise HTTPException(status_code=409, detail="La politique académique a changé au milieu de cette période. Une consolidation explicite est nécessaire.")
        policy_snapshot = snapshots[0]
    else:
        effective_policy = policies.resolve_effective_policy(
            tenant.tenant_id, academic_class_id, academic_year_id, period.start_date.isoformat(),
        )
        policy_snapshot = {
            "id": effective_policy["id"] if effective_policy else None,
            "version": effective_policy["version"] if effective_policy else None,
            "source": "CONFIGURED" if effective_policy else "LEGACY_DEFAULT",
            "evaluation_mode": effective_policy["evaluation_mode"] if effective_policy else "NUMERIC",
            "grading_scale": effective_policy["grading_scale"] if effective_policy else 20.0,
            "rounding_precision": effective_policy["rounding_precision"] if effective_policy else 2,
        }

    if policy_snapshot["evaluation_mode"] == "COMPETENCY":
        raise HTTPException(status_code=422, detail="Cette classe utilise une évaluation par compétences ; une moyenne numérique ne peut pas être calculée.")
    grading_scale = float(policy_snapshot["grading_scale"] or 20.0)
    rounding_precision = int(policy_snapshot["rounding_precision"])
    grades_by_assessment = {}
    for assessment in assessments:
        grades = repository.list_grades(tenant.tenant_id, UUID(assessment["id"]))
        grades_by_assessment[str(assessment["id"])] = {
            str(grade["student_id"]): float(grade["score"]) for grade in grades
        }
    roster = students.list_active_by_class_and_year(
        tenant.tenant_id, academic_class_id, academic_year_id,
    )
    results = []
    for student in roster:
        aggregate = aggregate_assessment_scores(
            assessments, grades_by_assessment, str(student.id),
            grading_scale=grading_scale, rounding_precision=rounding_precision,
        )
        results.append({
            "average_on_policy_scale": aggregate.average_on_policy_scale, 
            "student_id": student.id,
            "first_name": student.first_name,
            "last_name": student.last_name,
            "registration_number": student.registration_number,
            "average_out_of_20": aggregate.average_out_of_20,
            "graded_assessments": aggregate.graded_assessments,
            "total_assessments": aggregate.total_assessments,
            "coverage_percent": aggregate.coverage_percent,
            "provisional": aggregate.provisional,
        })
    return {
        "academic_class_id": academic_class_id,
        "academic_year_id": academic_year_id,
        "academic_period_id": academic_period_id,
        "subject_id": subject_id,
        "aggregation": "WEIGHTED_ON_EFFECTIVE_POLICY_SCALE",
        "policy": {
            "id": policy_snapshot.get("id"),
            "version": policy_snapshot.get("version"),
            "evaluation_mode": policy_snapshot["evaluation_mode"],
            "grading_scale": grading_scale,
            "rounding_precision": rounding_precision,
            "source": policy_snapshot.get("source", "CONFIGURED"),
            "fallback_used": policy_snapshot.get("source") == "LEGACY_DEFAULT",
        },
        "results": results,
    }


@router.post("/{assessment_id}/submit", dependencies=_teacher_roles)
def submit_assessment_for_review(
    assessment_id: UUID,
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    actor_role: str = Depends(get_active_membership_role),
    assignments: TeacherAssignmentRepository = Depends(get_teacher_assignment_repository),
    repository: SQLiteAssessmentRepository = Depends(get_assessment_repository),
):
    assessment = repository.find_assessment(tenant.tenant_id, assessment_id)
    if assessment is None:
        raise HTTPException(status_code=404, detail="Évaluation introuvable.")
    if actor_role.upper() in {"PROF", "TEACHER"} and (
        assessment["teacher_user_id"] != str(current_user.id)
        or not assignments.is_teacher_assigned(
            tenant.tenant_id, current_user.id, UUID(assessment["academic_class_id"]),
            UUID(assessment["subject_id"]), UUID(assessment["academic_year_id"]),
        )
    ):
        raise HTTPException(status_code=403, detail="Le professeur responsable doit toujours disposer de l'affectation active pour soumettre cette évaluation.")
    if not repository.submit_for_review(tenant.tenant_id, assessment_id, current_user.id, datetime.now(timezone.utc)):
        raise HTTPException(status_code=409, detail="Soumission impossible : aucune note saisie, état déjà modifié ou évaluation non modifiable.")
    return {"id": assessment_id, "review_status": "SUBMITTED"}


@router.post("/{assessment_id}/publish", dependencies=[Depends(require_role("ADMIN", "DIRECTION"))])
def publish_assessment(
    assessment_id: UUID,
    data: AssessmentReviewRequest,
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    repository: SQLiteAssessmentRepository = Depends(get_assessment_repository),
):
    if repository.find_assessment(tenant.tenant_id, assessment_id) is None:
        raise HTTPException(status_code=404, detail="Évaluation introuvable.")
    if not repository.publish(tenant.tenant_id, assessment_id, current_user.id, datetime.now(timezone.utc), data.expected_version):
        raise HTTPException(status_code=409, detail="Publication refusée : l'évaluation n'est pas soumise ou sa version a changé.")
    return {"id": assessment_id, "status": "PUBLISHED", "review_status": "APPROVED"}


@router.post("/{assessment_id}/request-changes", dependencies=[Depends(require_role("ADMIN", "DIRECTION"))])
def request_assessment_changes(
    assessment_id: UUID,
    data: AssessmentChangesRequest,
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    repository: SQLiteAssessmentRepository = Depends(get_assessment_repository),
):
    if repository.find_assessment(tenant.tenant_id, assessment_id) is None:
        raise HTTPException(status_code=404, detail="Évaluation introuvable.")
    if not data.note.strip():
        raise HTTPException(status_code=422, detail="Le motif du retour pour correction est obligatoire.")
    if not repository.request_changes(tenant.tenant_id, assessment_id, current_user.id, datetime.now(timezone.utc), data.note.strip(), data.expected_version):
        raise HTTPException(status_code=409, detail="Retour impossible : l'évaluation n'est pas soumise ou sa version a changé.")
    return {"id": assessment_id, "review_status": "CHANGES_REQUESTED", "note": data.note.strip()}


@router.post("/{assessment_id}/close", dependencies=[Depends(require_role("ADMIN", "DIRECTION"))])
def close_assessment(
    assessment_id: UUID,
    data: AssessmentReviewRequest,
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    repository: SQLiteAssessmentRepository = Depends(get_assessment_repository),
):
    if repository.find_assessment(tenant.tenant_id, assessment_id) is None:
        raise HTTPException(status_code=404, detail="Évaluation introuvable.")
    if not repository.close_assessment(tenant.tenant_id, assessment_id, current_user.id, datetime.now(timezone.utc), data.expected_version):
        raise HTTPException(status_code=409, detail="Clôture refusée : seule une évaluation publiée et à la version attendue peut être clôturée.")
    return {"id": assessment_id, "status": "CLOSED"}


@router.put("/{assessment_id}/grades/{student_id}", dependencies=_teacher_roles)
def correct_assessment_grade(
    assessment_id: UUID,
    student_id: UUID,
    data: CorrectAssessmentGradeRequest,
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    actor_role: str = Depends(get_active_membership_role),
    assignments: TeacherAssignmentRepository = Depends(get_teacher_assignment_repository),
    repository: SQLiteAssessmentRepository = Depends(get_assessment_repository),
    academic_records: SQLiteStudentAcademicRecordRepository = Depends(get_student_academic_record_repository),
):
    assessment = repository.find_assessment(tenant.tenant_id, assessment_id)
    if assessment is None:
        raise HTTPException(status_code=404, detail="Évaluation introuvable.")
    role = actor_role.upper()
    if role in {"PROF", "TEACHER"} and (
        assessment["teacher_user_id"] != str(current_user.id)
        or not assignments.is_teacher_assigned(
            tenant.tenant_id, current_user.id, UUID(assessment["academic_class_id"]),
            UUID(assessment["subject_id"]), UUID(assessment["academic_year_id"]),
        )
    ):
        raise HTTPException(status_code=403, detail="Cette évaluation ne relève pas de votre affectation.")
    post_publication = assessment["status"] == "PUBLISHED"
    if assessment["status"] == "CLOSED":
        raise HTTPException(status_code=409, detail="Une évaluation clôturée est verrouillée. Utilisez la procédure de révision académique.")
    if post_publication and role not in {"ADMIN", "DIRECTION"}:
        raise HTTPException(status_code=403, detail="Après publication, seule l’administration peut corriger une note avec un motif.")
    if post_publication:
        record = academic_records.find_by_student_and_period(
            student_id, UUID(assessment["academic_period_id"]), tenant.tenant_id,
        )
        if record is not None and record.status.value == "VALIDATED":
            raise HTTPException(status_code=409, detail="Le dossier académique est validé. Faites d’abord ouvrir une révision académique avant de corriger la note.")
        if record is not None and any(result.subject_id == UUID(assessment["subject_id"]) for result in record.subject_results):
            raise HTTPException(status_code=409, detail="Cette matière figure déjà dans le dossier académique. La correction doit être accompagnée d’une nouvelle consolidation avant toute validation.")
    try:
        result = repository.correct_grade(
            tenant.tenant_id, assessment_id, student_id, data.score, data.feedback,
            data.reason, current_user.id, datetime.now(timezone.utc),
            data.expected_version, float(assessment["maximum_score"]),
            allow_published=post_publication and role in {"ADMIN", "DIRECTION"},
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if post_publication:
        return {**result, "reconsolidation_required": True}
    return {**result, "reconsolidation_required": False}


@router.get("/{assessment_id}/grades/{student_id}/audit", dependencies=[Depends(require_role("ADMIN", "DIRECTION"))])
def get_assessment_grade_audit(
    assessment_id: UUID,
    student_id: UUID,
    tenant: TenantContext = Depends(get_tenant_context),
    repository: SQLiteAssessmentRepository = Depends(get_assessment_repository),
):
    if repository.find_assessment(tenant.tenant_id, assessment_id) is None:
        raise HTTPException(status_code=404, detail="Évaluation introuvable.")
    return repository.list_grade_audit(tenant.tenant_id, assessment_id, student_id)


@router.get("/{assessment_id}/workflow-audit", dependencies=[Depends(require_role("ADMIN", "DIRECTION"))])
def get_assessment_workflow_audit(
    assessment_id: UUID,
    tenant: TenantContext = Depends(get_tenant_context),
    repository: SQLiteAssessmentRepository = Depends(get_assessment_repository),
):
    if repository.find_assessment(tenant.tenant_id, assessment_id) is None:
        raise HTTPException(status_code=404, detail="Évaluation introuvable.")
    return repository.list_workflow_audit(tenant.tenant_id, assessment_id)
