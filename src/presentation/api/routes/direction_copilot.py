from fastapi import APIRouter, Depends

from src.academic.application.use_cases.direction_copilot import DirectionCopilotService
from src.infrastructure.repositories.sqlite_direction_copilot_repository import SQLiteDirectionCopilotRepository
from src.presentation.api.dependencies import get_container
from src.presentation.api.dependencies.auth import get_tenant_context, require_permission
from src.shared.application.context.tenant_context import TenantContext

router = APIRouter(prefix="/direction/copilot", tags=["Direction AI"])
_access = [
    Depends(require_permission("direction.dashboard.read")),
    Depends(require_permission("finance.analytics.read")),
]


@router.get("/summary", dependencies=_access)
def get_direction_copilot_summary(
    container=Depends(get_container),
    tenant: TenantContext = Depends(get_tenant_context),
):
    repository = SQLiteDirectionCopilotRepository(container._database)
    service = DirectionCopilotService(repository)
    return service.execute(tenant.tenant_id)
