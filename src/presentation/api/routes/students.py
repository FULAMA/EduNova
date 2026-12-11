from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from src.academic.application.dto.student_summary import StudentSummary
from src.academic.application.use_cases.change_student_status import ChangeStudentStatus
from src.academic.application.use_cases.create_student import CreateStudent
from src.academic.application.use_cases.get_student import GetStudent
from src.academic.application.use_cases.list_students import ListStudents
from src.academic.application.use_cases.update_student import UpdateStudent
from src.identity.application.dto.authenticated_user import AuthenticatedUser
from src.presentation.api.dependencies import (
    get_change_student_status_use_case,
    get_create_student_use_case,
    get_get_student_use_case,
    get_list_students_use_case,
    get_update_student_use_case,
)
from src.presentation.api.dependencies.auth import (
    get_active_membership_role,
    get_current_user,
    get_tenant_context,
    require_finance_manager_role,
    require_finance_role,
    require_role,
)
from src.presentation.api.schemas.student import (
    StudentCreatedResponse,
    StudentCreateRequest,
    StudentDuplicateCandidateResponse,
    StudentLifecycleResponse,
    StudentSummaryResponse,
    StudentSuspendRequest,
    StudentUpdateRequest,
)
from src.shared.application.context.tenant_context import TenantContext


router = APIRouter(prefix="/students", tags=["Students"])


def _student_response(student: StudentSummary) -> StudentSummaryResponse:
    return StudentSummaryResponse(
        id=student.id,
        first_name=student.first_name,
        last_name=student.last_name,
        email=student.email,
        registration_number=student.registration_number,
        active=student.active,
    )


@router.get(
    "",
    response_model=list[StudentSummaryResponse],
    dependencies=[Depends(require_finance_role())],
)
def list_students(
    use_case: ListStudents = Depends(get_list_students_use_case),
    tenant_context: TenantContext = Depends(get_tenant_context),
) -> list[StudentSummaryResponse]:
    return [
        _student_response(student)
        for student in use_case.execute(tenant_context.tenant_id)
    ]


@router.post(
    "",
    response_model=StudentCreatedResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_finance_manager_role())],
)
def create_student(
    data: StudentCreateRequest,
    use_case: CreateStudent = Depends(get_create_student_use_case),
    tenant_context: TenantContext = Depends(get_tenant_context),
) -> StudentCreatedResponse:
    try:
        student = use_case.execute(
            tenant_context.tenant_id,
            data.first_name,
            data.last_name,
            data.email,
            data.phone,
            data.registration_number,
        )
        return StudentCreatedResponse(
            id=student.id,
            first_name=student.first_name,
            last_name=student.last_name,
            email=student.email,
            registration_number=student.registration_number,
            active=student.active,
            potential_duplicates=[
                StudentDuplicateCandidateResponse(
                    id=candidate.id,
                    first_name=candidate.first_name,
                    last_name=candidate.last_name,
                    registration_number=candidate.registration_number,
                )
                for candidate in student.potential_duplicates
            ],
        )
    except ValueError as exc:
        status_code = status.HTTP_409_CONFLICT if "matricule" in str(exc).lower() else status.HTTP_400_BAD_REQUEST
        raise HTTPException(
            status_code=status_code,
            detail=str(exc),
        ) from exc


@router.get(
    "/{student_id}",
    response_model=StudentSummaryResponse,
    dependencies=[Depends(require_finance_role())],
)
def get_student(
    student_id: UUID,
    use_case: GetStudent = Depends(get_get_student_use_case),
    tenant_context: TenantContext = Depends(get_tenant_context),
) -> StudentSummaryResponse:
    student = use_case.execute(student_id, tenant_context.tenant_id)
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Eleve introuvable.",
        )

    return _student_response(student)


@router.put(
    "/{student_id}",
    response_model=StudentSummaryResponse,
    dependencies=[Depends(require_finance_manager_role())],
)
def update_student(
    student_id: UUID,
    data: StudentUpdateRequest,
    use_case: UpdateStudent = Depends(get_update_student_use_case),
    tenant_context: TenantContext = Depends(get_tenant_context),
) -> StudentSummaryResponse:
    try:
        return _student_response(
            use_case.execute(
                tenant_context.tenant_id,
                student_id,
                data.first_name,
                data.last_name,
                data.email,
                data.phone,
                data.active,
                data.registration_number,
            )
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Eleve introuvable.",
        ) from exc
    except ValueError as exc:
        status_code = status.HTTP_409_CONFLICT if "matricule" in str(exc).lower() else status.HTTP_400_BAD_REQUEST
        raise HTTPException(
            status_code=status_code,
            detail=str(exc),
        ) from exc


def _lifecycle_response(student) -> StudentLifecycleResponse:
    return StudentLifecycleResponse(
        id=student.id,
        first_name=student.first_name,
        last_name=student.last_name,
        email=student.email,
        registration_number=student.registration_number,
        active=student.active,
        status=student.status.value if student.status else ("ENROLLED" if student.active else "SUSPENDED"),
    )


@router.post(
    "/{student_id}/suspend",
    response_model=StudentLifecycleResponse,
    dependencies=[Depends(require_role("ADMIN", "DIRECTION"))],
)
def suspend_student(
    student_id: UUID,
    data: StudentSuspendRequest,
    use_case: ChangeStudentStatus = Depends(get_change_student_status_use_case),
    tenant_context: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    actor_role: str = Depends(get_active_membership_role),
) -> StudentLifecycleResponse:
    try:
        updated = use_case.suspend(
            tenant_context.tenant_id, student_id, current_user.id, actor_role, data.reason
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Eleve introuvable.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _lifecycle_response(updated)


@router.post(
    "/{student_id}/reactivate",
    response_model=StudentLifecycleResponse,
    dependencies=[Depends(require_role("ADMIN", "DIRECTION"))],
)
def reactivate_student(
    student_id: UUID,
    use_case: ChangeStudentStatus = Depends(get_change_student_status_use_case),
    tenant_context: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    actor_role: str = Depends(get_active_membership_role),
) -> StudentLifecycleResponse:
    try:
        updated = use_case.reactivate(
            tenant_context.tenant_id, student_id, current_user.id, actor_role
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Eleve introuvable.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _lifecycle_response(updated)


@router.post(
    "/{student_id}/graduate",
    response_model=StudentLifecycleResponse,
    dependencies=[Depends(require_role("ADMIN", "DIRECTION"))],
)
def graduate_student(
    student_id: UUID,
    use_case: ChangeStudentStatus = Depends(get_change_student_status_use_case),
    tenant_context: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    actor_role: str = Depends(get_active_membership_role),
) -> StudentLifecycleResponse:
    try:
        updated = use_case.graduate(
            tenant_context.tenant_id, student_id, current_user.id, actor_role
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Eleve introuvable.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _lifecycle_response(updated)


@router.post(
    "/{student_id}/withdraw",
    response_model=StudentLifecycleResponse,
    dependencies=[Depends(require_role("ADMIN", "DIRECTION"))],
)
def withdraw_student(
    student_id: UUID,
    use_case: ChangeStudentStatus = Depends(get_change_student_status_use_case),
    tenant_context: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    actor_role: str = Depends(get_active_membership_role),
) -> StudentLifecycleResponse:
    try:
        updated = use_case.withdraw(
            tenant_context.tenant_id, student_id, current_user.id, actor_role
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Eleve introuvable.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _lifecycle_response(updated)
