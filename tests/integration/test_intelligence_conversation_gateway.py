from uuid import uuid4

from fastapi.testclient import TestClient

from src.identity.domain.entities.user import User
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership, seed_tenant


def _client_for(container, user_id, tenant_id=TEST_TENANT_ID, role="ADMIN"):
    user = container._user_repository().find_by_id(user_id)
    if user is None:
        user = User(user_id, f"{uuid4().hex}@intelligence.test", "hash", role)
        container._user_repository().save(user)
    seed_membership(container, user.id, tenant_id=tenant_id, role=role)
    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=user.id, role=role, tenant_id=tenant_id,
    )
    client = TestClient(create_app(container))
    client.headers["Authorization"] = f"Bearer {token}"
    return client


def test_conversation_gateway_persists_user_message_and_is_idempotent():
    container = ApplicationContainer(database_path=":memory:")
    actor_id = uuid4()
    client = _client_for(container, actor_id)

    created = client.post(
        "/api/v1/intelligence/conversations",
        json={"title": "Pilotage de mon établissement"},
    )
    assert created.status_code == 201, created.text
    conversation_id = created.json()["id"]

    first = client.post(
        f"/api/v1/intelligence/conversations/{conversation_id}/messages",
        json={"content": "Explique-moi la différence entre architecture hexagonale et clean architecture."},
        headers={"Idempotency-Key": "message-001"},
    )
    second = client.post(
        f"/api/v1/intelligence/conversations/{conversation_id}/messages",
        json={"content": "Explique-moi la différence entre architecture hexagonale et clean architecture."},
        headers={"Idempotency-Key": "message-001"},
    )
    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    assert first.json()["message"]["id"] == second.json()["message"]["id"]
    assert first.json()["message"]["classification"] == "confidential"
    assert first.json()["assistant_response"] is None
    assert first.json()["processing_status"] == "consent_required"
    assert second.json()["processing_status"] == "consent_required"

    detail = client.get(f"/api/v1/intelligence/conversations/{conversation_id}")
    assert detail.status_code == 200
    assert len(detail.json()["messages"]) == 1
    assert detail.json()["messages"][0]["role"] == "user"

    listing = client.get("/api/v1/intelligence/conversations")
    assert listing.status_code == 200
    assert len(listing.json()["items"]) == 1
    with container._database.connect() as connection:
        audit_count = connection.execute(
            "SELECT COUNT(*) FROM intelligence_audit_events WHERE tenant_uid = ? AND actor_id = ?",
            (str(TEST_TENANT_ID), str(actor_id)),
        ).fetchone()[0]
    assert audit_count >= 5


def test_conversation_cannot_be_read_by_another_user_in_same_tenant():
    container = ApplicationContainer(database_path=":memory:")
    owner_client = _client_for(container, uuid4())
    created = owner_client.post("/api/v1/intelligence/conversations", json={})
    assert created.status_code == 201

    other_client = _client_for(container, uuid4())
    response = other_client.get(
        f"/api/v1/intelligence/conversations/{created.json()['id']}"
    )
    assert response.status_code == 404


def test_conversation_cannot_be_read_from_another_tenant():
    container = ApplicationContainer(database_path=":memory:")
    owner_id = uuid4()
    owner_client = _client_for(container, owner_id)
    created = owner_client.post("/api/v1/intelligence/conversations", json={})
    assert created.status_code == 201

    other_tenant = uuid4()
    seed_tenant(container, other_tenant)
    other_tenant_client = _client_for(
        container, uuid4(), tenant_id=other_tenant, role="ADMIN",
    )
    response = other_tenant_client.get(
        f"/api/v1/intelligence/conversations/{created.json()['id']}"
    )
    assert response.status_code == 404


def test_conversation_gateway_requires_authenticated_membership():
    container = ApplicationContainer(database_path=":memory:")
    client = TestClient(create_app(container))
    response = client.post("/api/v1/intelligence/conversations", json={})
    assert response.status_code in (401, 403)


