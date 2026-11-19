from fastapi.testclient import TestClient

from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer


def create_test_client():
    container = ApplicationContainer(
        database_path=":memory:"
    )

    app = create_app(container)

    return TestClient(app), container


def test_public_student_registration_requires_school_invitation():
    client, container = create_test_client()

    response = client.post(
        "/auth/register",
        json={
            "email": "student@edunova.com",
            "password": "EduNova@2026",
        },
    )

    assert response.status_code == 403
    assert "invitation" in response.json()["detail"]
    assert container._user_repository().find_by_email("student@edunova.com") is None


def test_register_user_http_duplicate_email():
    client, _ = create_test_client()

    payload = {
        "email": "admin@edunova.com",
        "password": "EduNova@2026",
    }

    first_response = client.post(
        "/auth/register",
        json=payload,
    )

    second_response = client.post(
        "/auth/register",
        json=payload,
    )

    assert first_response.status_code == 403
    assert second_response.status_code == 403


def test_register_user_http_rejects_short_password():
    client, _ = create_test_client()

    response = client.post(
        "/auth/register",
        json={
            "email": "admin@edunova.com",
            "password": "123",
        },
    )

    assert response.status_code == 422


def test_register_user_http_rejects_privileged_role_in_public_payload():
    client, _ = create_test_client()

    response = client.post(
        "/auth/register",
        json={
            "email": "attacker@edunova.com",
            "password": "EduNova@2026",
            "role": "ADMIN",
        },
    )

    assert response.status_code == 422
