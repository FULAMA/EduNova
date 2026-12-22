from uuid import uuid4

from fastapi.testclient import TestClient

from src.identity.domain.entities.user import User
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership


def create_client(role: str = "ADMIN") -> tuple[TestClient, ApplicationContainer, User]:
    container = ApplicationContainer(database_path=":memory:")
    user = User(
        id=uuid4(),
        email=f"{role.lower()}-{uuid4()}@edunova.com",
        password_hash="hashed-password",
        role=role,
    )
    container._user_repository().save(user)
    seed_membership(container, user.id, role=role)

    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=user.id,
        role=role,
        tenant_id=TEST_TENANT_ID,
    )
    client = TestClient(create_app(container))
    client.headers["Authorization"] = f"Bearer {token}"
    return client, container, user


def insert_student(container: ApplicationContainer, tenant_id=TEST_TENANT_ID):
    student_id = uuid4()
    with container._database.connect() as connection:
        connection.execute(
            """
            INSERT INTO students (
                id, tenant_id, first_name, last_name, email, phone, active
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(student_id),
                str(tenant_id),
                "Ada",
                "Lovelace",
                "ada@example.test",
                None,
                1,
            ),
        )
        if tenant_id == TEST_TENANT_ID:
            year = connection.execute(
                "SELECT id FROM academic_years WHERE tenant_id = ? AND status = 'ACTIVE'",
                (str(tenant_id),),
            ).fetchone()
            if year is None:
                academic_year_id = uuid4()
                connection.execute(
                    """
                    INSERT INTO academic_years (
                        id, tenant_id, label, start_date, end_date, status
                    ) VALUES (?, ?, '2026-2027', '2026-09-01', '2027-07-31', 'ACTIVE')
                    """,
                    (str(academic_year_id), str(tenant_id)),
                )
            else:
                academic_year_id = year["id"]
            academic_class = connection.execute(
                "SELECT id FROM academic_classes WHERE tenant_id = ? LIMIT 1",
                (str(tenant_id),),
            ).fetchone()
            if academic_class is None:
                academic_class_id = uuid4()
                connection.execute(
                    "INSERT INTO academic_classes (id, tenant_id, name) VALUES (?, ?, '6e primaire')",
                    (str(academic_class_id), str(tenant_id)),
                )
            else:
                academic_class_id = academic_class["id"]
            connection.execute(
                """
                INSERT INTO enrollments (
                    id, tenant_id, student_id, academic_year_id, academic_class_id,
                    enrollment_date, end_date, status
                ) VALUES (?, ?, ?, ?, ?, '2026-09-01', NULL, 'ACTIVE')
                """,
                (
                    str(uuid4()), str(tenant_id), str(student_id),
                    str(academic_year_id), str(academic_class_id),
                ),
            )
    return student_id


def test_admin_lists_only_students_from_active_tenant():
    client, container, _ = create_client()
    student_id = insert_student(container)
    insert_student(container, uuid4())

    response = client.get("/students")

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": str(student_id),
            "first_name": "Ada",
            "last_name": "Lovelace",
            "email": "ada@example.test",
            "registration_number": None,
            "active": True,
            "status": "ENROLLED",
        }
    ]


def test_empty_tenant_returns_empty_list():
    client, _, _ = create_client()

    response = client.get("/students")

    assert response.status_code == 200
    assert response.json() == []


def test_non_admin_cannot_list_students():
    client, container, _ = create_client(role="TEACHER")
    insert_student(container)

    response = client.get("/students")

    assert response.status_code == 403
    assert response.json()["detail"] == "Acces interdit."


def test_finance_roles_can_list_students():
    for role in ("DIRECTION", "ACCOUNTANT", "CASHIER"):
        client, container, _ = create_client(role=role)
        student_id = insert_student(container)

        response = client.get("/students")

        assert response.status_code == 200
        assert response.json()[0]["id"] == str(student_id)


def test_inactive_membership_cannot_list_students():
    client, container, user = create_client()
    with container._database.connect() as connection:
        connection.execute(
            "UPDATE memberships SET active = 0 WHERE user_id = ?",
            (str(user.id),),
        )
    insert_student(container)

    response = client.get("/students")

    assert response.status_code == 403
    assert "students" not in response.text


def test_tenant_from_membership_context_overrides_jwt_tenant_claim():
    client, container, user = create_client()
    other_tenant_id = uuid4()
    insert_student(container)
    other_student_id = insert_student(container, other_tenant_id)

    # The user has no active membership in the tenant claimed by this token.
    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=user.id,
        role="ADMIN",
        tenant_id=other_tenant_id,
    )
    client.headers["Authorization"] = f"Bearer {token}"

    response = client.get("/students")

    assert response.status_code == 403
    assert str(other_student_id) not in response.text


def test_student_list_requires_authentication():
    container = ApplicationContainer(database_path=":memory:")
    client = TestClient(create_app(container))

    response = client.get("/students")

    assert response.status_code == 401


def test_admin_gets_student_detail_from_active_tenant():
    client, container, _ = create_client()
    student_id = insert_student(container)

    response = client.get(f"/students/{student_id}")

    assert response.status_code == 200
    assert response.json() == {
        "id": str(student_id),
        "first_name": "Ada",
        "last_name": "Lovelace",
        "email": "ada@example.test",
        "registration_number": None,
        "active": True,
        "status": "ENROLLED",
    }


def test_missing_or_cross_tenant_student_is_indistinguishable():
    client, container, _ = create_client()
    other_student_id = insert_student(container, uuid4())

    cross_tenant_response = client.get(f"/students/{other_student_id}")
    missing_response = client.get(f"/students/{uuid4()}")

    assert cross_tenant_response.status_code == missing_response.status_code == 404
    assert cross_tenant_response.json() == missing_response.json() == {
        "detail": "Eleve introuvable."
    }


def test_detail_rejects_malformed_student_id():
    client, _, _ = create_client()

    response = client.get("/students/not-a-uuid")

    assert response.status_code == 422


def test_non_admin_cannot_get_student_detail():
    client, container, _ = create_client(role="TEACHER")
    student_id = insert_student(container)

    response = client.get(f"/students/{student_id}")

    assert response.status_code == 403
    assert response.json()["detail"] == "Acces interdit."


def test_finance_roles_can_get_student_detail():
    client, container, _ = create_client(role="CASHIER")
    student_id = insert_student(container)

    response = client.get(f"/students/{student_id}")

    assert response.status_code == 200
    assert response.json()["id"] == str(student_id)


def test_admin_creates_student_in_active_tenant():
    client, _, _ = create_client()

    response = client.post(
        "/students",
        json={
            "first_name": "Grace",
            "last_name": "Hopper",
            "email": "grace@example.test",
        },
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["first_name"] == "Grace"
    assert payload["last_name"] == "Hopper"
    assert payload["email"] == "grace@example.test"
    assert payload["active"] is True

    listed = client.get("/students")
    assert listed.status_code == 200
    assert listed.json()[0]["id"] == payload["id"]


def test_direction_can_create_student():
    client, _, _ = create_client(role="DIRECTION")

    response = client.post(
        "/students",
        json={"first_name": "Marie", "last_name": "Curie"},
    )

    assert response.status_code == 201
    assert response.json()["first_name"] == "Marie"


def test_cashier_cannot_create_student():
    client, _, _ = create_client(role="CASHIER")

    response = client.post(
        "/students",
        json={"first_name": "Alan", "last_name": "Turing"},
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Acces interdit."


def test_create_student_rejects_blank_name():
    client, _, _ = create_client()

    response = client.post(
        "/students",
        json={"first_name": "   ", "last_name": "Hopper"},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Le prenom ne peut pas etre vide."


def test_created_student_stays_in_creator_tenant():
    client, container, _ = create_client()
    created = client.post(
        "/students",
        json={"first_name": "Ada", "last_name": "Lovelace"},
    )
    insert_student(container, uuid4())

    listed = client.get("/students")

    assert created.status_code == 201
    created_payload = created.json()
    assert created_payload.pop("potential_duplicates") == []
    assert len(listed.json()) == 1
    assert listed.json()[0]["id"] == created_payload["id"]
    assert listed.json()[0]["first_name"] == created_payload["first_name"]
    assert listed.json()[0]["last_name"] == created_payload["last_name"]


def test_inactive_membership_cannot_get_student_detail():
    client, container, user = create_client()
    student_id = insert_student(container)
    with container._database.connect() as connection:
        connection.execute(
            "UPDATE memberships SET active = 0 WHERE user_id = ?",
            (str(user.id),),
        )

    response = client.get(f"/students/{student_id}")

    assert response.status_code == 403
    assert "Ada" not in response.text


def test_student_detail_requires_authentication():
    container = ApplicationContainer(database_path=":memory:")
    client = TestClient(create_app(container))

    response = client.get(f"/students/{uuid4()}")

    assert response.status_code == 401


def test_create_student_warns_about_same_tenant_potential_duplicates():
    client, container, _ = create_client()
    existing_id = insert_student(container)
    insert_student(container, uuid4())

    response = client.post(
        "/students",
        json={"first_name": "Ada", "last_name": "Lovelace"},
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["potential_duplicates"] == [
        {
            "id": str(existing_id),
            "first_name": "Ada",
            "last_name": "Lovelace",
            "registration_number": None,
        }
    ]


def test_admin_can_issue_inspect_and_revoke_single_use_student_invitation():
    client, container, admin = create_client()
    student_id = insert_student(container)

    initial = client.get(f"/students/{student_id}/account")
    assert initial.status_code == 200
    assert initial.json() == {
        "status": "NONE",
        "login_identifier": None,
        "expires_at": None,
    }

    issued = client.post(f"/students/{student_id}/account/invitations")
    assert issued.status_code == 201
    payload = issued.json()
    assert len(payload["token"]) >= 40
    assert payload["expires_at"]

    with container._database.connect() as connection:
        row = connection.execute(
            "SELECT token_hash, status, created_by, enrollment_id FROM student_account_invitations WHERE student_id = ?",
            (str(student_id),),
        ).fetchone()
    import hashlib
    assert row["token_hash"] == hashlib.sha256(payload["token"].encode()).hexdigest()
    assert row["token_hash"] != payload["token"]
    assert row["status"] == "PENDING"
    assert row["created_by"] == str(admin.id)
    assert row["enrollment_id"]

    pending = client.get(f"/students/{student_id}/account")
    assert pending.status_code == 200
    assert pending.json()["status"] == "PENDING"

    revoked = client.delete(f"/students/{student_id}/account/invitations")
    assert revoked.status_code == 204
    status_after_revoke = client.get(f"/students/{student_id}/account")
    assert status_after_revoke.json()["status"] == "REVOKED"


def test_student_invitation_endpoints_are_admin_only_and_tenant_scoped():
    teacher_client, container, _ = create_client(role="TEACHER")
    student_id = insert_student(container)
    assert teacher_client.get(f"/students/{student_id}/account").status_code == 403
    assert teacher_client.post(f"/students/{student_id}/account/invitations").status_code == 403

    admin_client, _, _ = create_client(role="ADMIN")
    other_tenant_student_id = insert_student(container, uuid4())
    assert admin_client.post(
        f"/students/{other_tenant_student_id}/account/invitations"
    ).status_code == 409


def test_student_invitation_cannot_be_issued_for_inactive_student():
    client, container, _ = create_client()
    student_id = insert_student(container)
    with container._database.connect() as connection:
        connection.execute(
            "UPDATE students SET active = 0 WHERE tenant_id = ? AND id = ?",
            (str(TEST_TENANT_ID), str(student_id)),
        )

    response = client.post(f"/students/{student_id}/account/invitations")

    assert response.status_code == 409


def test_reissuing_invitation_revokes_previous_token_hash():
    client, container, _ = create_client()
    student_id = insert_student(container)

    first = client.post(f"/students/{student_id}/account/invitations")
    second = client.post(f"/students/{student_id}/account/invitations")

    assert first.status_code == second.status_code == 201
    assert first.json()["token"] != second.json()["token"]
    with container._database.connect() as connection:
        rows = connection.execute(
            "SELECT token_hash, status FROM student_account_invitations "
            "WHERE tenant_id = ? AND student_id = ? ORDER BY created_at",
            (str(TEST_TENANT_ID), str(student_id)),
        ).fetchall()
    assert [row["status"] for row in rows] == ["REVOKED", "PENDING"]


def test_student_account_status_reflects_verified_active_link():
    client, container, admin = create_client()
    student_id = insert_student(container)
    student_user = User(uuid4(), "linked-student@example.test", "hash", "STUDENT")
    container._user_repository().save(student_user)
    seed_membership(container, student_user.id, role="STUDENT")

    linked = client.post("/student-links", json={
        "user_id": str(student_user.id),
        "student_id": str(student_id),
    })
    assert linked.status_code == 201

    response = client.get(f"/students/{student_id}/account")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ACTIVE",
        "login_identifier": "linked-student@example.test",
        "expires_at": None,
    }


def test_student_can_activate_invitation_and_create_tenant_account_without_prior_login():
    admin_client, container, _ = create_client()
    student_id = insert_student(container)

    invitation = admin_client.post(
        f"/students/{student_id}/account/invitations"
    )
    assert invitation.status_code == 201, invitation.text
    token = invitation.json()["token"]

    activation_client = TestClient(create_app(container))
    credentials = {
        "email": "student-activation@example.test",
        "password": "eleve-mot-de-passe-solide",
    }
    activated = activation_client.post(
        "/student-account/activate", json={"token": token, **credentials}
    )
    assert activated.status_code == 200, activated.text
    assert activated.json() == {"status": "ACTIVATED", "student_id": str(student_id)}
    student_user = container._user_repository().find_by_email(credentials["email"])
    assert student_user is not None
    assert student_user.role == "STUDENT"
    membership = container._membership_repository().find_by_user_and_tenant(
        student_user.id, TEST_TENANT_ID
    )
    assert membership is not None
    assert membership.role.value == "STUDENT"
    assert membership.active

    student_token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=student_user.id, role="STUDENT", tenant_id=TEST_TENANT_ID,
    )
    student_client = TestClient(create_app(container))
    student_client.headers["Authorization"] = f"Bearer {student_token}"
    assert student_client.get("/me/student").status_code == 200

    with container._database.connect() as connection:
        link = connection.execute(
            "SELECT user_id, student_id, created_by FROM student_user_links WHERE tenant_id = ? AND student_id = ?",
            (str(TEST_TENANT_ID), str(student_id)),
        ).fetchone()
        invitation_status = connection.execute(
            "SELECT status FROM student_account_invitations WHERE tenant_id = ? AND student_id = ?",
            (str(TEST_TENANT_ID), str(student_id)),
        ).fetchone()
    assert link["user_id"] == str(student_user.id)
    assert link["student_id"] == str(student_id)
    assert link["created_by"] == str(student_user.id)
    assert invitation_status["status"] == "CONSUMED"

    replay = activation_client.post(
        "/student-account/activate", json={"token": token, **credentials}
    )
    assert replay.status_code == 409

    with container._database.connect() as connection:
        connection.execute(
            "UPDATE enrollments SET status = 'TRANSFERRED', end_date = '2026-12-17' WHERE tenant_id = ? AND student_id = ?",
            (str(TEST_TENANT_ID), str(student_id)),
        )
    existing_session = student_client.get("/me/student")
    assert existing_session.status_code == 403


def test_student_activation_rechecks_enrollment_after_invitation_issue():
    admin_client, container, _ = create_client()
    student_id = insert_student(container)

    invitation = admin_client.post(
        f"/students/{student_id}/account/invitations"
    )
    assert invitation.status_code == 201, invitation.text
    with container._database.connect() as connection:
        connection.execute(
            "UPDATE enrollments SET status = 'TRANSFERRED', end_date = '2026-12-17' WHERE tenant_id = ? AND student_id = ?",
            (str(TEST_TENANT_ID), str(student_id)),
        )

    credentials = {
        "email": "student-transfer@example.test",
        "password": "eleve-mot-de-passe-solide",
    }
    response = TestClient(create_app(container)).post(
        "/student-account/activate",
        json={"token": invitation.json()["token"], **credentials},
    )
    assert response.status_code == 409
    with container._database.connect() as connection:
        links = connection.execute(
            "SELECT COUNT(*) FROM student_user_links WHERE tenant_id = ? AND student_id = ?",
            (str(TEST_TENANT_ID), str(student_id)),
        ).fetchone()[0]
    assert links == 0
    assert container._user_repository().find_by_email(credentials["email"]) is None


def test_student_invitation_can_attach_an_existing_account_with_its_password():
    admin_client, container, _ = create_client()
    student_id = insert_student(container)
    email = "already-registered-student@example.test"
    password = "existing-eleve-password"
    student_user = User(
        uuid4(), email, container._password_hasher().hash(password), "STUDENT"
    )
    container._user_repository().save(student_user)

    invitation = admin_client.post(f"/students/{student_id}/account/invitations")
    assert invitation.status_code == 201, invitation.text
    response = TestClient(create_app(container)).post(
        "/student-account/activate",
        json={
            "token": invitation.json()["token"],
            "email": email,
            "password": password,
        },
    )

    assert response.status_code == 200, response.text
    membership = container._membership_repository().find_by_user_and_tenant(
        student_user.id, TEST_TENANT_ID
    )
    assert membership is not None and membership.active
    with container._database.connect() as connection:
        link = connection.execute(
            "SELECT user_id, student_id FROM student_user_links WHERE tenant_id = ? AND student_id = ?",
            (str(TEST_TENANT_ID), str(student_id)),
        ).fetchone()
    assert link["user_id"] == str(student_user.id)
    assert link["student_id"] == str(student_id)
