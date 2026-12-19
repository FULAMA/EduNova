from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from src.identity.application.dto.authenticated_user import AuthenticatedUser
from src.identity.application.use_cases.manage_student_guardians import ManageStudentGuardians
from src.infrastructure.repositories.sqlite_student_guardian_repository import SQLiteStudentGuardianRepository
from src.infrastructure.repositories.sqlite_guardian_account_invitation_repository import (
    SQLiteGuardianAccountInvitationRepository,
)
from src.presentation.api.schemas.guardian_account_invitation import (
    GuardianAccountInvitationResponse,
)
from src.presentation.api.dependencies import get_container
from src.presentation.api.dependencies.auth import get_current_user, get_tenant_context, require_role
from src.presentation.api.schemas.student_guardian import (
    StudentGuardianCreateRequest, StudentGuardianResponse, StudentGuardianUpdateRequest,
)
from src.shared.application.context.tenant_context import TenantContext

router = APIRouter(prefix="/students/{student_id}/guardians", tags=["Student Guardians"])
_management_access = [Depends(require_role("ADMIN", "DIRECTION"))]


def _use_case(container=Depends(get_container)) -> ManageStudentGuardians:
    return ManageStudentGuardians(SQLiteStudentGuardianRepository(container._database))


def _response(item) -> StudentGuardianResponse:
    return StudentGuardianResponse(
        relationship_id=item.relationship_id, guardian_id=item.guardian_id,
        student_id=item.student_id, full_name=item.full_name, phone=item.phone, email=item.email,
        relationship_type=item.relationship_type.value,
        is_emergency_contact=item.is_emergency_contact, can_pick_up=item.can_pick_up,
        effective_from=item.effective_from, effective_until=item.effective_until, status=item.status,
    )


@router.get("", response_model=list[StudentGuardianResponse], dependencies=_management_access)
def list_student_guardians(
    student_id: UUID, tenant: TenantContext = Depends(get_tenant_context),
    use_case: ManageStudentGuardians = Depends(_use_case),
):
    try:
        return [_response(item) for item in use_case.list(tenant.tenant_id, student_id)]
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("", response_model=StudentGuardianResponse, status_code=status.HTTP_201_CREATED,
             dependencies=_management_access)
def add_student_guardian(
    student_id: UUID, data: StudentGuardianCreateRequest,
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
    use_case: ManageStudentGuardians = Depends(_use_case),
):
    try:
        return _response(use_case.add(tenant.tenant_id, student_id, data.model_dump(), actor.id))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        if "UNIQUE constraint failed" in str(exc):
            raise HTTPException(status_code=409, detail="Ce responsable est déjà associé à cet élève avec cette relation.") from exc
        raise


@router.put("/{relationship_id}", response_model=StudentGuardianResponse, dependencies=_management_access)
def update_student_guardian(
    student_id: UUID, relationship_id: UUID, data: StudentGuardianUpdateRequest,
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
    use_case: ManageStudentGuardians = Depends(_use_case),
):
    try:
        return _response(use_case.update(
            tenant.tenant_id, student_id, relationship_id, data.model_dump(), actor.id,
        ))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{relationship_id}/end", status_code=status.HTTP_204_NO_CONTENT,
             dependencies=_management_access)
def end_student_guardian(
    student_id: UUID, relationship_id: UUID,
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
    use_case: ManageStudentGuardians = Depends(_use_case),
):
    try:
        use_case.end(tenant.tenant_id, student_id, relationship_id, actor.id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post(
    "/{relationship_id}/account-invitations",
    response_model=GuardianAccountInvitationResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=_management_access,
)
def issue_guardian_account_invitation(
    student_id: UUID,
    relationship_id: UUID,
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
    container=Depends(get_container),
):
    repository = SQLiteGuardianAccountInvitationRepository(container._database)
    try:
        invitation = repository.issue(
            tenant.tenant_id, student_id, relationship_id, actor.id
        )
        return GuardianAccountInvitationResponse(**invitation)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.delete(
    "/{relationship_id}/account-invitations",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=_management_access,
)
def revoke_guardian_account_invitation(
    student_id: UUID,
    relationship_id: UUID,
    tenant: TenantContext = Depends(get_tenant_context),
    container=Depends(get_container),
):
    repository = SQLiteGuardianAccountInvitationRepository(container._database)
    repository.revoke(tenant.tenant_id, student_id, relationship_id)
