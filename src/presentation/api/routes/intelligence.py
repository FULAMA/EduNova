import json
import unicodedata
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from pydantic import BaseModel, Field

from src.identity.application.dto.authenticated_user import AuthenticatedUser
from src.infrastructure.repositories.sqlite_permission_repository import SQLitePermissionRepository
from src.infrastructure.repositories.sqlite_staff_hr_repository import SQLiteStaffHRRepository
from src.infrastructure.repositories.sqlite_secretariat_workflow_repository import SQLiteSecretariatWorkflowRepository
from src.infrastructure.repositories.sqlite_attendance_repository import SQLiteAttendanceRepository
from src.intelligence_platform.infrastructure.sqlite_conversation_store import SQLiteConversationStore
from src.intelligence_platform.application.read_only_business_tools import ReadOnlyBusinessTools
from src.intelligence_platform.application.agent_runtime import AgentRuntime
from src.intelligence_platform.application.actor_memory_service import ActorMemoryService
from src.intelligence_platform.infrastructure.sqlite_actor_memory_store import SQLiteActorMemoryStore
from src.intelligence_platform.application.conversation_service import ConversationService
from src.intelligence_platform.domain.contracts import (
    ActorContext, ConversationMessage, DataClassification,
)
from src.intelligence_platform.application.model_gateway import (
    ModelGateway, ModelGatewayError, ModelConsentRequired,
)
from src.intelligence_platform.infrastructure.sqlite_intelligence_settings_store import (
    SQLiteIntelligenceSettingsStore,
)
from src.infrastructure.ai.openai_compatible_client import OpenAICompatibleChatClient
from src.presentation.api.dependencies import get_container, get_rate_limiter
from src.presentation.api.dependencies.auth import (
    get_active_membership_role,
    get_current_user,
    get_tenant_context,
    require_permission,
)
from src.shared.application.context.tenant_context import TenantContext


router = APIRouter(prefix="/api/v1/intelligence", tags=["EduNova Intelligence"])


class ConversationCreateRequest(BaseModel):
    title: str = Field(default="Nouvelle conversation", min_length=1, max_length=120)


class UserMessageRequest(BaseModel):
    content: str = Field(min_length=1, max_length=20000)
    idempotency_key: UUID | None = None


def _service(container) -> ConversationService:
    return ConversationService(SQLiteConversationStore(container._database))


def _enforce_rate_limit(rate_limiter, key: str, limit: int, window_seconds: int = 60) -> None:
    result = rate_limiter.check_and_record(key, limit, window_seconds)
    if not result.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Trop de requêtes. Réessayez après le délai indiqué.",
            headers={"Retry-After": str(result.retry_after)},
        )


def _actor_context(
    container,
    user: AuthenticatedUser,
    tenant: TenantContext,
    role: str,
) -> ActorContext:
    permission_rows = SQLitePermissionRepository(container._database).list_my_permissions(
        tenant.tenant_id, user.id,
    )
    permissions = frozenset(
        row["permission_key"] for row in permission_rows if row["allowed"]
    )
    return ActorContext(
        user_id=user.id,
        tenant_uid=tenant.tenant_id,
        role=str(role).upper(),
        permissions=permissions,
        correlation_id=str(uuid4()),
    )


def _require_chat_access(
    current_user: AuthenticatedUser,
    tenant: TenantContext,
    role: str,
    container,
) -> ActorContext:
    actor = _actor_context(container, current_user, tenant, role)
    if "intelligence.conversation.use" not in actor.permissions:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Accès à l'intelligence EduNova refusé.")
    return actor