def test_idempotency_key_cannot_be_reused_across_conversations():
    container = ApplicationContainer(database_path=":memory:")
    client = _client_for(container, uuid4())
    first = client.post("/api/v1/intelligence/conversations", json={})
    second = client.post("/api/v1/intelligence/conversations", json={})
    assert first.status_code == second.status_code == 201

    sent = client.post(
        f"/api/v1/intelligence/conversations/{first.json()['id']}/messages",
        json={"content": "Premier message"},
        headers={"Idempotency-Key": "same-key"},
    )
    conflict = client.post(
        f"/api/v1/intelligence/conversations/{second.json()['id']}/messages",
        json={"content": "Autre message"},
        headers={"Idempotency-Key": "same-key"},
    )
    assert sent.status_code == 201
    assert conflict.status_code == 409



def test_conversation_owner_can_delete_history_and_audit_is_retained():
    container = ApplicationContainer(database_path=":memory:")
    client = _client_for(container, uuid4())
    created = client.post("/api/v1/intelligence/conversations", json={})
    conversation_id = created.json()["id"]
    sent = client.post(
        f"/api/v1/intelligence/conversations/{conversation_id}/messages",
        json={"content": "Information à supprimer"},
    )
    assert sent.status_code == 201

    deleted = client.delete(f"/api/v1/intelligence/conversations/{conversation_id}")
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/intelligence/conversations/{conversation_id}").status_code == 404

    with container._database.connect() as connection:
        message_count = connection.execute(
            "SELECT COUNT(*) FROM intelligence_messages WHERE conversation_id = ?",
            (conversation_id,),
        ).fetchone()[0]
        delete_audit = connection.execute(
            "SELECT outcome FROM intelligence_audit_events WHERE action = 'conversation.delete' AND resource_id = ?",
            (conversation_id,),
        ).fetchone()
    assert message_count == 0
    assert delete_audit["outcome"] == "SUCCESS"


def test_conversation_creation_rate_limit_is_enforced():
    container = ApplicationContainer(database_path=":memory:")
    client = _client_for(container, uuid4())

    responses = [
        client.post("/api/v1/intelligence/conversations", json={})
        for _ in range(11)
    ]
    assert all(response.status_code == 201 for response in responses[:10])
    assert responses[10].status_code == 429
    assert int(responses[10].headers["retry-after"]) >= 1


def test_read_only_business_tool_catalog_and_execution_are_tenant_scoped():
    container = ApplicationContainer(database_path=":memory:")
    client = _client_for(container, uuid4(), role="ADMIN")

    catalog = client.get("/api/v1/intelligence/tools")
    assert catalog.status_code == 200, catalog.text
    names = {item["name"] for item in catalog.json()["items"]}
    assert "school.overview.read" in names
    assert "school.finance.summary.read" in names

    result = client.post(
        "/api/v1/intelligence/tools/school.overview.read/execute",
        json={"arguments": {}},
    )
    assert result.status_code == 200, result.text
    payload = result.json()
    assert payload["mode"] == "READ_ONLY"
    assert payload["tenant_uid"] == str(TEST_TENANT_ID)
    assert payload["source"] == "academic.application.GetDirectionDashboard"

    denied = client.post(
        "/api/v1/intelligence/tools/school.overview.read/execute",
        json={"arguments": {"tenant_uid": str(uuid4())}},
    )
    assert denied.status_code == 422


def test_external_ai_consent_is_tenant_scoped_and_admin_only():
    container = ApplicationContainer(database_path=":memory:")
    admin = _client_for(container, uuid4(), role="ADMIN")
    other_tenant = uuid4()
    seed_tenant(container, other_tenant)
    other_admin = _client_for(container, uuid4(), tenant_id=other_tenant, role="ADMIN")

    initial = admin.get("/api/v1/intelligence/settings/external-ai-consent")
    assert initial.status_code == 200
    assert initial.json()["external_ai_consent"] is False
    assert initial.json()["can_manage"] is True

    enabled = admin.put(
        "/api/v1/intelligence/settings/external-ai-consent",
        json={"enabled": True},
    )
    assert enabled.status_code == 200, enabled.text
    assert enabled.json()["external_ai_consent"] is True

    isolated = other_admin.get("/api/v1/intelligence/settings/external-ai-consent")
    assert isolated.json()["external_ai_consent"] is False


