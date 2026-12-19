import base64
import os
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from src.identity.domain.entities.user import User
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from tests.integration.test_issued_school_documents_http import seed_school_enrollment
from tests.integration.test_parent_portal_http import _make_client
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership
from src.infrastructure.repositories.sqlite_secretariat_workflow_repository import SQLiteSecretariatWorkflowRepository


def _staff_client(container):
    staff = User(uuid4(), f"admin-{uuid4().hex[:6]}@edunova.test", "hash", "ADMIN")
    container._user_repository().save(staff)
    seed_membership(container, staff.id, role="ADMIN")
    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=staff.id, role="ADMIN", tenant_id=TEST_TENANT_ID,
    )
    client = TestClient(create_app(container))
    client.headers.update({"Authorization": f"Bearer {token}"})
    return client, staff


def test_parent_can_submit_and_track_request_only_for_linked_child():
    parent_client, container, parent = _make_client("PARENT")
    student_id = uuid4()
    with container._database.connect() as connection:
        connection.execute(
            "INSERT INTO students (id, tenant_id, first_name, last_name, active) VALUES (?, ?, 'Junior', 'Mbuyi', 1)",
            (str(student_id), str(TEST_TENANT_ID)),
        )
    admin_client, admin = _staff_client(container)
    container.link_parent_student().execute(
        TEST_TENANT_ID, parent.id, student_id, "FATHER", admin.id,
    )

    response = parent_client.post("/parent-portal/document-requests", json={
        "student_id": str(student_id),
        "document_type": "ENROLLMENT_CERTIFICATE",
        "purpose": "Dossier administratif",
    })
    assert response.status_code == 201, response.text
    request = response.json()
    assert request["status"] == "PENDING"
    assert request["requester_role"] == "PARENT"

    assert len(parent_client.get("/parent-portal/document-requests").json()) == 1
    assert len(admin_client.get("/document-requests?status=PENDING").json()) == 1

    duplicate = parent_client.post("/parent-portal/document-requests", json={
        "student_id": str(student_id), "document_type": "ENROLLMENT_CERTIFICATE",
    })
    assert duplicate.status_code == 409

    unrelated = uuid4()
    denied = parent_client.post("/parent-portal/document-requests", json={
        "student_id": str(unrelated), "document_type": "SCHOOLING_CERTIFICATE",
    })
    assert denied.status_code == 403


def test_staff_must_give_reason_to_reject_and_decisions_are_audited():
    parent_client, container, parent = _make_client("PARENT")
    student_id = uuid4()
    with container._database.connect() as connection:
        connection.execute(
            "INSERT INTO students (id, tenant_id, first_name, last_name, active) VALUES (?, ?, 'Junior', 'Mbuyi', 1)",
            (str(student_id), str(TEST_TENANT_ID)),
        )
    staff_client, staff = _staff_client(container)
    container.link_parent_student().execute(
        TEST_TENANT_ID, parent.id, student_id, "MOTHER", staff.id,
    )
    created = parent_client.post("/parent-portal/document-requests", json={
        "student_id": str(student_id), "document_type": "SCHOOLING_CERTIFICATE",
    })
    request_id = created.json()["id"]

    no_reason = staff_client.post(f"/document-requests/{request_id}/decision", json={
        "decision": "REJECTED",
    })
    assert no_reason.status_code == 409

    rejected = staff_client.post(f"/document-requests/{request_id}/decision", json={
        "decision": "REJECTED", "reason": "Inscription active non confirmÃ©e.",
    })
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "REJECTED"
    with container._database.connect() as connection:
        audit = connection.execute(
            "SELECT action, actor_user_id FROM school_document_request_audit WHERE request_id = ? ORDER BY occurred_at",
            (request_id,),
        ).fetchall()
    assert [row["action"] for row in audit] == ["SUBMITTED", "REJECTED"]
    assert audit[-1]["actor_user_id"] == str(staff.id)



