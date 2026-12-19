from sqlite3 import Connection

version = "066"


def upgrade(connection: Connection) -> None:
    connection.execute("""
        CREATE TABLE membership_permission_overrides (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            user_id TEXT NOT NULL,
            permission_key TEXT NOT NULL,
            effect TEXT NOT NULL CHECK (effect IN ('ALLOW','DENY')),
            reason TEXT NOT NULL,
            created_by TEXT NOT NULL,
            created_at TEXT NOT NULL,
            expires_at TEXT,
            revoked_at TEXT,
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT,
            FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE RESTRICT
        )
    """)
    connection.execute("""
        CREATE UNIQUE INDEX uq_permission_override_active
        ON membership_permission_overrides(tenant_id,user_id,permission_key)
        WHERE revoked_at IS NULL
    """)
    connection.execute("""
        CREATE TABLE membership_delegations (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            grantor_user_id TEXT NOT NULL,
            grantee_user_id TEXT NOT NULL,
            permission_key TEXT NOT NULL,
            reason TEXT NOT NULL,
            created_at TEXT NOT NULL,
            starts_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            revoked_at TEXT,
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
            FOREIGN KEY (grantor_user_id) REFERENCES users(id) ON DELETE RESTRICT,
            FOREIGN KEY (grantee_user_id) REFERENCES users(id) ON DELETE RESTRICT,
            CHECK (grantor_user_id <> grantee_user_id)
        )
    """)
    connection.execute("""
        CREATE UNIQUE INDEX uq_delegation_active
        ON membership_delegations(tenant_id,grantor_user_id,grantee_user_id,permission_key)
        WHERE revoked_at IS NULL
    """)
    connection.execute("""
        CREATE TABLE permission_audit (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            actor_user_id TEXT NOT NULL,
            action TEXT NOT NULL,
            target_user_id TEXT,
            permission_key TEXT NOT NULL,
            details_json TEXT,
            occurred_at TEXT NOT NULL,
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
            FOREIGN KEY (actor_user_id) REFERENCES users(id) ON DELETE RESTRICT,
            FOREIGN KEY (target_user_id) REFERENCES users(id) ON DELETE RESTRICT
        )
    """)
    connection.execute("CREATE INDEX ix_permission_audit_tenant_time ON permission_audit(tenant_id,occurred_at DESC)")
    connection.execute("""
        CREATE TRIGGER trg_permission_audit_no_update
        BEFORE UPDATE ON permission_audit
        BEGIN SELECT RAISE(ABORT, 'permission audit is append-only'); END
    """)
    connection.execute("""
        CREATE TRIGGER trg_permission_audit_no_delete
        BEFORE DELETE ON permission_audit
        BEGIN SELECT RAISE(ABORT, 'permission audit is append-only'); END
    """)
