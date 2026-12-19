from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from src.academic.application.exceptions import TransferConflictError, EnrollmentConflictError
from src.academic.application.use_cases.enroll_student import (
    ChangeEnrollmentStatus,
    EnrollStudent,
    ListStudentEnrollments,
    TransferEnrollment,
)
from src.presentation.api.dependencies import (
    get_change_enrollment_status_use_case,
    get_enroll_student_use_case,
    get_list_student_enrollments_use_case,
    get_transfer_enrollment_use_case,
)
from src.presentation.api.dependencies.auth import get_current_user, get_tenant_context, require_role
from src.identity.application.dto.authenticated_user import AuthenticatedUser
from src.presentation.api.schemas.enrollment import (
    EnrollmentCloseRequest,
    EnrollmentCreateRequest,
    EnrollmentResponse,
    EnrollmentTransferRequest,
)
from src.shared.application.context.tenant_context import TenantContext


router = APIRouter(prefix="/enrollments", tags=["Enrollments"])

_staff = [Depends(require_role("ADMIN", "DIRECTION"))]


def _to_response(enrollment) -> EnrollmentResponse:
    return EnrollmentResponse(
        id=enrollment.id,
        tenant_id=enrollment.tenant_id,
        student_id=enrollment.student_id,
        academic_year_id=enrollment.academic_year_id,
        academic_class_id=enrollment.academic_class_id,
        enrollment_date=enrollment.enrollment_date,
        end_date=enrollment.end_date,
        status=enrollment.status.value,
        previous_establishment=enrollment.previous_establishment,
        previous_class=enrollment.previous_class,
        transfer_reason=enrollment.transfer_reason,
    )


@router.get(
    "/students/{student_id}",
    response_model=list[EnrollmentResponse],
    dependencies=_staff,
)
def list_student_enrollments(
    student_id: UUID,
    use_case: ListStudentEnrollments = Depends(get_list_student_enrollments_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
) -> list[EnrollmentResponse]:
    return [
        _to_response(item)
        for item in use_case.execute(tenant.tenant_id, student_id)
    ]


@router.post(
    "",
    response_model=EnrollmentResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=_staff,
)
def create_enrollment(
    data: EnrollmentCreateRequest,
    use_case: EnrollStudent = Depends(get_enroll_student_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> EnrollmentResponse:
    try:
        created = use_case.execute(
            tenant.tenant_id,
            data.student_id,
            data.academic_year_id,
            data.academic_class_id,
            current_user.id,
            data.enrollment_date,
            data.previous_establishment,
            data.previous_class,
            data.transfer_reason,
            data.academic_option_id,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except EnrollmentConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _to_response(created)


@router.post(
    "/{enrollment_id}/transfer",
    response_model=EnrollmentResponse,
    dependencies=_staff,
)
def transfer_enrollment(
    enrollment_id: UUID,
    data: EnrollmentTransferRequest,
    use_case: TransferEnrollment = Depends(get_transfer_enrollment_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> EnrollmentResponse:
    try:
        updated = use_case.execute(
            tenant.tenant_id,
            enrollment_id,
            data.new_class_id,
            data.transfer_date,
            data.external_destination,
            data.reason,
            current_user.id,
            data.new_option_id,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except TransferConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _to_response(updated)


@router.post(
    "/{enrollment_id}/withdraw",
    response_model=EnrollmentResponse,
    dependencies=_staff,
)
def withdraw_enrollment(
    enrollment_id: UUID,
    data: EnrollmentCloseRequest | None = None,
    use_case: ChangeEnrollmentStatus = Depends(get_change_enrollment_status_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
) -> EnrollmentResponse:
    payload = data or EnrollmentCloseRequest()
    try:
        updated = use_case.withdraw(
            tenant.tenant_id, enrollment_id, payload.end_date, payload.reason
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except TransferConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _to_response(updated)


@router.post(
    "/{enrollment_id}/graduate",
    response_model=EnrollmentResponse,
    dependencies=_staff,
)
def graduate_enrollment(
    enrollment_id: UUID,
    data: EnrollmentCloseRequest | None = None,
    use_case: ChangeEnrollmentStatus = Depends(get_change_enrollment_status_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
) -> EnrollmentResponse:
    payload = data or EnrollmentCloseRequest()
    try:
        updated = use_case.graduate(
            tenant.tenant_id, enrollment_id, payload.end_date
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except TransferConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _to_response(updated)
