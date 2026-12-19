from uuid import uuid4

import pytest

from src.infrastructure.persistence.database import SQLiteDatabase
from src.infrastructure.repositories.sqlite_staff_hr_repository import SQLiteStaffHRRepository


def _seed(db):
    tenant_id, staff_id, admin_id = uuid4(), uuid4(), uuid4()
    with db.connect() as conn:
        conn.execute("INSERT INTO tenants(id,name,slug,active) VALUES(?,?,?,1)",
                     (str(tenant_id), "École Test", f"ecole-{tenant_id.hex}"))
        for user_id, email, role in (
            (staff_id, "enseignant@example.cd", "PROF"),
            (admin_id, "admin@example.cd", "ADMIN"),
        ):
            conn.execute(
                """INSERT INTO users(id,email,password_hash,role,is_active,lifecycle_status,two_factor_enabled,two_factor_secret)
                   VALUES(?,?,?,?,1,'ACTIVE',0,NULL)""",
                (str(user_id), email, "test-hash", role),
            )
            conn.execute(
                """INSERT INTO memberships(id,user_id,tenant_id,role,active,lifecycle_status)
                   VALUES(?,?,?,?,1,'ACTIVE')""",
                (str(uuid4()), str(user_id), str(tenant_id), role),
            )
    return tenant_id, staff_id, admin_id


@pytest.fixture
def repository():
    db = SQLiteDatabase(":memory:")
    db.initialize()
    tenant_id, staff_id, admin_id = _seed(db)
    yield SQLiteStaffHRRepository(db), tenant_id, staff_id, admin_id, db
    if db._connection:
        db._connection.close()


def test_profile_contract_assignment_and_tenant_isolation(repository):
    repo, tenant, staff, admin, _ = repository
    profile = repo.upsert_profile(tenant, staff, admin, {
        "first_name": "Aline", "last_name": "Kanku", "position": "Enseignante",
        "staff_code": "ENS-001", "employment_status": "ACTIVE",
    })
    profile_id = profile["id"]
    assert profile["email"] == "enseignant@example.cd"
    contract = repo.create_contract(tenant, __import__("uuid").UUID(profile_id), admin, {
        "contract_type": "FIXED_TERM", "start_date": "2026-09-01", "end_date": "2027-06-30",
    })
    assert contract["status"] == "DRAFT"
    assignment = repo.create_assignment(tenant, __import__("uuid").UUID(profile_id), admin, {
        "assignment_type": "DEPARTMENT", "label": "Sciences", "start_date": "2026-09-01",
    })
    assert assignment["label"] == "Sciences"
    with pytest.raises(LookupError):
        repo.get_profile(uuid4(), __import__("uuid").UUID(profile_id))


def test_leave_requires_own_profile_and_approval_is_audited(repository):
    repo, tenant, staff, admin, db = repository
    profile = repo.upsert_profile(tenant, staff, admin, {
        "first_name": "Aline", "last_name": "Kanku", "position": "Enseignante",
    })
    profile_id = __import__("uuid").UUID(profile["id"])
    leave = repo.request_leave(tenant, profile_id, staff, {
        "leave_type": "ANNUAL", "start_date": "2026-12-20", "end_date": "2026-12-27",
    })
    assert len(repo.list_my_leaves(tenant, staff)) == 1
    with pytest.raises(ValueError):
        repo.request_leave(tenant, profile_id, staff, {
            "leave_type": "OTHER", "start_date": "2026-12-22", "end_date": "2026-12-24",
        })
    result = repo.decide_leave(tenant, leave["id"], admin, "APPROVED")
    assert result["status"] == "APPROVED"
    assert repo.get_profile(tenant, profile_id)["employment_status"] == "ACTIVE"
    with db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM staff_hr_audit").fetchone()[0] >= 3
    with pytest.raises(PermissionError):
        repo.request_leave(tenant, profile_id, admin, {
            "leave_type": "ANNUAL", "start_date": "2027-01-01", "end_date": "2027-01-02",
        })


def test_invitation_token_is_hashed_single_use_and_email_bound(repository):
    repo, tenant, staff, admin, db = repository
    invite, token = repo.create_invitation(tenant, admin, "ADMIN", "nouveau@example.cd", "PROF")
    with db.connect() as conn:
        stored = conn.execute("SELECT token_hash FROM staff_invitations WHERE id=?",
                              (str(invite["id"]),)).fetchone()[0]
    assert stored != token
    assert len(stored) == 64
    assert "token" not in repo.list_invitations(tenant)[0]
    new_user = uuid4()
    with db.connect() as conn:
        conn.execute(
            """INSERT INTO users(id,email,password_hash,role,is_active,lifecycle_status,two_factor_enabled,two_factor_secret)
               VALUES(?,?,?, 'PROF',1,'ACTIVE',0,NULL)""",
            (str(new_user), "nouveau@example.cd", "test-hash"),
        )
    accepted = repo.accept_invitation(token, new_user, "nouveau@example.cd")
    assert accepted["role"] == "PROF"
    with pytest.raises(LookupError):
        repo.accept_invitation(token, new_user, "nouveau@example.cd")


