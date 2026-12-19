from uuid import uuid4

from fastapi.testclient import TestClient

from src.identity.domain.entities.user import User
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from src.infrastructure.repositories.sqlite_academic_structure_repository import (
    SQLiteAcademicStructureRepository,
)
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership, seed_tenant


def client_for(role: str = "ADMIN"):
    container = ApplicationContainer(database_path=":memory:")
    user = User(uuid4(), f"{role.lower()}-{uuid4()}@example.test", "hash", role)
    container._user_repository().save(user)
    seed_membership(container, user.id, role=role)
    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=user.id, role=role, tenant_id=TEST_TENANT_ID
    )
    client = TestClient(create_app(container))
    client.headers["Authorization"] = f"Bearer {token}"
    return client, container


def test_school_can_copy_customize_and_activate_rdc_structure():
    client, _ = client_for()

    created = client.post(
        "/academic-structures",
        json={"name": "Structure RDC de mon école", "template_key": "RDC_2026"},
    )
    assert created.status_code == 201, created.text
    profile = created.json()
    assert profile["status"] == "DRAFT"
    assert profile["template_version"] == "2026.1"
    assert len(profile["nodes"]) == 30

    primary_grade = next(node for node in profile["nodes"] if node["code"] == "PRI1")
    assert primary_grade["node_type"] == "GRADE"
    assert primary_grade["reference_status"] == "OFFICIAL"

    activated = client.post(f"/academic-structures/{profile['id']}/activate")
    assert activated.status_code == 200, activated.text
    assert activated.json()["status"] == "ACTIVE"

    class_response = client.post("/classes", json={"name": "1re primaire A"})
    assert class_response.status_code == 201, class_response.text
    class_id = class_response.json()["id"]

    assignment = client.post(
        f"/academic-structures/classes/{class_id}/assignment",
        json={"profile_id": profile["id"], "grade_node_id": primary_grade["id"]},
    )
    assert assignment.status_code == 201, assignment.text
    assert assignment.json()["grade_name"] == "1re année primaire"

    assignments = client.get(f"/academic-structures/{profile['id']}/class-assignments")
    assert assignments.status_code == 200
    assert len(assignments.json()) == 1


def test_structure_configuration_is_customizable_and_active_structure_is_immutable():
    client, _ = client_for()
    created = client.post(
        "/academic-structures", json={"name": "Parcours propre", "template_key": None}
    )
    assert created.status_code == 201, created.text
    profile_id = created.json()["id"]

    cycle = client.post(
        f"/academic-structures/{profile_id}/nodes",
        json={"node_type": "CYCLE", "code": "CYCLE_A", "name": "Cycle A"},
    )
    assert cycle.status_code == 201, cycle.text
    grade = client.post(
        f"/academic-structures/{profile_id}/nodes",
        json={
            "node_type": "GRADE", "code": "LEVEL_1", "name": "Niveau Alpha",
            "parent_node_id": cycle.json()["id"],
        },
    )
    assert grade.status_code == 201, grade.text

    activated = client.post(f"/academic-structures/{profile_id}/activate")
    assert activated.status_code == 200, activated.text
    forbidden_edit = client.post(
        f"/academic-structures/{profile_id}/nodes",
        json={"node_type": "CYCLE", "code": "CYCLE_B", "name": "Cycle B"},
    )
    assert forbidden_edit.status_code == 422


def test_school_can_have_only_one_active_academic_structure():
    client, _ = client_for()
    first = client.post(
        "/academic-structures",
        json={"name": "Structure A", "template_key": "RDC_2026"},
    )
    second = client.post(
        "/academic-structures",
        json={"name": "Structure B", "template_key": "RDC_2026"},
    )
    assert first.status_code == second.status_code == 201
    assert client.post(f"/academic-structures/{first.json()['id']}/activate").status_code == 200
    conflict = client.post(f"/academic-structures/{second.json()['id']}/activate")
    assert conflict.status_code == 409


def test_non_management_role_cannot_manage_academic_structures():
    client, _ = client_for("TEACHER")
    assert client.get("/academic-structures").status_code == 403
    assert client.post(
        "/academic-structures", json={"name": "Non autorisée"}
    ).status_code == 403



def test_structure_from_another_tenant_is_not_visible():
    client, container = client_for()
    foreign_tenant_id = uuid4()
    seed_tenant(container, foreign_tenant_id)
    foreign_profile = SQLiteAcademicStructureRepository(container._database).create_profile(
        foreign_tenant_id, "Structure privée", None, None, []
    )

    response = client.get(f"/academic-structures/{foreign_profile['id']}")

    assert response.status_code == 404



def test_draft_nodes_can_be_edited_and_deleted_without_changing_active_structures():
    client, _ = client_for()
    created = client.post(
        "/academic-structures", json={"name": "Brouillon modifiable", "template_key": None}
    )
    profile_id = created.json()["id"]
    cycle = client.post(
        f"/academic-structures/{profile_id}/nodes",
        json={"node_type": "CYCLE", "code": "CYCLE_A", "name": "Cycle A"},
    )
    cycle_id = cycle.json()["id"]
    grade = client.post(
        f"/academic-structures/{profile_id}/nodes",
        json={
            "node_type": "GRADE", "code": "GRADE_A", "name": "Niveau A",
            "parent_node_id": cycle_id,
        },
    )
    grade_id = grade.json()["id"]

    blocked_parent_delete = client.delete(f"/academic-structures/{profile_id}/nodes/{cycle_id}")
    assert blocked_parent_delete.status_code == 409

    updated = client.put(
        f"/academic-structures/{profile_id}/nodes/{grade_id}",
        json={
            "node_type": "GRADE", "code": "GRADE_ALPHA", "name": "Niveau Alpha",
            "parent_node_id": cycle_id, "sort_order": 2, "duration_years": 1,
            "reference_status": "CUSTOM",
        },
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["code"] == "GRADE_ALPHA"
    assert updated.json()["name"] == "Niveau Alpha"

    deleted = client.delete(f"/academic-structures/{profile_id}/nodes/{grade_id}")
    assert deleted.status_code == 204
    missing = client.get(f"/academic-structures/{profile_id}")
    assert all(node["id"] != grade_id for node in missing.json()["nodes"])


def test_active_structure_nodes_cannot_be_edited_or_deleted():
    client, _ = client_for()
    created = client.post(
        "/academic-structures",
        json={"name": "Structure protégée", "template_key": "RDC_2026"},
    )
    profile = created.json()
    node = next(item for item in profile["nodes"] if item["code"] == "PRI1")
    assert client.post(f"/academic-structures/{profile['id']}/activate").status_code == 200

    payload = {
        "node_type": node["node_type"], "code": node["code"],
        "name": "Nom modifié", "parent_node_id": node["parent_node_id"],
        "sort_order": node["sort_order"], "duration_years": node["duration_years"],
        "reference_status": node["reference_status"],
    }
    assert client.put(
        f"/academic-structures/{profile['id']}/nodes/{node['id']}", json=payload
    ).status_code == 422
    assert client.delete(
        f"/academic-structures/{profile['id']}/nodes/{node['id']}"
    ).status_code == 422
