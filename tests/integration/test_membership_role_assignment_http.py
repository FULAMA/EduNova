"""Phase 3.2 — Attribution sécurisée des rôles financiers (ACCOUNTANT/CASHIER).

Seuls ADMIN et DIRECTION peuvent attribuer ces rôles dans leur propre tenant.
Refus : auto-attribution, rôles privilégiés (ADMIN/DIRECTION), cross-tenant,
rôles non autorisés. Chaque modification autorisée est auditée.
"""
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from src.identity.domain.entities.user import User
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership

OTHER_TENANT_ID = UUID("00000000-0000-0000-0000-000000000002")


def make_role_client(container: ApplicationContainer, role: str, tenant_id=TEST_TENANT_ID) -> TestClient:
    user = User(uuid4(), f"{role.lower()}-{uuid4().hex[:8]}@example.test", "hashed-password", role)
    container._user_repository().save(user)
    seed_membership(container, user.id, tenant_id=tenant_id, role=role)
    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=user.id, role=role, tenant_id=tenant_id,
    )
    client = TestClient(create_app(container))
    client.headers.update({"Authorization": f"Bearer {token}"})
    return client


def seed_target_membership(container: ApplicationContainer, tenant_id, role: str) -> UUID:
    user = User(uuid4(), f"target-{uuid4().hex[:8]}@example.test", "hashed-password", role)
    container._user_repository().save(user)
    seed_membership(container, user.id, tenant_id=tenant_id, role=role)
    membership = container._membership_repository().find_by_user_and_tenant(user.id, tenant_id)
    assert membership is not None
    return membership.id


def stored_role(container: ApplicationContainer, membership_id: UUID) -> str:
    with container._database.connect() as connection:
        row = connection.execute(
            "SELECT role FROM memberships WHERE id = ?", (str(membership_id),)
        ).fetchone()
    return row["role"]


def audit_events(container: ApplicationContainer, membership_id: UUID) -> list:
    with container._database.connect() as connection:
        return connection.execute(
            "SELECT * FROM lifecycle_audit_events "
            "WHERE aggregate_type = 'MEMBERSHIP' AND aggregate_id = ? "
            "ORDER BY occurred_at",
            (str(membership_id),),
        ).fetchall()


def assign_role(client: TestClient, membership_id: UUID, role: str):
    return client.post(f"/memberships/{membership_id}/role", json={"role": role})


# --- attributions autorisées ---


def test_admin_assigns_accountant():
    container = ApplicationContainer(database_path=":memory:")
    admin = make_role_client(container, "ADMIN")
    membership_id = seed_target_membership(container, TEST_TENANT_ID, "PROF")

    response = assign_role(admin, membership_id, "ACCOUNTANT")
    assert response.status_code == 200, response.text
    assert response.json()["role"] == "ACCOUNTANT"
    assert stored_role(container, membership_id) == "ACCOUNTANT"

    events = audit_events(container, membership_id)
    assert len(events) == 1
    assert events[0]["from_status"] == "ROLE:PROF"
    assert events[0]["to_status"] == "ROLE:ACCOUNTANT"
    assert events[0]["actor_role"] == "ADMIN"


def test_admin_assigns_cashier():
    container = ApplicationContainer(database_path=":memory:")
    admin = make_role_client(container, "ADMIN")
    membership_id = seed_target_membership(container, TEST_TENANT_ID, "PARENT")

    response = assign_role(admin, membership_id, "CASHIER")
    assert response.status_code == 200, response.text
    assert stored_role(container, membership_id) == "CASHIER"


def test_direction_assigns_accountant():
    container = ApplicationContainer(database_path=":memory:")
    direction = make_role_client(container, "DIRECTION")
    membership_id = seed_target_membership(container, TEST_TENANT_ID, "PROF")

    response = assign_role(direction, membership_id, "ACCOUNTANT")
    assert response.status_code == 200, response.text
    assert stored_role(container, membership_id) == "ACCOUNTANT"
    assert audit_events(container, membership_id)[0]["actor_role"] == "DIRECTION"


def test_direction_assigns_cashier():
    container = ApplicationContainer(database_path=":memory:")
    direction = make_role_client(container, "DIRECTION")
    membership_id = seed_target_membership(container, TEST_TENANT_ID, "STUDENT")

    response = assign_role(direction, membership_id, "CASHIER")
    assert response.status_code == 200, response.text
    assert stored_role(container, membership_id) == "CASHIER"


# --- refus d'acteurs non autorisés ---


