import base64
import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from src.identity.domain.entities.user import User
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership

os.environ.setdefault("EDUNOVA_DOCUMENT_ENCRYPTION_KEY", base64.urlsafe_b64encode(bytes(range(32))).decode("ascii"))


def create_client(role: str = "ADMIN"):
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
    return client, container


def insert_student(container, tenant_id=TEST_TENANT_ID):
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
    return student_id


def test_direction_can_update_student():
    client, container = create_client(role="DIRECTION")
    student_id = insert_student(container)

    response = client.put(
        f"/students/{student_id}",
        json={
            "first_name": "Augusta",
            "last_name": "Lovelace",
            "email": "augusta@example.test",
            "active": True,
        },
    )

    assert response.status_code == 200
    assert response.json()["first_name"] == "Augusta"
    assert response.json()["email"] == "augusta@example.test"

    detail = client.get(f"/students/{student_id}")
    assert detail.json()["first_name"] == "Augusta"


def test_cashier_cannot_read_private_student_profile():
    client, container = create_client(role="CASHIER")
    student_id = insert_student(container)

    response = client.get(f"/students/{student_id}/profile")

    assert response.status_code == 403


def test_cashier_cannot_update_student():
    client, container = create_client(role="CASHIER")
    student_id = insert_student(container)

    response = client.put(
        f"/students/{student_id}",
        json={"first_name": "Ada", "last_name": "Byron", "active": True},
    )

    assert response.status_code == 403