def test_rejected_document_request_completes_secretariat_work_item_through_outbox():
    parent_client, container, parent = _make_client("PARENT")
    student_id = uuid4()
    with container._database.connect() as connection:
        connection.execute(
            "INSERT INTO students (id, tenant_id, first_name, last_name, active) VALUES (?, ?, 'Junior', 'Mbuyi', 1)",
            (str(student_id), str(TEST_TENANT_ID)),
        )
    staff_client, staff = _staff_client(container)
    container.link_parent_student().execute(
        TEST_TENANT_ID, parent.id, student_id, "MOTHER", staff.id,
    )
    created = parent_client.post("/parent-portal/document-requests", json={
        "student_id": str(student_id), "document_type": "SCHOOLING_CERTIFICATE",
    })
    assert created.status_code == 201, created.text
    request_id = UUID(created.json()["id"])

    secretariat = SQLiteSecretariatWorkflowRepository(container._database)
    assigned = secretariat.assign(TEST_TENANT_ID, request_id, staff.id, staff.id)
    assert assigned["work_status"] == "OPEN"

    rejected = staff_client.post(f"/document-requests/{request_id}/decision", json={
        "decision": "REJECTED", "reason": "Dossier incomplet.",
    })
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["status"] == "REJECTED"
    assert secretariat.get_item(TEST_TENANT_ID, request_id)["work_status"] == "OPEN"

    assert container.dispatch_integration_events() == 1
    completed = secretariat.get_item(TEST_TENANT_ID, request_id)
    assert completed["work_status"] == "COMPLETED"
    with container._database.connect() as connection:
        events = connection.execute(
            "SELECT event_type FROM secretariat_work_item_events WHERE work_item_id=? ORDER BY occurred_at",
            (completed["work_item_id"],),
        ).fetchall()
        outbox = connection.execute(
            "SELECT status FROM integration_outbox WHERE aggregate_id=?",
            (str(request_id),),
        ).fetchone()
    assert [row["event_type"] for row in events] == ["ASSIGNED", "SOURCE_REQUEST_RESOLVED"]
    assert outbox["status"] == "DELIVERED"

def test_approved_request_is_issued_once_and_atomically(monkeypatch):
    parent_client, container, parent = _make_client("PARENT")
    student_id = seed_school_enrollment(container)
    staff_client, staff = _staff_client(container)
    container.link_parent_student().execute(
        TEST_TENANT_ID, parent.id, student_id, "LEGAL_GUARDIAN", staff.id,
    )
    monkeypatch.setenv(
        "EDUNOVA_DOCUMENT_ENCRYPTION_KEY",
        base64.urlsafe_b64encode(os.urandom(32)).decode("ascii"),
    )

    created = parent_client.post("/parent-portal/document-requests", json={
        "student_id": str(student_id), "document_type": "ENROLLMENT_CERTIFICATE",
    })
    assert created.status_code == 201, created.text
    request_id = created.json()["id"]

    approved = staff_client.post(f"/document-requests/{request_id}/decision", json={
        "decision": "APPROVED",
    })
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "APPROVED"
    secretariat = SQLiteSecretariatWorkflowRepository(container._database)
    secretariat.assign(TEST_TENANT_ID, UUID(request_id), staff.id, staff.id)

    issued = staff_client.post(f"/document-requests/{request_id}/issue")
    assert issued.status_code == 200, issued.text
    assert issued.json()["status"] == "ISSUED"
    assert container.dispatch_integration_events() == 1
    assert secretariat.get_item(TEST_TENANT_ID, UUID(request_id))["work_status"] == "COMPLETED"
    document_id = issued.json()["issued_document_id"]
    assert document_id
    download = parent_client.get(f"/parent-portal/document-requests/{request_id}/download")
    assert download.status_code == 200
    assert download.content.startswith(b"%PDF")
    assert download.headers["cache-control"] == "private, no-store"
    timeline = staff_client.get(f"/students/{student_id}/documents/timeline")
    assert timeline.status_code == 200
    request_events = [event for event in timeline.json() if event["category"] == "DOCUMENT_REQUEST"]
    assert {event["action"] for event in request_events} == {"SUBMITTED", "APPROVED", "ISSUED"}

    issued_again = staff_client.post(f"/document-requests/{request_id}/issue")
    assert issued_again.status_code == 200
    assert issued_again.json()["issued_document_id"] == document_id

    with container._database.connect() as connection:
        docs = connection.execute(
            "SELECT COUNT(*) AS total FROM issued_school_documents WHERE request_id = ?",
            (request_id,),
        ).fetchone()["total"]
        audit = connection.execute(
            "SELECT action FROM school_document_request_audit WHERE request_id = ? ORDER BY occurred_at",
            (request_id,),
        ).fetchall()
    assert docs == 1
    assert [row["action"] for row in audit] == ["SUBMITTED", "APPROVED", "ISSUED"]