def test_only_admin_can_change_external_ai_consent():
    container = ApplicationContainer(database_path=":memory:")
    direction = _client_for(container, uuid4(), role="DIRECTION")
    response = direction.put(
        "/api/v1/intelligence/settings/external-ai-consent",
        json={"enabled": True},
    )
    assert response.status_code == 403


def test_confidential_message_is_not_sent_to_provider_without_tenant_consent():
    container = ApplicationContainer(database_path=":memory:")
    client = _client_for(container, uuid4(), role="ADMIN")
    created = client.post("/api/v1/intelligence/conversations", json={})
    response = client.post(
        f"/api/v1/intelligence/conversations/{created.json()['id']}/messages",
        json={"content": "Bonjour, peux-tu m'aider ?"},
    )
    assert response.status_code == 201, response.text
    assert response.json()["processing_status"] == "consent_required"
    assert response.json()["assistant_response"] is None
    detail = client.get(f"/api/v1/intelligence/conversations/{created.json()['id']}")
    assert [item["role"] for item in detail.json()["messages"]] == ["user"]


def test_model_gateway_reply_is_persisted_after_explicit_tenant_consent(monkeypatch):
    class FakeProvider:
        def generate_json(self, prompt, provider=None):
            assert "Tu es l'assistant EduNova" in prompt
            return {"answer": "Voici une réponse de test."}

    monkeypatch.setattr(
        "src.presentation.api.routes.intelligence.OpenAICompatibleChatClient",
        lambda: FakeProvider(),
    )
    container = ApplicationContainer(database_path=":memory:")
    client = _client_for(container, uuid4(), role="ADMIN")
    consent = client.put(
        "/api/v1/intelligence/settings/external-ai-consent",
        json={"enabled": True},
    )
    assert consent.status_code == 200

    created = client.post("/api/v1/intelligence/conversations", json={})
    response = client.post(
        f"/api/v1/intelligence/conversations/{created.json()['id']}/messages",
        json={"content": "Bonjour, peux-tu m'aider ?"},
    )
    assert response.status_code == 201, response.text
    assert response.json()["processing_status"] == "completed"
    assert response.json()["assistant_response"]["content"] == "Voici une réponse de test."

    detail = client.get(f"/api/v1/intelligence/conversations/{created.json()['id']}")
    assert [item["role"] for item in detail.json()["messages"]] == ["user", "assistant"]


def test_restricted_message_is_classified_and_never_sent_even_with_consent(monkeypatch):
    class ForbiddenProvider:
        def generate_json(self, prompt, provider=None):
            raise AssertionError("Aucun appel externe ne doit être effectué.")

    monkeypatch.setattr(
        "src.presentation.api.routes.intelligence.OpenAICompatibleChatClient",
        lambda: ForbiddenProvider(),
    )
    container = ApplicationContainer(database_path=":memory:")
    client = _client_for(container, uuid4(), role="ADMIN")
    client.put("/api/v1/intelligence/settings/external-ai-consent", json={"enabled": True})
    created = client.post("/api/v1/intelligence/conversations", json={})
    response = client.post(
        f"/api/v1/intelligence/conversations/{created.json()['id']}/messages",
        json={"content": "Voici mon mot de passe : secret-123"},
    )
    assert response.status_code == 201, response.text
    assert response.json()["processing_status"] == "restricted_data_blocked"
    assert response.json()["message"]["classification"] == "restricted"


