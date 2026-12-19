from sqlite3 import Connection


version = "082"


def upgrade(connection: Connection) -> None:
    connection.execute("""
        CREATE TABLE IF NOT EXISTS intelligence_conversations (
            id TEXT PRIMARY KEY,
            tenant_uid TEXT NOT NULL,
            actor_id TEXT NOT NULL,
            title TEXT NOT NULL CHECK(length(title) BETWEEN 1 AND 120),
            status TEXT NOT NULL DEFAULT 'OPEN'
                CHECK(status IN ('OPEN', 'ARCHIVED')),
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE(id, tenant_uid, actor_id)
        )
    """)
    connection.execute("""
        CREATE INDEX IF NOT EXISTS ix_intelligence_conversations_owner
        ON intelligence_conversations(tenant_uid, actor_id, updated_at DESC)
    """)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS intelligence_messages (
            id TEXT PRIMARY KEY,
            conversation_id TEXT NOT NULL,
            tenant_uid TEXT NOT NULL,
            actor_id TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('user', 'assistant', 'system')),
            content TEXT NOT NULL CHECK(length(content) BETWEEN 1 AND 20000),
            classification TEXT NOT NULL DEFAULT 'confidential'
                CHECK(classification IN ('public', 'internal', 'confidential', 'restricted')),
            idempotency_key TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY(conversation_id, tenant_uid, actor_id)
                REFERENCES intelligence_conversations(id, tenant_uid, actor_id)
                ON DELETE CASCADE
        )
    """)
    connection.execute("""
        CREATE INDEX IF NOT EXISTS ix_intelligence_messages_conversation
        ON intelligence_messages(tenant_uid, conversation_id, created_at, id)
    """)
    connection.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS uq_intelligence_messages_idempotency
        ON intelligence_messages(tenant_uid, actor_id, idempotency_key)
        WHERE idempotency_key IS NOT NULL
    """)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS intelligence_audit_events (
            id TEXT PRIMARY KEY,
            tenant_uid TEXT NOT NULL,
            actor_id TEXT NOT NULL,
            action TEXT NOT NULL,
            resource_id TEXT,
            correlation_id TEXT NOT NULL,
            outcome TEXT NOT NULL,
            occurred_at TEXT NOT NULL
        )
    """)
    connection.execute("""
        CREATE INDEX IF NOT EXISTS ix_intelligence_audit_tenant_time
        ON intelligence_audit_events(tenant_uid, occurred_at DESC)
    """)
