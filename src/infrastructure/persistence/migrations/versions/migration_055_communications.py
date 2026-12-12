from sqlite3 import Connection


version = "055"


def upgrade(connection: Connection) -> None:
    connection.execute("""
        CREATE TABLE IF NOT EXISTS announcements (
            id TEXT NOT NULL,
            tenant_id TEXT NOT NULL,
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            audience TEXT NOT NULL CHECK (audience IN ('ALL', 'PARENTS', 'TEACHERS', 'STUDENTS')),
            status TEXT NOT NULL CHECK (status IN ('DRAFT', 'PUBLISHED', 'ARCHIVED')),
            created_by TEXT NOT NULL,
            created_at TEXT NOT NULL,
            published_by TEXT,
            published_at TEXT,
            archived_by TEXT,
            archived_at TEXT,
            PRIMARY KEY (tenant_id, id),
            CHECK (status != 'DRAFT' OR published_at IS NULL),
            CHECK (status != 'ARCHIVED' OR (archived_at IS NOT NULL AND published_at IS NOT NULL))
        )
    """)
    connection.execute("""
        CREATE INDEX IF NOT EXISTS ix_announcements_audience
        ON announcements (tenant_id, status, audience, published_at)
    """)
