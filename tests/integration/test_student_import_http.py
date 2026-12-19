"""
Tests d'intégration HTTP — Import massif d'élèves (RB-INT-006, E3).

Scénarios vérifiés :
1. Prévisualisation : lignes valides, erreurs par ligne, aucun élève créé
2. Détection de doublons intra-fichier (matricule et nom)
3. Détection de matricule déjà attribué en base
4. Candidats doublons en base remontés dans la prévisualisation
5. Commit : écriture définitive des lignes validées
6. Commit : ligne en échec signalée sans annuler les autres
7. RBAC : seul ADMIN peut prévisualiser/valider un import (403 pour TEACHER)
8. Colonnes CSV inconnues ou obligatoires manquantes rejetées (400)
"""

from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from src.identity.domain.entities.user import User
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership


def _client_for(role: str = "ADMIN"):
    container = ApplicationContainer(database_path=":memory:")
    user = User(uuid4(), f"{role.lower()}-{uuid4().hex[:6]}@example.test", "hash", role)
    container._user_repository().save(user)
    seed_membership(container, user.id, role=role)
    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=user.id, role=role, tenant_id=TEST_TENANT_ID,
    )
    client = TestClient(create_app(container))
    client.headers["Authorization"] = f"Bearer {token}"
    return client, container, user


def _seed_student(container, first_name, last_name, registration_number=None):
    with container._database.connect() as connection:
        connection.execute(
            "INSERT INTO students (id, tenant_id, first_name, last_name, active, registration_number) "
            "VALUES (?, ?, ?, ?, 1, ?)",
            (str(uuid4()), str(TEST_TENANT_ID), first_name, last_name, registration_number),
        )


def test_preview_validates_rows_without_writing():
    client, container, _ = _client_for()
    csv_content = (
        "first_name,last_name,email,registration_number\n"
        "Junior,Tshilombo,junior@test.cd,MAT-001\n"
        ",SansPrenom,,MAT-002\n"
        "Marie,Kabongo,email-invalide,\n"
    )
    resp = client.post("/students/import/preview", json={"csv_content": csv_content})
    assert resp.status_code == 200, resp.text
    report = resp.json()
    assert report["total_lines"] == 3
    assert report["valid_count"] == 1
    assert report["error_count"] == 2
    assert report["valid_rows"][0]["values"]["first_name"] == "Junior"

    errors_by_line = {e["line"]: e["errors"] for e in report["errors"]}
    assert any("prenom" in msg for msg in errors_by_line[3])
    assert any("e-mail" in msg for msg in errors_by_line[4])

    # Aucune écriture pendant la prévisualisation
    assert client.get("/students").json()["total"] if isinstance(
        client.get("/students").json(), dict) else True
    with container._database.connect() as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM students WHERE tenant_id = ?", (str(TEST_TENANT_ID),)
        ).fetchone()[0]
    assert count == 0


def test_preview_detects_intra_file_duplicates():
    client, _, _ = _client_for()
    csv_content = (
        "first_name,last_name,registration_number\n"
        "Junior,Tshilombo,MAT-100\n"
        "Junior,Tshilombo,MAT-100\n"
    )
    report = client.post("/students/import/preview", json={"csv_content": csv_content}).json()
    # La première occurrence reste valide, la seconde porte les deux erreurs.
    assert report["valid_count"] == 1
    assert report["error_count"] == 1
    assert report["errors"][0]["line"] == 3
    assert any("Matricule duplique" in msg for msg in report["errors"][0]["errors"])
    assert any("Doublon de nom" in msg for msg in report["errors"][0]["errors"])


def test_preview_detects_existing_registration_number():
    client, container, _ = _client_for()
    _seed_student(container, "Existant", "Eleve", "MAT-500")
    csv_content = (
        "first_name,last_name,registration_number\n"
        "Nouveau,Eleve,MAT-500\n"
    )
    report = client.post("/students/import/preview", json={"csv_content": csv_content}).json()
    assert report["error_count"] == 1
    assert any("deja attribue" in msg for msg in report["errors"][0]["errors"])


def test_preview_surfaces_potential_duplicates_from_database():
    client, container, _ = _client_for()
    _seed_student(container, "Junior", "Tshilombo")
    csv_content = (
        "first_name,last_name\n"
        "Junior,Tshilombo\n"
    )
    report = client.post("/students/import/preview", json={"csv_content": csv_content}).json()
    assert report["valid_count"] == 1
    assert len(report["valid_rows"][0]["potential_duplicates"]) >= 1


def test_commit_writes_validated_rows():
    client, container, _ = _client_for()
    csv_content = (
        "first_name,last_name,email,registration_number\n"
        "Junior,Tshilombo,junior@test.cd,MAT-001\n"
        "Marie,Kabongo,,MAT-002\n"
    )
    preview = client.post("/students/import/preview", json={"csv_content": csv_content}).json()
    resp = client.post(
        "/students/import/commit",
        json={"preview_id": preview["preview_id"]},
    )
    assert resp.status_code == 200, resp.text
    report = resp.json()
    assert report["created_count"] == 2
    assert report["failed_count"] == 0

    with container._database.connect() as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM students WHERE tenant_id = ?", (str(TEST_TENANT_ID),)
        ).fetchone()[0]
    assert count == 2


