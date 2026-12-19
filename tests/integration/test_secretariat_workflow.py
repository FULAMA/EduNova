from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from src.infrastructure.persistence.database import SQLiteDatabase
from src.infrastructure.repositories.sqlite_school_document_request_repository import SQLiteSchoolDocumentRequestRepository
from src.infrastructure.repositories.sqlite_secretariat_workflow_repository import SQLiteSecretariatWorkflowRepository


@pytest.fixture
def secretariat():
    db = SQLiteDatabase(":memory:")
    db.initialize()
    tenant, admin, assignee, requester, student = uuid4(), uuid4(), uuid4(), uuid4(), uuid4()
    with db.connect() as conn:
        conn.execute("INSERT INTO tenants(id,name,slug,active) VALUES(?,?,?,1)",
                     (str(tenant), "École secrétariat", f"secretariat-{tenant.hex}"))
        for user_id, email, role in (
            (admin, "admin@secretariat.cd", "ADMIN"),
            (assignee, "prof@secretariat.cd", "PROF"),
            (requester, "parent@secretariat.cd", "PARENT"),
        ):
            conn.execute(
                """INSERT INTO users(id,email,password_hash,role,is_active,lifecycle_status,two_factor_enabled,two_factor_secret)
                   VALUES(?,?,?, ?,1,'ACTIVE',0,NULL)""",
                (str(user_id), email, "test-hash", role),
            )
        for user_id, role in ((admin, "ADMIN"), (assignee, "PROF")):
            conn.execute(
                """INSERT INTO memberships(id,user_id,tenant_id,role,active,lifecycle_status)
                   VALUES(?,?,?,?,1,'ACTIVE')""",
                (str(uuid4()), str(user_id), str(tenant), role),
            )
        conn.execute(
            """INSERT INTO students(id,tenant_id,first_name,last_name,email,phone,active,registration_number,lifecycle_status)
               VALUES(?,?,?,?,?,?,1,?,'ENROLLED')""",
            (str(student), str(tenant), "Junior", "Mwamba", None, None, "EL-001"),
        )
    requests = SQLiteSchoolDocumentRequestRepository(db)
    request = requests.create(tenant, student, requester, "PARENT", "ENROLLMENT_CERTIFICATE", None)
    yield db, tenant, admin, assignee, requester, student, request, requests
    if db._connection:
        db._connection.close()


def test_submission_creates_private_in_app_notifications_for_admin_and_direction(secretariat):
    db, tenant, admin, assignee, requester, student, request, requests = secretariat
    workflow = SQLiteSecretariatWorkflowRepository(db)
    admin_notifications = workflow.list_notifications(tenant, admin)
    assert len(admin_notifications) == 1
    assert admin_notifications[0]["title"] == "Nouvelle demande administrative"
    assert workflow.list_notifications(tenant, assignee) == []
    assert "parent@secretariat.cd" not in admin_notifications[0]["body"]


def test_assignment_progress_and_completion_are_audited_and_notify_assignee(secretariat):
    db, tenant, admin, assignee, requester, student, request, requests = secretariat
    workflow = SQLiteSecretariatWorkflowRepository(db)
    due = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    item = workflow.assign(tenant, request["id"], admin, assignee, due, "Vérifier les pièces.")
    assert item["assigned_to"] == str(assignee)
    assert item["work_status"] == "OPEN"
    assert workflow.list_notifications(tenant, assignee)[0]["title"] == "Nouveau dossier du secrétariat"
    in_progress = workflow.update_status(tenant, request["id"], assignee, "IN_PROGRESS")
    assert in_progress["work_status"] == "IN_PROGRESS"
    with pytest.raises(ValueError):
        workflow.update_status(tenant, request["id"], assignee, "COMPLETED")
    requests.decide(tenant, request["id"], admin, "ADMIN", "APPROVED", None)
    with db.connect() as conn:
        conn.execute("UPDATE school_document_requests SET status='ISSUED' WHERE id=?", (request["id"],))
    completed = workflow.update_status(tenant, request["id"], assignee, "COMPLETED")
    assert completed["work_status"] == "COMPLETED"
    assert workflow.list_items(tenant, status="COMPLETED")[0]["request_id"] == request["id"]


def test_assignee_cannot_take_over_another_member_work_item_and_notifications_are_private(secretariat):
    db, tenant, admin, assignee, requester, student, request, requests = secretariat
    workflow = SQLiteSecretariatWorkflowRepository(db)
    workflow.assign(tenant, request["id"], admin, assignee)
    with pytest.raises(PermissionError):
        workflow.update_status(tenant, request["id"], requester, "IN_PROGRESS", actor_role="PARENT")
    notifications = workflow.list_notifications(tenant, admin)
    workflow.mark_notification_read(tenant, admin, notifications[0]["id"])
    assert workflow.list_notifications(tenant, admin, unread_only=True) == []
    assert len(workflow.list_notifications(uuid4(), admin)) == 0


def test_assignment_rejects_non_staff_and_expired_due_dates(secretariat):
    db, tenant, admin, assignee, requester, student, request, requests = secretariat
    workflow = SQLiteSecretariatWorkflowRepository(db)
    with pytest.raises(LookupError):
        workflow.assign(tenant, request["id"], admin, requester)
    expired = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    with pytest.raises(ValueError):
        workflow.assign(tenant, request["id"], admin, assignee, expired)


def test_assignment_rejects_membership_with_stale_active_flag(secretariat):
    db, tenant, admin, assignee, requester, student, request, requests = secretariat
    workflow = SQLiteSecretariatWorkflowRepository(db)
    with db.connect() as conn:
        conn.execute(
            "UPDATE memberships SET lifecycle_status='SUSPENDED' WHERE tenant_id=? AND user_id=?",
            (str(tenant), str(assignee)),
        )
    with pytest.raises(LookupError):
        workflow.assign(tenant, request["id"], admin, assignee)
    assert workflow.list_items(tenant)[0]["assigned_to"] is None


def test_new_document_request_does_not_notify_suspended_admin_with_stale_active_flag(secretariat):
    db, tenant, admin, assignee, requester, student, request, requests = secretariat
    with db.connect() as conn:
        conn.execute("UPDATE memberships SET lifecycle_status='SUSPENDED' WHERE tenant_id=? AND user_id=?",
                     (str(tenant), str(admin)))
    requests.create(tenant, student, requester, "PARENT", "SCHOOLING_CERTIFICATE", "Test")
    workflow = SQLiteSecretariatWorkflowRepository(db)
    assert len(workflow.list_notifications(tenant, admin)) == 1



def test_intelligence_summary_counts_queue_without_exposing_personal_details(secretariat):
    db, tenant, admin, assignee, requester, student, request, requests = secretariat
    workflow = SQLiteSecretariatWorkflowRepository(db)
    initial = workflow.intelligence_summary(tenant)
    assert initial["requests_awaiting_assignment"] == 1
    assert initial["work_items_by_status"] == {}
    workflow.assign(tenant, request["id"], admin, assignee)
    with db.connect() as conn:
        conn.execute(
            "UPDATE secretariat_work_items SET due_at=? WHERE request_id=?",
            ("2000-01-01T00:00:00+00:00", request["id"]),
        )
    summary = workflow.intelligence_summary(tenant)
    assert summary["work_items_by_status"] == {"OPEN": 1}
    assert summary["overdue_open_items"] == 1
    assert summary["requests_awaiting_assignment"] == 0
    assert "Junior" not in str(summary)
    assert "parent@secretariat.cd" not in str(summary)
    assert workflow.intelligence_summary(uuid4())["overdue_open_items"] == 0
