from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

from src.identity.application.dto.authenticated_user import AuthenticatedUser
from src.identity.application.use_cases.student_account_lifecycle import StudentAccountLifecycle
from src.presentation.api.dependencies import get_rate_limiter, get_student_account_lifecycle_use_case
from src.presentation.api.dependencies.auth import get_current_user, get_tenant_context, require_role
from src.shared.application.context.tenant_context import TenantContext


router = APIRouter(tags=["Student Accounts"])


class ActivationRequest(BaseModel):
    token: str = Field(min_length=20, max_length=256)
    password: str = Field(min_length=8, max_length=256)


@router.get("/students/{student_id}/account", dependencies=[Depends(require_role("ADMIN"))])
def account_status(student_id: UUID, service: StudentAccountLifecycle = Depends(get_student_account_lifecycle_use_case), tenant: TenantContext = Depends(get_tenant_context)):
    try:
        result = service.status(tenant.tenant_id, student_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Élève introuvable.") from exc
    return result or {"status": "NONE", "login_identifier": None, "expires_at": None}


@router.post("/students/{student_id}/account/invitations", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_role("ADMIN"))])
def create_invitation(student_id: UUID, service: StudentAccountLifecycle = Depends(get_student_account_lifecycle_use_case), tenant: TenantContext = Depends(get_tenant_context), actor: AuthenticatedUser = Depends(get_current_user)):
    try:
        result = service.issue(tenant.tenant_id, student_id, actor.id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return result


@router.delete("/students/{student_id}/account/invitations", dependencies=[Depends(require_role("ADMIN"))])
def revoke_invitation(student_id: UUID, service: StudentAccountLifecycle = Depends(get_student_account_lifecycle_use_case), tenant: TenantContext = Depends(get_tenant_context)):
    return {"revoked": service.revoke(tenant.tenant_id, student_id)}


@router.post("/student-account-invitations/activate")
def activate_student_account(data: ActivationRequest, request: Request, service: StudentAccountLifecycle = Depends(get_student_account_lifecycle_use_case), rate_limiter=Depends(get_rate_limiter)):
    client_ip = request.client.host if request.client else "unknown"
    result = rate_limiter.check_and_record(f"student_activation:ip:{client_ip}", limit=10, window_seconds=60)
    if not result.allowed:
        raise HTTPException(status_code=429, detail="Trop de tentatives. Réessayez plus tard.", headers={"Retry-After": str(result.retry_after)})
    try:
        return service.activate(data.token, data.password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
