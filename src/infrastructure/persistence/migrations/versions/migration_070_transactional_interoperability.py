from sqlite3 import Connection

version = "070"


def upgrade(connection: Connection) -> None:
    connection.execute("""
        CREATE TABLE integration_outbox (
            event_id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            event_type TEXT NOT NULL,
            schema_version INTEGER NOT NULL CHECK (schema_version > 0),
            aggregate_type TEXT NOT NULL,
            aggregate_id TEXT NOT NULL,
            occurred_at TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'PENDING'
                CHECK (status IN ('PENDING','DELIVERED','DEAD')),
            attempt_count INTEGER NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
            available_at TEXT NOT NULL,
            delivered_at TEXT,
            last_error TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT
        )
    """)
    connection.execute("""
        CREATE INDEX ix_integration_outbox_ready
        ON integration_outbox(status, available_at, created_at)
    """)
    connection.execute("""
        CREATE INDEX ix_integration_outbox_tenant
        ON integration_outbox(tenant_id, created_at DESC)
    """)
    connection.execute("""
        CREATE INDEX ix_integration_outbox_aggregate
        ON integration_outbox(tenant_id, aggregate_type, aggregate_id, occurred_at)
    """)
    connection.execute("""
        CREATE TRIGGER trg_integration_outbox_payload_immutable
        BEFORE UPDATE OF event_id, tenant_id, event_type, schema_version,
            aggregate_type, aggregate_id, occurred_at, payload_json, created_at
        ON integration_outbox
        BEGIN
            SELECT RAISE(ABORT, 'integration outbox event payload is immutable');
        END
    """)
    connection.execute("""
        CREATE TABLE integration_inbox (
            tenant_id TEXT NOT NULL,
            consumer_name TEXT NOT NULL,
            event_id TEXT NOT NULL,
            processed_at TEXT NOT NULL,
            PRIMARY KEY (tenant_id, consumer_name, event_id),
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT
        )
    """)
    connection.execute("""
        CREATE INDEX ix_integration_inbox_event
        ON integration_inbox(tenant_id, event_id)
    """)
