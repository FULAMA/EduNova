import os
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.intelligence_platform.application.custom_modules import (
    CustomModules, ModuleDefinition, ProposalRequest, RecordRequest, propose, propose_with_model,
)
from src.infrastructure.ai.openai_compatible_client import OpenAICompatibleChatClient
from src.intelligence_platform.application.policy import IntelligencePolicy
from src.intelligence_platform.domain.contracts import DataClassification
from src.intelligence_platform.infrastructure.sqlite_intelligence_settings_store import SQLiteIntelligenceSettingsStore
from src.presentation.api.dependencies import get_container
from src.presentation.api.dependencies.auth import get_tenant_context, require_role
from src.shared.application.context.tenant_context import TenantContext

router = APIRouter(prefix="/api/v1/custom-modules", tags=["Modules personnalisés"],
                   dependencies=[Depends(require_role("ADMIN", "DIRECTION"))])


def service(tenant: TenantContext = Depends(get_tenant_context), container=Depends(get_container)):
    return CustomModules(container._database, tenant.tenant_id)


def result(operation):
    try:
        return operation()
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("")
def list_modules(modules: CustomModules = Depends(service)):
    return {"items": modules.list()}


@router.get("/catalogue")
def catalogue(modules: CustomModules = Depends(service)):
    return {"items": modules.catalogue()}


@router.post("/propose")
def propose_module(data: ProposalRequest, modules: CustomModules = Depends(service)):
    consent = SQLiteIntelligenceSettingsStore(modules.database).external_ai_consent(modules.tenant)
    if consent and IntelligencePolicy.may_send_to_external_model(DataClassification.CONFIDENTIAL, tenant_opt_in=consent):
        client = OpenAICompatibleChatClient(timeout_seconds=4.0)
        providers = client.configured_providers()
        if providers:
            preference = os.getenv("EDUNOVA_CONVERSATION_PROVIDER", "auto").strip().lower()
            selected_provider = preference if preference in providers else providers[0]

            class SelectedProvider:
                selected = selected_provider

                def generate_json(self, prompt, provider):
                    return client.generate_json(prompt, provider=provider)

            proposal = propose_with_model(data.request, modules.catalogue(), SelectedProvider())
            if proposal:
                return {**proposal, "proposal_source": "ai"}
    return {**propose(data.request, modules.list()), "proposal_source": "local"}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_module(data: ModuleDefinition, modules: CustomModules = Depends(service)):
    return result(lambda: modules.create(data))


@router.get("/references")
def references(target: str, q: str = Query(default="", max_length=100),
               modules: CustomModules = Depends(service)):
    return {"items": result(lambda: modules.references(target, q, 100))}



@router.get("/links")
def linked_records(target: str, record_id: UUID, modules: CustomModules = Depends(service)):
    return {"items": result(lambda: modules.linked_records(target, str(record_id)))}


@router.get("/{module_id}")
def get_module(module_id: UUID, modules: CustomModules = Depends(service)):
    return result(lambda: modules.get(str(module_id)))


@router.get("/{module_id}/records")
def list_records(module_id: UUID, modules: CustomModules = Depends(service)):
    return {"items": result(lambda: modules.records(str(module_id)))}


@router.post("/{module_id}/records", status_code=status.HTTP_201_CREATED)
def create_record(module_id: UUID, data: RecordRequest, modules: CustomModules = Depends(service)):
    return result(lambda: modules.save_record(str(module_id), data.values))


@router.put("/{module_id}/records/{record_id}")
def update_record(module_id: UUID, record_id: UUID, data: RecordRequest,
                  modules: CustomModules = Depends(service)):
    return result(lambda: modules.save_record(str(module_id), data.values, str(record_id)))
