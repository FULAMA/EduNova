from uuid import uuid4

from fastapi.testclient import TestClient

from src.identity.domain.entities.user import User
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership


def _client_for(container, user_id):
    user = container._user_repository().find_by_id(user_id)
    if user is None:
        user = User(user_id, f"{uuid4().hex}@memory.test", "hash", "ADMIN")
        container._user_repository().save(user)
    seed_membership(container, user.id, tenant_id=TEST_TENANT_ID, role="ADMIN")
    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=user.id, role="ADMIN", tenant_id=TEST_TENANT_ID,
    )
    client = TestClient(create_app(container))
    client.headers["Authorization"] = f"Bearer {token}"
    return client


def test_actor_memory_is_private_and_explicitly_saved():
    container = ApplicationContainer(database_path=":memory:")
    owner = _client_for(container, uuid4())
    created = owner.post("/api/v1/intelligence/memories", json={
        "memory_key": "preferences.learning",
        "content": "Je préfère les explications progressives avec un exemple concret.",
    })
    assert created.status_code == 201, created.text
    memory = created.json()
    assert memory["classification"] == "confidential"
    assert memory["memory_key"] == "preferences.learning"

    listing = owner.get("/api/v1/intelligence/memories")
    assert listing.status_code == 200
    assert listing.json()["scope"] == "PRIVATE_TO_ACTOR_AND_TENANT"
    assert listing.json()["external_sharing"] is False
    assert len(listing.json()["items"]) == 1

    other = _client_for(container, uuid4())
    other_listing = other.get("/api/v1/intelligence/memories")
    assert other_listing.status_code == 200
    assert other_listing.json()["items"] == []


def test_actor_memory_update_is_upsert_and_delete_is_owner_scoped():
    container = ApplicationContainer(database_path=":memory:")
    owner = _client_for(container, uuid4())
    first = owner.post("/api/v1/intelligence/memories", json={
        "memory_key": "preferences.language", "content": "Répondre en français.",
    })
    second = owner.post("/api/v1/intelligence/memories", json={
        "memory_key": "preferences.language", "content": "Répondre en français professionnel.",
    })
    assert first.status_code == second.status_code == 201
    assert first.json()["id"] == second.json()["id"]

    other = _client_for(container, uuid4())
    denied = other.delete(f"/api/v1/intelligence/memories/{first.json()['id']}")
    assert denied.status_code == 404

    deleted = owner.delete(f"/api/v1/intelligence/memories/{first.json()['id']}")
    assert deleted.status_code == 204
    assert owner.get("/api/v1/intelligence/memories").json()["items"] == []


def test_actor_memory_rejects_restricted_content_and_invalid_keys():
    container = ApplicationContainer(database_path=":memory:")
    client = _client_for(container, uuid4())
    restricted = client.post("/api/v1/intelligence/memories", json={
        "memory_key": "preferences.secret",
        "content": "Mon mot de passe est secret.",
    })
    assert restricted.status_code == 422

    invalid_key = client.post("/api/v1/intelligence/memories", json={
        "memory_key": "x", "content": "Contenu ordinaire.",
    })
    assert invalid_key.status_code == 422


def test_actor_memory_upsert_resets_ninety_day_retention():
    container = ApplicationContainer(database_path=":memory:")
    client = _client_for(container, uuid4())
    saved = client.post("/api/v1/intelligence/memories", json={
        "memory_key": "workstyle.focus", "content": "Privilégier la sécurité.",
    })
    assert saved.status_code == 201
    from datetime import datetime, timezone
    expires = datetime.fromisoformat(saved.json()["expires_at"])
    remaining_days = (expires - datetime.now(timezone.utc)).total_seconds() / 86400
    assert 89.9 <= remaining_days <= 90.1
