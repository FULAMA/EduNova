from sqlite3 import Connection


version = "048"


def upgrade(connection: Connection) -> None:
    connection.execute("""
        CREATE TABLE IF NOT EXISTS platform_subscriptions (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            plan TEXT NOT NULL DEFAULT 'FREE',
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            billing_cycle TEXT NOT NULL DEFAULT 'MONTHLY',
            max_students INTEGER NOT NULL DEFAULT 100,
            max_users INTEGER NOT NULL DEFAULT 20,
            price_cents INTEGER NOT NULL DEFAULT 0,
            currency TEXT NOT NULL DEFAULT 'XAF',
            started_at TEXT NOT NULL,
            expires_at TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (tenant_id) REFERENCES tenants(id)
        )
    """)
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_platform_subs_tenant "
        "ON platform_subscriptions(tenant_id)"
    )

    connection.execute("""
        CREATE TABLE IF NOT EXISTS platform_usage_metrics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tenant_id TEXT NOT NULL,
            student_count INTEGER NOT NULL DEFAULT 0,
            user_count INTEGER NOT NULL DEFAULT 0,
            ai_requests_month INTEGER NOT NULL DEFAULT 0,
            storage_mb REAL NOT NULL DEFAULT 0.0,
            collected_at TEXT NOT NULL,
            FOREIGN KEY (tenant_id) REFERENCES tenants(id)
        )
    """)
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_platform_usage_tenant "
        "ON platform_usage_metrics(tenant_id, collected_at)"
    )

    connection.execute("""
        CREATE TABLE IF NOT EXISTS platform_invoices (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            subscription_id TEXT NOT NULL,
            amount_cents INTEGER NOT NULL,
            currency TEXT NOT NULL DEFAULT 'XAF',
            period_start TEXT NOT NULL,
            period_end TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'DRAFT',
            issued_at TEXT NOT NULL,
            paid_at TEXT,
            FOREIGN KEY (tenant_id) REFERENCES tenants(id),
            FOREIGN KEY (subscription_id) REFERENCES platform_subscriptions(id)
        )
    """)
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_platform_inv_tenant "
        "ON platform_invoices(tenant_id, issued_at)"
    )
