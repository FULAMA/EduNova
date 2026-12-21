from uuid import uuid4

import pytest

from src.infrastructure.persistence.database import SQLiteDatabase
from src.infrastructure.repositories.sqlite_permission_repository import SQLitePermissionRepository


@pytest.fixture
def permission_context():
    db = SQLiteDatabase(":memory:")
    db.initialize()
    tenant, admin, direction, teacher = uuid4(), uuid4(), uuid4(), uuid4()
    with db.connect() as conn:
        conn.execute("INSERT INTO tenants(id,name,slug,active) VALUES(?,?,?,1)",
                     (str(tenant), "École permissions", f"permissions-{tenant.hex}"))
        for user_id, email, role in (
            (admin, "admin@permissions.cd", "ADMIN"),
            (direction, "direction@permissions.cd", "DIRECTION"),
            (teacher, "prof@permissions.cd", "PROF"),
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
    yield SQLitePermissionRepository(db), tenant, admin, direction, teacher, db
    if db._connection:
        db._connection.close()


def test_role_defaults_are_least_privilege_and_tenant_scoped(permission_context):
    repo, tenant, admin, direction, teacher, _ = permission_context
    assert repo.has_permission(tenant, admin, "hr.contract.write")
    assert repo.has_permission(tenant, direction, "hr.leave.review")
    assert repo.has_permission(tenant, teacher, "hr.leave.request")
    assert not repo.has_permission(tenant, teacher, "hr.directory.read")
    assert not repo.has_permission(uuid4(), admin, "hr.directory.read")


def test_admin_can_grant_or_deny_explicit_member_permission(permission_context):
    repo, tenant, admin, _, teacher, _ = permission_context
    repo.set_override(tenant, admin, teacher, "hr.directory.read", "ALLOW", "Remplacement temporaire", 3)
    assert repo.has_permission(tenant, teacher, "hr.directory.read")
    repo.set_override(tenant, admin, teacher, "hr.directory.read", "DENY", "Retrait du remplacement", 3)
    assert not repo.has_permission(tenant, teacher, "hr.directory.read")
    with pytest.raises(PermissionError):
        repo.set_override(tenant, teacher, admin, "hr.directory.read", "ALLOW", "Tentative non autorisée")


def test_delegation_is_time_limited_revocable_and_not_transitive(permission_context):
    repo, tenant, admin, direction, teacher, _ = permission_context
    delegation = repo.create_delegation(
        tenant, direction, teacher, "hr.directory.read", "Remplacement de la direction", 5
    )
    assert repo.has_permission(tenant, teacher, "hr.directory.read")
    with pytest.raises(PermissionError):
        repo.create_delegation(
            tenant, teacher, admin, "hr.directory.read", "Délégation secondaire", 2
        )
    repo.revoke_delegation(tenant, direction, __import__("uuid").UUID(delegation["id"]))
    assert not repo.has_permission(tenant, teacher, "hr.directory.read")
    with pytest.raises(ValueError):
        repo.create_delegation(tenant, direction, direction, "hr.directory.read", "Auto-délégation", 2)


def test_delegation_cannot_exceed_thirty_days_or_delegate_privilege_management(permission_context):
    repo, tenant, admin, direction, teacher, _ = permission_context
    with pytest.raises(ValueError):
        repo.create_delegation(tenant, admin, teacher, "hr.directory.read", "Durée excessive", 31)
    with pytest.raises(ValueError):
        repo.create_delegation(tenant, admin, teacher, "permissions.manage", "Élévation interdite", 3)

def test_expired_deny_override_does_not_block_grantors_delegation(permission_context):
    repo, tenant, admin, direction, teacher, db = permission_context
    repo.set_override(
        tenant, admin, direction, "hr.directory.read", "DENY", "Restriction temporaire", 1
    )
    with db.connect() as conn:
        conn.execute(
            """UPDATE membership_permission_overrides SET expires_at='2000-01-01T00:00:00+00:00'
               WHERE tenant_id=? AND user_id=? AND permission_key=? AND revoked_at IS NULL""",
            (str(tenant), str(direction), "hr.directory.read"),
        )

    delegation = repo.create_delegation(
        tenant, direction, teacher, "hr.directory.read", "Remplacement après expiration", 3
    )

    assert repo.has_permission(tenant, teacher, "hr.directory.read")
    assert delegation["status"] == "ACTIVE"


def test_suspended_lifecycle_status_denies_permissions_even_if_active_flag_is_stale(permission_context):
    repo, tenant, _, direction, teacher, db = permission_context
    with db.connect() as conn:
        conn.execute(
            """UPDATE memberships SET lifecycle_status='SUSPENDED'
               WHERE tenant_id=? AND user_id=?""",
            (str(tenant), str(direction)),
        )

    assert not repo.has_permission(tenant, direction, "hr.directory.read")
    with pytest.raises(LookupError):
        repo.create_delegation(
            tenant, direction, teacher, "hr.directory.read", "Membre suspendu", 3
        )

def test_delegation_stops_working_when_grantor_membership_is_deactivated(permission_context):
    repo, tenant, _, direction, teacher, db = permission_context
    repo.create_delegation(
        tenant, direction, teacher, "hr.directory.read", "Remplacement temporaire", 5
    )
    assert repo.has_permission(tenant, teacher, "hr.directory.read")

    with db.connect() as conn:
        conn.execute(
            "UPDATE memberships SET active=0 WHERE tenant_id=? AND user_id=?",
            (str(tenant), str(direction)),
        )

    assert not repo.has_permission(tenant, teacher, "hr.directory.read")



def test_direction_alert_permission_is_limited_to_admin_and_direction(permission_context):
    repo, tenant, admin, direction, teacher, _ = permission_context
    assert repo.has_permission(tenant, admin, "direction.alerts.read")
    assert repo.has_permission(tenant, direction, "direction.alerts.read")
    assert not repo.has_permission(tenant, teacher, "direction.alerts.read")
    assert not repo.has_permission(uuid4(), admin, "direction.alerts.read")
