from sqlite3 import Connection

version = "085"


def upgrade(connection: Connection) -> None:
    connection.execute("""
        CREATE TABLE IF NOT EXISTS custom_modules (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL REFERENCES tenants(id),
            name TEXT NOT NULL,
            name_key TEXT NOT NULL,
            description TEXT NOT NULL,
            fields_json TEXT NOT NULL,
            related_modules_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE (tenant_id, name_key),
            UNIQUE (tenant_id, id)
        )
    """)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS custom_module_records (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            module_id TEXT NOT NULL,
            values_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (tenant_id, module_id) REFERENCES custom_modules(tenant_id, id)
        )
    """)
    connection.execute("""
        CREATE INDEX IF NOT EXISTS ix_custom_module_records_module
        ON custom_module_records(tenant_id, module_id, updated_at)
    """)
