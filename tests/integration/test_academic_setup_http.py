import sqlite3
from uuid import uuid4

from fastapi.testclient import TestClient

from src.identity.domain.entities.user import User
from src.infrastructure.repositories.sqlite_academic_class_repository import (
    SQLiteAcademicClassRepository,
)
from src.infrastructure.repositories.sqlite_academic_option_repository import (
    SQLiteAcademicOptionRepository,
)
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.dependencies import get_assign_option_to_class_use_case
from src.presentation.api.container import ApplicationContainer
from src.academic.domain.entities.academic_class import AcademicClass
from src.academic.domain.entities.academic_option import AcademicOption
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership


def client_for(role: str = "ADMIN"):
    container = ApplicationContainer(database_path=":memory:")
    user = User(uuid4(), f"{role.lower()}-{uuid4()}@example.test", "hash", role)
    container._user_repository().save(user)
    seed_membership(container, user.id, role=role)
    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=user.id,
        role=role,
        tenant_id=TEST_TENANT_ID,
    )
    client = TestClient(create_app(container))
    client.headers["Authorization"] = f"Bearer {token}"
    return client, container


def test_admin_can_create_classes_and_options_and_assign_option():
    client, _ = client_for()

    created_class = client.post("/classes", json={"name": "6e Scientifique"})
    assert created_class.status_code == 201, created_class.text
    class_id = created_class.json()["id"]
    assert created_class.json()["name"] == "6e Scientifique"
    assert created_class.json()["active"] is True

    duplicate_class = client.post("/classes", json={"name": " 6E SCIENTIFIQUE "})
    assert duplicate_class.status_code == 409

    created_option = client.post(
        "/academic-catalogues/options",
        json={"name": "Mathématiques", "code": "math"},
    )
    assert created_option.status_code == 201, created_option.text
    option_id = created_option.json()["id"]
    assert created_option.json()["code"] == "MATH"

    listed_options = client.get("/academic-catalogues/options")
    assert listed_options.status_code == 200
    assert [item["id"] for item in listed_options.json()] == [option_id]

    assigned = client.post(
        f"/classes/{class_id}/options",
        json={"academic_option_id": option_id},
    )
    assert assigned.status_code == 201, assigned.text
    assert assigned.json()["academic_class_id"] == class_id
    assert assigned.json()["academic_option_id"] == option_id

    listed_assignments = client.get(f"/classes/{class_id}/options")
    assert listed_assignments.status_code == 200
    assert len(listed_assignments.json()) == 1

    duplicate_assignment = client.post(
        f"/classes/{class_id}/options",
        json={"academic_option_id": option_id},
    )
    assert duplicate_assignment.status_code == 409


def test_academic_options_and_classes_are_tenant_scoped():
    client, container = client_for()
    other_tenant_id = uuid4()
    class_repository = SQLiteAcademicClassRepository(container._database)
    option_repository = SQLiteAcademicOptionRepository(container._database)
    other_class = AcademicClass(uuid4(), other_tenant_id, "Classe confidentielle")
    other_option = AcademicOption(
        uuid4(), other_tenant_id, "Option confidentielle", "SECRET"
    )
    class_repository.save(other_class)
    option_repository.save(other_option)

    classes = client.get("/classes")
    options = client.get("/academic-catalogues/options")

    assert classes.status_code == 200
    assert all(item["name"] != other_class.name for item in classes.json())
    assert options.status_code == 200
    assert all(item["code"] != other_option.code for item in options.json())


def test_non_admin_cannot_create_classes_or_options():
    client, _ = client_for("TEACHER")

    assert client.post("/classes", json={"name": "6e"}).status_code == 403
    assert client.post(
        "/academic-catalogues/options",
        json={"name": "Scientifique", "code": "SCI"},
    ).status_code == 403


def test_invalid_academic_setup_payloads_are_rejected():
    client, _ = client_for()

    assert client.post("/classes", json={"name": " "}).status_code == 422
    assert client.post(
        "/academic-catalogues/options",
        json={"name": "Option", "code": "!"}
    ).status_code == 422
def test_class_option_integrity_conflict_returns_option_assignment_message():
    client, _ = client_for()

    class ConflictingUseCase:
        def execute(self, *_args):
            raise sqlite3.IntegrityError("unique constraint")

    client.app.dependency_overrides[get_assign_option_to_class_use_case] = (
        lambda: ConflictingUseCase()
    )
    response = client.post(
        f"/classes/{uuid4()}/options",
        json={"academic_option_id": str(uuid4())},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Cette option est déjà associée à cette classe."


def test_class_option_listing_returns_not_found_for_unknown_or_foreign_class():
    client, container = client_for()
    other_tenant_id = uuid4()
    foreign_class = AcademicClass(uuid4(), other_tenant_id, "Classe étrangère")
    SQLiteAcademicClassRepository(container._database).save(foreign_class)

    assert client.get(f"/classes/{uuid4()}/options").status_code == 404
    assert client.get(f"/classes/{foreign_class.id}/options").status_code == 404
