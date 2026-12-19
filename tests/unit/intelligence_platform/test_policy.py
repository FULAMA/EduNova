from uuid import uuid4

from src.intelligence_platform.application.orchestrator import IntelligenceOrchestrator
from src.intelligence_platform.application.policy import IntelligencePolicy
from src.intelligence_platform.application.tool_registry import ToolRegistry
from src.intelligence_platform.domain.contracts import ActorContext, ConversationMessage, DataClassification, ToolDefinition, ToolInvocation


def make_actor(permissions=frozenset({"students.read"})):
    return ActorContext(uuid4(), uuid4(), "DIRECTION", permissions, "trace-1")


def test_tenant_mismatch_is_denied():
    actor = make_actor()
    registry = ToolRegistry()
    registry.register(ToolDefinition("students.list", "students.read"))
    result = IntelligenceOrchestrator(registry).authorize_tool(actor, ToolInvocation("students.list", uuid4(), {}))
    assert not result.allowed


def test_missing_permission_is_denied():
    actor = make_actor(frozenset())
    registry = ToolRegistry()
    registry.register(ToolDefinition("students.list", "students.read"))
    result = IntelligenceOrchestrator(registry).authorize_tool(actor, ToolInvocation("students.list", actor.tenant_uid, {}))
    assert not result.allowed


def test_mutation_requires_explicit_confirmation():
    actor = make_actor()
    registry = ToolRegistry()
    registry.register(ToolDefinition("students.update", "students.read", mutating=True, confirmation_required=True))
    orchestrator = IntelligenceOrchestrator(registry)
    pending = orchestrator.authorize_tool(actor, ToolInvocation("students.update", actor.tenant_uid, {}))
    confirmed = orchestrator.authorize_tool(actor, ToolInvocation("students.update", actor.tenant_uid, {}, "confirmation-1"))
    assert not pending.allowed and pending.requires_confirmation
    assert confirmed.allowed


def test_unknown_tool_is_denied():
    actor = make_actor()
    result = IntelligenceOrchestrator(ToolRegistry()).authorize_tool(actor, ToolInvocation("python.exec", actor.tenant_uid, {}))
    assert not result.allowed


def test_external_model_data_policy_is_fail_closed():
    policy = IntelligencePolicy()
    assert policy.may_send_to_external_model(DataClassification.INTERNAL)
    assert not policy.may_send_to_external_model(DataClassification.CONFIDENTIAL)
    assert policy.may_send_to_external_model(DataClassification.CONFIDENTIAL, tenant_opt_in=True)
    assert not policy.may_send_to_external_model(DataClassification.RESTRICTED, tenant_opt_in=True)


def test_conversation_context_is_bounded():
    IntelligenceOrchestrator.validate_messages((ConversationMessage("user", "Bonjour"),))
    try:
        IntelligenceOrchestrator.validate_messages((ConversationMessage("assistant", "Bonjour"),))
    except ValueError:
        pass
    else:
        raise AssertionError("Final message must be from the user.")
