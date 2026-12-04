from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from src.academic.application.use_cases.manage_academic_governance import ManageAcademicGovernance
from src.academic.domain.policies.academic_policy import AcademicPolicy
from src.identity.application.dto.authenticated_user import AuthenticatedUser
from src.presentation.api.dependencies import get_manage_academic_governance_use_case
from src.presentation.api.dependencies.auth import get_current_user, get_tenant_context, require_role
from src.shared.application.context.tenant_context import TenantContext


router = APIRouter(prefix="/academic-governance", tags=["Academic Governance"])
_admin_only = [Depends(require_role("ADMIN"))]


class PolicyRequest(BaseModel):
    version: int = Field(ge=1)
    grading_scale: float = Field(default=20, gt=0)
    passing_average: float = Field(default=10, ge=0)
    minimum_subject_average: float = Field(default=8, ge=0)
    max_failed_subjects: int = Field(default=2, ge=0)
    rounding_precision: int = Field(default=2, ge=0)


class ProfileRequest(BaseModel):
    level: str = Field(min_length=1, max_length=100)
    program: str | None = Field(default=None, max_length=100)
    academic_option_id: UUID | None = None
    version: int = Field(ge=1)
    periods_profile: dict = Field(default_factory=dict)
    policy_id: UUID | None = None


@router.post("/policies", status_code=status.HTTP_201_CREATED, dependencies=_admin_only)
def create_policy(
    data: PolicyRequest,
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
    use_case: ManageAcademicGovernance = Depends(get_manage_academic_governance_use_case),
):
    try:
        policy = AcademicPolicy(
            grading_scale=data.grading_scale,
            passing_average=data.passing_average,
            minimum_subject_average=data.minimum_subject_average,
            max_failed_subjects=data.max_failed_subjects,
            rounding_precision=data.rounding_precision,
        )
        record = use_case.create_policy(
            tenant.tenant_id,
            actor.id,
            policy,
            data.version,
        )
        return {
            "id": str(record.id),
            "tenant_id": str(record.tenant_id),
            "version": record.version,
            "active": record.active,
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/profiles", status_code=status.HTTP_201_CREATED, dependencies=_admin_only)
def create_profile(
    data: ProfileRequest,
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
    use_case: ManageAcademicGovernance = Depends(get_manage_academic_governance_use_case),
):
    try:
        profile = use_case.create_profile(
            tenant.tenant_id,
            actor.id,
            data.level,
            data.program,
            data.academic_option_id,
            data.version,
            data.periods_profile,
            data.policy_id,
        )
        return {
            "id": str(profile.id),
            "tenant_id": str(profile.tenant_id),
            "level": profile.level,
            "program": profile.program,
            "version": profile.version,
            "active": profile.active,
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
