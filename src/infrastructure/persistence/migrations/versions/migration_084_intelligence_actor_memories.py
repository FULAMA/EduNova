from sqlite3 import Connection


version = "084"


def upgrade(connection: Connection) -> None:
    connection.execute("""
        CREATE TABLE IF NOT EXISTS intelligence_actor_memories (
            id TEXT PRIMARY KEY,
            tenant_uid TEXT NOT NULL,
            actor_id TEXT NOT NULL,
            memory_key TEXT NOT NULL CHECK(length(memory_key) BETWEEN 3 AND 80),
            content TEXT NOT NULL CHECK(length(content) BETWEEN 1 AND 1000),
            classification TEXT NOT NULL DEFAULT 'confidential'
                CHECK(classification = 'confidential'),
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            UNIQUE(tenant_uid, actor_id, memory_key),
            FOREIGN KEY(tenant_uid) REFERENCES tenants(id) ON DELETE CASCADE
        )
    """)
    connection.execute("""
        CREATE INDEX IF NOT EXISTS ix_intelligence_actor_memories_owner_expiry
        ON intelligence_actor_memories(tenant_uid, actor_id, expires_at)
    """)
