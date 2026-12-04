from datetime import date
from uuid import UUID

from fastapi import APIRouter, Body, Depends, status
from pydantic import BaseModel, Field

from src.identity.application.dto.authenticated_user import AuthenticatedUser
from src.presentation.api.dependencies.auth import (
    get_current_user,
    get_tenant_context,
    require_role,
)
from src.shared.application.context.tenant_context import TenantContext


class SyncAttendanceRecord(BaseModel):
    id: UUID
    student_id: UUID
    academic_class_id: UUID
    academic_year_id: UUID
    academic_period_id: UUID
    attendance_date: date
    status: str = Field(pattern="^(PRESENT|ABSENT|LATE)$")


router = APIRouter(prefix="/sync", tags=["sync"])
_sync_staff = [Depends(require_role("ADMIN", "DIRECTION", "PROF", "TEACHER"))]


def get_sync_service():
    raise NotImplementedError("Wired via dependency override")


@router.get("/manifest", dependencies=_sync_staff)
async def get_sync_manifest(
    tenant_context: TenantContext = Depends(get_tenant_context),
    sync_service=Depends(get_sync_service),
):
    """Retourne les timestamps de dernière modification par type de ressource."""
    manifest = sync_service.get_manifest(tenant_context.tenant_id)
    return manifest


@router.post("/attendance/batch", status_code=status.HTTP_201_CREATED, dependencies=_sync_staff)
async def batch_sync_attendance(
    records: list[SyncAttendanceRecord] = Body(..., max_length=100),
    tenant_context: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    sync_service=Depends(get_sync_service),
):
    """Reçoit un lot d'enregistrements de présence mis en cache hors-ligne."""
    payload = [r.model_dump() for r in records]
    result = sync_service.batch_sync_attendance(
        tenant_context.tenant_id,
        payload,
        recorded_by=current_user.id,
    )
    return result
