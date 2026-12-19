from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest

from src.intelligence_platform.application.read_only_business_tools import ReadOnlyBusinessTools
from src.intelligence_platform.domain.contracts import ActorContext


def dashboard():
    return SimpleNamespace(
        active_students=42,
        headcount_by_class=(SimpleNamespace(class_name="1ère", active_students=42),),
        expected_amounts=(SimpleNamespace(currency="CDF", amount=Decimal("100")),),
        paid_amounts=(SimpleNamespace(currency="CDF", amount=Decimal("70")),),
        remaining_amounts=(SimpleNamespace(currency="CDF", amount=Decimal("30")),),
        recovery_rates=(SimpleNamespace(currency="CDF", rate_percent=Decimal("70")),),
    )


def actor(permissions):
    return ActorContext(uuid4(), uuid4(), "DIRECTION", frozenset(permissions), "trace-42")


def test_catalog_is_filtered_by_actor_permissions():
    tools = ReadOnlyBusinessTools(lambda tenant: dashboard())
    assert [item["name"] for item in tools.catalog(actor({"direction.dashboard.read"}))] == [
        "school.overview.read"
    ]


def test_read_only_tool_returns_tenant_and_source_provenance():
    tools = ReadOnlyBusinessTools(lambda tenant: dashboard())
    user = actor({"direction.dashboard.read"})
    result = tools.execute(user, "school.overview.read")
    assert result["tenant_uid"] == str(user.tenant_uid)
    assert result["source"] == "academic.application.GetDirectionDashboard"
    assert result["data"]["active_students"] == 42
    assert result["mode"] == "READ_ONLY"


def test_tool_permission_is_enforced_at_execution_time():
    tools = ReadOnlyBusinessTools(lambda tenant: dashboard())
    with pytest.raises(PermissionError):
        tools.execute(actor(set()), "school.overview.read")


def test_client_cannot_supply_tenant_or_other_arguments():
    tools = ReadOnlyBusinessTools(lambda tenant: dashboard())
    with pytest.raises(ValueError):
        tools.execute(actor({"direction.dashboard.read"}), "school.overview.read", {"tenant_uid": str(uuid4())})


def test_unknown_or_mutating_tool_is_not_executable():
    tools = ReadOnlyBusinessTools(lambda tenant: dashboard())
    with pytest.raises(LookupError):
        tools.execute(actor({"direction.dashboard.read"}), "students.delete")



def test_hr_tool_returns_only_aggregated_tenant_scoped_data():
    tenant_id = uuid4()
    seen = []
    tools = ReadOnlyBusinessTools(
        lambda tenant: dashboard(),
        hr_summary_provider=lambda tenant: seen.append(tenant) or {
            "staff_by_status": {"ACTIVE": 8},
            "leave_requests_by_status": {"PENDING": 2},
            "invitations_by_status": {"PENDING": 1},
        },
    )
    user = ActorContext(uuid4(), tenant_id, "ADMIN", frozenset({"hr.directory.read"}), "trace-hr")
    result = tools.execute(user, "school.hr.summary.read")
    assert seen == [tenant_id]
    assert result["tenant_uid"] == str(tenant_id)
    assert result["data"]["staff_by_status"] == {"ACTIVE": 8}
    assert "first_name" not in str(result["data"])
    assert "reason" not in str(result["data"])


def test_secretariat_tool_requires_its_own_permission():
    tools = ReadOnlyBusinessTools(
        lambda tenant: dashboard(),
        secretariat_summary_provider=lambda tenant: {"overdue_open_items": 3},
    )
    user = actor({"hr.directory.read"})
    assert "school.secretariat.queue.read" not in {
        item["name"] for item in tools.catalog(user)
    }
    with pytest.raises(PermissionError):
        tools.execute(user, "school.secretariat.queue.read")


