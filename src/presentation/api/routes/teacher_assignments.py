import json
import sqlite3
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.academic.application.use_cases.assign_teacher import AssignTeacher
from src.academic.application.use_cases.list_teacher_assignments import ListTeacherAssignments
from src.academic.application.interfaces.student_repository import StudentRepository
from src.academic.application.interfaces.teacher_assignment_repository import TeacherAssignmentRepository
from src.academic.application.interfaces.student_academic_record_repository import StudentAcademicRecordRepository
from src.academic.application.use_cases.list_academic_periods import ListAcademicPeriods
from src.academic.domain.entities.academic_period import AcademicPeriodStatus
from src.presentation.api.dependencies import get_list_academic_periods_use_case, get_student_academic_record_repository
from src.identity.application.dto.authenticated_user import AuthenticatedUser
from src.presentation.api.dependencies import (
    get_assign_teacher_use_case,
    get_list_teacher_assignments_use_case,
    get_student_repository,
    get_teacher_assignment_repository,
    get_revoke_teacher_assignment_use_case,
)
from src.presentation.api.dependencies.auth import (
    get_current_user,
    get_tenant_context,
    require_role,
)
from src.presentation.api.schemas.teacher_assignment import (
    AssignTeacherInput,
    TeacherAssignmentResponse,
    RevokeTeacherAssignmentInput,
)
from src.shared.application.context.tenant_context import TenantContext


router = APIRouter(tags=["Teacher Assignments"])
_admin_or_direction = [Depends(require_role("ADMIN", "DIRECTION"))]
_teacher_only = [Depends(require_role("PROF", "TEACHER"))]


