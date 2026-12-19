from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from src.identity.application.dto.authenticated_user import AuthenticatedUser
from src.infrastructure.repositories.sqlite_student_support_repository import SQLiteStudentSupportRepository
from src.presentation.api.dependencies import get_container
from src.presentation.api.dependencies.auth import (
    get_active_membership_role, get_current_user, get_tenant_context, require_permission,
)
from src.presentation.api.schemas.student_support import StudentSupportInterventionInput, StudentSupportStatusInput
from src.shared.application.context.tenant_context import TenantContext

router = APIRouter(prefix="/pedagogy/interventions", tags=["Pedagogical Support"])


def _repo(container=Depends(get_container)) -> SQLiteStudentSupportRepository:
    return SQLiteStudentSupportRepository(container._database)


def _handle(call):
    try:
        return call()
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("", dependencies=[Depends(require_permission("pedagogy.intervention.manage"))])
def list_student_interventions(
    status: str | None = Query(default=None),
    assigned_to: UUID | None = None,
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    repo: SQLiteStudentSupportRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
):
    return _handle(lambda: repo.list_interventions(tenant.tenant_id, assigned_to, status, limit, offset))


@router.get("/my", dependencies=[Depends(require_permission("pedagogy.intervention.update"))])
def list_my_student_interventions(
    status: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    repo: SQLiteStudentSupportRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    return _handle(lambda: repo.list_interventions(tenant.tenant_id, actor.id, status, limit, offset))


@router.get("/teacher-summary", dependencies=[Depends(require_permission("pedagogy.teacher.coaching.read"))])
def get_teacher_intervention_summary(
    repo: SQLiteStudentSupportRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
):
    return repo.teacher_summary(tenant.tenant_id)


@router.post("", status_code=201, dependencies=[Depends(require_permission("pedagogy.intervention.manage"))])
def create_student_intervention(
    data: StudentSupportInterventionInput,
    repo: SQLiteStudentSupportRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    return _handle(lambda: repo.create(tenant.tenant_id, actor.id, data.model_dump(mode="json")))


@router.post("/{intervention_id}/status", dependencies=[Depends(require_permission("pedagogy.intervention.update"))])
def update_student_intervention_status(
    intervention_id: UUID, data: StudentSupportStatusInput,
    repo: SQLiteStudentSupportRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
    actor_role: str = Depends(get_active_membership_role),
):
    return _handle(lambda: repo.update_status(
        tenant.tenant_id, intervention_id, actor.id, actor_role, data.status, data.outcome,
    ))
