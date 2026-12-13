from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from src.infrastructure.repositories.sqlite_lifecycle_audit_repository import (
    SQLiteLifecycleAuditRepository,
)
from src.presentation.api.dependencies import get_lifecycle_audit_repository
from src.presentation.api.dependencies.auth import get_tenant_context, require_role
from src.presentation.api.schemas.audit import (
    LifecycleAuditEventResponse,
    LifecycleAuditListResponse,
)
from src.shared.application.context.tenant_context import TenantContext


router = APIRouter(prefix="/audit", tags=["Audit"])


@router.get(
    "/lifecycle",
    response_model=LifecycleAuditListResponse,
    dependencies=[Depends(require_role("ADMIN", "DIRECTION"))],
)
def list_lifecycle_audit_events(
    aggregate_type: str | None = Query(default=None, max_length=64),
    aggregate_id: UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    repository: SQLiteLifecycleAuditRepository = Depends(
        get_lifecycle_audit_repository
    ),
    tenant: TenantContext = Depends(get_tenant_context),
) -> LifecycleAuditListResponse:
    try:
        items, total = repository.list_by_tenant(
            tenant.tenant_id,
            aggregate_type=aggregate_type,
            aggregate_id=aggregate_id,
            limit=limit,
            offset=offset,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return LifecycleAuditListResponse(
        items=[
            LifecycleAuditEventResponse(
                event_id=event.event_id,
                aggregate_type=event.aggregate_type,
                aggregate_id=event.aggregate_id,
                tenant_id=event.tenant_id,
                from_status=event.from_status,
                to_status=event.to_status,
                actor_id=event.actor_id,
                actor_role=event.actor_role,
                reason=event.reason,
                occurred_at=event.occurred_at,
            )
            for event in items
        ],
        total=total,
        limit=limit,
        offset=offset,
    )
