from uuid import uuid4

from fastapi.testclient import TestClient

from src.identity.domain.entities.user import User
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership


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


def test_school_can_create_activate_and_version_numeric_policy():
    client, _ = client_for()
    payload = {
        "name": "Politique générale",
        "scope_type": "SCHOOL",
        "evaluation_mode": "NUMERIC",
        "grading_scale": 100,
        "passing_average": 50,
        "minimum_subject_average": 40,
        "max_failed_subjects": 1,
        "rounding_precision": 1,
        "effective_from": "2026-09-01",
    }
    created = client.post("/academic-policies", json=payload)
    assert created.status_code == 201, created.text
    first = created.json()
    assert first["version"] == 1
    assert first["status"] == "DRAFT"
    assert first["grading_scale"] == 100

    activated = client.post(f"/academic-policies/{first['id']}/activate")
    assert activated.status_code == 200, activated.text
    assert activated.json()["status"] == "ACTIVE"

    second = client.post("/academic-policies", json=payload)
    assert second.status_code == 201, second.text
    assert second.json()["version"] == 2
    assert second.json()["status"] == "DRAFT"

    conflict = client.post(f"/academic-policies/{second.json()['id']}/activate")
    assert conflict.status_code == 409

    archived = client.post(f"/academic-policies/{first['id']}/archive")
    assert archived.status_code == 200, archived.text
    assert archived.json()["status"] == "ARCHIVED"
    activated_second = client.post(f"/academic-policies/{second.json()['id']}/activate")
    assert activated_second.status_code == 200, activated_second.text
    assert activated_second.json()["version"] == 2


def test_school_can_create_competency_only_policy_without_numeric_scale():
    client, _ = client_for()
    created = client.post("/academic-policies", json={
        "name": "Évaluation par compétences",
        "scope_type": "SCHOOL",
        "evaluation_mode": "COMPETENCY",
        "competency_levels": ["Non acquis", "En cours", "Acquis", "Dépassé"],
    })
    assert created.status_code == 201, created.text
    policy = created.json()
    assert policy["grading_scale"] is None
    assert policy["competency_levels"] == ["Non acquis", "En cours", "Acquis", "Dépassé"]


def test_policy_rejects_incoherent_numeric_thresholds():
    client, _ = client_for()
    response = client.post("/academic-policies", json={
        "name": "Seuil impossible",
        "scope_type": "SCHOOL",
        "evaluation_mode": "NUMERIC",
        "grading_scale": 20,
        "passing_average": 25,
        "minimum_subject_average": 8,
        "max_failed_subjects": 2,
    })
    assert response.status_code == 422


def test_policy_scope_and_data_are_tenant_isolated():
    client, _ = client_for()
    created = client.post("/academic-policies", json={
        "name": "Politique école",
        "scope_type": "SCHOOL",
        "evaluation_mode": "NUMERIC",
    })
    assert created.status_code == 201
    assert client.get(f"/academic-policies/{uuid4()}").status_code == 404
    teacher, _ = client_for("TEACHER")
    assert teacher.get("/academic-policies").status_code == 403
    assert teacher.post("/academic-policies", json={
        "name": "Interdite", "scope_type": "SCHOOL",
    }).status_code == 403


def test_competency_policy_requires_at_least_two_levels():
    client, _ = client_for()
    response = client.post("/academic-policies", json={
        "name": "Niveaux insuffisants",
        "scope_type": "SCHOOL",
        "evaluation_mode": "COMPETENCY",
        "competency_levels": ["Acquis"],
    })
    assert response.status_code == 422


def test_grade_policy_requires_a_grade_in_the_active_tenant_structure():
    client, _ = client_for()
    structure = client.post("/academic-structures", json={
        "name": "Structure active", "template_key": None,
    })
    profile_id = structure.json()["id"]
    cycle = client.post(f"/academic-structures/{profile_id}/nodes", json={
        "node_type": "CYCLE", "code": "CYCLE_A", "name": "Cycle A",
    })
    grade = client.post(f"/academic-structures/{profile_id}/nodes", json={
        "node_type": "GRADE", "code": "GRADE_A", "name": "Niveau A",
        "parent_node_id": cycle.json()["id"],
    })
    assert client.post(f"/academic-structures/{profile_id}/activate").status_code == 200

    created = client.post("/academic-policies", json={
        "name": "Politique niveau A",
        "scope_type": "GRADE",
        "scope_id": grade.json()["id"],
        "evaluation_mode": "NUMERIC",
    })
    assert created.status_code == 201, created.text
    assert created.json()["scope_type"] == "GRADE"

    invalid = client.post("/academic-policies", json={
        "name": "Niveau étranger",
        "scope_type": "GRADE",
        "scope_id": str(uuid4()),
        "evaluation_mode": "NUMERIC",
    })
    assert invalid.status_code == 422


def test_admin_can_edit_draft_policy_but_cannot_edit_active_or_change_scope():
    client, _ = client_for()
    created = client.post("/academic-policies", json={
        "name": "Brouillon initial", "scope_type": "SCHOOL",
        "evaluation_mode": "NUMERIC", "grading_scale": 20,
        "passing_average": 10, "minimum_subject_average": 8,
        "max_failed_subjects": 2, "rounding_precision": 2,
    })
    assert created.status_code == 201, created.text
    profile = created.json()
    updated = client.patch(f"/academic-policies/{profile['id']}", json={
        "name": "Barème révisé", "scope_type": "SCHOOL",
        "evaluation_mode": "NUMERIC", "grading_scale": 100,
        "passing_average": 50, "minimum_subject_average": 40,
        "max_failed_subjects": 1, "rounding_precision": 1,
        "effective_from": "2026-09-01",
    })
    assert updated.status_code == 200, updated.text
    assert updated.json()["name"] == "Barème révisé"
    assert updated.json()["version"] == 1
    assert updated.json()["status"] == "DRAFT"
    assert updated.json()["grading_scale"] == 100

    changed_scope = client.patch(f"/academic-policies/{profile['id']}", json={
        "name": "Déplacement interdit", "scope_type": "ACADEMIC_YEAR",
        "scope_id": str(uuid4()), "evaluation_mode": "NUMERIC",
    })
    assert changed_scope.status_code == 409

    assert client.post(f"/academic-policies/{profile['id']}/activate").status_code == 200
    active_edit = client.patch(f"/academic-policies/{profile['id']}", json={
        "name": "Modification interdite", "scope_type": "SCHOOL",
        "evaluation_mode": "NUMERIC",
    })
    assert active_edit.status_code == 409
