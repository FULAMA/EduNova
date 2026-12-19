from uuid import uuid4

import pytest

from src.intelligence_platform.application.agent_runtime import AgentPlan, AgentRuntime, AgentStep
from src.intelligence_platform.domain.contracts import ActorContext
from src.intelligence_platform.application.read_only_business_tools import ReadOnlyBusinessTools


def actor(permissions=frozenset()):
    return ActorContext(uuid4(), uuid4(), "DIRECTION", permissions, "agent-test")


def test_full_school_report_is_planned_as_bounded_read_only_steps():
    runtime = AgentRuntime()
    plan = runtime.plan("Prépare-moi un bilan complet de mon établissement.")
    assert plan.intent == "SCHOOL_FULL_OVERVIEW"
    assert len(plan.steps) == 6
    assert all(step.mode == "READ_ONLY" for step in plan.steps)
    assert not plan.requires_human_confirmation


def test_planner_selects_only_relevant_tools_and_does_not_guess():
    runtime = AgentRuntime()
    assert [s.tool_name for s in runtime.plan("Donne-moi les impayés.").steps] == [
        "school.finance.summary.read",
    ]
    assert runtime.plan("Bonjour, peux-tu m'aider ?").steps == ()


def test_execution_continues_after_permission_denial_and_reports_partial():
    runtime = AgentRuntime()
    plan = runtime.plan("Bilan complet")
    calls = []

    def executor(current_actor, tool_name):
        calls.append((current_actor.tenant_uid, tool_name))
        if tool_name == "school.finance.summary.read":
            raise PermissionError
        return {"tool": tool_name, "mode": "READ_ONLY", "tenant_uid": str(current_actor.tenant_uid)}

    result = runtime.execute_read_only(actor(), plan, executor)
    assert result.status == "PARTIAL"
    assert len(result.results) == 6
    assert result.results[1].status == "DENIED"
    assert len(calls) == 6


def test_agent_runtime_rejects_unregistered_or_mutating_steps():
    runtime = AgentRuntime()
    malicious = AgentPlan("x", "TEST", (AgentStep("python.exec"),))
    with pytest.raises(PermissionError):
        runtime.execute_read_only(actor(), malicious, lambda *_: {})
    too_many = AgentPlan("x", "TEST", tuple(AgentStep("school.overview.read") for _ in range(7)))
    with pytest.raises(ValueError):
        runtime.execute_read_only(actor(), too_many, lambda *_: {})


def test_direction_alerts_never_read_modules_without_their_permissions():
    calls = []
    tools = ReadOnlyBusinessTools(
        lambda tenant: calls.append("finance") or (_ for _ in ()).throw(AssertionError("finance leak")),
        hr_summary_provider=lambda tenant: calls.append("hr") or {},
        secretariat_summary_provider=lambda tenant: calls.append("secretariat") or {},
        attendance_summary_provider=lambda tenant: calls.append("attendance") or {},
    )
    result = tools.execute(actor({"direction.alerts.read"}), "school.direction.alerts.read")
    assert result["data"]["signals"] == []
    assert calls == []
