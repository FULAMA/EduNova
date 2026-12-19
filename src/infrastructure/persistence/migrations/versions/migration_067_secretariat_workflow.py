from sqlite3 import Connection

version = "067"


def upgrade(connection: Connection) -> None:
    connection.execute("""
        CREATE TABLE secretariat_work_items (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            request_id TEXT NOT NULL UNIQUE,
            assigned_to TEXT NOT NULL,
            assigned_by TEXT NOT NULL,
            assigned_at TEXT NOT NULL,
            due_at TEXT,
            status TEXT NOT NULL CHECK (status IN ('OPEN','IN_PROGRESS','COMPLETED')),
            notes TEXT,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
            FOREIGN KEY (request_id) REFERENCES school_document_requests(id) ON DELETE RESTRICT,
            FOREIGN KEY (assigned_to) REFERENCES users(id) ON DELETE RESTRICT,
            FOREIGN KEY (assigned_by) REFERENCES users(id) ON DELETE RESTRICT
        )
    """)
    connection.execute("CREATE INDEX ix_secretariat_work_queue ON secretariat_work_items(tenant_id,status,due_at,assigned_to)")
    connection.execute("""
        CREATE TABLE secretariat_work_item_events (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            work_item_id TEXT NOT NULL,
            actor_user_id TEXT NOT NULL,
            event_type TEXT NOT NULL,
            details_json TEXT,
            occurred_at TEXT NOT NULL,
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
            FOREIGN KEY (work_item_id) REFERENCES secretariat_work_items(id) ON DELETE RESTRICT,
            FOREIGN KEY (actor_user_id) REFERENCES users(id) ON DELETE RESTRICT
        )
    """)
    connection.execute("""
        CREATE TRIGGER trg_secretariat_work_events_no_update
        BEFORE UPDATE ON secretariat_work_item_events
        BEGIN SELECT RAISE(ABORT, 'secretariat work events are append-only'); END
    """)
    connection.execute("""
        CREATE TRIGGER trg_secretariat_work_events_no_delete
        BEFORE DELETE ON secretariat_work_item_events
        BEGIN SELECT RAISE(ABORT, 'secretariat work events are append-only'); END
    """)
    connection.execute("""
        CREATE TABLE secretariat_notifications (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            recipient_user_id TEXT NOT NULL,
            request_id TEXT NOT NULL,
            event_key TEXT NOT NULL,
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            created_at TEXT NOT NULL,
            read_at TEXT,
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
            FOREIGN KEY (recipient_user_id) REFERENCES users(id) ON DELETE RESTRICT,
            FOREIGN KEY (request_id) REFERENCES school_document_requests(id) ON DELETE RESTRICT,
            UNIQUE (tenant_id,recipient_user_id,event_key)
        )
    """)
    connection.execute("CREATE INDEX ix_secretariat_notifications_inbox ON secretariat_notifications(tenant_id,recipient_user_id,read_at,created_at DESC)")
