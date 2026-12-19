from datetime import date
from uuid import uuid4

from src.school.domain.entities.school_profile import SchoolProfile
from tests.integration.test_students_update_http import create_client, insert_student
from tests.support.tenant import TEST_TENANT_ID


def seed_school_enrollment(container):
    student_id = insert_student(container)
    actor_row = None
    with container._database.connect() as connection:
        actor_row = connection.execute("SELECT id FROM users LIMIT 1").fetchone()
        actor_id = actor_row["id"]
        year_id = str(uuid4())
        class_id = str(uuid4())
        enrollment_id = str(uuid4())
        connection.execute(
            "INSERT INTO academic_years (id, tenant_id, label, start_date, end_date, status) VALUES (?, ?, ?, ?, ?, ?)",
            (year_id, str(TEST_TENANT_ID), "2026-2027", "2026-09-01", "2027-07-31", "ACTIVE"),
        )
        connection.execute(
            "INSERT INTO academic_classes (id, tenant_id, name) VALUES (?, ?, ?)",
            (class_id, str(TEST_TENANT_ID), "6e secondaire"),
        )
        connection.execute(
            """
            INSERT INTO enrollments (
                id, tenant_id, student_id, academic_year_id, academic_class_id,
                enrollment_date, end_date, status, previous_establishment,
                previous_class, transfer_reason
            ) VALUES (?, ?, ?, ?, ?, ?, NULL, 'ACTIVE', NULL, NULL, NULL)
            """,
            (enrollment_id, str(TEST_TENANT_ID), str(student_id), year_id, class_id, date(2026, 9, 5).isoformat()),
        )
    container._school_profile_repository().save(
        SchoolProfile(
            tenant_id=TEST_TENANT_ID,
            legal_name="Institut de demonstration",
            display_name="Institut Demo",
            address="Kinshasa",
            phone="+243000000000",
        ),
        __import__("uuid").UUID(actor_id),
    )
    return student_id


def test_admin_can_issue_and_download_official_certificate():
    client, container = create_client()
    student_id = seed_school_enrollment(container)

    issued = client.post(
        f"/students/{student_id}/official-documents",
        json={"document_type": "ENROLLMENT_CERTIFICATE"},
    )
    assert issued.status_code == 201, issued.text
    payload = issued.json()
    assert payload["document_number"].startswith("AI-2026-2027-")
    assert len(payload["pdf_sha256"]) == 64
    with container._database.connect() as connection:
        stored = connection.execute(
            "SELECT pdf_content, pdf_nonce, snapshot_json, snapshot_nonce FROM issued_school_documents WHERE id = ?",
            (payload["id"],),
        ).fetchone()
    assert bytes(stored["pdf_content"])[:4] != b"%PDF"
    assert b"Ada" not in bytes(stored["snapshot_json"])
    assert len(stored["pdf_nonce"]) == 12
    assert len(stored["snapshot_nonce"]) == 12

    listed = client.get(f"/students/{student_id}/official-documents")
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    downloaded = client.get(
        f"/students/{student_id}/official-documents/{payload['id']}/download"
    )
    assert downloaded.status_code == 200
    assert downloaded.content.startswith(b"%PDF")
    assert downloaded.headers["x-document-sha256"] == payload["pdf_sha256"]
    assert downloaded.headers["cache-control"] == "private, no-store"

    timeline = client.get(f"/students/{student_id}/documents/timeline")
    assert timeline.status_code == 200
    assert any(event["category"] == "OFFICIAL_DOCUMENT" and event["action"] == "ISSUED"
               for event in timeline.json())


def test_issued_document_numbers_are_sequential_and_records_are_immutable():
    client, container = create_client()
    student_id = seed_school_enrollment(container)

    first = client.post(
        f"/students/{student_id}/official-documents",
        json={"document_type": "ENROLLMENT_CERTIFICATE"},
    ).json()
    second = client.post(
        f"/students/{student_id}/official-documents",
        json={"document_type": "SCHOOLING_CERTIFICATE"},
    ).json()
    assert first["document_number"].endswith("00001")
    assert second["document_number"].endswith("00002")

    with container._database.connect() as connection:
        import pytest
        with pytest.raises(Exception):
            connection.execute(
                "UPDATE issued_school_documents SET document_number = 'MODIFIED' WHERE id = ?",
                (first["id"],),
            )


def test_cashier_cannot_issue_official_documents():
    client, container = create_client(role="CASHIER")
    student_id = seed_school_enrollment(container)
    response = client.post(
        f"/students/{student_id}/official-documents",
        json={"document_type": "ENROLLMENT_CERTIFICATE"},
    )
    assert response.status_code == 403


def test_official_documents_are_tenant_scoped():
    client, container = create_client()
    other_student = insert_student(container, tenant_id=__import__("uuid").uuid4())
    response = client.get(f"/students/{other_student}/official-documents")
    assert response.status_code == 404


def test_issue_requires_active_enrollment_and_school_profile():
    client, container = create_client()
    student_id = insert_student(container)
    response = client.post(
        f"/students/{student_id}/official-documents",
        json={"document_type": "ENROLLMENT_CERTIFICATE"},
    )
    assert response.status_code == 409
    assert "profil de l'etablissement" in response.json()["detail"]


def test_issuing_document_fails_closed_without_encryption_key(monkeypatch):
    client, container = create_client()
    student_id = seed_school_enrollment(container)
    monkeypatch.delenv("EDUNOVA_DOCUMENT_ENCRYPTION_KEY", raising=False)

    response = client.post(
        f"/students/{student_id}/official-documents",
        json={"document_type": "ENROLLMENT_CERTIFICATE"},
    )
    assert response.status_code == 503
    with container._database.connect() as connection:
        count = connection.execute("SELECT COUNT(*) AS count FROM issued_school_documents").fetchone()["count"]
    assert count == 0