@router.post(
    "/teacher-assignments",
    response_model=TeacherAssignmentResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=_admin_or_direction,
)
def assign_teacher(
    data: AssignTeacherInput,
    use_case: AssignTeacher = Depends(get_assign_teacher_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TeacherAssignmentResponse:
    try:
        assignment = use_case.execute(
            tenant_id=tenant.tenant_id,
            teacher_user_id=data.teacher_user_id,
            academic_class_id=data.academic_class_id,
            subject_id=data.subject_id,
            academic_year_id=data.academic_year_id,
            assigned_by=current_user.id,
        )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="L'affectation ne peut pas etre enregistree (contrainte d'integrite).",
        ) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return TeacherAssignmentResponse(**assignment.__dict__)


@router.get(
    "/teacher-assignments",
    response_model=list[TeacherAssignmentResponse],
    dependencies=_admin_or_direction,
)
def list_teacher_assignments(
    teacher_user_id: UUID | None = Query(None, description="Filtrer par enseignant"),
    academic_class_id: UUID | None = Query(None, description="Filtrer par classe"),
    academic_year_id: UUID | None = Query(None, description="Filtrer par annee scolaire"),
    use_case: ListTeacherAssignments = Depends(get_list_teacher_assignments_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
) -> list[TeacherAssignmentResponse]:
    if teacher_user_id is not None:
        assignments = use_case.execute_for_teacher(tenant.tenant_id, teacher_user_id, academic_year_id)
    elif academic_class_id is not None:
        assignments = use_case.execute_for_class(tenant.tenant_id, academic_class_id, academic_year_id)
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Au moins teacher_user_id ou academic_class_id doit etre specifie.",
        )
    return [TeacherAssignmentResponse(**a.__dict__) for a in assignments]


@router.get(
    "/teacher/assignments",
    response_model=list[TeacherAssignmentResponse],
    dependencies=_teacher_only,
)
def list_my_teacher_assignments(
    academic_year_id: UUID | None = Query(None, description="Filtrer par annee scolaire"),
    use_case: ListTeacherAssignments = Depends(get_list_teacher_assignments_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> list[TeacherAssignmentResponse]:
    assignments = use_case.execute_for_teacher(tenant.tenant_id, current_user.id, academic_year_id)
    return [TeacherAssignmentResponse(**a.__dict__) for a in assignments]


@router.get(
    "/teacher/assignments/{academic_class_id}/{academic_year_id}/students",
    dependencies=_teacher_only,
)
def list_my_assigned_class_students(
    academic_class_id: UUID,
    academic_year_id: UUID,
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    assignments: TeacherAssignmentRepository = Depends(get_teacher_assignment_repository),
    students: StudentRepository = Depends(get_student_repository),
):
    teacher_has_assignment = any(
        item.academic_class_id == academic_class_id
        and item.academic_year_id == academic_year_id
        for item in assignments.list_by_teacher(
            tenant.tenant_id, current_user.id, academic_year_id
        )
    )
    if not teacher_has_assignment:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Vous n'êtes pas affecté à cette classe.")
    return [
        {
            "id": student.id,
            "first_name": student.first_name,
            "last_name": student.last_name,
            "registration_number": student.registration_number,
        }
        for student in students.list_active_by_class_and_year(
            tenant.tenant_id, academic_class_id, academic_year_id
        )
    ]


@router.post(
    "/teacher-assignments/revoke",
    status_code=status.HTTP_200_OK,
    dependencies=_admin_or_direction,
)
def revoke_teacher_assignment(
    data: RevokeTeacherAssignmentInput,
    use_case=Depends(get_revoke_teacher_assignment_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict[str, str]:
    try:
        use_case.execute(
            tenant_id=tenant.tenant_id,
            teacher_user_id=data.teacher_user_id,
            academic_class_id=data.academic_class_id,
            subject_id=data.subject_id,
            academic_year_id=data.academic_year_id,
            revoked_by=current_user.id,
            reason=data.reason,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return {"status": "REVOKED", "message": "Affectation enseignant révoquée."}


@router.get(
    "/teacher/assignments/{academic_class_id}/{academic_year_id}/{subject_id}/periods",
    dependencies=_teacher_only,
)
def list_my_grade_entry_periods(
    academic_class_id: UUID,
    academic_year_id: UUID,
    subject_id: UUID,
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    assignments: TeacherAssignmentRepository = Depends(get_teacher_assignment_repository),
    periods: ListAcademicPeriods = Depends(get_list_academic_periods_use_case),
):
    if not assignments.is_teacher_assigned(
        tenant.tenant_id, current_user.id, academic_class_id, subject_id, academic_year_id
    ):
        raise HTTPException(status_code=403, detail="Cette affectation ne vous appartient pas.")
    return [
        {
            "id": period.id,
            "name": period.name,
            "start_date": period.start_date,
            "end_date": period.end_date,
        }
        for period in periods.execute(tenant.tenant_id)
        if period.status is AcademicPeriodStatus.ACTIVE
        and period.academic_year_id == academic_year_id
    ]


@router.get(
    "/teacher/assignments/{academic_class_id}/{academic_year_id}/{subject_id}/gradebook/{academic_period_id}",
    dependencies=_teacher_only,
)
def get_my_gradebook(
    academic_class_id: UUID,
    academic_year_id: UUID,
    subject_id: UUID,
    academic_period_id: UUID,
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    assignments: TeacherAssignmentRepository = Depends(get_teacher_assignment_repository),
    students: StudentRepository = Depends(get_student_repository),
    periods: ListAcademicPeriods = Depends(get_list_academic_periods_use_case),
    records: StudentAcademicRecordRepository = Depends(get_student_academic_record_repository),
):
    if not assignments.is_teacher_assigned(
        tenant.tenant_id, current_user.id, academic_class_id, subject_id, academic_year_id
    ):
        raise HTTPException(status_code=403, detail="Cette affectation ne vous appartient pas.")

    period = next(
        (
            item for item in periods.execute(tenant.tenant_id)
            if item.id == academic_period_id
            and item.academic_year_id == academic_year_id
            and item.status is AcademicPeriodStatus.ACTIVE
        ),
        None,
    )
    if period is None:
        raise HTTPException(status_code=404, detail="Période active introuvable pour cette année scolaire.")

    rows = []
    for student in students.list_active_by_class_and_year(
        tenant.tenant_id, academic_class_id, academic_year_id
    ):
        record = records.find_by_student_and_period(
            student.id, academic_period_id, tenant.tenant_id
        )
        result = next(
            (item for item in record.subject_results if item.subject_id == subject_id),
            None,
        ) if record is not None else None
        snapshot = {}
        if record is not None and record.policy_snapshot_json:
            try:
                parsed_snapshot = json.loads(record.policy_snapshot_json)
                snapshot = parsed_snapshot if isinstance(parsed_snapshot, dict) else {}
            except (TypeError, ValueError):
                snapshot = {}
        can_enter = (
            record is not None
            and record.status.value == "DRAFT"
            and result is None
            and snapshot.get("evaluation_mode", "NUMERIC") != "COMPETENCY"
        )
        rows.append({
            "student_id": student.id,
            "first_name": student.first_name,
            "last_name": student.last_name,
            "registration_number": student.registration_number,
            "record_status": record.status.value if record is not None else "MISSING",
            "record_version": record.version if record is not None else None,
            "grading_scale": record.grading_scale if record is not None else None,
            "average": result.average if result is not None else None,
            "entry_status": (
                "RECORDED" if result is not None
                else "READY" if can_enter
                else "MISSING_RECORD" if record is None
                else "COMPETENCY_MODE" if snapshot.get("evaluation_mode") == "COMPETENCY"
                else "LOCKED"
            ),
            "can_enter": can_enter,
        })

    return {
        "academic_class_id": academic_class_id,
        "academic_year_id": academic_year_id,
        "subject_id": subject_id,
        "academic_period_id": academic_period_id,
        "period_name": period.name,
        "students": rows,
    }
