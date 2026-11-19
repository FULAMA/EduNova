from uuid import uuid4

from fastapi.testclient import TestClient

from src.identity.domain.entities.user import User
from src.infrastructure.security.jwt_service import JwtService
from src.integrations.infrastructure.services.open_library_book_catalog import CatalogBook, OpenLibraryBookCatalog
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from src.presentation.api.routes.student_library import get_open_library_catalog
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership


def client_for(role: str):
    container = ApplicationContainer(database_path=":memory:")
    user = User(uuid4(), f"{role.lower()}-{uuid4().hex[:8]}@example.test", "hash", role)
    container._user_repository().save(user)
    seed_membership(container, user.id, tenant_id=TEST_TENANT_ID, role=role)
    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=user.id, role=role, tenant_id=TEST_TENANT_ID,
    )
    app = create_app(container)
    app.dependency_overrides[get_open_library_catalog] = lambda: FakeCatalog()
    client = TestClient(app)
    client.headers["Authorization"] = f"Bearer {token}"
    return client


class FakeCatalog(OpenLibraryBookCatalog):
    def search(self, query: str, limit: int = 10):
        return (CatalogBook(
            provider_id="OL123W", title="Maths", authors=("Ada Lovelace",),
            first_publish_year=1843, cover_id=42, languages=("eng",),
            has_fulltext=True, source_url="https://openlibrary.org/works/OL123W",
        ),)


def test_student_can_search_public_book_catalog_without_storing_book_data():
    response = client_for("STUDENT").get("/me/student/library/books?q=math")
    assert response.status_code == 200
    payload = response.json()
    assert payload["provider"] == "Open Library"
    assert payload["items"][0]["title"] == "Maths"
    assert payload["items"][0]["cover_url"].endswith("/42-M.jpg?default=false")
    assert payload["items"][0]["source_url"] == "https://openlibrary.org/works/OL123W"


def test_book_catalog_is_student_only():
    assert client_for("PARENT").get("/me/student/library/books?q=math").status_code == 403
    assert client_for("ADMIN").get("/me/student/library/books?q=math").status_code == 403


def test_book_catalog_rejects_too_short_search():
    response = client_for("STUDENT").get("/me/student/library/books?q=x")
    assert response.status_code == 422
