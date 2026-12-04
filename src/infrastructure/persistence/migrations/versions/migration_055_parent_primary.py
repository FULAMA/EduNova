from sqlite3 import Connection


version = "055"


def upgrade(connection: Connection) -> None:
    table_names = {
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )
    }
    if "parent_student_links" not in table_names:
        return

    columns = {
        row[1]
        for row in connection.execute(
            "PRAGMA table_info(parent_student_links)"
        )
    }
    if "is_primary" not in columns:
        connection.execute(
            "ALTER TABLE parent_student_links "
            "ADD COLUMN is_primary INTEGER NOT NULL DEFAULT 0"
        )
    connection.execute(
        """
        UPDATE parent_student_links
        SET is_primary = 0
        """
    )
    connection.execute(
        """
        UPDATE parent_student_links
        SET is_primary = 1
        WHERE (tenant_id, student_id, created_at) IN (
            SELECT tenant_id, student_id, MIN(created_at)
            FROM parent_student_links
            GROUP BY tenant_id, student_id
        )
        """
    )
    connection.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS uq_primary_parent_per_student
        ON parent_student_links(tenant_id, student_id)
        WHERE is_primary = 1
        """
    )