def test_school_overview_question_uses_authorized_read_only_tool_before_model(monkeypatch):
    class FakeProvider:
        def generate_json(self, prompt, provider=None):
            assert "active_students" in prompt
            assert "GetDirectionDashboard" in prompt
            return {"answer": "Les indicateurs de l'établissement sont disponibles."}

    monkeypatch.setattr(
        "src.presentation.api.routes.intelligence.OpenAICompatibleChatClient",
        lambda: FakeProvider(),
    )
    container = ApplicationContainer(database_path=":memory:")
    client = _client_for(container, uuid4(), role="ADMIN")
    client.put("/api/v1/intelligence/settings/external-ai-consent", json={"enabled": True})
    created = client.post("/api/v1/intelligence/conversations", json={})
    response = client.post(
        f"/api/v1/intelligence/conversations/{created.json()['id']}/messages",
        json={"content": "Combien d'élèves sont inscrits ?"},
    )
    assert response.status_code == 201, response.text
    assert response.json()["processing_status"] == "completed"
    assert response.json()["assistant_response"]["content"] == (
        "Les indicateurs de l'établissement sont disponibles."
    )


def test_internal_read_only_tool_works_without_external_ai_consent():
    container = ApplicationContainer(database_path=":memory:")
    client = _client_for(container, uuid4(), role="ADMIN")
    created = client.post("/api/v1/intelligence/conversations", json={})
    assert created.status_code == 201, created.text

    response = client.post(
        f"/api/v1/intelligence/conversations/{created.json()['id']}/messages",
        json={"content": "Combien d'élèves inscrits dans mon établissement ?"},
    )
    assert response.status_code == 201, response.text
    payload = response.json()
    assert payload["processing_status"] == "internal_tool_completed"
    assert payload["provider_mode"] == "INTERNAL_READ_ONLY"
    assert payload["tool_execution"]["name"] == "school.overview.read"
    assert payload["assistant_response"] is not None
    assert "Aucun fournisseur IA externe n'a été contacté" in payload["assistant_response"]["content"]

    consent = client.get("/api/v1/intelligence/settings/external-ai-consent")
    assert consent.status_code == 200
    assert consent.json()["external_ai_consent"] is False


def test_internal_tool_result_survives_unavailable_external_provider():
    container = ApplicationContainer(database_path=":memory:")
    client = _client_for(container, uuid4(), role="ADMIN")
    enabled = client.put(
        "/api/v1/intelligence/settings/external-ai-consent",
        json={"enabled": True},
    )
    assert enabled.status_code == 200
    created = client.post("/api/v1/intelligence/conversations", json={})
    response = client.post(
        f"/api/v1/intelligence/conversations/{created.json()['id']}/messages",
        json={"content": "Quel est le nombre d'élèves inscrits ?"},
    )
    assert response.status_code == 201, response.text
    payload = response.json()
    assert payload["processing_status"] == "internal_tool_completed"
    assert payload["provider_mode"] == "INTERNAL_READ_ONLY_FALLBACK"
    assert payload["assistant_response"] is not None
    assert "modèle IA externe est indisponible" in payload["assistant_response"]["content"]


def test_agent_runtime_executes_full_read_only_report_without_external_consent():
    container = ApplicationContainer(database_path=":memory:")
    client = _client_for(container, uuid4(), role="ADMIN")
    created = client.post("/api/v1/intelligence/conversations", json={})
    response = client.post(
        f"/api/v1/intelligence/conversations/{created.json()['id']}/messages",
        json={"content": "Prépare-moi un bilan complet de mon établissement."},
    )
    assert response.status_code == 201, response.text
    payload = response.json()
    assert payload["processing_status"] == "internal_tool_completed"
    assert payload["tool_execution"]["intent"] == "SCHOOL_FULL_OVERVIEW"
    assert payload["tool_execution"]["status"] == "COMPLETED"
    assert len(payload["tool_execution"]["steps"]) == 6
    assert all(step["status"] == "SUCCESS" for step in payload["tool_execution"]["steps"])
    assert payload["assistant_response"] is not None
    assert payload["provider_mode"] == "INTERNAL_READ_ONLY"
