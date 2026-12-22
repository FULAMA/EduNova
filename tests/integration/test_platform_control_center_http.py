import json
from datetime import datetime, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

from src.identity.domain.entities.user import User
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership, seed_tenant
from src.academic.domain.events.subject_result_added import SubjectResultAdded
from src.infrastructure.events.sqlite_outbox_repository import SQLiteOutboxRepository


def _client(monkeypatch, *, platform_owner: bool):
    container = ApplicationContainer(database_path=":memory:")
    user = User(uuid4(), f"platform-{uuid4().hex[:8]}@test.local", "hashed-password", "ADMIN", two_factor_enabled=True)
    container._user_repository().save(user)
    seed_membership(container, user.id, tenant_id=TEST_TENANT_ID, role="ADMIN")
    if platform_owner:
        monkeypatch.setenv("EDUNOVA_PLATFORM_ADMIN_USER_IDS", str(user.id))
    else:
        monkeypatch.setenv("EDUNOVA_PLATFORM_ADMIN_USER_IDS", str(uuid4()))
    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=user.id, role="ADMIN", tenant_id=TEST_TENANT_ID,
    )
    client = TestClient(create_app(container))
    client.headers.update({"Authorization": f"Bearer {token}"})
    return client, container, user


def test_school_admin_cannot_access_platform_control_center(monkeypatch):
    client, _, _ = _client(monkeypatch, platform_owner=False)
    response = client.get("/platform-control/overview")
    assert response.status_code == 403
    assert client.get("/platform-control/integration-events").status_code == 403


def test_platform_owner_can_create_plan_and_assign_subscription(monkeypatch):
    client, container, _ = _client(monkeypatch, platform_owner=True)
    plan = client.post("/platform-control/plans", json={
        "code": "STARTER", "name": "Starter", "description": "Test",
        "amount_minor": 1200, "currency": "USD", "billing_interval": "MONTHLY",
        "trial_days": 14,
    })
    assert plan.status_code == 201, plan.text
    subscription = client.post("/platform-control/subscriptions", json={
        "tenant_id": str(TEST_TENANT_ID), "plan_id": plan.json()["id"],
        "status": "TRIAL", "starts_at": datetime.now(timezone.utc).isoformat(),
    })
    assert subscription.status_code == 201, subscription.text
    overview = client.get("/platform-control/overview")
    assert overview.status_code == 200
    assert overview.json()["subscriptions"]["TRIAL"] == 1
    with container._database.connect() as connection:
        audit_count = connection.execute("SELECT COUNT(*) FROM platform_audit_log").fetchone()[0]
    assert audit_count == 2


def test_platform_owner_can_record_and_resolve_incident(monkeypatch):
    client, _, _ = _client(monkeypatch, platform_owner=True)
    incident = client.post("/platform-control/incidents", json={
        "tenant_id": str(TEST_TENANT_ID), "source": "API", "severity": "HIGH",
        "title": "API latency elevated", "fingerprint": "api-latency-tenant-a",
    })
    assert incident.status_code == 201, incident.text
    resolved = client.post(f"/platform-control/incidents/{incident.json()['id']}/resolve")
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "RESOLVED"


