import sqlite3
from uuid import uuid4

import pytest

from src.infrastructure.persistence.database import SQLiteDatabase
from src.infrastructure.persistence.migrations.versions import migration_092_admissions
from src.infrastructure.repositories.sqlite_user_repository import SQLiteUserRepository
from src.identity.domain.entities.user import User


def test_migration_091_adds_audited_promotion_and_explicit_outbox_states():
    database = SQLiteDatabase(":memory:")
    database.initialize()
    with database.connect() as connection:
        columns = {
            row["name"] for row in connection.execute(
                "PRAGMA table_info(integration_outbox)"
            ).fetchall()
        }
        assert {"correlation_id", "causation_id", "actor_id"}.issubset(columns)
        version = connection.execute(
            "SELECT version FROM schema_migrations ORDER BY version DESC LIMIT 1"
        ).fetchone()[0]
        assert version == "092"
        assert connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' "
            "AND name='student_annual_promotion_audit'"
        ).fetchone() is not None
        assert connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' "
            "AND name='admission_applications'"
        ).fetchone() is not None

        tenant_id = "migration-091-tenant"
        connection.execute(
            "INSERT INTO tenants(id,name,slug,active) VALUES(?,?,?,1)",
            (tenant_id, "Migration", "migration-091-tenant"),
        )
        row_template = (
            "INSERT INTO integration_outbox (event_id,tenant_id,event_type,schema_version,"
            "aggregate_type,aggregate_id,occurred_at,payload_json,status,attempt_count,"
            "available_at,created_at) VALUES(?,?,?,1,'aggregate','id','now','{}',?,0,'now','now')"
        )
        for index, status in enumerate((
            "PENDING", "PROCESSING", "RETRY", "NO_CONSUMER", "UNKNOWN_TYPE", "DELIVERED", "DEAD",
        )):
            connection.execute(row_template, (f"event-{index}", tenant_id, "future.type", status))
        with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
            connection.execute(row_template, ("invalid-event", tenant_id, "future.type", "INVALID"))


def test_migration_092_preserves_preexisting_staff_invitations_and_adds_secretariat_role():
    database = SQLiteDatabase(":memory:")
    database.initialize()
    with database.connect() as connection:
        tenant_id, user_id, invitation_id = str(uuid4()), uuid4(), str(uuid4())
        connection.execute(
            "INSERT INTO tenants(id,name,slug,active) VALUES(?,?,?,1)",
            (tenant_id, "Migration 092", "migration-092-" + tenant_id[:8]),
        )
        SQLiteUserRepository(database).save(User(user_id, "migration@example.test", "hash", "ADMIN"), connection)
        for table in (
            "admission_document_audit", "admission_documents", "admission_application_audit",
            "admission_applications", "admission_policies", "staff_invitations",
        ):
            connection.execute(f"DROP TABLE {table}")
        connection.execute("""
            CREATE TABLE staff_invitations (
                id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, email TEXT NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('ADMIN','DIRECTION','PROF','ACCOUNTANT','CASHIER')),
                token_hash TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL CHECK (status IN ('PENDING','ACCEPTED','REVOKED','EXPIRED')),
                expires_at TEXT NOT NULL, created_by TEXT NOT NULL, created_at TEXT NOT NULL,
                accepted_by TEXT, accepted_at TEXT, revoked_at TEXT,
                FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
                FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE RESTRICT,
                FOREIGN KEY (accepted_by) REFERENCES users(id) ON DELETE RESTRICT
            )
        """)
        connection.execute("CREATE UNIQUE INDEX uq_staff_invitation_pending_email ON staff_invitations(tenant_id, LOWER(email)) WHERE status='PENDING'")
        connection.execute("CREATE INDEX ix_staff_invitations_tenant_status ON staff_invitations(tenant_id,status,created_at DESC)")
        connection.execute(
            """INSERT INTO staff_invitations
               (id,tenant_id,email,role,token_hash,status,expires_at,created_by,created_at)
               VALUES(?,?,?,?,?,'PENDING','2027-01-01T00:00:00Z',?,'2026-12-18T00:00:00Z')""",
            (invitation_id, tenant_id, "existing@example.test", "PROF", "unique-token-hash", str(user_id)),
        )
        migration_092_admissions.upgrade(connection)
        invitation = connection.execute(
            "SELECT email,role,status FROM staff_invitations WHERE id=?", (invitation_id,),
        ).fetchone()
        assert tuple(invitation) == ("existing@example.test", "PROF", "PENDING")
        connection.execute(
            """INSERT INTO staff_invitations
               (id,tenant_id,email,role,token_hash,status,expires_at,created_by,created_at)
               VALUES(?,?,?,'SECRETARIAT',?,'PENDING','2027-01-01T00:00:00Z',?,'2026-12-18T00:00:00Z')""",
            (str(uuid4()), tenant_id, "secretary@example.test", "secretary-token-hash", str(user_id)),
        )
        with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
            connection.execute(
                """INSERT INTO staff_invitations
                   (id,tenant_id,email,role,token_hash,status,expires_at,created_by,created_at)
                   VALUES(?,?,?,'NOT_A_ROLE',?,'PENDING','2027-01-01T00:00:00Z',?,'2026-12-18T00:00:00Z')""",
                (str(uuid4()), tenant_id, "invalid@example.test", "invalid-role-hash", str(user_id)),
            )
