from typing import Any
from uuid import uuid4

from fastapi.testclient import TestClient

from src.academic.application.services import wikiversity_resource_search as resource_search_module
from src.academic.application.services.wikiversity_resource_search import (
    AcademicResourcesUnavailable,
    WikiversityResourceSearch,
)
from src.identity.domain.entities.user import User
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership


class _FakeResponse:
    def __init__(self, payload: Any, status_code: int = 200) -> None:
        self.payload = payload
        self.status_code = status_code

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise resource_search_module.httpx.HTTPStatusError(
                "upstream error",
                request=resource_search_module.httpx.Request("GET", "https://example.test"),
                response=resource_search_module.httpx.Response(self.status_code),
            )

    def json(self) -> Any:
        return self.payload


def test_wikiversity_search_returns_attributed_results_and_strips_html(monkeypatch) -> None:
    captured: dict[str, Any] = {}

    def fake_get(url: str, *, params: dict[str, Any], headers: dict[str, str], timeout: float):
        captured.update({"url": url, "params": params, "headers": headers, "timeout": timeout})
        return _FakeResponse({
            "query": {"search": [{
                "title": "Cours de mathématiques",
                "pageid": 42,
                "snippet": "<span class=\"searchmatch\">Mathématiques</span> &amp; sciences",
            }]},
        })

    monkeypatch.setattr(resource_search_module.httpx, "get", fake_get)

    result = WikiversityResourceSearch().search("  mathématiques   ", limit=6)

    assert result["query"] == "mathématiques"
    assert result["source"] == "Wikiversité"
    assert result["license_url"] == "https://creativecommons.org/licenses/by-sa/3.0/deed.fr"
    assert result["resources"] == [{
        "title": "Cours de mathématiques",
        "url": "https://fr.wikiversity.org/wiki/Cours_de_math%C3%A9matiques",
        "excerpt": "Mathématiques & sciences",
    }]
    assert captured["params"]["srnamespace"] == 0
    assert captured["params"]["srlimit"] == 6
    assert captured["params"]["maxlag"] == 5
    assert "EduNova" in captured["headers"]["User-Agent"]
    assert captured["timeout"] == 5.0


def test_wikiversity_search_rejects_bad_query_before_calling_upstream(monkeypatch) -> None:
    called = False

    def fail_if_called(*args, **kwargs):
        nonlocal called
        called = True
        raise AssertionError("The upstream should not be called")

    monkeypatch.setattr(resource_search_module.httpx, "get", fail_if_called)

    try:
        WikiversityResourceSearch().search(" ")
    except ValueError:
        pass
    else:
        raise AssertionError("An empty search phrase should be rejected")

    assert not called


def test_wikiversity_search_maps_upstream_failure_to_unavailable(monkeypatch) -> None:
    monkeypatch.setattr(
        resource_search_module.httpx,
        "get",
        lambda *args, **kwargs: _FakeResponse({}, status_code=503),
    )

    try:
        WikiversityResourceSearch().search("biologie")
    except AcademicResourcesUnavailable:
        pass
    else:
        raise AssertionError("An upstream failure should be reported as unavailable")


def _client_for(container: ApplicationContainer, user: User) -> TestClient:
    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=user.id,
        role=user.role,
        tenant_id=TEST_TENANT_ID,
    )
    client = TestClient(create_app(container))
    client.headers["Authorization"] = f"Bearer {token}"
    return client


def test_academic_resources_endpoint_is_student_only_and_calls_search_service() -> None:
    container = ApplicationContainer(database_path=":memory:")
    student = User(uuid4(), "resources-student@example.test", "hash", "STUDENT")
    teacher = User(uuid4(), "resources-teacher@example.test", "hash", "TEACHER")
    for user, role in ((student, "STUDENT"), (teacher, "TEACHER")):
        container._user_repository().save(user)
        seed_membership(container, user.id, role=role)

    student_client = _client_for(container, student)
    class SearchStub:
        def search(self, query: str) -> dict[str, Any]:
            return {
            "query": query,
            "source": "Wikiversité",
            "source_url": "https://fr.wikiversity.org/",
            "license_name": "CC BY-SA 3.0",
            "license_url": "https://creativecommons.org/licenses/by-sa/3.0/deed.fr",
            "resources": [{
                "title": "Leçon de biologie",
                "url": "https://fr.wikiversity.org/wiki/Le%C3%A7on_de_biologie",
                "excerpt": "Une leçon ouverte.",
            }],
            }

    student_client.app.dependency_overrides[WikiversityResourceSearch] = SearchStub

    response = student_client.get("/me/student/academic-resources?query=biologie")

    assert response.status_code == 200
    assert response.json()["resources"][0]["title"] == "Leçon de biologie"
    assert response.json()["query"] == "biologie"

    teacher_response = _client_for(container, teacher).get(
        "/me/student/academic-resources?query=biologie",
    )
    assert teacher_response.status_code == 403
    assert TestClient(create_app(container)).get(
        "/me/student/academic-resources?query=biologie",
    ).status_code == 401


def test_academic_resources_endpoint_rejects_empty_and_long_queries() -> None:
    container = ApplicationContainer(database_path=":memory:")
    student = User(uuid4(), "resources-query-student@example.test", "hash", "STUDENT")
    container._user_repository().save(student)
    seed_membership(container, student.id, role="STUDENT")
    client = _client_for(container, student)

    assert client.get("/me/student/academic-resources?query=%20%20").status_code == 422
    assert client.get(
        f"/me/student/academic-resources?query={'x' * 121}",
    ).status_code == 422


def test_academic_resources_endpoint_explains_upstream_unavailability() -> None:
    container = ApplicationContainer(database_path=":memory:")
    student = User(uuid4(), "resources-offline-student@example.test", "hash", "STUDENT")
    container._user_repository().save(student)
    seed_membership(container, student.id, role="STUDENT")
    client = _client_for(container, student)

    class UnavailableSearch:
        def search(self, query: str) -> dict[str, Any]:
            raise AcademicResourcesUnavailable

    client.app.dependency_overrides[WikiversityResourceSearch] = UnavailableSearch

    response = client.get("/me/student/academic-resources?query=biologie")

    assert response.status_code == 503
    assert response.headers["retry-after"] == "30"
    assert "temporairement indisponible" in response.json()["detail"]
