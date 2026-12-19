from sqlite3 import Connection

version = "072"


def upgrade(connection: Connection) -> None:
    """Persist academic class activation state without changing existing classes."""
    columns = {
        row[1]
        for row in connection.execute("PRAGMA table_info(academic_classes)").fetchall()
    }
    if "active" not in columns:
        connection.execute(
            "ALTER TABLE academic_classes "
            "ADD COLUMN active INTEGER NOT NULL DEFAULT 1 "
            "CHECK (active IN (0, 1))"
        )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS ix_academic_classes_tenant_active_name "
        "ON academic_classes(tenant_id, active, name)"
    )
