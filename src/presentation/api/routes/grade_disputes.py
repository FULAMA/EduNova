from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.academic.application.use_cases.list_grade_disputes import ListGradeDisputes
from src.academic.application.use_cases.resolve_grade_dispute import ResolveGradeDispute
from src.academic.application.use_cases.review_grade_dispute import ReviewGradeDispute
from src.academic.application.use_cases.submit_grade_dispute import SubmitGradeDispute
from src.academic.application.interfaces.teacher_assignment_repository import TeacherAssignmentRepository
from src.academic.domain.entities.grade_dispute import GradeDispute, GradeDisputeStatus
from src.identity.application.dto.authenticated_user import AuthenticatedUser
from src.identity.application.interfaces.parent_student_link_repository import (
    ParentStudentLinkRepository,
)
from src.identity.application.interfaces.student_user_link_repository import (
    StudentUserLinkRepository,
)
from src.presentation.api.dependencies import (
    get_list_grade_disputes_use_case,
    get_parent_student_link_repository,
    get_resolve_grade_dispute_use_case,
    get_review_grade_dispute_use_case,
    get_student_user_link_repository,
    get_submit_grade_dispute_use_case,
    get_teacher_assignment_repository,
)
from src.presentation.api.dependencies.auth import (
    get_active_membership_role,
    get_current_user,
    get_tenant_context,
    require_role,
)
from src.presentation.api.schemas.grade_dispute import (
    CreateGradeDisputeRequest,
    GradeDisputeResponse,
    ResolveGradeDisputeRequest,
)
from src.shared.application.context.tenant_context import TenantContext


router = APIRouter(prefix="/academic/disputes", tags=["Grade Disputes"])
_admin_or_direction = [Depends(require_role("ADMIN", "DIRECTION"))]


def _to_response(d: GradeDispute) -> GradeDisputeResponse:
    return GradeDisputeResponse(
        id=d.id,
        tenant_id=d.tenant_id,
        student_id=d.student_id,
        academic_period_id=d.academic_period_id,
        subject_id=d.subject_id,
        reason=d.reason,
        status=d.status,
        submitted_by=d.submitted_by,
        submitted_at=d.submitted_at,
        reviewed_by=d.reviewed_by,
        reviewed_at=d.reviewed_at,
        resolution_notes=d.resolution_notes,
        resolved_at=d.resolved_at,
    )


