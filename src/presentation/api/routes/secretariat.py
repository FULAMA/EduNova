from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from src.identity.application.dto.authenticated_user import AuthenticatedUser
from src.infrastructure.repositories.sqlite_secretariat_workflow_repository import SQLiteSecretariatWorkflowRepository
from src.presentation.api.dependencies import get_container
from src.presentation.api.dependencies.auth import (
    get_active_membership_role, get_current_user, get_tenant_context, require_permission,
)
from src.presentation.api.schemas.secretariat import SecretariatAssignmentInput, SecretariatWorkStatusInput
from src.shared.application.context.tenant_context import TenantContext

router = APIRouter(prefix="/secretariat", tags=["Secretariat"])


def _repo(container=Depends(get_container)) -> SQLiteSecretariatWorkflowRepository:
    return SQLiteSecretariatWorkflowRepository(container._database)


def _handle(call):
    try:
        return call()
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/work-items", dependencies=[Depends(require_permission("secretariat.queue.read"))])
def list_secretariat_work_items(
    status: str | None = Query(default=None),
    assigned_to: UUID | None = None,
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    repo: SQLiteSecretariatWorkflowRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
):
    return _handle(lambda: repo.list_items(tenant.tenant_id, status, assigned_to, limit, offset))


@router.get("/my-work", dependencies=[Depends(require_permission("secretariat.work_item.update"))])
def list_my_secretariat_work_items(
    repo: SQLiteSecretariatWorkflowRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    return _handle(lambda: repo.list_items(tenant.tenant_id, assigned_to=actor.id))


@router.post("/requests/{request_id}/assignment", dependencies=[Depends(require_permission("secretariat.workflow.manage"))])
def assign_secretariat_request(
    request_id: UUID, data: SecretariatAssignmentInput,
    repo: SQLiteSecretariatWorkflowRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    return _handle(lambda: repo.assign(
        tenant.tenant_id, request_id, actor.id, data.assigned_to,
        data.due_at.isoformat() if data.due_at else None, data.notes,
    ))


@router.post("/requests/{request_id}/status", dependencies=[Depends(require_permission("secretariat.work_item.update"))])
def update_secretariat_work_status(
    request_id: UUID, data: SecretariatWorkStatusInput,
    repo: SQLiteSecretariatWorkflowRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
    actor_role: str = Depends(get_active_membership_role),
):
    return _handle(lambda: repo.update_status(
        tenant.tenant_id, request_id, actor.id, data.status, data.notes, actor_role,
    ))


@router.get("/notifications")
def list_secretariat_notifications(
    unread_only: bool = False,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    repo: SQLiteSecretariatWorkflowRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    return _handle(lambda: repo.list_notifications(tenant.tenant_id, actor.id, unread_only, limit, offset))


@router.post("/notifications/{notification_id}/read")
def mark_secretariat_notification_read(
    notification_id: UUID,
    repo: SQLiteSecretariatWorkflowRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    def mark_read() -> dict[str, str]:
        repo.mark_notification_read(tenant.tenant_id, actor.id, notification_id)
        return {"status": "READ"}

    return _handle(mark_read)
