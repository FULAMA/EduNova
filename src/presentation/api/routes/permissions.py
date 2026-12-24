from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from src.identity.application.dto.authenticated_user import AuthenticatedUser
from src.infrastructure.repositories.sqlite_permission_repository import (
    PERMISSION_KEYS, SQLitePermissionRepository,
)
from src.presentation.api.dependencies import get_container
from src.presentation.api.dependencies.auth import (
    get_current_user, get_tenant_context, require_permission, require_role,
)
from src.presentation.api.schemas.permissions import PermissionDelegationInput, PermissionOverrideInput
from src.shared.application.context.tenant_context import TenantContext

router = APIRouter(prefix="/permissions", tags=["Permissions"])


def _repo(container=Depends(get_container)) -> SQLitePermissionRepository:
    return SQLitePermissionRepository(container._database)


def _handle(call):
    try:
        return call()
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/catalog")
def list_permission_catalog():
    return [{"permission_key": key} for key in PERMISSION_KEYS]


@router.get("/me", dependencies=[Depends(require_permission("hr.self.read"))])
def get_my_permissions(
    repo: SQLitePermissionRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    return repo.list_my_permissions(tenant.tenant_id, actor.id)


@router.get("/members/{user_id}", dependencies=[Depends(require_role("ADMIN"))])
def get_member_permissions(
    user_id: UUID,
    repo: SQLitePermissionRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
):
    return _handle(lambda: repo.list_my_permissions(tenant.tenant_id, user_id))


@router.put("/members/{user_id}/overrides", dependencies=[Depends(require_role("ADMIN"))])
def set_member_permission_override(
    user_id: UUID, data: PermissionOverrideInput,
    repo: SQLitePermissionRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    return _handle(lambda: repo.set_override(
        tenant.tenant_id, actor.id, user_id, data.permission_key, data.effect,
        data.reason, data.expires_in_days,
    ))


@router.delete("/members/{user_id}/overrides/{permission_key}", dependencies=[Depends(require_role("ADMIN"))])
def revoke_member_permission_override(
    user_id: UUID, permission_key: str,
    repo: SQLitePermissionRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    def revoke_override() -> dict[str, str]:
        repo.revoke_override(tenant.tenant_id, actor.id, user_id, permission_key)
        return {"status": "REVOKED"}

    return _handle(revoke_override)


@router.get("/delegations", dependencies=[Depends(require_permission("permissions.delegate"))])
def list_my_delegations(
    repo: SQLitePermissionRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    return repo.list_delegations(tenant.tenant_id, actor.id)


@router.post("/delegations", status_code=201, dependencies=[Depends(require_permission("permissions.delegate"))])
def create_permission_delegation(
    data: PermissionDelegationInput,
    repo: SQLitePermissionRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    return _handle(lambda: repo.create_delegation(
        tenant.tenant_id, actor.id, data.grantee_user_id, data.permission_key,
        data.reason, data.expires_in_days,
    ))


@router.post("/delegations/{delegation_id}/revoke", dependencies=[Depends(require_permission("permissions.delegate"))])
def revoke_permission_delegation(
    delegation_id: UUID,
    repo: SQLitePermissionRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    def revoke_delegation() -> dict[str, str]:
        repo.revoke_delegation(tenant.tenant_id, actor.id, delegation_id)
        return {"status": "REVOKED"}

    return _handle(revoke_delegation)