def test_platform_owner_can_inspect_and_replay_dead_letter_event_with_audit(monkeypatch):
    client, container, owner = _client(monkeypatch, platform_owner=True)
    event = SubjectResultAdded.create(
        occurred_at=datetime.now(timezone.utc),
        tenant_id=TEST_TENANT_ID,
        student_id=uuid4(),
        academic_period_id=uuid4(),
        subject_id=uuid4(),
        average=12.5,
        coefficient=2.0,
        record_version=3,
    )
    with container._database.connect() as connection:
        SQLiteOutboxRepository.enqueue(connection, event)
        connection.execute(
            """
            UPDATE integration_outbox
            SET status='DEAD', attempt_count=4, last_error='RuntimeError'
            WHERE event_id=?
            """,
            (str(event.event_id),),
        )

    overview = client.get("/platform-control/integration-events/overview")
    assert overview.status_code == 200
    assert overview.json()["counts"]["DEAD"] == 1

    listed = client.get(
        "/platform-control/integration-events",
        params={"status": "DEAD", "tenant_uid": str(TEST_TENANT_ID)},
    )
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    item = listed.json()["items"][0]
    assert item["event_id"] == str(event.event_id)
    assert item["tenant_uid"] == str(TEST_TENANT_ID)
    assert "payload_json" not in item

    replay = client.post(
        f"/platform-control/integration-events/{event.event_id}/retry",
        json={"reason": "Consommateur réparé après analyse"},
    )
    assert replay.status_code == 200, replay.text
    assert replay.json()["status"] == "PENDING"
    assert replay.json()["previous_attempts"] == 4
    with container._database.connect() as connection:
        row = connection.execute(
            "SELECT status,attempt_count,last_error,payload_json FROM integration_outbox WHERE event_id=?",
            (str(event.event_id),),
        ).fetchone()
        audit = connection.execute(
            "SELECT action,details_json FROM platform_audit_log WHERE resource_id=?",
            (str(event.event_id),),
        ).fetchone()
    assert row["status"] == "PENDING"
    assert row["attempt_count"] == 0
    assert row["last_error"] is None
    assert str(event.student_id) in row["payload_json"]
    assert audit["action"] == "INTEGRATION_EVENT_REPLAY_REQUESTED"
    audit_details = json.loads(audit["details_json"])
    assert audit_details["tenant_uid"] == str(TEST_TENANT_ID)
    assert audit_details["reason"] == "Consommateur réparé après analyse"

    repeated = client.post(
        f"/platform-control/integration-events/{event.event_id}/retry",
        json={"reason": "Nouvelle tentative"},
    )
    assert repeated.status_code == 409


def test_platform_owner_can_see_events_without_consumers(monkeypatch):
    client, container, _ = _client(monkeypatch, platform_owner=True)
    event = SubjectResultAdded.create(
        occurred_at=datetime.now(timezone.utc), tenant_id=TEST_TENANT_ID,
        student_id=uuid4(), academic_period_id=uuid4(), subject_id=uuid4(),
        average=12.5, coefficient=2.0, record_version=3,
    )
    with container._database.connect() as connection:
        SQLiteOutboxRepository.enqueue(connection, event)

    assert container.dispatch_integration_events() == 1
    overview = client.get("/platform-control/integration-events/overview")
    assert overview.status_code == 200
    assert overview.json()["counts"]["NO_CONSUMER"] == 1
    assert overview.json()["oldest_unconsumed_at"] is not None
    listed = client.get(
        "/platform-control/integration-events",
        params={"status": "NO_CONSUMER"},
    )
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert listed.json()["items"][0]["last_error"].startswith(
        "Aucun consommateur activé"
    )


def test_platform_owner_can_schedule_maintenance(monkeypatch):
    client, _, _ = _client(monkeypatch, platform_owner=True)
    response = client.post("/platform-control/maintenance", json={
        "title": "Maintenance base", "description": "Mise à jour contrôlée",
        "starts_at": "2027-01-01T01:00:00+00:00",
        "ends_at": "2027-01-01T02:00:00+00:00",
    })
    assert response.status_code == 201, response.text
    assert client.get("/platform-control/maintenance").json()["items"][0]["status"] == "SCHEDULED"


def test_platform_owner_allowlist_must_be_configured(monkeypatch):
    client, _, _ = _client(monkeypatch, platform_owner=False)
    monkeypatch.delenv("EDUNOVA_PLATFORM_ADMIN_USER_IDS", raising=False)
    response = client.get("/platform-control/overview")
    assert response.status_code == 503

def test_incident_fingerprint_deduplication_is_tenant_scoped(monkeypatch):
    client, container, _ = _client(monkeypatch, platform_owner=True)
    other_tenant = uuid4()
    seed_tenant(container, other_tenant)
    payload = {
        "source": "API", "severity": "HIGH",
        "title": "Same endpoint failure", "fingerprint": "same-fingerprint-123",
    }
    first = client.post("/platform-control/incidents", json={**payload, "tenant_id": str(TEST_TENANT_ID)})
    second = client.post("/platform-control/incidents", json={**payload, "tenant_id": str(other_tenant)})
    repeated = client.post("/platform-control/incidents", json={**payload, "tenant_id": str(TEST_TENANT_ID)})
    assert first.status_code == second.status_code == repeated.status_code == 201
    assert first.json()["id"] != second.json()["id"]
    assert repeated.json()["id"] == first.json()["id"]
    assert repeated.json()["deduplicated"] is True


