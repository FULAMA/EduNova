from datetime import date, timedelta
from uuid import uuid4

import pytest

from src.infrastructure.persistence.database import SQLiteDatabase
from src.infrastructure.repositories.sqlite_student_support_repository import SQLiteStudentSupportRepository


@pytest.fixture
def support_context():
    db = SQLiteDatabase(":memory:")
    db.initialize()
    tenant, admin, teacher, student, period = uuid4(), uuid4(), uuid4(), uuid4(), uuid4()
    with db.connect() as conn:
        conn.execute("INSERT INTO tenants(id,name,slug,active) VALUES(?,?,?,1)",
                     (str(tenant), "École suivi", f"support-{tenant.hex}"))
        for user_id, email, role in (
            (admin, "admin@support.cd", "ADMIN"),
            (teacher, "teacher@support.cd", "PROF"),
        ):
            conn.execute(
                """INSERT INTO users(id,email,password_hash,role,is_active,lifecycle_status,two_factor_enabled,two_factor_secret)
                   VALUES(?,?,?, ?,1,'ACTIVE',0,NULL)""",
                (str(user_id), email, "test-hash", role),
            )
            conn.execute(
                """INSERT INTO memberships(id,user_id,tenant_id,role,active,lifecycle_status)
                   VALUES(?,?,?,?,1,'ACTIVE')""",
                (str(uuid4()), str(user_id), str(tenant), role),
            )
        conn.execute(
            """INSERT INTO students(id,tenant_id,first_name,last_name,email,phone,active,registration_number,lifecycle_status)
               VALUES(?,?,?,?,?,?,1,?,'ENROLLED')""",
            (str(student), str(tenant), "Amina", "Kanku", None, None, "EL-090"),
        )
        conn.execute(
            """INSERT INTO academic_periods(id,tenant_id,name,start_date,end_date,status)
               VALUES(?,?,?,?,?,'ACTIVE')""",
            (str(period), str(tenant), "Trimestre 1", "2026-09-01", "2026-12-20"),
        )
    yield db, SQLiteStudentSupportRepository(db), tenant, admin, teacher, student, period
    if db._connection:
        db._connection.close()


def _payload(student, period, teacher):
    return {
        "student_id": str(student), "academic_period_id": str(period), "assigned_to": str(teacher),
        "intervention_type": "ATTENDANCE", "priority": "HIGH",
        "objective": "Rétablir une présence régulière et soutenir la progression.",
        "action_plan": ["Contacter la famille avec accord de la direction.", "Faire un point hebdomadaire avec l'élève."],
        "follow_up_date": (date.today() + timedelta(days=7)).isoformat(),
        "source_risk_level": "HIGH", "source_risk_score": 78,
    }


def test_intervention_creation_and_assigned_teacher_workflow_are_audited(support_context):
    db, repo, tenant, admin, teacher, student, period = support_context
    item = repo.create(tenant, admin, _payload(student, period, teacher))
    assert item["status"] == "PLANNED"
    assert item["source_risk_score"] == 78
    assert len(item["action_plan"]) == 2
    assert len(repo.list_interventions(tenant, assigned_to=teacher)) == 1
    started = repo.update_status(tenant, item["id"], teacher, "PROF", "IN_PROGRESS")
    assert started["status"] == "IN_PROGRESS"
    with pytest.raises(ValueError):
        repo.update_status(tenant, item["id"], teacher, "PROF", "COMPLETED")
    completed = repo.update_status(tenant, item["id"], teacher, "PROF", "COMPLETED", "Présence améliorée, suivi à poursuivre.")
    assert completed["status"] == "COMPLETED"
    assert completed["outcome"]


def test_intervention_rejects_cross_tenant_student_and_non_staff_assignee(support_context):
    db, repo, tenant, admin, teacher, student, period = support_context
    data = _payload(student, period, teacher)
    data["student_id"] = str(uuid4())
    with pytest.raises(LookupError):
        repo.create(tenant, admin, data)
    data = _payload(student, period, uuid4())
    with pytest.raises(LookupError):
        repo.create(tenant, admin, data)


def test_intervention_transition_and_assignment_permissions_are_enforced(support_context):
    db, repo, tenant, admin, teacher, student, period = support_context
    item = repo.create(tenant, admin, _payload(student, period, teacher))
    with pytest.raises(PermissionError):
        repo.update_status(tenant, item["id"], uuid4(), "PARENT", "IN_PROGRESS")
    cancelled = repo.update_status(tenant, item["id"], admin, "ADMIN", "CANCELLED")
    assert cancelled["status"] == "CANCELLED"
    with pytest.raises(ValueError):
        repo.update_status(tenant, item["id"], admin, "ADMIN", "IN_PROGRESS")


def test_teacher_summary_is_aggregated_and_tenant_scoped(support_context):
    db, repo, tenant, admin, teacher, student, period = support_context
    repo.create(tenant, admin, _payload(student, period, teacher))
    summary = repo.teacher_summary(tenant)
    assert summary == [{
        "assigned_to": str(teacher), "email": "teacher@support.cd",
        "planned": 1, "in_progress": 0, "completed": 0, "overdue_followups": 0,
    }]
    assert repo.teacher_summary(uuid4()) == []


def test_intervention_rejects_assignee_with_stale_active_flag(support_context):
    db, repo, tenant, admin, teacher, student, period = support_context
    with db.connect() as conn:
        conn.execute(
            "UPDATE memberships SET lifecycle_status='SUSPENDED' WHERE tenant_id=? AND user_id=?",
            (str(tenant), str(teacher)),
        )
    with pytest.raises(LookupError):
        repo.create(tenant, admin, _payload(student, period, teacher))