@router.post(
    "/conversations",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("intelligence.conversation.use"))],
)
def create_conversation(
    data: ConversationCreateRequest,
    container=Depends(get_container),
    current_user: AuthenticatedUser = Depends(get_current_user),
    tenant: TenantContext = Depends(get_tenant_context),
    role: str = Depends(get_active_membership_role),
    rate_limiter=Depends(get_rate_limiter),
):
    actor = _require_chat_access(current_user, tenant, role, container)
    _enforce_rate_limit(rate_limiter, f"intelligence:create:{tenant.tenant_id}:{current_user.id}", 10)
    try:
        return _service(container).create(actor, data.title)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get(
    "/conversations",
    dependencies=[Depends(require_permission("intelligence.conversation.use"))],
)
def list_conversations(
    limit: int = Query(default=30, ge=1, le=50),
    container=Depends(get_container),
    current_user: AuthenticatedUser = Depends(get_current_user),
    tenant: TenantContext = Depends(get_tenant_context),
    role: str = Depends(get_active_membership_role),
):
    actor = _require_chat_access(current_user, tenant, role, container)
    return {"items": _service(container).list_for_actor(actor, limit)}


@router.get(
    "/conversations/{conversation_id}",
    dependencies=[Depends(require_permission("intelligence.conversation.use"))],
)
def get_conversation(
    conversation_id: UUID,
    container=Depends(get_container),
    current_user: AuthenticatedUser = Depends(get_current_user),
    tenant: TenantContext = Depends(get_tenant_context),
    role: str = Depends(get_active_membership_role),
):
    actor = _require_chat_access(current_user, tenant, role, container)
    conversation = _service(container).get(actor, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation introuvable.")
    return conversation


@router.post(
    "/conversations/{conversation_id}/messages",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("intelligence.conversation.use"))],
)
def add_user_message(
    conversation_id: UUID,
    data: UserMessageRequest,
    container=Depends(get_container),
    current_user: AuthenticatedUser = Depends(get_current_user),
    tenant: TenantContext = Depends(get_tenant_context),
    role: str = Depends(get_active_membership_role),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    rate_limiter=Depends(get_rate_limiter),
):
    actor = _require_chat_access(current_user, tenant, role, container)
    _enforce_rate_limit(rate_limiter, f"intelligence:message:{tenant.tenant_id}:{current_user.id}", 20)
    try:
        message = _service(container).add_user_message(
            actor, conversation_id, data.content, idempotency_key or (str(data.idempotency_key) if data.idempotency_key else None),
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if message is None:
        raise HTTPException(status_code=404, detail="Conversation introuvable.")

    conversation = _service(container).get(actor, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation introuvable.")
    stored_messages = conversation.get("messages", [])
    if not stored_messages or stored_messages[-1]["id"] != message["id"]:
        return {
            "message": message,
            "processing_status": "replayed",
            "assistant_response": None,
            "notice": "Ce message a déjà été traité.",
        }

    if any(item.get("classification") == DataClassification.RESTRICTED.value for item in stored_messages):
        return {
            "message": message,
            "processing_status": "restricted_data_blocked",
            "assistant_response": None,
            "notice": "Cette conversation contient des données restreintes. Aucun contenu ne sera transmis à un fournisseur IA externe.",
        }

    settings_store = SQLiteIntelligenceSettingsStore(container._database)
    external_ai_consent = settings_store.external_ai_consent(str(actor.tenant_uid))

    context_messages = [
        ConversationMessage(item["role"], item["content"])
        for item in stored_messages[-39:]
    ]
    agent_runtime = AgentRuntime()
    agent_plan = agent_runtime.plan(data.content)
    requested_tool = agent_plan.steps[0].tool_name if agent_plan.steps else None
    tool_context = None
    if agent_plan.steps:
        audit_store = SQLiteConversationStore(container._database)
        business_tools = _business_tools(container)
        execution = agent_runtime.execute_read_only(
            actor,
            agent_plan,
            lambda current_actor, tool_name: business_tools.execute(
                current_actor, tool_name,
            ),
        )
        step_payloads = []
        data_by_tool: dict[str, object] = {}
        source_names: list[str] = []
        generated_at: str | None = None
        for step_result in execution.results:
            audit_outcomes = {
                "SUCCESS": "SUCCESS",
                "DENIED": "DENIED",
                "UNAVAILABLE": "UNAVAILABLE",
                "INVALID": "INVALID_ARGUMENTS",
            }
            audit_store.record_tool_event(
                tenant_uid=str(actor.tenant_uid), actor_id=str(actor.user_id),
                tool_name=step_result.tool_name, correlation_id=actor.correlation_id,
                outcome=audit_outcomes[step_result.status],
            )
            payload: dict[str, object] = {
                "tool": step_result.tool_name,
                "status": step_result.status,
                "reason": step_result.reason,
            }
            if step_result.result is not None:
                data_by_tool[step_result.tool_name] = step_result.result.get("data", {})
                source_value = step_result.result.get("source", "unknown")
                source = source_value if isinstance(source_value, str) else "unknown"
                source_names.append(source)
                payload["source"] = source
                generated_value = step_result.result.get("generated_at")
                if isinstance(generated_value, str):
                    generated_at = generated_value
                    payload["generated_at"] = generated_value
            step_payloads.append(payload)
        tool_context = {
            "mode": "READ_ONLY",
            "plan_id": execution.plan_id,
            "intent": agent_plan.intent,
            "status": execution.status,
            "steps": step_payloads,
            "source": ", ".join(dict.fromkeys(source_names)) or "intelligence_platform.agent_runtime",
            "generated_at": generated_at,
            "data": data_by_tool,
        }

    if (
        external_ai_consent
        and requested_tool
        and isinstance(tool_context, dict)
        and tool_context.get("mode") == "READ_ONLY"
        and tool_context.get("status") == "BLOCKED"
    ):
        answer = "Le plan a été bloqué : aucune source métier n'a pu être consultée avec les permissions de cet utilisateur. Aucun fournisseur IA n'a été sollicité."
        assistant_message = _service(container).add_assistant_message(
            actor, conversation_id, answer,
        )
        return {
            "message": message,
            "processing_status": "internal_tool_blocked",
            "assistant_response": assistant_message,
            "provider_mode": "INTERNAL_READ_ONLY",
            "tool_execution": {
                "name": requested_tool,
                "source": tool_context.get("source"),
                "generated_at": tool_context.get("generated_at"),
                "plan_id": tool_context.get("plan_id"),
                "intent": tool_context.get("intent"),
                "status": tool_context.get("status"),
                "steps": tool_context.get("steps", []),
            },
            "notice": "Exécution bloquée par les permissions. Aucune donnée métier ni requête n'a été transmise au fournisseur IA.",
        }

    if not external_ai_consent:
        if requested_tool and isinstance(tool_context, dict) and tool_context.get("mode") == "READ_ONLY":
            execution_status = tool_context.get("status")
            if execution_status == "BLOCKED":
                answer = "Le plan a été bloqué : aucune source métier n'a pu être consultée avec les permissions de cet utilisateur."
            else:
                lead = (
                    "Analyse partielle : certaines sources ont été refusées ou indisponibles."
                    if execution_status == "PARTIAL"
                    else "Résultat obtenu depuis les données internes autorisées de votre établissement."
                )
                answer = (
                    lead + " Aucun fournisseur IA externe n'a été contacté.\n\n"
                    + json.dumps(tool_context.get("data", {}), ensure_ascii=False, indent=2)
                )
            assistant_message = _service(container).add_assistant_message(
                actor, conversation_id, answer,
            )
            return {
                "message": message,
                "processing_status": "internal_tool_blocked" if execution_status == "BLOCKED" else "internal_tool_completed",
                "assistant_response": assistant_message,
                "provider_mode": "INTERNAL_READ_ONLY",
                "tool_execution": {
                    "name": requested_tool,
                    "source": tool_context.get("source"),
                    "generated_at": tool_context.get("generated_at"),
                    "plan_id": tool_context.get("plan_id"),
                    "intent": tool_context.get("intent"),
                    "status": tool_context.get("status"),
                    "steps": tool_context.get("steps", []),
                },
                "notice": "Analyse interne terminée. Aucune donnée n'a été transmise à un fournisseur IA externe.",
            }
        return {
            "message": message,
            "processing_status": "consent_required",
            "assistant_response": None,
            "notice": "Les outils internes restent disponibles sans consentement externe. Pour une réponse générative, l'administrateur doit autoriser explicitement le traitement par un fournisseur IA.",
        }

    if tool_context is not None and context_messages:
        context_messages.insert(
            len(context_messages) - 1,
            ConversationMessage(
                "system",
                "Données métier vérifiées par un outil en lecture seule. "
                "Ne révèle que les indicateurs nécessaires à la question. "
                + json.dumps(tool_context, ensure_ascii=False, separators=(",", ":"))[:15000],
            ),
        )

    try:
        result = ModelGateway(OpenAICompatibleChatClient()).complete(
            tuple(context_messages),
            classification=DataClassification.CONFIDENTIAL,
            tenant_external_ai_consent=True,
        )
        assistant_message = _service(container).add_assistant_message(
            actor, conversation_id, result.answer,
        )
        return {
            "message": message,
            "processing_status": "completed",
            "assistant_response": assistant_message,
            "provider_mode": result.provider_mode,
            "tool_execution": (
                {
                    "name": requested_tool,
                    "source": tool_context.get("source"),
                    "generated_at": tool_context.get("generated_at"),
                    "plan_id": tool_context.get("plan_id"),
                    "intent": tool_context.get("intent"),
                    "status": tool_context.get("status"),
                    "steps": tool_context.get("steps", []),
                }
                if requested_tool and isinstance(tool_context, dict) and tool_context.get("mode") == "READ_ONLY"
                else None
            ),
            "notice": "Réponse générée. Les données métier restent en lecture seule.",
        }
    except ModelConsentRequired:
        return {
            "message": message,
            "processing_status": "consent_required",
            "assistant_response": None,
            "notice": "Le consentement de l'établissement est requis.",
        }
    except (ModelGatewayError, OSError, TimeoutError):
        if requested_tool and isinstance(tool_context, dict) and tool_context.get("mode") == "READ_ONLY":
            execution_status = tool_context.get("status")
            if execution_status == "BLOCKED":
                answer = "Le modèle externe est indisponible et le plan interne a été bloqué faute de permissions suffisantes."
            else:
                lead = (
                    "Analyse interne partielle ; certaines sources sont indisponibles ou refusées."
                    if execution_status == "PARTIAL"
                    else "Le modèle IA externe est indisponible. Voici le résultat de l'outil interne autorisé."
                )
                answer = (
                    lead + " Aucun fournisseur externe n'a traité ces données.\n\n"
                    + json.dumps(tool_context.get("data", {}), ensure_ascii=False, indent=2)
                )
            assistant_message = _service(container).add_assistant_message(
                actor, conversation_id, answer,
            )
            return {
                "message": message,
                "processing_status": "internal_tool_blocked" if execution_status == "BLOCKED" else "internal_tool_completed",
                "assistant_response": assistant_message,
                "provider_mode": "INTERNAL_READ_ONLY_FALLBACK",
                "tool_execution": {
                    "name": requested_tool,
                    "source": tool_context.get("source"),
                    "generated_at": tool_context.get("generated_at"),
                    "plan_id": tool_context.get("plan_id"),
                    "intent": tool_context.get("intent"),
                    "status": tool_context.get("status"),
                    "steps": tool_context.get("steps", []),
                },
                "notice": "Le fournisseur IA est indisponible ; les indicateurs internes ont été fournis sans transmission externe.",
            }
        return {
            "message": message,
            "processing_status": "provider_unavailable",
            "assistant_response": None,
            "notice": "Aucun fournisseur IA configuré ou disponible. Votre message reste enregistré.",
        }


@router.delete(
    "/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission("intelligence.conversation.use"))],
)
def delete_conversation(
    conversation_id: UUID,
    container=Depends(get_container),
    current_user: AuthenticatedUser = Depends(get_current_user),
    tenant: TenantContext = Depends(get_tenant_context),
    role: str = Depends(get_active_membership_role),
):
    actor = _require_chat_access(current_user, tenant, role, container)
    if not _service(container).delete(actor, conversation_id):
        raise HTTPException(status_code=404, detail="Conversation introuvable.")
    return None


def _requested_read_only_tool(message: str) -> str | None:
    normalized = unicodedata.normalize("NFKD", message.casefold())
    normalized = "".join(char for char in normalized if not unicodedata.combining(char))
    finance_terms = ("finance", "encaissement", "recouvrement", "paiement", "frais scolaires", "recettes", "impayes")
    hr_terms = ("rh", "ressources humaines", "personnel", "employes", "effectif du personnel", "conges", "contrats", "recrutement")
    attendance_terms = ("presence", "presences", "absences", "absenteisme", "assiduite", "retards des eleves", "taux de presence")
    alert_terms = ("alerte", "alertes", "vigilance", "risques de direction", "points critiques")
    secretariat_terms = ("secretariat", "dossiers administratifs", "demandes de documents", "file d'attente", "dossiers en retard", "documents en attente")
    overview_terms = ("effectif", "inscription", "inscrits", "eleves", "classes", "scolarise")
    if any(term in normalized for term in finance_terms):
        return "school.finance.summary.read"
    if any(term in normalized for term in alert_terms):
        return "school.direction.alerts.read"
    if any(term in normalized for term in attendance_terms):
        return "school.attendance.summary.read"
    if any(term in normalized for term in hr_terms):
        return "school.hr.summary.read"
    if any(term in normalized for term in secretariat_terms):
        return "school.secretariat.queue.read"
    if any(term in normalized for term in overview_terms):
        return "school.overview.read"
    return None


def _business_tools(container) -> ReadOnlyBusinessTools:
    return ReadOnlyBusinessTools(
        lambda tenant_uid: container.get_direction_dashboard().execute(tenant_uid),
        hr_summary_provider=lambda tenant_uid: SQLiteStaffHRRepository(container._database).intelligence_summary(tenant_uid),
        secretariat_summary_provider=lambda tenant_uid: SQLiteSecretariatWorkflowRepository(container._database).intelligence_summary(tenant_uid),
        attendance_summary_provider=lambda tenant_uid: SQLiteAttendanceRepository(container._database).intelligence_summary(tenant_uid),
    )


@router.get("/tools")
def list_read_only_tools(
    container=Depends(get_container),
    current_user: AuthenticatedUser = Depends(get_current_user),
    tenant: TenantContext = Depends(get_tenant_context),
    role: str = Depends(get_active_membership_role),
):
    actor = _require_chat_access(current_user, tenant, role, container)
    return {
        "tenant_uid": str(actor.tenant_uid),
        "mode": "READ_ONLY",
        "items": _business_tools(container).catalog(actor),
    }


class ToolExecuteRequest(BaseModel):
    arguments: dict[str, object] = Field(default_factory=dict)


@router.post("/tools/{tool_name}/execute")
def execute_read_only_tool(
    tool_name: str,
    data: ToolExecuteRequest,
    container=Depends(get_container),
    current_user: AuthenticatedUser = Depends(get_current_user),
    tenant: TenantContext = Depends(get_tenant_context),
    role: str = Depends(get_active_membership_role),
    rate_limiter=Depends(get_rate_limiter),
):
    actor = _require_chat_access(current_user, tenant, role, container)
    _enforce_rate_limit(
        rate_limiter,
        f"intelligence:tool:{tenant.tenant_id}:{current_user.id}",
        30,
    )
    audit_store = SQLiteConversationStore(container._database)
    try:
        result = _business_tools(container).execute(actor, tool_name, data.arguments)
        audit_store.record_tool_event(
            tenant_uid=str(actor.tenant_uid), actor_id=str(actor.user_id),
            tool_name=tool_name, correlation_id=actor.correlation_id, outcome="SUCCESS",
        )
        return result
    except PermissionError as exc:
        audit_store.record_tool_event(
            tenant_uid=str(actor.tenant_uid), actor_id=str(actor.user_id),
            tool_name=tool_name, correlation_id=actor.correlation_id, outcome="DENIED",
        )
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        audit_store.record_tool_event(
            tenant_uid=str(actor.tenant_uid), actor_id=str(actor.user_id),
            tool_name=tool_name, correlation_id=actor.correlation_id, outcome="NOT_FOUND",
        )
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        audit_store.record_tool_event(
            tenant_uid=str(actor.tenant_uid), actor_id=str(actor.user_id),
            tool_name=tool_name, correlation_id=actor.correlation_id, outcome="INVALID_ARGUMENTS",
        )
        raise HTTPException(status_code=422, detail=str(exc)) from exc


class ExternalAIConsentRequest(BaseModel):
    enabled: bool


@router.get("/settings/external-ai-consent")
def get_external_ai_consent(
    container=Depends(get_container),
    current_user: AuthenticatedUser = Depends(get_current_user),
    tenant: TenantContext = Depends(get_tenant_context),
    role: str = Depends(get_active_membership_role),
):
    actor = _require_chat_access(current_user, tenant, role, container)
    enabled = SQLiteIntelligenceSettingsStore(container._database).external_ai_consent(
        str(actor.tenant_uid)
    )
    return {
        "tenant_uid": str(actor.tenant_uid),
        "external_ai_consent": enabled,
        "can_manage": "intelligence.ai.consent.manage" in actor.permissions,
        "classification_policy": {
            "public": "allowed",
            "internal": "allowed",
            "confidential": "requires_explicit_tenant_consent",
            "restricted": "blocked",
        },
    }


@router.put(
    "/settings/external-ai-consent",
    dependencies=[Depends(require_permission("intelligence.ai.consent.manage"))],
)
def update_external_ai_consent(
    data: ExternalAIConsentRequest,
    container=Depends(get_container),
    current_user: AuthenticatedUser = Depends(get_current_user),
    tenant: TenantContext = Depends(get_tenant_context),
    role: str = Depends(get_active_membership_role),
):
    actor = _actor_context(container, current_user, tenant, role)
    if "intelligence.ai.consent.manage" not in actor.permissions:
        raise HTTPException(status_code=403, detail="Seul un administrateur autorisé peut gérer ce consentement.")
    return SQLiteIntelligenceSettingsStore(container._database).set_external_ai_consent(
        tenant_uid=str(actor.tenant_uid),
        actor_id=str(actor.user_id),
        enabled=data.enabled,
        correlation_id=actor.correlation_id,
    )


class ActorMemoryCreateRequest(BaseModel):
    memory_key: str = Field(min_length=3, max_length=80)
    content: str = Field(min_length=1, max_length=1000)


def _memory_service(container) -> ActorMemoryService:
    return ActorMemoryService(SQLiteActorMemoryStore(container._database))


@router.get(
    "/memories",
    dependencies=[Depends(require_permission("intelligence.conversation.use"))],
)
def list_actor_memories(
    container=Depends(get_container),
    current_user: AuthenticatedUser = Depends(get_current_user),
    tenant: TenantContext = Depends(get_tenant_context),
    role: str = Depends(get_active_membership_role),
):
    actor = _require_chat_access(current_user, tenant, role, container)
    return {
        "items": _memory_service(container).list(actor),
        "scope": "PRIVATE_TO_ACTOR_AND_TENANT",
        "retention_days": ActorMemoryService.TTL_DAYS,
        "external_sharing": False,
    }


@router.post(
    "/memories",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("intelligence.conversation.use"))],
)
def save_actor_memory(
    data: ActorMemoryCreateRequest,
    container=Depends(get_container),
    current_user: AuthenticatedUser = Depends(get_current_user),
    tenant: TenantContext = Depends(get_tenant_context),
    role: str = Depends(get_active_membership_role),
    rate_limiter=Depends(get_rate_limiter),
):
    actor = _require_chat_access(current_user, tenant, role, container)
    _enforce_rate_limit(rate_limiter, f"intelligence:memory:{tenant.tenant_id}:{current_user.id}", 10)
    try:
        return _memory_service(container).save(actor, data.memory_key, data.content)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.delete(
    "/memories/{memory_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission("intelligence.conversation.use"))],
)
def delete_actor_memory(
    memory_id: UUID,
    container=Depends(get_container),
    current_user: AuthenticatedUser = Depends(get_current_user),
    tenant: TenantContext = Depends(get_tenant_context),
    role: str = Depends(get_active_membership_role),
):
    actor = _require_chat_access(current_user, tenant, role, container)
    if not _memory_service(container).delete(actor, str(memory_id)):
        raise HTTPException(status_code=404, detail="Mémoire introuvable.")
    return None