def test_platform_owner_can_suspend_subscription_with_audited_reason(monkeypatch):
    client, container, _ = _client(monkeypatch, platform_owner=True)
    plan = client.post("/platform-control/plans", json={
        "code": "OPS", "name": "Operations", "amount_minor": 0,
        "currency": "USD", "billing_interval": "MONTHLY", "trial_days": 0,
    }).json()
    subscription = client.post("/platform-control/subscriptions", json={
        "tenant_id": str(TEST_TENANT_ID), "plan_id": plan["id"],
        "status": "ACTIVE", "starts_at": datetime.now(timezone.utc).isoformat(),
    }).json()
    changed = client.post(
        f"/platform-control/subscriptions/{subscription['id']}/status",
        json={"status": "SUSPENDED", "reason": "Facture échue après relance"},
    )
    assert changed.status_code == 200
    assert changed.json()["status"] == "SUSPENDED"
    with container._database.connect() as connection:
        audit = connection.execute(
            "SELECT action,details_json FROM platform_audit_log ORDER BY created_at DESC LIMIT 1"
        ).fetchone()
    assert audit["action"] == "SUBSCRIPTION_STATUS_CHANGED"
    assert "reason" in audit["details_json"]


def test_platform_control_requires_two_factor_even_for_allowlisted_owner(monkeypatch):
    container = ApplicationContainer(database_path=":memory:")
    user = User(uuid4(), f"no-mfa-{uuid4().hex[:8]}@test.local", "hashed-password", "ADMIN")
    container._user_repository().save(user)
    seed_membership(container, user.id, tenant_id=TEST_TENANT_ID, role="ADMIN")
    monkeypatch.setenv("EDUNOVA_PLATFORM_ADMIN_USER_IDS", str(user.id))
    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=user.id, role="ADMIN", tenant_id=TEST_TENANT_ID,
    )
    client = TestClient(create_app(container))
    client.headers.update({"Authorization": f"Bearer {token}"})
    assert client.get("/platform-control/overview").status_code == 403


def test_platform_audit_log_is_append_only(monkeypatch):
    client, container, _ = _client(monkeypatch, platform_owner=True)
    created = client.post("/platform-control/plans", json={
        "code": "AUDIT", "name": "Audit plan", "amount_minor": 0,
        "currency": "USD", "billing_interval": "MONTHLY", "trial_days": 0,
    })
    assert created.status_code == 201
    with container._database.connect() as connection:
        audit_id = connection.execute("SELECT id FROM platform_audit_log LIMIT 1").fetchone()["id"]
        try:
            connection.execute("UPDATE platform_audit_log SET action='TAMPERED' WHERE id=?", (audit_id,))
            assert False, "Audit updates must be rejected by SQLite."
        except Exception as exc:
            assert "append-only" in str(exc)
        try:
            connection.execute("DELETE FROM platform_audit_log WHERE id=?", (audit_id,))
            assert False, "Audit deletes must be rejected by SQLite."
        except Exception as exc:
            assert "append-only" in str(exc)


def test_maintenance_requires_timezone_aware_dates(monkeypatch):
    client, _, _ = _client(monkeypatch, platform_owner=True)
    response = client.post("/platform-control/maintenance", json={
        "title": "Timezone validation",
        "starts_at": "2027-01-01T01:00:00",
        "ends_at": "2027-01-01T02:00:00",
    })
    assert response.status_code == 422

def test_unhandled_api_exceptions_are_recorded_without_leaking_exception_details(monkeypatch):
    client, container, _ = _client(monkeypatch, platform_owner=True)
    headers = dict(client.headers)
    client = TestClient(client.app, raise_server_exceptions=False)
    client.headers.update(headers)
    client.app.add_api_route("/_test/unhandled", lambda: 1 / 0, methods=["GET"])

    first = client.get("/_test/unhandled")
    second = client.get("/_test/unhandled")

    assert first.status_code == second.status_code == 500
    assert first.json()["incident_id"] == second.json()["incident_id"]
    assert "division by zero" not in first.text
    with container._database.connect() as connection:
        incident = connection.execute(
            "SELECT tenant_id,source,severity,title,occurrence_count FROM platform_incidents WHERE id=?",
            (first.json()["incident_id"],),
        ).fetchone()
    assert incident["tenant_id"] == str(TEST_TENANT_ID)
    assert incident["source"] == "API"
    assert incident["severity"] == "HIGH"
    assert "ZeroDivisionError" in incident["title"]
    assert incident["occurrence_count"] == 2
