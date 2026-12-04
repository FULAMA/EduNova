from uuid import uuid4

from fastapi.testclient import TestClient

from src.identity.domain.entities.user import User
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership


def test_platform_admin_can_create_tenant_and_receive_safe_credentials_response():
    container = ApplicationContainer(database_path=":memory:")
    platform_admin = User(
        uuid4(),
        "platform-admin@edunova.test",
        "hashed-password",
        "ADMIN",
    )
    container._user_repository().save(platform_admin)
    seed_membership(
        container,
        platform_admin.id,
        tenant_id=TEST_TENANT_ID,
        role="ADMIN",
    )

    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=platform_admin.id,
        role="ADMIN",
        tenant_id=TEST_TENANT_ID,
    )
    client = TestClient(create_app(container))
    client.headers.update({"Authorization": f"Bearer {token}"})

    response = client.post(
        "/platform/tenants",
        json={
            "school_name": "Collège EduNova Test",
            "admin_name": "Directrice Test",
            "email": "admin.creation@edunova.test",
            "password": "Password123!",
        },
    )

    assert response.status_code == 201, response.text
    payload = response.json()
    assert payload["tenant_name"] == "Collège EduNova Test"
    assert payload["tenant_slug"]
    assert payload["tenant_id"]
    assert payload["role"] == "ADMIN"
    assert "password" not in payload
    assert "password_hash" not in payload