def test_student_can_request_only_own_document():
    student_client, container, student_user = _make_client("STUDENT")
    student_id = seed_school_enrollment(container)
    other_student_id = uuid4()
    with container._database.connect() as connection:
        connection.executemany(
            "INSERT INTO students (id, tenant_id, first_name, last_name, active) VALUES (?, ?, 'ElÃ¨ve', 'Test', 1)",
            [(str(other_student_id), str(TEST_TENANT_ID))],
        )
    container.link_student_account().execute(
        TEST_TENANT_ID, student_user.id, student_id, student_user.id,
    )

    own = student_client.post("/me/student/document-requests", json={
        "student_id": str(student_id), "document_type": "SCHOOLING_CERTIFICATE",
    })
    assert own.status_code == 201, own.text
    assert own.json()["requester_role"] == "STUDENT"

    other = student_client.post("/me/student/document-requests", json={
        "student_id": str(other_student_id), "document_type": "SCHOOLING_CERTIFICATE",
    })
    assert other.status_code == 403
    assert len(student_client.get("/me/student/document-requests").json()) == 1



def test_admin_queue_supports_tenant_scoped_filters_and_pagination():
    parent_client, container, parent = _make_client("PARENT")
    staff_client, staff = _staff_client(container)
    student_ids = [uuid4(), uuid4()]
    with container._database.connect() as connection:
        connection.executemany(
            "INSERT INTO students (id, tenant_id, first_name, last_name, active) VALUES (?, ?, ?, ?, 1)",
            [
                (str(student_ids[0]), str(TEST_TENANT_ID), "Junior", "Mbuyi"),
                (str(student_ids[1]), str(TEST_TENANT_ID), "Aline", "Kanku"),
            ],
        )
    for student_id in student_ids:
        container.link_parent_student().execute(
            TEST_TENANT_ID, parent.id, student_id, "FATHER", staff.id,
        )
    first = parent_client.post("/parent-portal/document-requests", json={
        "student_id": str(student_ids[0]), "document_type": "ENROLLMENT_CERTIFICATE",
    })
    second = parent_client.post("/parent-portal/document-requests", json={
        "student_id": str(student_ids[1]), "document_type": "SCHOOLING_CERTIFICATE",
    })
    assert first.status_code == 201
    assert second.status_code == 201

    all_requests = staff_client.get("/document-requests?limit=1&offset=0")
    assert all_requests.status_code == 200
    assert len(all_requests.json()) == 1

    filtered = staff_client.get(
        "/document-requests?search=junior&document_type=ENROLLMENT_CERTIFICATE&status=PENDING",
    )
    assert filtered.status_code == 200
    assert len(filtered.json()) == 1
    assert filtered.json()[0]["student_first_name"] == "Junior"

    invalid = staff_client.get("/document-requests?limit=201")
    assert invalid.status_code == 422

    parent_forbidden = parent_client.get("/document-requests")
    assert parent_forbidden.status_code == 403