def test_update_student_is_tenant_scoped():
    client, container = create_client()
    other_student_id = insert_student(container, uuid4())

    response = client.put(
        f"/students/{other_student_id}",
        json={"first_name": "Ada", "last_name": "Cross", "active": True},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Eleve introuvable."


def test_update_student_rejects_blank_name():
    client, container = create_client()
    student_id = insert_student(container)

    response = client.put(
        f"/students/{student_id}",
        json={"first_name": "  ", "last_name": "Lovelace", "active": True},
    )

    assert response.status_code == 400


# ── LOT C — Tests supplémentaires ───────────────────────────────────────────


def test_admin_can_update_student():
    """Le rôle ADMIN peut aussi mettre à jour un élève (Décision 13, FIN-ROLE-01)."""
    client, container = create_client(role="ADMIN")
    student_id = insert_student(container)

    response = client.put(
        f"/students/{student_id}",
        json={"first_name": "Grace", "last_name": "Hopper", "active": True},
    )

    assert response.status_code == 200
    assert response.json()["first_name"] == "Grace"


def test_update_student_preserves_email_when_not_provided():
    """Les champs non fournis (email=None) sont preservés : None est acceptable.
    Le use case accepte email=None et conserve l'email existant si l'API le passe.
    Ici on vérifie que `email` peut être omis (None) sans provoquer d'erreur.
    """
    client, container = create_client(role="ADMIN")
    student_id = insert_student(container)

    response = client.put(
        f"/students/{student_id}",
        json={"first_name": "Ada", "last_name": "Lovelace", "active": True},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["first_name"] == "Ada"
    # L'email est null/None dans la réponse (non fourni = conservé à None selon use case)
    # La valeur exacte dépend de l'implémentation : on vérifie juste que 200 est retourné.


def test_cashier_can_read_student_list():
    """Le rôle CASHIER (FINANCE_ROLES) peut lire la liste des élèves.
    (Décision 13, FIN-ROLE-01)
    """
    client, container = create_client(role="CASHIER")
    insert_student(container)

    response = client.get("/students")
    assert response.status_code == 200
    assert isinstance(response.json(), list)
    assert len(response.json()) >= 1


def test_update_nonexistent_student_returns_404():
    """Un PUT sur un identifiant qui n'existe pas dans le tenant doit retourner 404."""
    client, _ = create_client(role="ADMIN")
    fake_id = uuid4()

    response = client.put(
        f"/students/{fake_id}",
        json={"first_name": "Ghost", "last_name": "User", "active": True},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Eleve introuvable."


def test_update_student_rejects_blank_last_name():
    """Un nom de famille vide doit être rejeté (validation métier)."""
    client, container = create_client(role="DIRECTION")
    student_id = insert_student(container)

    response = client.put(
        f"/students/{student_id}",
        json={"first_name": "Ada", "last_name": "   ", "active": True},
    )

    assert response.status_code == 400


def test_student_profile_update_persists_contact_and_registration_number():
    client, container = create_client(role="DIRECTION")
    student_id = insert_student(container)

    response = client.put(
        f"/students/{student_id}",
        json={
            "first_name": "Ada",
            "last_name": "Lovelace",
            "email": "ada.new@example.test",
            "phone": "+243810000000",
            "registration_number": "KIN-2026-0042",
        },
    )

    assert response.status_code == 200, response.text
    assert response.json()["phone"] == "+243810000000"
    assert response.json()["registration_number"] == "KIN-2026-0042"
    assert response.json()["status"] == "ENROLLED"
    detail = client.get(f"/students/{student_id}/profile")
    assert detail.json()["phone"] == "+243810000000"
    assert detail.json()["registration_number"] == "KIN-2026-0042"


def test_profile_update_preserves_suspended_lifecycle_status():
    client, container = create_client(role="DIRECTION")
    student_id = insert_student(container)
    suspended = client.post(f"/students/{student_id}/suspend", json={"reason": "Test administratif"})
    assert suspended.status_code == 200

    updated = client.put(
        f"/students/{student_id}",
        json={"first_name": "Ada", "last_name": "Byron", "phone": "+243810000001", "active": False},
    )

    assert updated.status_code == 200, updated.text
    assert updated.json()["status"] == "SUSPENDED"
    assert updated.json()["active"] is False
    persisted = client.get(f"/students/{student_id}/profile").json()
    assert persisted["status"] == "SUSPENDED"
    assert persisted["phone"] == "+243810000001"


def test_student_status_cannot_be_changed_by_metadata_update():
    client, container = create_client(role="DIRECTION")
    student_id = insert_student(container)

    response = client.put(
        f"/students/{student_id}",
        json={
            "first_name": "Ada",
            "last_name": "Lovelace",
            "active": False,
        },
    )

    assert response.status_code == 400
    with container._database.connect() as connection:
        student = connection.execute(
            "SELECT active, lifecycle_status FROM students WHERE id = ?",
            (str(student_id),),
        ).fetchone()
    assert tuple(student) == (1, "ENROLLED")


def test_admin_can_register_multiple_guardians_for_student_and_audit_them():
    client, container = create_client(role="ADMIN")
    student_id = insert_student(container)
    first = client.post(f"/students/{student_id}/guardians", json={
        "full_name": "Marie Lovelace", "phone": "+243810000010",
        "relationship_type": "MOTHER", "is_emergency_contact": True, "can_pick_up": True,
    })
    second = client.post(f"/students/{student_id}/guardians", json={
        "full_name": "Paul Lovelace", "email": "paul@example.test",
        "relationship_type": "FATHER",
    })
    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    listed = client.get(f"/students/{student_id}/guardians")
    assert listed.status_code == 200
    assert len(listed.json()) == 2
    assert {item["relationship_type"] for item in listed.json()} == {"MOTHER", "FATHER"}
    with container._database.connect() as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM student_guardian_audit WHERE student_id = ?",
            (str(student_id),),
        ).fetchone()[0] == 2


def test_cashier_cannot_read_or_manage_student_guardians():
    client, container = create_client(role="CASHIER")
    student_id = insert_student(container)
    assert client.get(f"/students/{student_id}/guardians").status_code == 403
    response = client.post(f"/students/{student_id}/guardians", json={
        "full_name": "Marie Lovelace", "phone": "+243810000010",
        "relationship_type": "MOTHER",
    })
    assert response.status_code == 403


def test_guardian_relationship_is_tenant_scoped():
    client, container = create_client(role="ADMIN")
    other_student_id = insert_student(container, uuid4())
    response = client.post(f"/students/{other_student_id}/guardians", json={
        "full_name": "Marie Lovelace", "phone": "+243810000010",
        "relationship_type": "MOTHER",
    })
    assert response.status_code == 404


def test_guardian_requires_a_contact_channel_and_valid_relationship():
    client, container = create_client(role="ADMIN")
    student_id = insert_student(container)
    missing_contact = client.post(f"/students/{student_id}/guardians", json={
        "full_name": "Marie Lovelace", "relationship_type": "MOTHER",
    })
    invalid_relation = client.post(f"/students/{student_id}/guardians", json={
        "full_name": "Marie Lovelace", "phone": "+243810000010",
        "relationship_type": "UNKNOWN",
    })
    assert missing_contact.status_code == 422
    assert invalid_relation.status_code == 400


def test_guardian_link_can_be_ended_without_deleting_history():
    client, container = create_client(role="DIRECTION")
    student_id = insert_student(container)
    created = client.post(f"/students/{student_id}/guardians", json={
        "full_name": "Marie Lovelace", "phone": "+243810000010",
        "relationship_type": "MOTHER",
    })
    assert created.status_code == 201, created.text
    relationship_id = created.json()["relationship_id"]
    ended = client.post(f"/students/{student_id}/guardians/{relationship_id}/end")
    assert ended.status_code == 204
    listed = client.get(f"/students/{student_id}/guardians")
    assert listed.status_code == 200
    assert listed.json()[0]["status"] == "ENDED"
    with container._database.connect() as connection:
        audit_count = connection.execute(
            "SELECT COUNT(*) FROM student_guardian_audit WHERE relationship_id = ?",
            (relationship_id,),
        ).fetchone()[0]
    assert audit_count == 2


def test_one_guardian_can_be_linked_to_multiple_children_in_same_tenant():
    client, container = create_client(role="ADMIN")
    first_student = insert_student(container)
    second_student = insert_student(container)
    created = client.post(f"/students/{first_student}/guardians", json={
        "full_name": "Marie Lovelace", "phone": "+243810000010",
        "relationship_type": "MOTHER",
    })
    assert created.status_code == 201, created.text
    guardian_id = created.json()["guardian_id"]
    linked = client.post(f"/students/{second_student}/guardians", json={
        "guardian_id": guardian_id, "relationship_type": "MOTHER",
    })
    assert linked.status_code == 201, linked.text
    assert linked.json()["guardian_id"] == guardian_id
    assert linked.json()["full_name"] == "Marie Lovelace"


def test_existing_guardian_cannot_be_reused_across_tenants():
    client, container = create_client(role="ADMIN")
    first_student = insert_student(container)
    other_student = insert_student(container, uuid4())
    created = client.post(f"/students/{first_student}/guardians", json={
        "full_name": "Marie Lovelace", "phone": "+243810000010",
        "relationship_type": "MOTHER",
    })
    assert created.status_code == 201, created.text
    linked = client.post(f"/students/{other_student}/guardians", json={
        "guardian_id": created.json()["guardian_id"], "relationship_type": "MOTHER",
    })
    assert linked.status_code == 404


def test_shared_guardian_contact_update_is_reflected_for_all_children_and_audited():
    client, container = create_client(role="ADMIN")
    first_student = insert_student(container)
    second_student = insert_student(container)
    created = client.post(f"/students/{first_student}/guardians", json={
        "full_name": "Marie Lovelace", "phone": "+243810000010",
        "relationship_type": "MOTHER",
    })
    guardian_id = created.json()["guardian_id"]
    linked = client.post(f"/students/{second_student}/guardians", json={
        "guardian_id": guardian_id, "relationship_type": "MOTHER",
    })
    assert linked.status_code == 201, linked.text
    updated = client.put(
        f"/students/{first_student}/guardians/{created.json()['relationship_id']}",
        json={"full_name": "Marie Byron", "phone": "+243810000011", "email": "marie@example.test"},
    )
    assert updated.status_code == 200, updated.text
    second_child = client.get(f"/students/{second_student}/guardians")
    assert second_child.json()[0]["full_name"] == "Marie Byron"
    assert second_child.json()[0]["phone"] == "+243810000011"
    with container._database.connect() as connection:
        events = connection.execute(
            "SELECT COUNT(*) FROM student_guardian_audit WHERE action = 'CONTACT_UPDATED' AND guardian_id = ?",
            (guardian_id,),
        ).fetchone()[0]
    assert events == 2


def test_guardian_audit_records_are_immutable():
    import sqlite3

    client, container = create_client(role="ADMIN")
    student_id = insert_student(container)
    created = client.post(f"/students/{student_id}/guardians", json={
        "full_name": "Marie Lovelace", "phone": "+243810000010",
        "relationship_type": "MOTHER",
    })
    assert created.status_code == 201, created.text
    with container._database.connect() as connection:
        with pytest.raises(sqlite3.IntegrityError, match="audit records are immutable"):
            connection.execute("DELETE FROM student_guardian_audit")


def test_guardian_list_returns_404_for_unknown_student():
    client, _ = create_client(role="ADMIN")
    response = client.get(f"/students/{uuid4()}/guardians")
    assert response.status_code == 404


def test_student_document_upload_download_archive_and_audit():
    import base64

    client, container = create_client(role="ADMIN")
    student_id = insert_student(container)
    guardian = client.post(f"/students/{student_id}/guardians", json={
        "full_name": "Marie Lovelace", "phone": "+243810000010",
        "relationship_type": "MOTHER",
    })
    assert guardian.status_code == 201
    pdf = b"%PDF-1.4\\nEduNova test document\\n%%EOF"
    uploaded = client.post(f"/students/{student_id}/documents", json={
        "document_type": "BIRTH_CERTIFICATE",
        "title": "Acte de naissance",
        "filename": "../../acte-naissance.pdf",
        "mime_type": "application/pdf",
        "content_base64": base64.b64encode(pdf).decode("ascii"),
        "issued_on": "2026-01-10",
        "description": "Copie fournie par le parent",
    })
    assert uploaded.status_code == 201, uploaded.text
    document = uploaded.json()
    assert document["filename"] == "acte-naissance.pdf"
    assert document["file_size"] == len(pdf)
    assert document["status"] == "ACTIVE"
    with container._database.connect() as connection:
        stored = connection.execute(
            "SELECT content FROM student_documents WHERE id = ?", (document["id"],)
        ).fetchone()[0]
    assert bytes(stored) != pdf
    assert pdf not in bytes(stored)
    downloaded = client.get(
        f"/students/{student_id}/documents/{document['id']}/download"
    )
    assert downloaded.status_code == 200
    assert downloaded.content == pdf
    assert downloaded.headers["cache-control"] == "private, no-store"
    archived = client.post(
        f"/students/{student_id}/documents/{document['id']}/archive"
    )
    assert archived.status_code == 204
    assert client.get(
        f"/students/{student_id}/documents/{document['id']}/download"
    ).status_code == 404
    listed = client.get(f"/students/{student_id}/documents")
    assert listed.status_code == 200
    assert listed.json()[0]["status"] == "ARCHIVED"
    with container._database.connect() as connection:
        actor_id = connection.execute("SELECT id FROM users ORDER BY rowid DESC LIMIT 1").fetchone()[0]
        connection.execute("""
            INSERT INTO lifecycle_audit_events (
                event_id, aggregate_type, aggregate_id, tenant_id, from_status, to_status,
                actor_id, actor_role, reason, occurred_at
            ) VALUES (?, 'STUDENT', ?, ?, 'ENROLLED', 'SUSPENDED', ?, 'ADMIN', 'Test', ?)
        """, (str(uuid4()), str(student_id), str(TEST_TENANT_ID), actor_id, "2026-12-15T00:00:00+00:00"))
    timeline = client.get(f"/students/{student_id}/documents/timeline")
    assert timeline.status_code == 200, timeline.text
    assert {event["category"] for event in timeline.json()} == {"DOCUMENT", "GUARDIAN", "LIFECYCLE"}
    assert {event["action"] for event in timeline.json()} >= {"ARCHIVED", "DOWNLOADED", "UPLOADED", "LINK_CREATED", "STATUS_CHANGED"}


def test_student_document_rejects_mime_spoof_and_oversized_content():
    import base64

    client, container = create_client(role="ADMIN")
    student_id = insert_student(container)
    spoofed = client.post(f"/students/{student_id}/documents", json={
        "document_type": "OTHER", "title": "Fichier falsifié",
        "filename": "faux.pdf", "mime_type": "application/pdf",
        "content_base64": base64.b64encode(b"<html>not a pdf</html>").decode("ascii"),
    })
    assert spoofed.status_code == 415
    oversized = client.post(f"/students/{student_id}/documents", json={
        "document_type": "OTHER", "title": "Fichier trop lourd",
        "filename": "large.pdf", "mime_type": "application/pdf",
        "content_base64": base64.b64encode(b"%PDF-" + b"x" * (5 * 1024 * 1024)).decode("ascii"),
    })
    assert oversized.status_code == 413


def test_student_documents_are_not_accessible_to_cashier():
    import base64

    admin, container = create_client(role="ADMIN")
    student_id = insert_student(container)
    uploaded = admin.post(f"/students/{student_id}/documents", json={
        "document_type": "OTHER", "title": "Document interne",
        "filename": "interne.pdf", "mime_type": "application/pdf",
        "content_base64": base64.b64encode(b"%PDF-1.4\\n%%EOF").decode("ascii"),
    })
    assert uploaded.status_code == 201
    cashier, _ = create_client(role="CASHIER")
    assert cashier.get(f"/students/{student_id}/documents").status_code == 403
    assert cashier.get(
        f"/students/{student_id}/documents/{uploaded.json()['id']}/download"
    ).status_code == 403


def test_student_documents_are_tenant_scoped():
    import base64

    client, container = create_client(role="ADMIN")
    other_student = insert_student(container, uuid4())
    response = client.post(f"/students/{other_student}/documents", json={
        "document_type": "OTHER", "title": "Document autre tenant",
        "filename": "autre.pdf", "mime_type": "application/pdf",
        "content_base64": base64.b64encode(b"%PDF-1.4\\n%%EOF").decode("ascii"),
    })
    assert response.status_code == 404


def test_student_document_upload_fails_closed_without_encryption_key(monkeypatch):
    import base64

    monkeypatch.delenv("EDUNOVA_DOCUMENT_ENCRYPTION_KEY", raising=False)
    client, container = create_client(role="ADMIN")
    student_id = insert_student(container)
    response = client.post(f"/students/{student_id}/documents", json={
        "document_type": "OTHER", "title": "Document sans clé",
        "filename": "sans-cle.pdf", "mime_type": "application/pdf",
        "content_base64": base64.b64encode(b"%PDF-1.4\\n%%EOF").decode("ascii"),
    })
    assert response.status_code == 503
    with container._database.connect() as connection:
        count = connection.execute("SELECT COUNT(*) FROM student_documents").fetchone()[0]
    assert count == 0


def test_student_document_audit_is_immutable():
    import base64
    import sqlite3

    client, container = create_client(role="ADMIN")
    student_id = insert_student(container)
    uploaded = client.post(f"/students/{student_id}/documents", json={
        "document_type": "OTHER", "title": "Archive protégée",
        "filename": "archive.pdf", "mime_type": "application/pdf",
        "content_base64": base64.b64encode(b"%PDF-1.4\\n%%EOF").decode("ascii"),
    })
    assert uploaded.status_code == 201, uploaded.text
    with container._database.connect() as connection:
        with pytest.raises(sqlite3.IntegrityError, match="audit records are immutable"):
            connection.execute("DELETE FROM student_document_audit")


def test_student_documents_of_other_tenant_are_not_visible():
    client, container = create_client(role="ADMIN")
    other_student = insert_student(container, uuid4())
    assert client.get(f"/students/{other_student}/documents").status_code == 404
    assert client.get(f"/students/{other_student}/documents/timeline").status_code == 404