def test_invitation_rejects_existing_members_and_audits_expiration(repository):
    repo, tenant, staff, admin, db = repository
    with pytest.raises(ValueError, match="déjà un rattachement"):
        repo.create_invitation(tenant, admin, "ADMIN", "enseignant@example.cd", "PROF")

    invitation, token = repo.create_invitation(
        tenant, admin, "ADMIN", "expire@example.cd", "PROF", expires_in_hours=1,
    )
    with db.connect() as conn:
        conn.execute(
            "UPDATE staff_invitations SET expires_at=? WHERE id=?",
            ("2000-01-01T00:00:00+00:00", str(invitation["id"])),
        )

    with pytest.raises(LookupError, match="expiré"):
        repo.accept_invitation(token, staff, "enseignant@example.cd")
    with db.connect() as conn:
        stored = conn.execute(
            "SELECT status FROM staff_invitations WHERE id=?", (str(invitation["id"]),)
        ).fetchone()
        audit = conn.execute(
            "SELECT action FROM staff_hr_audit WHERE aggregate_id=? ORDER BY occurred_at DESC LIMIT 1",
            (str(invitation["id"]),),
        ).fetchone()
    assert stored["status"] == "EXPIRED"
    assert audit["action"] == "INVITATION_EXPIRED"


def test_invitation_cannot_be_accepted_by_another_email_or_overprivileged_by_direction(repository):
    repo, tenant, staff, admin, _ = repository
    with pytest.raises(PermissionError):
        repo.create_invitation(tenant, staff, "DIRECTION", "finance@example.cd", "ACCOUNTANT")
    invite, token = repo.create_invitation(tenant, admin, "ADMIN", "nouveau@example.cd", "CASHIER")
    new_user = uuid4()
    with repository[4].connect() as conn:
        conn.execute(
            """INSERT INTO users(id,email,password_hash,role,is_active,lifecycle_status,two_factor_enabled,two_factor_secret)
               VALUES(?,?,?, 'CASHIER',1,'ACTIVE',0,NULL)""",
            (str(new_user), "autre@example.cd", "test-hash"),
        )
    with pytest.raises(PermissionError):
        repo.accept_invitation(token, new_user, "autre@example.cd")



def test_profile_rejects_membership_with_inactive_flag(repository):
    repo, tenant, staff, admin, db = repository
    with db.connect() as conn:
        conn.execute(
            "UPDATE memberships SET active=0 WHERE tenant_id=? AND user_id=?",
            (str(tenant), str(staff)),
        )
    with pytest.raises(LookupError, match="accès actif"):
        repo.upsert_profile(tenant, staff, admin, {
            "first_name": "Aline", "last_name": "Kanku", "position": "Enseignante",
        })


def test_class_assignment_rejects_target_from_another_tenant(repository):
    repo, tenant_a, staff, admin, db = repository
    profile = repo.upsert_profile(tenant_a, staff, admin, {
        "first_name": "Aline", "last_name": "Kanku", "position": "Enseignante",
    })
    tenant_b = uuid4()
    foreign_class = uuid4()
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO tenants(id,name,slug,active) VALUES(?,?,?,1)",
            (str(tenant_b), "Ecole B", f"ecole-{tenant_b.hex}"),
        )
        conn.execute(
            "INSERT INTO academic_classes(id,tenant_id,name) VALUES(?,?,?)",
            (str(foreign_class), str(tenant_b), "Classe étrangère"),
        )
    with pytest.raises(LookupError, match="dans cet établissement"):
        repo.create_assignment(tenant_a, __import__("uuid").UUID(profile["id"]), admin, {
            "assignment_type": "CLASS", "target_id": foreign_class,
            "label": "Classe étrangère", "start_date": "2026-09-01",
        })


def test_class_assignment_requires_a_target_id(repository):
    repo, tenant, staff, admin, _ = repository
    profile = repo.upsert_profile(tenant, staff, admin, {
        "first_name": "Aline", "last_name": "Kanku", "position": "Enseignante",
    })
    with pytest.raises(ValueError, match="cible est obligatoire"):
        repo.create_assignment(tenant, __import__("uuid").UUID(profile["id"]), admin, {
            "assignment_type": "CLASS", "label": "Classe sans cible", "start_date": "2026-09-01",
        })



def test_intelligence_summary_is_aggregated_and_tenant_scoped(repository):
    repo, tenant, staff, admin, _ = repository
    profile = repo.upsert_profile(tenant, staff, admin, {
        "first_name": "Aline", "last_name": "Kanku", "position": "Enseignante",
    })
    repo.request_leave(tenant, __import__("uuid").UUID(profile["id"]), staff, {
        "leave_type": "SICK", "start_date": "2026-12-20", "end_date": "2026-12-21",
        "reason": "private leave note",
    })
    summary = repo.intelligence_summary(tenant)
    assert summary["staff_by_status"] == {"ACTIVE": 1}
    assert summary["leave_requests_by_status"] == {"PENDING": 1}
    assert "private leave note" not in str(summary)
    assert repo.intelligence_summary(__import__("uuid").uuid4()) == {
        "staff_by_status": {}, "leave_requests_by_status": {}, "invitations_by_status": {},
    }
