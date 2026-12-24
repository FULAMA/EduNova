from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.identity.application.dto.authenticated_user import AuthenticatedUser
from src.infrastructure.repositories.sqlite_staff_hr_repository import SQLiteStaffHRRepository
from src.presentation.api.dependencies import get_container, get_membership_repository
from src.presentation.api.dependencies.auth import get_current_user, get_tenant_context, require_permission
from src.presentation.api.schemas.staff_hr import (
    StaffAssignmentInput, StaffContractInput, StaffInvitationAcceptInput,
    StaffInvitationInput, StaffLeaveDecisionInput, StaffLeaveInput, StaffProfileInput,
)
from src.shared.application.context.tenant_context import TenantContext

router = APIRouter(prefix="/hr", tags=["Human Resources"])
def _permission(key: str):
    return [Depends(require_permission(key))]


def _repo(container=Depends(get_container)) -> SQLiteStaffHRRepository:
    return SQLiteStaffHRRepository(container._database)


def _handle(call):
    try:
        return call()
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/staff", dependencies=_permission("hr.directory.read"))
def list_staff(
    status_filter: str | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    repo: SQLiteStaffHRRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
):
    return _handle(lambda: repo.list_profiles(tenant.tenant_id, status_filter, search, limit, offset))


@router.put("/staff/{user_id}/profile", status_code=status.HTTP_200_OK, dependencies=_permission("hr.profile.write"))
def save_staff_profile(
    user_id: UUID, data: StaffProfileInput,
    repo: SQLiteStaffHRRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    return _handle(lambda: repo.upsert_profile(tenant.tenant_id, user_id, actor.id, data.model_dump(mode="json")))


@router.post("/staff/{profile_id}/contracts", status_code=201, dependencies=_permission("hr.contract.write"))
def create_contract(
    profile_id: UUID, data: StaffContractInput,
    repo: SQLiteStaffHRRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    return _handle(lambda: repo.create_contract(tenant.tenant_id, profile_id, actor.id, data.model_dump(mode="json")))


@router.get("/staff/{profile_id}/contracts", dependencies=_permission("hr.contract.read"))
def list_contracts(profile_id: UUID, repo: SQLiteStaffHRRepository = Depends(_repo),
                   tenant: TenantContext = Depends(get_tenant_context)):
    return _handle(lambda: repo.list_contracts(tenant.tenant_id, profile_id))


@router.post("/staff/{profile_id}/assignments", status_code=201, dependencies=_permission("hr.assignment.write"))
def create_assignment(
    profile_id: UUID, data: StaffAssignmentInput,
    repo: SQLiteStaffHRRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    return _handle(lambda: repo.create_assignment(tenant.tenant_id, profile_id, actor.id, data.model_dump(mode="json")))


@router.get("/staff/{profile_id}/assignments", dependencies=_permission("hr.directory.read"))
def list_assignments(profile_id: UUID, repo: SQLiteStaffHRRepository = Depends(_repo),
                     tenant: TenantContext = Depends(get_tenant_context)):
    return _handle(lambda: repo.list_assignments(tenant.tenant_id, profile_id))


@router.post("/staff/{profile_id}/leave-requests", status_code=201, dependencies=_permission("hr.leave.request"))
def request_leave(
    profile_id: UUID, data: StaffLeaveInput,
    repo: SQLiteStaffHRRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    return _handle(lambda: repo.request_leave(tenant.tenant_id, profile_id, actor.id, data.model_dump(mode="json")))


@router.get("/leave-requests", dependencies=_permission("hr.leave.review"))
def list_leave_requests(
    status_filter: str | None = Query(default=None, alias="status"),
    profile_id: UUID | None = None,
    repo: SQLiteStaffHRRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
):
    return _handle(lambda: repo.list_leaves(tenant.tenant_id, status_filter, profile_id))


@router.post("/leave-requests/{leave_id}/decision", dependencies=_permission("hr.leave.review"))
def decide_leave(
    leave_id: UUID, data: StaffLeaveDecisionInput,
    repo: SQLiteStaffHRRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    return _handle(lambda: repo.decide_leave(tenant.tenant_id, leave_id, actor.id, data.decision, data.reason))


@router.post("/invitations", status_code=201, dependencies=_permission("hr.invitation.manage"))
def create_invitation(
    data: StaffInvitationInput,
    repo: SQLiteStaffHRRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
    membership_repo = Depends(get_membership_repository),
):
    membership = membership_repo.find_by_user_and_tenant(actor.id, tenant.tenant_id)
    if membership is None:
        raise HTTPException(status_code=403, detail="Accès établissement refusé.")
    role = str(getattr(membership.role, "value", membership.role))
    result, token = _handle(lambda: repo.create_invitation(
        tenant.tenant_id, actor.id, role, data.email, data.role, data.expires_in_hours
    ))
    return {**result, "token": token, "delivery": "MANUAL_LINK_REQUIRED"}


@router.get("/invitations", dependencies=_permission("hr.invitation.manage"))
def list_invitations(repo: SQLiteStaffHRRepository = Depends(_repo),
                     tenant: TenantContext = Depends(get_tenant_context)):
    return repo.list_invitations(tenant.tenant_id)


@router.post("/invitations/{invitation_id}/revoke", dependencies=_permission("hr.invitation.manage"))
def revoke_invitation(invitation_id: UUID, repo: SQLiteStaffHRRepository = Depends(_repo),
                      tenant: TenantContext = Depends(get_tenant_context),
                      actor: AuthenticatedUser = Depends(get_current_user)):
    def revoke() -> dict[str, str]:
        repo.revoke_invitation(tenant.tenant_id, invitation_id, actor.id)
        return {"status": "REVOKED"}

    return _handle(revoke)


@router.get("/me/profile", dependencies=_permission("hr.self.read"))
def get_my_hr_profile(
    repo: SQLiteStaffHRRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    return _handle(lambda: repo.get_profile_for_user(tenant.tenant_id, actor.id))


@router.get("/me/leave-requests", dependencies=_permission("hr.self.read"))
def list_my_leave_requests(
    repo: SQLiteStaffHRRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    return _handle(lambda: repo.list_my_leaves(tenant.tenant_id, actor.id))


@router.post("/me/leave-requests", status_code=201, dependencies=_permission("hr.leave.request"))
def submit_my_leave_request(
    data: StaffLeaveInput,
    repo: SQLiteStaffHRRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    def submit():
        profile = repo.get_profile_for_user(tenant.tenant_id, actor.id)
        return repo.request_leave(
            tenant.tenant_id, UUID(profile["id"]), actor.id, data.model_dump(mode="json")
        )
    return _handle(submit)


@router.post("/invitations/accept")
def accept_invitation(data: StaffInvitationAcceptInput,
                      repo: SQLiteStaffHRRepository = Depends(_repo),
                      actor: AuthenticatedUser = Depends(get_current_user)):
    return _handle(lambda: repo.accept_invitation(data.token, actor.id, actor.email))
