from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from src.academic.application.dto.add_subject_result_request import AddSubjectResultRequest
from src.academic.application.interfaces.academic_period_repository import AcademicPeriodRepository
from src.academic.application.interfaces.student_academic_record_repository import StudentAcademicRecordRepository
from src.academic.application.interfaces.student_assignment_repository import StudentAssignmentRepository
from src.academic.application.interfaces.student_repository import StudentRepository
from src.academic.application.interfaces.teacher_assignment_repository import TeacherAssignmentRepository
from src.academic.application.use_cases.add_subject_result import AddSubjectResult
from src.academic.application.use_cases.list_teacher_assignments import ListTeacherAssignments
from src.academic.domain.entities.student_assignment import StudentAssignmentStatus
from src.academic.domain.entities.student_academic_record import AcademicRecordStatus
from src.identity.application.dto.authenticated_user import AuthenticatedUser
from src.presentation.api.dependencies import (
    get_academic_period_repository,
    get_add_subject_result_use_case,
    get_list_teacher_assignments_use_case,
    get_student_academic_record_repository,
    get_student_assignment_repository,
    get_student_repository,
    get_teacher_assignment_repository,
)
from src.presentation.api.dependencies.auth import get_current_user, get_tenant_context, require_role
from src.shared.application.context.tenant_context import TenantContext


router = APIRouter(prefix="/teacher/workbench", tags=["Teacher Workbench"])
_teacher = [Depends(require_role("PROF", "TEACHER"))]


class TeacherWorkItem(BaseModel):
    student_id: UUID
    first_name: str
    last_name: str
    has_record: bool
    record_status: str | None
    record_version: int | None


class TeacherWorkList(BaseModel):
    academic_class_id: UUID
    subject_id: UUID
    academic_period_id: UUID
    class_label: str
    subject_label: str
    period_label: str
    items: list[TeacherWorkItem]


class TeacherPeriodChoice(BaseModel):
    id: UUID
    name: str


class TeacherDraftResultInput(BaseModel):
    average: float = Field(ge=0, le=20, allow_inf_nan=False)


class TeacherDraftResultResponse(BaseModel):
    student_id: UUID
    academic_period_id: UUID
    subject_id: UUID
    average: float
    coefficient: float


def _require_period_and_assignment(
    user_id: UUID,
    tenant_id: UUID,
    academic_class_id: UUID,
    subject_id: UUID,
    academic_period_id: UUID,
    assignments: TeacherAssignmentRepository,
    periods: AcademicPeriodRepository,
):
    period = periods.find_by_id(academic_period_id, tenant_id)
    if period is None or period.academic_year_id is None:
        raise HTTPException(status_code=404, detail="Période académique introuvable.")
    if not assignments.is_teacher_assigned(tenant_id, user_id, academic_class_id, subject_id, period.academic_year_id):
        raise HTTPException(status_code=403, detail="Cette classe et cette matière ne sont pas dans vos affectations.")
    return period


@router.get("/periods", response_model=list[TeacherPeriodChoice], dependencies=_teacher)
def list_teacher_periods(
    academic_year_id: UUID,
    tenant: TenantContext = Depends(get_tenant_context),
    user: AuthenticatedUser = Depends(get_current_user),
    assignments: TeacherAssignmentRepository = Depends(get_teacher_assignment_repository),
    periods: AcademicPeriodRepository = Depends(get_academic_period_repository),
):
    if not assignments.list_by_teacher(tenant.tenant_id, user.id, academic_year_id):
        raise HTTPException(status_code=403, detail="Aucune affectation enseignante pour cette année scolaire.")
    return [TeacherPeriodChoice(id=period.id, name=period.name)
            for period in periods.list_by_tenant(tenant.tenant_id)
            if period.academic_year_id == academic_year_id]


