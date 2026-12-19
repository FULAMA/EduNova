from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from src.identity.application.dto.authenticated_user import AuthenticatedUser
from src.presentation.api.dependencies import (
    get_assign_membership_role_use_case,
    get_change_membership_status_use_case,
    get_list_tenant_memberships_use_case,
    get_membership_repository,
)
from src.presentation.api.dependencies.auth import (
    get_active_membership_role,
    get_current_user,
    get_tenant_context,
    require_role,
)
from src.presentation.api.schemas.membership import (
    MembershipReasonRequest,
    MembershipResponse,
    MembershipRoleChangeRequest,
)
from src.presentation.api.schemas.staff import StaffMemberResponse
from src.shared.application.context.tenant_context import TenantContext
from src.tenancy.application.interfaces.membership_repository import MembershipRepository
from src.tenancy.application.use_cases.manage_membership_lifecycle import (
    AssignMembershipRole,
    ChangeMembershipStatus,
    ListTenantMemberships,
)


router = APIRouter(prefix="/memberships", tags=["Memberships"])


def _to_response(membership) -> MembershipResponse:
    role_val = getattr(membership.role, "value", str(membership.role))
    status_val = getattr(membership.status, "value", str(membership.status))
    return MembershipResponse(
        id=membership.id,
        user_id=membership.user_id,
        tenant_id=membership.tenant_id,
        role=role_val,
        active=membership.active,
        status=status_val,
    )


@router.get(
    "",
    response_model=list[MembershipResponse],
    dependencies=[Depends(require_role("ADMIN", "DIRECTION"))],
)
def list_tenant_memberships(
    use_case: ListTenantMemberships = Depends(get_list_tenant_memberships_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
) -> list[MembershipResponse]:
    return [_to_response(item) for item in use_case.execute(tenant.tenant_id)]


@router.post(
    "/{membership_id}/approve",
    response_model=MembershipResponse,
    dependencies=[Depends(require_role("ADMIN", "DIRECTION"))],
)
def approve_membership(
    membership_id: UUID,
    use_case: ChangeMembershipStatus = Depends(get_change_membership_status_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    actor_role: str = Depends(get_active_membership_role),
) -> MembershipResponse:
    try:
        return _to_response(
            use_case.approve(tenant.tenant_id, membership_id, current_user.id, actor_role)
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/{membership_id}/suspend",
    response_model=MembershipResponse,
    dependencies=[Depends(require_role("ADMIN", "DIRECTION"))],
)
def suspend_membership(
    membership_id: UUID,
    data: MembershipReasonRequest,
    use_case: ChangeMembershipStatus = Depends(get_change_membership_status_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    actor_role: str = Depends(get_active_membership_role),
) -> MembershipResponse:
    try:
        return _to_response(
            use_case.suspend(
                tenant.tenant_id, membership_id, current_user.id, actor_role, data.reason
            )
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/{membership_id}/reactivate",
    response_model=MembershipResponse,
    dependencies=[Depends(require_role("ADMIN", "DIRECTION"))],
)
def reactivate_membership(
    membership_id: UUID,
    use_case: ChangeMembershipStatus = Depends(get_change_membership_status_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    actor_role: str = Depends(get_active_membership_role),
) -> MembershipResponse:
    try:
        return _to_response(
            use_case.reactivate(tenant.tenant_id, membership_id, current_user.id, actor_role)
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/{membership_id}/revoke",
    response_model=MembershipResponse,
    dependencies=[Depends(require_role("ADMIN", "DIRECTION"))],
)
def revoke_membership(
    membership_id: UUID,
    data: MembershipReasonRequest,
    use_case: ChangeMembershipStatus = Depends(get_change_membership_status_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    actor_role: str = Depends(get_active_membership_role),
) -> MembershipResponse:
    try:
        return _to_response(
            use_case.revoke(
                tenant.tenant_id, membership_id, current_user.id, actor_role, data.reason
            )
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/{membership_id}/role",
    response_model=MembershipResponse,
    dependencies=[Depends(require_role("ADMIN", "DIRECTION"))],
)
def assign_membership_role(
    membership_id: UUID,
    data: MembershipRoleChangeRequest,
    use_case: AssignMembershipRole = Depends(get_assign_membership_role_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    actor_role: str = Depends(get_active_membership_role),
) -> MembershipResponse:
    try:
        return _to_response(
            use_case.execute(
                tenant.tenant_id,
                membership_id,
                data.role,
                current_user.id,
                actor_role,
                data.reason,
            )
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get(
    "/staff",
    response_model=list[StaffMemberResponse],
    dependencies=[Depends(require_role("ADMIN", "DIRECTION"))],
)
def list_staff_directory(
    role: str | None = Query(default=None),
    membership_status: str | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    repository: MembershipRepository = Depends(get_membership_repository),
    tenant: TenantContext = Depends(get_tenant_context),
) -> list[StaffMemberResponse]:
    try:
        rows = repository.list_staff_by_tenant(
            tenant.tenant_id,
            role=role,
            status=membership_status,
            search=search,
            limit=limit,
            offset=offset,
        )
        return [StaffMemberResponse(**row) for row in rows]
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