def test_secretariat_tool_returns_aggregate_metrics_and_provenance():
    tenant_id = uuid4()
    tools = ReadOnlyBusinessTools(
        lambda tenant: dashboard(),
        secretariat_summary_provider=lambda tenant: {
            "work_items_by_status": {"OPEN": 4, "IN_PROGRESS": 2},
            "overdue_open_items": 1,
            "requests_awaiting_assignment": 3,
        },
    )
    user = ActorContext(uuid4(), tenant_id, "DIRECTION", frozenset({"secretariat.queue.read"}), "trace-sec")
    result = tools.execute(user, "school.secretariat.queue.read")
    assert result["tenant_uid"] == str(tenant_id)
    assert result["data"]["overdue_open_items"] == 1
    assert result["source"].endswith("intelligence_summary")


def test_hr_and_secretariat_tools_are_hidden_when_providers_are_unavailable():
    tools = ReadOnlyBusinessTools(lambda tenant: dashboard())
    user = actor({"hr.directory.read", "secretariat.queue.read"})
    assert tools.catalog(user) == []
    with pytest.raises(LookupError):
        tools.execute(user, "school.hr.summary.read")



def test_attendance_tool_is_permission_gated_and_aggregate_only():
    tenant_id = uuid4()
    provider_calls = []
    tools = ReadOnlyBusinessTools(
        lambda tenant: dashboard(),
        attendance_summary_provider=lambda tenant: provider_calls.append(tenant) or {
            "all_time": {"PRESENT": 12, "ABSENT": 3, "LATE": 1},
            "last_30_days": {
                "PRESENT": 8, "ABSENT": 2, "LATE": 1,
                "justified_absences": 1, "unjustified_absences": 1,
                "total_sessions": 11, "attendance_rate_percent": 72.73,
            },
        },
    )
    user = ActorContext(uuid4(), tenant_id, "DIRECTION", frozenset({"direction.dashboard.read"}), "trace-att")
    result = tools.execute(user, "school.attendance.summary.read")
    assert provider_calls == [tenant_id]
    assert result["tenant_uid"] == str(tenant_id)
    assert result["data"]["last_30_days"]["total_sessions"] == 11
    assert "student_id" not in str(result["data"])


def test_direction_alerts_are_explainable_aggregate_signals():
    tools = ReadOnlyBusinessTools(
        lambda tenant: dashboard(),
        hr_summary_provider=lambda tenant: {"leave_requests_by_status": {"PENDING": 2}},
        secretariat_summary_provider=lambda tenant: {
            "overdue_open_items": 1, "requests_awaiting_assignment": 3,
        },
        attendance_summary_provider=lambda tenant: {
            "last_30_days": {"total_sessions": 25, "attendance_rate_percent": 84.0},
        },
    )
    user = actor({"direction.alerts.read", "direction.dashboard.read", "secretariat.queue.read", "hr.directory.read", "finance.analytics.read"})
    result = tools.execute(user, "school.direction.alerts.read")
    codes = {item["code"] for item in result["data"]["signals"]}
    assert codes == {
        "ATTENDANCE_RATE_LOW", "SECRETARIAT_OVERDUE",
        "SECRETARIAT_UNASSIGNED", "HR_LEAVE_PENDING",
        "FINANCE_OUTSTANDING_BALANCE",
    }
    assert result["data"]["signal_count"] == 5
    assert "aucune action automatique" in result["data"]["notice"]


def test_direction_alerts_do_not_flag_low_attendance_with_small_sample():
    tools = ReadOnlyBusinessTools(
        lambda tenant: dashboard(),
        attendance_summary_provider=lambda tenant: {
            "last_30_days": {"total_sessions": 4, "attendance_rate_percent": 25.0},
        },
    )
    result = tools.execute(actor({"direction.alerts.read", "direction.dashboard.read"}), "school.direction.alerts.read")
    assert "ATTENDANCE_RATE_LOW" not in {
        item["code"] for item in result["data"]["signals"]
    }


