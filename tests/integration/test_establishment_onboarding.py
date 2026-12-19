from uuid import UUID

import pytest

from src.identity.application.use_cases.register_establishment import RegisterEstablishment
from src.infrastructure.repositories.sqlite_school_profile_repository import SQLiteSchoolProfileRepository
from src.presentation.api.dependencies import get_register_establishment_use_case


@pytest.fixture
def onboarding_client(api_client, application_container):
    # Do not send welcome messages from an automated run.
    use_case = RegisterEstablishment(
        application_container._establishment_provisioning_unit_of_work(),
        application_container._tenant_repository(),
        application_container._user_repository(),
        application_container._password_hasher(),
    )
    api_client.app.dependency_overrides[get_register_establishment_use_case] = lambda: use_case
    yield api_client
    api_client.app.dependency_overrides.pop(get_register_establishment_use_case, None)


def test_new_establishment_has_its_name_and_default_branding(onboarding_client, memory_database):
    response = onboarding_client.post("/auth/register-establishment", json={
        "school_name": "École des Lilas",
        "admin_name": "Marie Kabeya",
        "email": "marie@example.test",
        "password": "Exemple12345",
    })
    assert response.status_code == 201, response.text
    result = response.json()
    assert result["tenant_name"] == "École des Lilas"
    assert result["tenant_slug"] == "ecole-des-lilas"
    profile = SQLiteSchoolProfileRepository(memory_database).find_by_tenant(UUID(result["tenant_id"]))
    assert profile is not None
    assert profile.legal_name == "École des Lilas"
    assert profile.display_name == "École des Lilas"


def test_same_school_names_receive_distinct_usable_identifiers(onboarding_client):
    payload = {
        "school_name": "École " + "a" * 190,
        "admin_name": "Marie Kabeya",
        "email": "marie@example.test",
        "password": "Exemple12345",
    }
    first = onboarding_client.post("/auth/register-establishment", json=payload)
    second = onboarding_client.post(
        "/auth/register-establishment", json={**payload, "email": "paul@example.test"}
    )
    assert first.status_code == second.status_code == 201, (first.text, second.text)
    assert first.json()["tenant_id"] != second.json()["tenant_id"]
    first_slug, second_slug = first.json()["tenant_slug"], second.json()["tenant_slug"]
    assert first_slug != second_slug
    assert len(first_slug) <= 80 and len(second_slug) <= 80
    assert "--" not in first_slug and "--" not in second_slug


@pytest.mark.parametrize(("field", "value"), [
    ("school_name", " A "),
    ("admin_name", " A "),
    ("email", "nom@@ecole.test"),
    ("email", "nom@ecole"),
    ("password", "court"),
])
def test_invalid_registration_fields_are_reported(onboarding_client, field, value):
    payload = {
        "school_name": "École des Lilas",
        "admin_name": "Marie Kabeya",
        "email": "marie@example.test",
        "password": "Exemple12345",
    }
    response = onboarding_client.post("/auth/register-establishment", json={**payload, field: value})
    assert response.status_code in (400, 422), response.text
