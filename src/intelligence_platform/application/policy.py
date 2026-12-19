from dataclasses import dataclass

from src.intelligence_platform.domain.contracts import ActorContext, DataClassification, ToolDefinition, ToolInvocation

@dataclass(frozen=True, slots=True)
class PolicyDecision:
    allowed: bool
    reason: str
    requires_confirmation: bool = False

class IntelligencePolicy:
    """Fail-closed policy gate shared by chat, voice and agents."""
    def authorize_tool(self, actor: ActorContext, definition: ToolDefinition, invocation: ToolInvocation) -> PolicyDecision:
        if invocation.tenant_uid != actor.tenant_uid:
            return PolicyDecision(False, "Tenant mismatch.")
        if definition.required_permission not in actor.permissions:
            return PolicyDecision(False, "Permission denied.")
        if definition.mutating and not definition.confirmation_required:
            return PolicyDecision(False, "Mutations must require explicit confirmation.")
        if definition.confirmation_required and not invocation.confirmation_id:
            return PolicyDecision(False, "Human confirmation required.", True)
        return PolicyDecision(True, "Authorized.")

    @staticmethod
    def may_send_to_external_model(classification: DataClassification, *, tenant_opt_in: bool = False) -> bool:
        if classification in {DataClassification.PUBLIC, DataClassification.INTERNAL}:
            return True
        if classification is DataClassification.CONFIDENTIAL:
            return tenant_opt_in
        return False