def test_commit_reports_failed_rows_without_rolling_back_others():
    client, container, _ = _client_for()
    csv_content = (
        "first_name,last_name,registration_number\n"
        "Valide,Importe,MAT-002\n"
        "Autre,Import,MAT-003\n"
    )
    preview = client.post(
        "/students/import/preview", json={"csv_content": csv_content}
    ).json()
    # Une inscription concurrente prend le matricule après la prévisualisation.
    _seed_student(container, "Concurrent", "Matricule", "MAT-002")
    resp = client.post(
        "/students/import/commit",
        json={"preview_id": preview["preview_id"]},
    )
    assert resp.status_code == 200
    report = resp.json()
    assert report["created_count"] == 1
    assert report["failed_count"] == 1
    assert report["created"][0]["registration_number"] == "MAT-003"
    assert "deja attribue" in report["failed"][0]["error"]


def test_import_is_admin_only():
    teacher_client, _, _ = _client_for("TEACHER")
    resp = teacher_client.post("/students/import/preview", json={"csv_content": "first_name,last_name\nA,B\n"})
    assert resp.status_code == 403
    resp = teacher_client.post(
        "/students/import/commit", json={"preview_id": str(uuid4())}
    )
    assert resp.status_code == 403


def test_import_commit_requires_an_existing_preview_and_rejects_client_rows():
    client, _, _ = _client_for()
    forged = client.post(
        "/students/import/commit",
        json={"rows": [{"line": 2, "first_name": "Forgé", "last_name": "Client"}]},
    )
    assert forged.status_code == 422

    unknown_preview = client.post(
        "/students/import/commit",
        json={"preview_id": str(uuid4())},
    )
    assert unknown_preview.status_code == 400
    assert "Prévisualisation introuvable" in unknown_preview.json()["detail"]


def test_import_preview_is_bound_to_actor_and_consumed_once():
    client, container, owner = _client_for()
    csv_content = "first_name,last_name\nAlice,Import\n"
    preview = client.post(
        "/students/import/preview", json={"csv_content": csv_content}
    ).json()
    with pytest.raises(ValueError, match="Prévisualisation introuvable"):
        container._student_import_preview_repository().consume(
            UUID(preview["preview_id"]), uuid4(), owner.id
        )

    other_user = User(
        uuid4(), f"other-{uuid4().hex[:6]}@example.test", "hash", "ADMIN"
    )
    container._user_repository().save(other_user)
    seed_membership(container, other_user.id, role="ADMIN")
    other_token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=other_user.id, role="ADMIN", tenant_id=TEST_TENANT_ID,
    )
    other_client = TestClient(client.app)
    other_client.headers["Authorization"] = f"Bearer {other_token}"
    denied = other_client.post(
        "/students/import/commit",
        json={"preview_id": preview["preview_id"]},
    )
    assert denied.status_code == 400

    accepted = client.post(
        "/students/import/commit",
        json={"preview_id": preview["preview_id"]},
    )
    assert accepted.status_code == 200
    with container._database.connect() as connection:
        stored_payload = connection.execute(
            "SELECT payload_json FROM student_import_previews WHERE preview_id = ?",
            (preview["preview_id"],),
        ).fetchone()["payload_json"]
    assert stored_payload == "[]"
    replay = client.post(
        "/students/import/commit",
        json={"preview_id": preview["preview_id"]},
    )
    assert replay.status_code == 400
    assert "déjà été utilisée" in replay.json()["detail"]


def test_expired_import_preview_is_rejected_and_purged():
    client, container, _ = _client_for()
    preview = client.post(
        "/students/import/preview",
        json={"csv_content": "first_name,last_name\nExpired,Lot\n"},
    ).json()
    with container._database.connect() as connection:
        connection.execute(
            "UPDATE student_import_previews SET expires_at = ? WHERE preview_id = ?",
            ("2000-01-01T00:00:00+00:00", preview["preview_id"]),
        )

    response = client.post(
        "/students/import/commit",
        json={"preview_id": preview["preview_id"]},
    )
    assert response.status_code == 400
    assert "expiré" in response.json()["detail"]
    with container._database.connect() as connection:
        remaining = connection.execute(
            "SELECT COUNT(*) FROM student_import_previews WHERE preview_id = ?",
            (preview["preview_id"],),
        ).fetchone()[0]
    assert remaining == 0


def test_rejects_unknown_duplicate_or_missing_csv_columns_and_extra_cells():
    client, _, _ = _client_for()
    duplicate_header = client.post(
        "/students/import/preview",
        json={"csv_content": "first_name,last_name,first_name\nA,B,C\n"},
    )
    assert duplicate_header.status_code == 400
    assert "en-têtes" in duplicate_header.json()["detail"]

    extra_cell = client.post(
        "/students/import/preview",
        json={"csv_content": "first_name,last_name\nA,B,C\n"},
    )
    assert extra_cell.status_code == 400
    assert "trop de colonnes" in extra_cell.json()["detail"]
    bad_unknown = client.post("/students/import/preview", json={
        "csv_content": "first_name,last_name,grade\nA,B,5\n"})
    assert bad_unknown.status_code == 400
    assert "Colonnes inconnues" in bad_unknown.json()["detail"]

    bad_missing = client.post("/students/import/preview", json={
        "csv_content": "first_name\nA\n"})
    assert bad_missing.status_code == 400
    assert "obligatoires manquantes" in bad_missing.json()["detail"]
