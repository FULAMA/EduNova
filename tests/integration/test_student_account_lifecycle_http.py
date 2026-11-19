from uuid import uuid4

from fastapi.testclient import TestClient

from src.identity.domain.entities.user import User
from src.infrastructure.repositories.sqlite_user_repository import SQLiteUserRepository
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer


def test_admin_issues_one_time_invite_and_student_logs_in_with_school_id():
    container = ApplicationContainer(database_path=":memory:")
    app = create_app(container)
    client = TestClient(app)
    tenant_id, admin_id, student_id = uuid4(), uuid4(), uuid4()
    admin = User(admin_id, "school-admin@example.test", "admin-hash", "ADMIN")
    SQLiteUserRepository(container._database).save(admin)
    with container._database.connect() as conn:
        conn.execute("INSERT INTO tenants(id,name,slug,active) VALUES(?,?,?,1)", (str(tenant_id), "School", f"school-{tenant_id.hex}"))
        conn.execute("INSERT INTO students(id,tenant_id,first_name,last_name,active) VALUES(?,?, 'Lina','Test',1)", (str(student_id), str(tenant_id)))
        conn.execute("INSERT INTO memberships(id,user_id,tenant_id,role,active) VALUES(?,?,?,'ADMIN',1)", (str(uuid4()), str(admin_id), str(tenant_id)))
    token = container._jwt_service().create_access_token(admin_id, "ADMIN", tenant_id)

    invitation = client.post(f"/students/{student_id}/account/invitations", headers={"Authorization": f"Bearer {token}"})
    assert invitation.status_code == 201
    secret = invitation.json()["token"]
    with container._database.connect() as conn:
        stored = conn.execute("SELECT token_hash FROM student_account_invitations").fetchone()["token_hash"]
    assert stored != secret
    assert client.get(f"/students/{student_id}/account", headers={"Authorization": f"Bearer {token}"}).json()["status"] == "PENDING"

    activated = client.post("/student-account-invitations/activate", json={"token": secret, "password": "A-Strong-Student-Password"})
    assert activated.status_code == 200
    identifier = activated.json()["login_identifier"]
    assert identifier.startswith("EN-")
    assert client.post("/student-account-invitations/activate", json={"token": secret, "password": "A-Strong-Student-Password"}).status_code == 400

    login = client.post("/auth/login", json={"email": identifier.lower(), "password": "A-Strong-Student-Password"})
    assert login.status_code == 200
    assert login.json()["authenticated"] is True
    assert login.json()["email"] is None
    student_token = login.json()["access_token"]
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {student_token}"})
    assert me.status_code == 200
    assert me.json()["email"] is None
    assert client.get(f"/students/{student_id}/account", headers={"Authorization": f"Bearer {token}"}).json() == {
        "status": "ACTIVE", "login_identifier": identifier, "expires_at": None
    }


def test_direction_cannot_issue_student_activation():
    container = ApplicationContainer(database_path=":memory:")
    client = TestClient(create_app(container))
    tenant_id, user_id, student_id = uuid4(), uuid4(), uuid4()
    SQLiteUserRepository(container._database).save(User(user_id, "direction@example.test", "hash", "DIRECTION"))
    with container._database.connect() as conn:
        conn.execute("INSERT INTO tenants(id,name,slug,active) VALUES(?,?,?,1)", (str(tenant_id), "School", f"school-{tenant_id.hex}"))
        conn.execute("INSERT INTO students(id,tenant_id,first_name,last_name,active) VALUES(?,?, 'Noa','Test',1)", (str(student_id), str(tenant_id)))
        conn.execute("INSERT INTO memberships(id,user_id,tenant_id,role,active) VALUES(?,?,?,'DIRECTION',1)", (str(uuid4()), str(user_id), str(tenant_id)))
    token = container._jwt_service().create_access_token(user_id, "DIRECTION", tenant_id)
    response = client.post(f"/students/{student_id}/account/invitations", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403
    with container._database.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM student_account_invitations").fetchone()[0] == 0
