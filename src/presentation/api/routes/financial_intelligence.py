from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from src.identity.application.dto.authenticated_user import AuthenticatedUser
from src.infrastructure.repositories.sqlite_financial_intelligence_repository import SQLiteFinancialIntelligenceRepository
from src.presentation.api.dependencies import get_container
from src.presentation.api.dependencies.auth import get_current_user, get_tenant_context, require_permission
from src.presentation.api.schemas.financial_intelligence import FinancialStatementImportInput
from src.shared.application.context.tenant_context import TenantContext

router = APIRouter(prefix="/finance-intelligence", tags=["Financial Intelligence"])


def _repo(container=Depends(get_container)) -> SQLiteFinancialIntelligenceRepository:
    return SQLiteFinancialIntelligenceRepository(container._database)


def _handle(call):
    try:
        return call()
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/summary", dependencies=[Depends(require_permission("finance.analytics.read"))])
def get_financial_intelligence_summary(
    repo: SQLiteFinancialIntelligenceRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
):
    return _handle(lambda: repo.get_summary(tenant.tenant_id))


@router.post("/reconciliation/import", status_code=201,
             dependencies=[Depends(require_permission("finance.reconciliation.import"))])
def import_financial_statement(
    data: FinancialStatementImportInput,
    repo: SQLiteFinancialIntelligenceRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    return _handle(lambda: repo.import_statement(
        tenant.tenant_id, actor.id, data.source_name,
        [row.model_dump(mode="json") for row in data.rows],
    ))


@router.get("/reconciliation/batches", dependencies=[Depends(require_permission("finance.reconciliation.read"))])
def list_reconciliation_batches(
    repo: SQLiteFinancialIntelligenceRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
):
    return repo.list_batches(tenant.tenant_id)


@router.get("/reconciliation/batches/{batch_id}",
            dependencies=[Depends(require_permission("finance.reconciliation.read"))])
def get_reconciliation_batch(
    batch_id: UUID,
    repo: SQLiteFinancialIntelligenceRepository = Depends(_repo),
    tenant: TenantContext = Depends(get_tenant_context),
):
    return _handle(lambda: repo.get_batch(tenant.tenant_id, batch_id))