def test_financial_and_non_financial_actors_are_rejected():
    for actor_role in ("ACCOUNTANT", "CASHIER", "PROF", "PARENT", "STUDENT"):
        container = ApplicationContainer(database_path=":memory:")
        actor = make_role_client(container, actor_role)
        membership_id = seed_target_membership(container, TEST_TENANT_ID, "PROF")

        response = assign_role(actor, membership_id, "ACCOUNTANT")
        assert response.status_code == 403, (actor_role, response.text)
        assert stored_role(container, membership_id) == "PROF", actor_role
        assert audit_events(container, membership_id) == [], actor_role


# --- refus de cibles et de contextes interdits ---


def test_assigning_privileged_roles_is_rejected():
    container = ApplicationContainer(database_path=":memory:")
    admin = make_role_client(container, "ADMIN")
    membership_id = seed_target_membership(container, TEST_TENANT_ID, "PROF")

    for role in ("ADMIN", "DIRECTION", "prof", "TEACHER"):
        response = assign_role(admin, membership_id, role)
        assert response.status_code == 400, (role, response.text)
        assert stored_role(container, membership_id) == "PROF", role
    assert audit_events(container, membership_id) == []


def test_self_assignment_is_rejected():
    container = ApplicationContainer(database_path=":memory:")
    user = User(uuid4(), f"self-{uuid4().hex[:8]}@example.test", "hashed-password", "ADMIN")
    container._user_repository().save(user)
    seed_membership(container, user.id, tenant_id=TEST_TENANT_ID, role="ADMIN")
    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=user.id, role="ADMIN", tenant_id=TEST_TENANT_ID,
    )
    client = TestClient(create_app(container))
    client.headers.update({"Authorization": f"Bearer {token}"})
    own_membership_id = container._membership_repository().find_by_user_and_tenant(
        user.id, TEST_TENANT_ID,
    ).id

    response = assign_role(client, own_membership_id, "ACCOUNTANT")
    assert response.status_code == 400, response.text
    assert stored_role(container, own_membership_id) == "ADMIN"


def test_cross_tenant_modification_is_rejected():
    container = ApplicationContainer(database_path=":memory:")
    admin_a = make_role_client(container, "ADMIN", tenant_id=TEST_TENANT_ID)
    membership_b = seed_target_membership(container, OTHER_TENANT_ID, "PROF")

    response = assign_role(admin_a, membership_b, "ACCOUNTANT")
    assert response.status_code == 404, response.text
    assert stored_role(container, membership_b) == "PROF"
    assert audit_events(container, membership_b) == []


def test_unknown_membership_is_rejected():
    container = ApplicationContainer(database_path=":memory:")
    admin = make_role_client(container, "ADMIN")

    response = assign_role(admin, uuid4(), "ACCOUNTANT")
    assert response.status_code == 404, response.text


def test_staff_directory_is_tenant_scoped_and_filters_role_and_search():
    container = ApplicationContainer(database_path=":memory:")
    admin = make_role_client(container, "ADMIN")
    teacher_id = seed_target_membership(container, TEST_TENANT_ID, "PROF")
    seed_target_membership(container, OTHER_TENANT_ID, "PROF")
    accountant_id = seed_target_membership(container, TEST_TENANT_ID, "ACCOUNTANT")

    with container._database.connect() as connection:
        teacher_email = connection.execute(
            "SELECT u.email FROM users u JOIN memberships m ON m.user_id=u.id WHERE m.id=?",
            (str(teacher_id),),
        ).fetchone()["email"]

    response = admin.get("/memberships/staff?role=PROF&search=" + teacher_email.split("@")[0])
    assert response.status_code == 200, response.text
    data = response.json()
    assert len(data) == 1
    assert data[0]["membership_id"] == str(teacher_id)
    assert data[0]["email"] == teacher_email
    assert data[0]["role"] == "PROF"
    assert "password_hash" not in data[0]
    assert all(row["tenant_id"] == str(TEST_TENANT_ID) for row in data)

    paged = admin.get("/memberships/staff?limit=1&offset=0")
    assert paged.status_code == 200
    assert len(paged.json()) == 1

    invalid = admin.get("/memberships/staff?role=STUDENT")
    assert invalid.status_code == 400

    assert accountant_id is not None


def test_staff_directory_is_forbidden_to_non_management_roles():
    container = ApplicationContainer(database_path=":memory:")
    teacher = make_role_client(container, "PROF")
    response = teacher.get("/memberships/staff")
    assert response.status_code == 403
