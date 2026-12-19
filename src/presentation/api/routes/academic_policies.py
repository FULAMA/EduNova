import sqlite3
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from src.academic.application.use_cases.manage_academic_policies import ManageAcademicPolicies
from src.presentation.api.dependencies import get_manage_academic_policies_use_case
from src.presentation.api.dependencies.auth import get_tenant_context, require_role
from src.presentation.api.schemas.academic_policy import AcademicPolicyCreateInput, AcademicPolicyResponse
from src.shared.application.context.tenant_context import TenantContext


router = APIRouter(prefix="/academic-policies", tags=["Academic Policies"])


@router.get("", response_model=list[AcademicPolicyResponse],
            dependencies=[Depends(require_role("ADMIN", "DIRECTION"))])
def list_academic_policies(
    use_case: ManageAcademicPolicies = Depends(get_manage_academic_policies_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
):
    return use_case.list_profiles(tenant.tenant_id)


@router.get("/{profile_id}", response_model=AcademicPolicyResponse,
            dependencies=[Depends(require_role("ADMIN", "DIRECTION"))])
def get_academic_policy(
    profile_id: UUID,
    use_case: ManageAcademicPolicies = Depends(get_manage_academic_policies_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
):
    try:
        return use_case.get_profile(tenant.tenant_id, profile_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("", response_model=AcademicPolicyResponse, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(require_role("ADMIN"))])
def create_academic_policy(
    data: AcademicPolicyCreateInput,
    use_case: ManageAcademicPolicies = Depends(get_manage_academic_policies_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
):
    try:
        return use_case.create_profile(tenant.tenant_id, data.model_dump(mode="json"))
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=422, detail="Le périmètre doit référencer un niveau actif ou une année scolaire de cet établissement.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.patch("/{profile_id}", response_model=AcademicPolicyResponse,
              dependencies=[Depends(require_role("ADMIN"))])
def update_draft_academic_policy(
    profile_id: UUID,
    data: AcademicPolicyCreateInput,
    use_case: ManageAcademicPolicies = Depends(get_manage_academic_policies_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
):
    try:
        return use_case.update_draft_profile(tenant.tenant_id, profile_id, data.model_dump(mode="json"))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/{profile_id}/activate", response_model=AcademicPolicyResponse,
             dependencies=[Depends(require_role("ADMIN"))])
def activate_academic_policy(
    profile_id: UUID,
    use_case: ManageAcademicPolicies = Depends(get_manage_academic_policies_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
):
    try:
        return use_case.activate(tenant.tenant_id, profile_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="Une politique est déjà active pour ce périmètre.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/{profile_id}/archive", response_model=AcademicPolicyResponse,
             dependencies=[Depends(require_role("ADMIN"))])
def archive_academic_policy(
    profile_id: UUID,
    use_case: ManageAcademicPolicies = Depends(get_manage_academic_policies_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
):
    try:
        return use_case.archive(tenant.tenant_id, profile_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