@router.get("/classes/{academic_class_id}/subjects/{subject_id}/periods/{academic_period_id}", response_model=TeacherWorkList, dependencies=_teacher)
def list_teacher_work_items(
    academic_class_id: UUID,
    subject_id: UUID,
    academic_period_id: UUID,
    tenant: TenantContext = Depends(get_tenant_context),
    user: AuthenticatedUser = Depends(get_current_user),
    assignments: TeacherAssignmentRepository = Depends(get_teacher_assignment_repository),
    student_assignments: StudentAssignmentRepository = Depends(get_student_assignment_repository),
    students: StudentRepository = Depends(get_student_repository),
    periods: AcademicPeriodRepository = Depends(get_academic_period_repository),
    records: StudentAcademicRecordRepository = Depends(get_student_academic_record_repository),
    labeled_assignments: ListTeacherAssignments = Depends(get_list_teacher_assignments_use_case),
):
    period = _require_period_and_assignment(user.id, tenant.tenant_id, academic_class_id, subject_id, academic_period_id, assignments, periods)
    assignment = next((row for row in labeled_assignments.execute_for_teacher(tenant.tenant_id, user.id, period.academic_year_id)
                       if row.academic_class_id == academic_class_id and row.subject_id == subject_id), None)
    if assignment is None:
        raise HTTPException(status_code=403, detail="Affectation enseignant introuvable.")

    items: list[TeacherWorkItem] = []
    for enrollment in student_assignments.list_by_class(academic_class_id, tenant.tenant_id):
        if enrollment.academic_year_id != period.academic_year_id or enrollment.status is not StudentAssignmentStatus.ACTIVE:
            continue
        student = students.get_by_id_and_tenant(enrollment.student_id, tenant.tenant_id)
        if student is None:
            continue
        record = records.find_by_student_and_period(student.id, academic_period_id, tenant.tenant_id)
        items.append(TeacherWorkItem(
            student_id=student.id,
            first_name=student.first_name,
            last_name=student.last_name,
            has_record=record is not None,
            record_status=record.status.value if record else None,
            record_version=record.version if record else None,
        ))
    items.sort(key=lambda item: (item.last_name.casefold(), item.first_name.casefold(), str(item.student_id)))
    return TeacherWorkList(
        academic_class_id=academic_class_id,
        subject_id=subject_id,
        academic_period_id=academic_period_id,
        class_label=assignment.academic_class_label or "Classe indisponible",
        subject_label=assignment.subject_label or "Matière indisponible",
        period_label=period.name,
        items=items,
    )


@router.post("/classes/{academic_class_id}/students/{student_id}/periods/{academic_period_id}/subjects/{subject_id}/draft-result", response_model=TeacherDraftResultResponse, dependencies=_teacher)
def add_teacher_draft_result(
    academic_class_id: UUID,
    student_id: UUID,
    academic_period_id: UUID,
    subject_id: UUID,
    data: TeacherDraftResultInput,
    tenant: TenantContext = Depends(get_tenant_context),
    user: AuthenticatedUser = Depends(get_current_user),
    assignments: TeacherAssignmentRepository = Depends(get_teacher_assignment_repository),
    student_assignments: StudentAssignmentRepository = Depends(get_student_assignment_repository),
    periods: AcademicPeriodRepository = Depends(get_academic_period_repository),
    students: StudentRepository = Depends(get_student_repository),
    records: StudentAcademicRecordRepository = Depends(get_student_academic_record_repository),
    add_result: AddSubjectResult = Depends(get_add_subject_result_use_case),
):
    period = _require_period_and_assignment(user.id, tenant.tenant_id, academic_class_id, subject_id, academic_period_id, assignments, periods)
    student = students.get_by_id_and_tenant(student_id, tenant.tenant_id)
    if student is None:
        raise HTTPException(status_code=404, detail="Élève introuvable dans cet établissement.")
    enrollment = next((row for row in student_assignments.list_by_student(student_id, tenant.tenant_id)
                       if row.status is StudentAssignmentStatus.ACTIVE
                       and row.academic_year_id == period.academic_year_id
                       and row.academic_class_id == academic_class_id), None)
    if enrollment is None:
        raise HTTPException(status_code=403, detail="Cet élève n’appartient pas à votre classe affectée.")
    record = records.find_by_student_and_period(student_id, academic_period_id, tenant.tenant_id)
    if record is None:
        raise HTTPException(status_code=409, detail="Le dossier de notes doit être créé par l’administration avant la saisie enseignante.")
    if record.status is not AcademicRecordStatus.DRAFT:
        raise HTTPException(status_code=409, detail="Un dossier validé ne peut pas être modifié par un enseignant.")

    try:
        result = add_result.execute(AddSubjectResultRequest(
            tenant_id=tenant.tenant_id,
            student_id=student_id,
            academic_period_id=academic_period_id,
            subject_id=subject_id,
            average=data.average,
        ))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return TeacherDraftResultResponse(
        student_id=student_id,
        academic_period_id=academic_period_id,
        subject_id=result.subject_id,
        average=result.average,
        coefficient=result.coefficient,
    )
