import hashlib
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from src.infrastructure.persistence.database import SQLiteDatabase
from src.infrastructure.repositories.sqlite_student_account_lifecycle_repository import SQLiteStudentAccountLifecycleRepository
from src.infrastructure.repositories.sqlite_user_repository import SQLiteUserRepository
from src.identity.domain.entities.user import User


def setup_case(tmp_path):
    database = SQLiteDatabase(tmp_path / "student-accounts-test.db")
    database.initialize()
    tenant_id, student_id, admin_id = uuid4(), uuid4(), uuid4()
    with database.connect() as conn:
        conn.execute("INSERT INTO tenants(id,name,slug,active) VALUES(?,?,?,1)", (str(tenant_id), "École test", f"ecole-{tenant_id.hex}"))
        conn.execute("INSERT INTO students(id,tenant_id,first_name,last_name,email,phone,active) VALUES(?,?,?,?,?,?,1)", (str(student_id), str(tenant_id), "Amina", "Test", None, None))
    user = User(admin_id, f"admin-{admin_id.hex}@example.test", "hash", "ADMIN")
    SQLiteUserRepository(database).save(user)
    with database.connect() as conn:
        conn.execute("INSERT INTO memberships(id,user_id,tenant_id,role,active) VALUES(?,?,?,'ADMIN',1)", (str(uuid4()), str(admin_id), str(tenant_id)))
    return database, tenant_id, student_id, admin_id


def test_student_activation_is_single_use_and_stores_only_token_digest(tmp_path):
    database, tenant_id, student_id, admin_id = setup_case(tmp_path)
    repository = SQLiteStudentAccountLifecycleRepository(database)
    token = "one-time-secret-token"
    expires = datetime.now(timezone.utc) + timedelta(hours=1)
    repository.issue(tenant_id, student_id, admin_id, hashlib.sha256(token.encode()).hexdigest(), expires)
    with database.connect() as conn:
        stored = conn.execute("SELECT token_hash FROM student_account_invitations").fetchone()["token_hash"]
    assert stored != token

    identifier = repository.activate(hashlib.sha256(token.encode()).hexdigest(), "argon-hash", datetime.now(timezone.utc))
    assert identifier.startswith("EN-")
    student_user = SQLiteUserRepository(database).find_by_login_identifier(identifier.lower())
    assert student_user is not None
    assert student_user.role == "STUDENT"
    assert SQLiteUserRepository(database).find_by_email(student_user.email) is None
    with database.connect() as conn:
        link = conn.execute("SELECT tenant_id, student_id FROM student_user_links WHERE user_id=?", (str(student_user.id),)).fetchone()
        membership = conn.execute("SELECT role, active FROM memberships WHERE user_id=?", (str(student_user.id),)).fetchone()
    assert (link["tenant_id"], link["student_id"]) == (str(tenant_id), str(student_id))
    assert (membership["role"], membership["active"]) == ("STUDENT", 1)
    with pytest.raises(ValueError, match="invalide ou expirée"):
        repository.activate(hashlib.sha256(token.encode()).hexdigest(), "another-hash", datetime.now(timezone.utc))


def test_invite_requires_active_admin_and_exact_tenant_student(tmp_path):
    database, tenant_id, student_id, admin_id = setup_case(tmp_path)
    repository = SQLiteStudentAccountLifecycleRepository(database)
    with pytest.raises(LookupError):
        repository.issue(uuid4(), student_id, admin_id, "digest", datetime.now(timezone.utc) + timedelta(hours=1))
    with pytest.raises(PermissionError):
        repository.issue(tenant_id, student_id, uuid4(), "digest", datetime.now(timezone.utc) + timedelta(hours=1))


def test_expired_and_revoked_invites_cannot_be_activated(tmp_path):
    database, tenant_id, student_id, admin_id = setup_case(tmp_path)
    repository = SQLiteStudentAccountLifecycleRepository(database)
    now = datetime.now(timezone.utc)
    repository.issue(tenant_id, student_id, admin_id, "expired-digest", now - timedelta(seconds=1))
    with pytest.raises(ValueError, match="invalide ou expirée"):
        repository.ensure_valid("expired-digest", now)

    repository.issue(tenant_id, student_id, admin_id, "revoked-digest", now + timedelta(hours=1))
    assert repository.revoke(tenant_id, student_id, now)
    with pytest.raises(ValueError, match="invalide ou expirée"):
        repository.ensure_valid("revoked-digest", now)
