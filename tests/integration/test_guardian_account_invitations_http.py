from uuid import uuid4


from fastapi.testclient import TestClient

from src.identity.domain.entities.user import User
from src.infrastructure.repositories.sqlite_student_guardian_repository import (
    SQLiteStudentGuardianRepository,
)
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership


def _user(container, role: str, email: str):
    user = User(uuid4(), email, "hashed-pass", role)
    container._user_repository().save(user)
    seed_membership(container, user.id, role=role)
    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=user.id, role=role, tenant_id=TEST_TENANT_ID,
    )
    client = TestClient(create_app(container))
    client.headers.update({"Authorization": f"Bearer {token}"})
    return client, user


def _setup():
    container = ApplicationContainer(database_path=":memory:")
    admin_client, admin = _user(container, "ADMIN", "admin-guardian@test.cd")
    parent_client, parent = _user(container, "PARENT", "mother@test.cd")
    student_id = uuid4()
    with container._database.connect() as connection:
        connection.execute(
            """
            INSERT INTO students (id, tenant_id, first_name, last_name, active)
            VALUES (?, ?, 'Mireille', 'Kanku', 1)
            """,
            (str(student_id), str(TEST_TENANT_ID)),
        )
    relation = SQLiteStudentGuardianRepository(container._database).create_link(
        TEST_TENANT_ID, student_id, "Mireille's mother", None, parent.email,
        "MOTHER", False, False, admin.id,
    )
    return container, admin_client, admin, parent_client, parent, student_id, relation


def test_guardian_invitation_requires_school_recorded_email_and_active_relation():
    container, admin_client, _, _, _, student_id, relation = _setup()
    response = admin_client.post(
        f"/students/{student_id}/guardians/{relation.relationship_id}/account-invitations"
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["target_email"] == "mother@test.cd"
    assert len(body["token"]) >= 40

    with container._database.connect() as connection:
        row = connection.execute(
            "SELECT token_hash, status FROM guardian_account_invitations WHERE id = ?",
            (body["invitation_id"],),
        ).fetchone()
    import hashlib
    assert row["token_hash"] == hashlib.sha256(body["token"].encode()).hexdigest()
    assert row["token_hash"] != body["token"]
    assert row["status"] == "PENDING"


def test_guardian_invitation_accepts_only_matching_parent_account_and_is_one_time():
    _, admin_client, _, parent_client, _, student_id, relation = _setup()
    invitation = admin_client.post(
        f"/students/{student_id}/guardians/{relation.relationship_id}/account-invitations"
    ).json()

    accepted = parent_client.post(
        "/parent-portal/guardian-invitations/accept",
        json={"token": invitation["token"]},
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["student_id"] == str(student_id)

    replay = parent_client.post(
        "/parent-portal/guardian-invitations/accept",
        json={"token": invitation["token"]},
    )
    assert replay.status_code == 400

    children = parent_client.get("/parent-portal/students")
    assert children.status_code == 200
    assert [item["student"]["id"] for item in children.json()] == [str(student_id)]


def test_guardian_invitation_cannot_be_consumed_from_another_tenant():
    container, admin_client, _, _, parent, student_id, relation = _setup()
    invitation = admin_client.post(
        f"/students/{student_id}/guardians/{relation.relationship_id}/account-invitations"
    ).json()

    other_tenant_id = uuid4()
    seed_membership(container, parent.id, tenant_id=other_tenant_id, role="PARENT")
    other_tenant_token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=parent.id, role="PARENT", tenant_id=other_tenant_id,
    )
    other_tenant_client = TestClient(create_app(container))
    other_tenant_client.headers.update({"Authorization": f"Bearer {other_tenant_token}"})

    response = other_tenant_client.post(
        "/parent-portal/guardian-invitations/accept",
        json={"token": invitation["token"]},
    )
    assert response.status_code in {400, 403}
    with container._database.connect() as connection:
        row = connection.execute(
            "SELECT status FROM guardian_account_invitations WHERE id = ?",
            (invitation["invitation_id"],),
        ).fetchone()
    assert row["status"] == "PENDING"


def test_guardian_invitation_rejects_different_parent_email():
    container, admin_client, _, _, _, student_id, relation = _setup()
    other_client, _ = _user(container, "PARENT", "other@test.cd")
    invitation = admin_client.post(
        f"/students/{student_id}/guardians/{relation.relationship_id}/account-invitations"
    ).json()
    response = other_client.post(
        "/parent-portal/guardian-invitations/accept",
        json={"token": invitation["token"]},
    )
    assert response.status_code == 400 or response.status_code == 403


def test_ending_guardian_relationship_revokes_pending_invitation_and_parent_access():
    _, admin_client, _, parent_client, _, student_id, relation = _setup()
    invitation = admin_client.post(
        f"/students/{student_id}/guardians/{relation.relationship_id}/account-invitations"
    ).json()
    accepted = parent_client.post(
        "/parent-portal/guardian-invitations/accept",
        json={"token": invitation["token"]},
    )
    assert accepted.status_code == 200

    ended = admin_client.post(
        f"/students/{student_id}/guardians/{relation.relationship_id}/end"
    )
    assert ended.status_code == 204

    children = parent_client.get("/parent-portal/students")
    assert children.status_code == 200
    assert children.json() == []



def test_ending_guardian_relationship_revokes_unconsumed_invitation():
    _, admin_client, _, parent_client, _, student_id, relation = _setup()
    invitation = admin_client.post(
        f"/students/{student_id}/guardians/{relation.relationship_id}/account-invitations"
    ).json()

    ended = admin_client.post(
        f"/students/{student_id}/guardians/{relation.relationship_id}/end"
    )
    assert ended.status_code == 204

    accepted = parent_client.post(
        "/parent-portal/guardian-invitations/accept",
        json={"token": invitation["token"]},
    )
    assert accepted.status_code == 400


def test_membership_revocation_invalidates_existing_parent_access_token():
    container, _, _, parent_client, parent, student_id, relation = _setup()
    # Link through the school-approved invitation before revoking membership.
    admin_client, _ = _user(container, "ADMIN", "another-admin@test.cd")
    invitation = admin_client.post(
        f"/students/{student_id}/guardians/{relation.relationship_id}/account-invitations"
    ).json()
    accepted = parent_client.post(
        "/parent-portal/guardian-invitations/accept",
        json={"token": invitation["token"]},
    )
    assert accepted.status_code == 200

    with container._database.connect() as connection:
        connection.execute(
            "UPDATE memberships SET active = 0, lifecycle_status = 'SUSPENDED' WHERE user_id = ? AND tenant_id = ?",
            (str(parent.id), str(TEST_TENANT_ID)),
        )

    response = parent_client.get("/parent-portal/students")
    assert response.status_code == 403


def test_guardian_invitation_expires_and_cannot_be_replayed():
    container, admin_client, _, parent_client, _, student_id, relation = _setup()
    invitation = admin_client.post(
        f"/students/{student_id}/guardians/{relation.relationship_id}/account-invitations"
    ).json()
    with container._database.connect() as connection:
        connection.execute(
            "UPDATE guardian_account_invitations SET expires_at = '2000-01-01T00:00:00+00:00' WHERE id = ?",
            (invitation["invitation_id"],),
        )

    response = parent_client.post(
        "/parent-portal/guardian-invitations/accept",
        json={"token": invitation["token"]},
    )
    assert response.status_code == 400
    with container._database.connect() as connection:
        row = connection.execute(
            "SELECT status FROM guardian_account_invitations WHERE id = ?",
            (invitation["invitation_id"],),
        ).fetchone()
    assert row["status"] == "EXPIRED"
