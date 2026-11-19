from fastapi import APIRouter, Depends

from src.presentation.api.dependencies.auth import get_tenant_context
from src.shared.application.context.tenant_context import TenantContext


router = APIRouter(prefix="/sync", tags=["sync"])


def get_sync_service():
    raise NotImplementedError("Wired via dependency override")


@router.get("/manifest")
async def get_sync_manifest(
    tenant_context: TenantContext = Depends(get_tenant_context),
    sync_service=Depends(get_sync_service),
):
    """Retourne les timestamps de dernière modification par type de ressource."""
    manifest = sync_service.get_manifest(tenant_context.tenant_id)
    return manifest


@router.post("/attendance/batch", status_code=201)
async def batch_sync_attendance(
    records: list[dict],
    tenant_context: TenantContext = Depends(get_tenant_context),
    sync_service=Depends(get_sync_service),
):
    """Reçoit un lot d'enregistrements de présence mis en cache hors-ligne."""
    result = sync_service.batch_sync_attendance(tenant_context.tenant_id, records)
    return result
