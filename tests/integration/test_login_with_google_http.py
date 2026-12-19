from fastapi.testclient import TestClient

from src.identity.application.use_cases.login_user import LoginUserResponse, TenantOptionDto
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from tests.support.tenant import TEST_TENANT_ID


class FakeGoogleLogin:
    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error

    def execute(self, request):
        if self.error:
            raise ValueError(self.error)
        return self.result


def build_client(use_case):
    container = ApplicationContainer(database_path=":memory:")
    return TestClient(
        create_app(
            container=container,
            login_with_google_use_case=use_case,
        )
    )


def test_google_login_returns_edunova_session_tokens():
    client = build_client(
        FakeGoogleLogin(
            result=LoginUserResponse(
                authenticated=True,
                two_factor_required=False,
                two_factor_token=None,
                access_token="access-token",
                refresh_token="refresh-token",
            )
        )
    )

    response = client.post(
        "/auth/google",
        json={
            "id_token": "google-id-token",
            "tenant_id": str(TEST_TENANT_ID),
            "nonce": "test-google-nonce",
        },
    )

    assert response.status_code == 200
    assert response.json()["access_token"] == "access-token"



def test_google_login_returns_tenant_selection_for_multi_tenant_identity():
    tenant_a = TEST_TENANT_ID
    tenant_b = TEST_TENANT_ID.__class__("22222222-2222-4222-8222-222222222222")
    client = build_client(
        FakeGoogleLogin(
            result=LoginUserResponse(
                authenticated=False,
                two_factor_required=False,
                two_factor_token=None,
                access_token=None,
                refresh_token=None,
                email="multi@example.com",
                tenant_selection_required=True,
                tenant_selection_token="short-lived-selection-token",
                available_tenants=(
                    TenantOptionDto(tenant_a, "Ecole A", "ecole-a", "STUDENT"),
                    TenantOptionDto(tenant_b, "Ecole B", "ecole-b", "PARENT"),
                ),
            )
        )
    )

    response = client.post(
        "/auth/google",
        json={"id_token": "google-id-token", "nonce": "test-google-nonce"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["tenant_selection_required"] is True
    assert body["tenant_selection_token"] == "short-lived-selection-token"
    assert body["access_token"] is None
    assert body["refresh_token"] is None
    assert [item["tenant_slug"] for item in body["available_tenants"]] == [
        "ecole-a",
        "ecole-b",
    ]


def test_google_login_does_not_disclose_unknown_account_details():
    client = build_client(FakeGoogleLogin(error="Identifiants invalides."))

    response = client.post(
        "/auth/google",
        json={
            "id_token": "google-id-token",
            "tenant_id": str(TEST_TENANT_ID),
            "nonce": "test-google-nonce",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Authentification Google refusee."


def test_google_login_is_rate_limited_per_client_ip():
    client = build_client(
        FakeGoogleLogin(
            result=LoginUserResponse(
                authenticated=True,
                two_factor_required=False,
                two_factor_token=None,
                access_token="access-token",
                refresh_token="refresh-token",
            )
        )
    )
    payload = {
        "id_token": "google-id-token",
        "tenant_id": str(TEST_TENANT_ID),
        "nonce": "test-google-nonce",
    }

    for _ in range(15):
        response = client.post("/auth/google", json=payload)
        assert response.status_code == 200, response.text

    limited = client.post("/auth/google", json=payload)
    assert limited.status_code == 429
    assert limited.headers.get("Retry-After")
