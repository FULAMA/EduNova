from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from src.identity.application.dto.authenticated_user import AuthenticatedUser
from src.infrastructure.config.settings import Settings
from src.infrastructure.persistence.database import SQLiteDatabase
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from tests.support.security import TEST_JWT_SECRET


@pytest.fixture
def administrative_api():
    db = SQLiteDatabase(":memory:")
    db.initialize()
    tenant_id, other_tenant_id = uuid4(), uuid4()
    actors = {
        role: AuthenticatedUser(uuid4(), f"{role.lower()}@e2e.example", role, True, False)
        for role in ("ADMIN", "DIRECTION", "PROF", "ACCOUNTANT", "CASHIER")
    }
    with db.connect() as conn:
        for tenant, slug in ((tenant_id, "e2e-main"), (other_tenant_id, "e2e-other")):
            conn.execute(
                "INSERT INTO tenants(id,name,slug,active) VALUES(?,?,?,1)",
                (str(tenant), "Établissement E2E", f"{slug}-{tenant.hex}"),
            )
        for role, actor in actors.items():
            conn.execute(
                """INSERT INTO users(id,email,password_hash,role,is_active,lifecycle_status,
                   two_factor_enabled,two_factor_secret)
                   VALUES(?,?,?,?,1,'ACTIVE',0,NULL)""",
                (str(actor.id), actor.email, "test-hash", role),
            )
            conn.execute(
                """INSERT INTO memberships(id,user_id,tenant_id,role,active,lifecycle_status)
                   VALUES(?,?,?,?,1,'ACTIVE')""",
                (str(uuid4()), str(actor.id), str(tenant_id), role),
            )

    settings = Settings.from_environment()
    container = ApplicationContainer(database=db, settings=settings)
    app = create_app(container=container)
    client = TestClient(app)
    jwt = JwtService(secret_key=TEST_JWT_SECRET)

    def authenticate(actor, tenant=tenant_id):
        token = jwt.create_access_token(
            user_id=actor.id, role=actor.role, tenant_id=tenant
        )
        client.headers.update({"Authorization": f"Bearer {token}"})

    state = {"authenticate": authenticate}
    authenticate(actors["ADMIN"])
    yield client, state, actors, tenant_id, other_tenant_id, db
    client.close()
    if db._connection:
        db._connection.close()


def test_admin_and_teacher_api_access_matrix(administrative_api):
    client, state, actors, *_ = administrative_api

    admin_checks = (
        ("/hr/staff", 200),
        ("/hr/leave-requests", 200),
        ("/permissions/me", 200),
        ("/direction/copilot/summary", 200),
        ("/secretariat/work-items", 200),
        ("/finance-intelligence/summary", 200),
        ("/pedagogy/interventions", 200),
        ("/pedagogy/interventions/teacher-summary", 200),
    )
    state["authenticate"](actors["ADMIN"])
    for path, expected in admin_checks:
        response = client.get(path)
        assert response.status_code == expected, (path, response.status_code, response.text)
        assert response.headers.get("x-content-type-options") == "nosniff"
        assert response.headers.get("cache-control") == "no-store"

    teacher_checks = (
        ("/hr/staff", 403),
        ("/hr/leave-requests", 403),
        ("/direction/copilot/summary", 403),
        ("/secretariat/work-items", 403),
        ("/finance-intelligence/summary", 403),
        ("/pedagogy/interventions", 403),
        ("/pedagogy/interventions/my", 200),
        ("/secretariat/my-work", 200),
        ("/hr/me/profile", 404),
    )
    state["authenticate"](actors["PROF"])
    for path, expected in teacher_checks:
        response = client.get(path)
        assert response.status_code == expected, (path, response.status_code, response.text)


def test_accountant_gets_finance_scope_but_not_direction_copilot(administrative_api):
    client, state, actors, *_ = administrative_api
    state["authenticate"](actors["ACCOUNTANT"])
    assert client.get("/finance-intelligence/summary").status_code == 200
    assert client.get("/finance-intelligence/reconciliation/batches").status_code == 200
    assert client.get("/direction/copilot/summary").status_code == 403
    assert client.get("/hr/staff").status_code == 403


def test_direction_invitation_cannot_escalate_to_admin_and_token_is_not_listed(administrative_api):
    client, state, actors, *_ = administrative_api
    state["authenticate"](actors["DIRECTION"])
    forbidden = client.post(
        "/hr/invitations",
        json={"email": "new-admin@example.cd", "role": "ADMIN", "expires_in_hours": 24},
    )
    assert forbidden.status_code == 403

    created = client.post(
        "/hr/invitations",
        json={"email": "new-teacher@example.cd", "role": "PROF", "expires_in_hours": 24},
    )
    assert created.status_code == 201, created.text
    payload = created.json()
    assert payload["delivery"] == "MANUAL_LINK_REQUIRED"
    assert len(payload["token"]) >= 32

    listed = client.get("/hr/invitations")
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert "token" not in listed.json()[0]