@router.post(
    "",
    response_model=GradeDisputeResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_dispute(
    data: CreateGradeDisputeRequest,
    use_case: SubmitGradeDispute = Depends(get_submit_grade_dispute_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    actor_role: str = Depends(get_active_membership_role),
    student_link_repo: StudentUserLinkRepository = Depends(
        get_student_user_link_repository
    ),
    parent_link_repo: ParentStudentLinkRepository = Depends(
        get_parent_student_link_repository
    ),
    teacher_assignment_repo: TeacherAssignmentRepository = Depends(
        get_teacher_assignment_repository
    ),
):
    if actor_role == "STUDENT":
        links = student_link_repo.find_by_user(current_user.id, tenant.tenant_id)
        if not links or links[0].student_id != data.student_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Vous ne pouvez soumettre une contestation que pour votre propre dossier eleve.",
            )
    elif actor_role == "PARENT":
        if not parent_link_repo.is_parent_of(
            tenant.tenant_id, current_user.id, data.student_id
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Acces refuse : cet eleve n est pas associe a votre compte parent.",
            )
    elif actor_role in ("TEACHER", "PROF"):
        if not teacher_assignment_repo.is_teacher_assigned_to_student_for_period(
            tenant.tenant_id,
            current_user.id,
            data.student_id,
            data.academic_period_id,
            data.subject_id,
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Aucune affectation active ne vous autorise a contester cette note.",
            )
    elif actor_role not in ("ADMIN", "DIRECTION"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Role non autorise a soumettre une contestation.",
        )

    try:
        dispute = use_case.execute(
            tenant_id=tenant.tenant_id,
            student_id=data.student_id,
            academic_period_id=data.academic_period_id,
            subject_id=data.subject_id,
            reason=data.reason,
            submitted_by=current_user.id,
        )
        return _to_response(dispute)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/{dispute_id}/review",
    response_model=GradeDisputeResponse,
    dependencies=_admin_or_direction,
)
def review_dispute(
    dispute_id: UUID,
    use_case: ReviewGradeDispute = Depends(get_review_grade_dispute_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        dispute = use_case.execute(
            tenant_id=tenant.tenant_id,
            dispute_id=dispute_id,
            reviewer_id=current_user.id,
        )
        return _to_response(dispute)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/{dispute_id}/resolve",
    response_model=GradeDisputeResponse,
    dependencies=_admin_or_direction,
)
def resolve_dispute(
    dispute_id: UUID,
    data: ResolveGradeDisputeRequest,
    use_case: ResolveGradeDispute = Depends(get_resolve_grade_dispute_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        dispute = use_case.execute(
            tenant_id=tenant.tenant_id,
            dispute_id=dispute_id,
            decision=data.decision,
            resolution_notes=data.resolution_notes,
            reviewer_id=current_user.id,
        )
        return _to_response(dispute)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get(
    "",
    response_model=list[GradeDisputeResponse],
)
def list_disputes(
    student_id: UUID | None = Query(None),
    academic_period_id: UUID | None = Query(None),
    subject_id: UUID | None = Query(None),
    status_filter: GradeDisputeStatus | None = Query(None, alias="status"),
    use_case: ListGradeDisputes = Depends(get_list_grade_disputes_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    actor_role: str = Depends(get_active_membership_role),
    student_link_repo: StudentUserLinkRepository = Depends(
        get_student_user_link_repository
    ),
    parent_link_repo: ParentStudentLinkRepository = Depends(
        get_parent_student_link_repository
    ),
    teacher_assignment_repo: TeacherAssignmentRepository = Depends(
        get_teacher_assignment_repository
    ),
):
    if actor_role == "STUDENT":
        links = student_link_repo.find_by_user(current_user.id, tenant.tenant_id)
        if not links:
            if student_id is not None:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Acces interdit aux contestations d autres eleves.",
                )
            return []
        own_student_id = links[0].student_id
        if student_id is not None and student_id != own_student_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Acces interdit aux contestations d autres eleves.",
            )
        student_id = own_student_id
    elif actor_role == "PARENT":
        if student_id is not None:
            if not parent_link_repo.is_parent_of(
                tenant.tenant_id, current_user.id, student_id
            ):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Acces refuse : cet eleve n est pas associe a votre compte parent.",
                )
        else:
            children = parent_link_repo.list_by_parent(
                tenant.tenant_id, current_user.id
            )
            active_child_ids = {c.student_id for c in children}
            disputes = use_case.execute(
                tenant_id=tenant.tenant_id,
                academic_period_id=academic_period_id,
                subject_id=subject_id,
                status=status_filter,
            )
            return [
                _to_response(d)
                for d in disputes
                if d.student_id in active_child_ids
            ]
    elif actor_role in ("TEACHER", "PROF"):
        if student_id is None or subject_id is None or academic_period_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Un enseignant doit preciser student_id, subject_id et academic_period_id.",
            )
        if not teacher_assignment_repo.is_teacher_assigned_to_student_for_period(
            tenant.tenant_id,
            current_user.id,
            student_id,
            academic_period_id,
            subject_id,
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Aucune affectation active ne vous autorise a consulter cette contestation.",
            )
    elif actor_role not in ("ADMIN", "DIRECTION"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acces interdit.",
        )

    disputes = use_case.execute(
        tenant_id=tenant.tenant_id,
        student_id=student_id,
        academic_period_id=academic_period_id,
        subject_id=subject_id,
        status=status_filter,
    )
    return [_to_response(d) for d in disputes]
