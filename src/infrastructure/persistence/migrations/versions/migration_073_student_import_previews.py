from sqlite3 import Connection

version = "073"


def upgrade(connection: Connection) -> None:
    """Persist tenant- and actor-bound, short-lived student import previews."""
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS student_import_previews (
            preview_id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            actor_id TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            consumed_at TEXT
        )
        """
    )
    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_student_import_previews_tenant_expiry
        ON student_import_previews(tenant_id, expires_at)
        """
    )
