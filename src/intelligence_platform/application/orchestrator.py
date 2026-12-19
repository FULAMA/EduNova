from dataclasses import dataclass

from src.intelligence_platform.application.policy import IntelligencePolicy
from src.intelligence_platform.application.tool_registry import ToolRegistry
from src.intelligence_platform.domain.contracts import ActorContext, ConversationMessage, ToolInvocation

@dataclass(frozen=True, slots=True)
class ToolAuthorization:
    allowed: bool
    requires_confirmation: bool
    reason: str

class IntelligenceOrchestrator:
    """Policy-first orchestration; business data stays behind business APIs."""
    def __init__(self, registry: ToolRegistry, policy: IntelligencePolicy | None = None):
        self._registry = registry
        self._policy = policy or IntelligencePolicy()

    def authorize_tool(self, actor: ActorContext, invocation: ToolInvocation) -> ToolAuthorization:
        definition = self._registry.get(invocation.name)
        if definition is None:
            return ToolAuthorization(False, False, "Unknown tool.")
        decision = self._policy.authorize_tool(actor, definition, invocation)
        return ToolAuthorization(decision.allowed, decision.requires_confirmation, decision.reason)

    @staticmethod
    def validate_messages(messages: tuple[ConversationMessage, ...]) -> None:
        if not messages or messages[-1].role != "user":
            raise ValueError("La conversation doit se terminer par un message utilisateur.")
        if len(messages) > 40:
            raise ValueError("Trop de messages dans le contexte de conversation.")
