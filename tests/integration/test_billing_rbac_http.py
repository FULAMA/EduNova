"""Matrice RBAC financière validée (Phase 3.1).

- CASHIER : consultation + encaissement uniquement.
- ACCOUNTANT : saisie (charges), encaissement, correction/annulation de paiements.
- Correction de paiement interdite à CASHIER (route + domaine).
- Gestion des types de frais réservée à ADMIN et DIRECTION.
- PROF, PARENT, STUDENT : aucun accès financier.
"""
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from src.identity.domain.entities.user import User
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership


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


def make_client(role: str, tenant_id=TEST_TENANT_ID):
    container = ApplicationContainer(database_path=":memory:")
    return make_role_client(container, role, tenant_id), container


def seed_student(container: ApplicationContainer, tenant_id=TEST_TENANT_ID) -> str:
    student_id = uuid4()
    with container._database.connect() as connection:
        connection.execute(
            "INSERT INTO students (id, tenant_id, first_name, last_name, email, active) "
            "VALUES (?, ?, ?, ?, ?, 1)",
            (str(student_id), str(tenant_id), "Ada", "Lovelace", None),
        )
    return str(student_id)


def create_charge(client: TestClient, student_id: str, expected: int = 201) -> dict:
    response = client.post("/billing/charges", json={
        "student_id": student_id, "description": "Frais RBAC",
        "amount": "100.00", "currency": "USD",
    })
    assert response.status_code == expected, response.text
    return response.json()


def create_payment(client: TestClient, charge_id: str, key: str, expected: int = 200) -> dict:
    response = client.post("/billing/payments", json={
        "charge_id": charge_id, "amount": "40.00", "currency": "USD",
        "idempotency_key": key,
    })
    assert response.status_code == expected, response.text
    return response.json()


# --- CASHIER : encaissement autorisé, saisie et correction interdites ---


def test_cashier_cannot_create_charge():
    client, container = make_client("CASHIER")
    student_id = seed_student(container)
    create_charge(client, student_id, expected=403)


def test_cashier_can_record_payment_on_existing_charge():
    container = ApplicationContainer(database_path=":memory:")
    admin_client = make_role_client(container, "ADMIN")
    student_id = seed_student(container)
    charge = create_charge(admin_client, student_id)

    cashier_client = make_role_client(container, "CASHIER")
    payment = create_payment(cashier_client, charge["id"], "cashier-pay-1")
    assert payment["receipt_number"]


def test_cashier_cannot_correct_payment():
    container = ApplicationContainer(database_path=":memory:")
    admin_client = make_role_client(container, "ADMIN")
    student_id = seed_student(container)
    charge = create_charge(admin_client, student_id)
    payment = create_payment(admin_client, charge["id"], "cashier-correction-base")

    cashier_client = make_role_client(container, "CASHIER")
    response = cashier_client.post(
        f"/billing/payments/{payment['id']}/correction", json={"reason": "Erreur"},
    )
    assert response.status_code == 403, response.text


def test_cashier_keeps_consultation_access():
    cashier_client, _ = make_client("CASHIER")
    assert cashier_client.get("/billing/fee-types").status_code == 200
    assert cashier_client.get("/billing/payments").status_code == 200
    assert cashier_client.get("/billing/arrears").status_code == 200


# --- ACCOUNTANT : saisie + correction autorisées, catalogue de frais interdit ---


def test_accountant_can_create_charge_and_correct_payment():
    client, container = make_client("ACCOUNTANT")
    student_id = seed_student(container)
    charge = create_charge(client, student_id)
    payment = create_payment(client, charge["id"], "accountant-correction-1")

    corrected = client.post(
        f"/billing/payments/{payment['id']}/correction", json={"reason": "Erreur de saisie"},
    )
    assert corrected.status_code == 200, corrected.text


def test_accountant_cannot_manage_fee_catalogue():
    client, _ = make_client("ACCOUNTANT")
    assert client.post("/billing/fee-types", json={
        "name": "Examen", "category": "EXAM", "amount": "10.00", "currency": "CDF",
    }).status_code == 403
    assert client.post(f"/billing/fee-types/{uuid4()}/publish").status_code == 403
    assert client.post(f"/billing/fee-types/{uuid4()}/archive").status_code == 403
    assert client.post(
        f"/billing/fee-types/{uuid4()}/assign", json={"student_id": str(uuid4())},
    ).status_code == 403


# --- ADMIN et DIRECTION : permissions attendues ---


def test_admin_has_full_financial_permissions():
    client, container = make_client("ADMIN")
    student_id = seed_student(container)
    charge = create_charge(client, student_id)
    payment = create_payment(client, charge["id"], "admin-correction-1")
    corrected = client.post(
        f"/billing/payments/{payment['id']}/correction", json={"reason": "Erreur"},
    )
    assert corrected.status_code == 200, corrected.text
    fee = client.post("/billing/fee-types", json={
        "name": "Inscription", "category": "REGISTRATION", "amount": "50.00", "currency": "USD",
    })
    assert fee.status_code == 201, fee.text


def test_direction_can_create_charge_and_manage_fee_catalogue():
    client, container = make_client("DIRECTION")
    student_id = seed_student(container)
    create_charge(client, student_id, expected=201)
    fee = client.post("/billing/fee-types", json={
        "name": "Tenue", "category": "OTHER", "amount": "15.00", "currency": "USD",
    })
    assert fee.status_code == 201, fee.text
    assert client.post(f"/billing/fee-types/{fee.json()['id']}/publish").status_code == 200


# --- PROF, PARENT, STUDENT : aucun accès financier ---


def test_non_financial_roles_are_rejected_everywhere():
    for role in ("PROF", "PARENT", "STUDENT"):
        client, _ = make_client(role)
        create_charge(client, str(uuid4()), expected=403)
        create_payment(client, str(UUID(int=0)), f"{role.lower()}-pay", expected=403)
        assert client.post("/billing/fee-types", json={
            "name": "X", "category": "OTHER", "amount": "1.00", "currency": "USD",
        }).status_code == 403, role
        assert client.get("/billing/fee-types").status_code == 403, role
        assert client.get("/billing/payments").status_code == 403, role


# --- contrôle négatif global : aucun privilège additionnel obtenu ---


def test_no_role_outside_entry_matrix_can_create_charges():
    for role in ("PROF", "PARENT", "STUDENT", "CASHIER"):
        client, _ = make_client(role)
        create_charge(client, str(uuid4()), expected=403)
