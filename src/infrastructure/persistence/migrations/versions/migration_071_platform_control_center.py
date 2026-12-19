from sqlite3 import Connection

version = "071"


def upgrade(connection: Connection) -> None:
    connection.execute("""
        CREATE TABLE platform_subscription_plans (
            id TEXT PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            amount_minor INTEGER NOT NULL CHECK (amount_minor >= 0),
            currency TEXT NOT NULL CHECK (currency IN ('USD','CDF','EUR')),
            billing_interval TEXT NOT NULL CHECK (billing_interval IN ('MONTHLY','YEARLY','LIFETIME')),
            trial_days INTEGER NOT NULL DEFAULT 0 CHECK (trial_days BETWEEN 0 AND 365),
            active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0,1)),
            created_at TEXT NOT NULL
        )
    """)
    connection.execute("""
        CREATE TABLE platform_subscriptions (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL UNIQUE,
            plan_id TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('TRIAL','ACTIVE','PAST_DUE','SUSPENDED','CANCELLED')),
            starts_at TEXT NOT NULL,
            current_period_ends_at TEXT,
            trial_ends_at TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
            FOREIGN KEY (plan_id) REFERENCES platform_subscription_plans(id) ON DELETE RESTRICT
        )
    """)
    connection.execute("CREATE INDEX ix_platform_subscriptions_status ON platform_subscriptions(status, current_period_ends_at)")
    connection.execute("""
        CREATE TABLE platform_incidents (
            id TEXT PRIMARY KEY,
            tenant_id TEXT,
            source TEXT NOT NULL CHECK (source IN ('API','FRONTEND','WORKER','MANUAL')),
            severity TEXT NOT NULL CHECK (severity IN ('LOW','MEDIUM','HIGH','CRITICAL')),
            title TEXT NOT NULL,
            fingerprint TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN','ACKNOWLEDGED','RESOLVED','IGNORED')),
            occurrence_count INTEGER NOT NULL DEFAULT 1 CHECK (occurrence_count > 0),
            first_seen_at TEXT NOT NULL,
            last_seen_at TEXT NOT NULL,
            resolved_at TEXT,
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT
        )
    """)
    connection.execute("CREATE INDEX ix_platform_incidents_status ON platform_incidents(status, severity, last_seen_at DESC)")
    connection.execute("CREATE UNIQUE INDEX ux_platform_incidents_active_fingerprint ON platform_incidents(COALESCE(tenant_id, ''), fingerprint) WHERE status IN ('OPEN','ACKNOWLEDGED')")
    connection.execute("""
        CREATE TABLE platform_maintenance_windows (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            starts_at TEXT NOT NULL,
            ends_at TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('SCHEDULED','ACTIVE','COMPLETED','CANCELLED')),
            created_by TEXT NOT NULL,
            created_at TEXT NOT NULL,
            CHECK (ends_at > starts_at)
        )
    """)
    connection.execute("CREATE INDEX ix_platform_maintenance_window ON platform_maintenance_windows(status, starts_at)")
    connection.execute("""
        CREATE TABLE platform_audit_log (
            id TEXT PRIMARY KEY,
            actor_user_id TEXT NOT NULL,
            action TEXT NOT NULL,
            resource_type TEXT NOT NULL,
            resource_id TEXT NOT NULL,
            details_json TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL
        )
    """)
    connection.execute("CREATE INDEX ix_platform_audit_created ON platform_audit_log(created_at DESC)")
    connection.execute("""
        CREATE TRIGGER trg_platform_audit_no_update
        BEFORE UPDATE ON platform_audit_log
        BEGIN
            SELECT RAISE(ABORT, 'platform audit log is append-only');
        END
    """)
    connection.execute("""
        CREATE TRIGGER trg_platform_audit_no_delete
        BEFORE DELETE ON platform_audit_log
        BEGIN
            SELECT RAISE(ABORT, 'platform audit log is append-only');
        END
    """)