def test_hr_self_service_cannot_submit_leave_for_another_member(administrative_api):
    client, state, actors, *_ = administrative_api
    state["authenticate"](actors["ADMIN"])
    teacher_profile = client.put(
        f"/hr/staff/{actors['PROF'].id}/profile",
        json={"first_name": "Aline", "last_name": "Kanku", "position": "Enseignante"},
    )
    admin_profile = client.put(
        f"/hr/staff/{actors['ADMIN'].id}/profile",
        json={"first_name": "Jean", "last_name": "Ilunga", "position": "Direction"},
    )
    assert teacher_profile.status_code == 200
    assert admin_profile.status_code == 200

    state["authenticate"](actors["PROF"])
    own_leave = client.post(
        "/hr/me/leave-requests",
        json={"leave_type": "ANNUAL", "start_date": "2027-01-10", "end_date": "2027-01-12"},
    )
    assert own_leave.status_code == 201, own_leave.text
    foreign_leave = client.post(
        f"/hr/staff/{admin_profile.json()['id']}/leave-requests",
        json={"leave_type": "ANNUAL", "start_date": "2027-02-10", "end_date": "2027-02-12"},
    )
    assert foreign_leave.status_code == 403
    mine = client.get("/hr/me/leave-requests")
    assert mine.status_code == 200
    assert len(mine.json()) == 1


def test_invitation_acceptance_is_bound_to_authenticated_email_and_single_use(administrative_api):
    client, state, actors, tenant_id, _, db = administrative_api
    state["authenticate"](actors["ADMIN"])
    invitation = client.post(
        "/hr/invitations",
        json={"email": "invited-prof@example.cd", "role": "PROF", "expires_in_hours": 24},
    )
    assert invitation.status_code == 201, invitation.text
    token = invitation.json()["token"]

    invited = AuthenticatedUser(uuid4(), "invited-prof@example.cd", "PROF", True, False)
    with db.connect() as conn:
        conn.execute(
            """INSERT INTO users(id,email,password_hash,role,is_active,lifecycle_status,
               two_factor_enabled,two_factor_secret)
               VALUES(?,?,?,'PROF',1,'ACTIVE',0,NULL)""",
            (str(invited.id), invited.email, "test-hash"),
        )
    state["authenticate"](invited)
    accepted = client.post("/hr/invitations/accept", json={"token": token})
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["role"] == "PROF"
    replay = client.post("/hr/invitations/accept", json={"token": token})
    assert replay.status_code == 404

    with db.connect() as conn:
        membership = conn.execute(
            "SELECT role,active FROM memberships WHERE tenant_id=? AND user_id=?",
            (str(tenant_id), str(invited.id)),
        ).fetchone()
    assert membership["role"] == "PROF"
    assert membership["active"] == 1


def test_hr_rejects_invalid_enums_and_malformed_invitation_email(administrative_api):
    client, state, actors, *_ = administrative_api
    state["authenticate"](actors["ADMIN"])
    invalid_profile = client.put(
        f"/hr/staff/{actors['PROF'].id}/profile",
        json={
            "first_name": "Aline",
            "last_name": "Kanku",
            "position": "Enseignante",
            "employment_status": "SUPER_ADMIN",
        },
    )
    assert invalid_profile.status_code == 422

    profile = client.put(
        f"/hr/staff/{actors['PROF'].id}/profile",
        json={"first_name": "Aline", "last_name": "Kanku", "position": "Enseignante"},
    )
    assert profile.status_code == 200
    invalid_contract = client.post(
        f"/hr/staff/{profile.json()['id']}/contracts",
        json={"contract_type": "UNLIMITED_POWER", "start_date": "2027-01-01"},
    )
    assert invalid_contract.status_code == 422

    invalid_email = client.post(
        "/hr/invitations",
        json={"email": "not-an-email", "role": "PROF", "expires_in_hours": 24},
    )
    assert invalid_email.status_code == 422


def test_permission_and_tenant_checks_fail_closed(administrative_api):
    client, state, actors, _, other_tenant_id, _ = administrative_api
    state["authenticate"](actors["ADMIN"])
    state["authenticate"](actors["ADMIN"], other_tenant_id)
    assert client.get("/hr/staff").status_code == 403
    assert client.get("/finance-intelligence/summary").status_code == 403

    client.headers.pop("Authorization", None)
    response = client.get("/hr/staff")
    assert response.status_code in (401, 403)
