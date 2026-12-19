from sqlite3 import Connection


version = "083"


def upgrade(connection: Connection) -> None:
    connection.execute("""
        CREATE TABLE IF NOT EXISTS intelligence_tenant_settings (
            tenant_uid TEXT PRIMARY KEY,
            external_ai_consent INTEGER NOT NULL DEFAULT 0
                CHECK(external_ai_consent IN (0, 1)),
            consent_updated_by TEXT,
            consent_updated_at TEXT,
            FOREIGN KEY(tenant_uid) REFERENCES tenants(id) ON DELETE CASCADE
        )
    """)
