from uuid import uuid4

from src.academic.application.use_cases.direction_copilot import DirectionCopilotService
from src.infrastructure.persistence.database import SQLiteDatabase
from src.infrastructure.repositories.sqlite_direction_copilot_repository import SQLiteDirectionCopilotRepository


def _metrics():
    return {
        "active_students": 120, "active_enrollments": 110, "enrollments_last_30_days": 12,
        "enrollments_total": 130, "active_class_assignments": 110,
        "staff_memberships_by_role": {"PROF": 8, "ADMIN": 1},
        "staff_profiles_total": 9, "staff_profiles_active": 8,
        "pending_leave_requests": 2, "pending_invitations": 1, "expired_pending_invitations": 1,
        "pending_document_requests": 3, "approved_document_requests_waiting_issue": 1,
        "financial": {"expected": {"USD": "1000.00"}, "collected": {"USD": "700.00"},
                      "outstanding": {"USD": "300.00"}, "recovery_rate_percent": {"USD": "70.00"}},
        "overdue_charges_by_currency": {"USD": {"charge_count": 4, "outstanding": "300.00"}},
        "overpaid_open_charges_count": 0, "as_of": "2026-12-15T00:00:00+00:00",
    }


class FakeMetrics:
    def get_metrics(self, tenant_id):
        return _metrics()


class FakeAI:
    def __init__(self, result):
        self.result = result
        self.calls = []

    def generate_json(self, prompt, provider=None):
        self.calls.append((prompt, provider))
        return self.result


def test_copilot_metrics_are_aggregated_and_tenant_scoped():
    db = SQLiteDatabase(":memory:")
    db.initialize()
    tenant = uuid4()
    with db.connect() as conn:
        conn.execute("INSERT INTO tenants(id,name,slug,active) VALUES(?,?,?,1)",
                     (str(tenant), "École métriques", f"copilot-{tenant.hex}"))
    metrics = SQLiteDirectionCopilotRepository(db).get_metrics(tenant)
    assert metrics["active_students"] == 0
    assert metrics["financial"]["expected"] == {}
    assert "email" not in metrics and "students" not in metrics
    assert "staff_memberships_by_role" in metrics


def test_copilot_uses_deterministic_fallback_without_explicit_business_data_consent(monkeypatch):
    monkeypatch.delenv("EDUNOVA_AI_ALLOW_AGGREGATE_BUSINESS_DATA", raising=False)
    ai = FakeAI({"summary": "Should not be used", "recommendations": []})
    result = DirectionCopilotService(FakeMetrics(), ai).execute(uuid4())
    assert ai.calls == []
    assert result["analysis_mode"] == "DETERMINISTIC"
    assert result["data_scope"] == "AGGREGATED_ONLY"
    assert result["human_approval_required"] is True
    assert any(item["key"] == "OVERDUE_CHARGES" for item in result["alerts"])


def test_copilot_accepts_only_grounded_metric_recommendations_with_consent(monkeypatch):
    monkeypatch.setenv("EDUNOVA_AI_ALLOW_AGGREGATE_BUSINESS_DATA", "true")
    monkeypatch.setenv("EDUNOVA_AI_COPILOT_PROVIDER", "groq")
    ai = FakeAI({
        "summary": "Les indicateurs montrent des dossiers à traiter.",
        "recommendations": [
            {"metric_key": "pending_document_requests", "action": "Organiser le traitement des dossiers en attente."},
            {"metric_key": "unknown_metric", "action": "Inventer une tendance."},
            {"metric_key": "pending_leave_requests", "action": "Traiter 42 demandes immédiatement."},
        ],
    })
    result = DirectionCopilotService(FakeMetrics(), ai).execute(uuid4())
    assert len(ai.calls) == 1
    assert result["analysis_mode"] == "AI_AGGREGATE"
    assert len(result["recommendations"]) == 1
    assert result["recommendations"][0]["metric_key"] == "pending_document_requests"
    assert result["recommendations"][0]["evidence"] == 3
    assert result["recommendations"][0]["source"] == "AI_AGGREGATE_ANALYSIS"


def test_copilot_staff_metrics_exclude_suspended_members_with_stale_active_flag():
    db = SQLiteDatabase(":memory:")
    db.initialize()
    tenant, active_user, suspended_user = uuid4(), uuid4(), uuid4()
    with db.connect() as conn:
        conn.execute("INSERT INTO tenants(id,name,slug,active) VALUES(?,?,?,1)",
                     (str(tenant), "Ecole test", f"copilot-members-{tenant.hex}"))
        for user_id, email in ((active_user, "active@test.cd"), (suspended_user, "suspended@test.cd")):
            conn.execute(
                "INSERT INTO users(id,email,password_hash,role,is_active,lifecycle_status,two_factor_enabled) VALUES(?,?,?,?,1,'ACTIVE',0)",
                (str(user_id), email, "hash", "PROF"),
            )
        conn.execute("INSERT INTO memberships(id,user_id,tenant_id,role,active,lifecycle_status) VALUES(?,?,?,?,1,'ACTIVE')",
                     (str(uuid4()), str(active_user), str(tenant), "PROF"))
        conn.execute("INSERT INTO memberships(id,user_id,tenant_id,role,active,lifecycle_status) VALUES(?,?,?,?,1,'SUSPENDED')",
                     (str(uuid4()), str(suspended_user), str(tenant), "PROF"))
    metrics = SQLiteDirectionCopilotRepository(db).get_metrics(tenant)
    assert metrics["staff_memberships_by_role"] == {"PROF": 1}
