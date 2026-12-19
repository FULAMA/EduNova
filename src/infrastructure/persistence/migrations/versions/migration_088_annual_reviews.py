from sqlite3 import Connection

version = "088"


def upgrade(connection: Connection) -> None:
    connection.execute("""
        CREATE TABLE IF NOT EXISTS annual_reviews (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            student_id TEXT NOT NULL,
            academic_year_id TEXT NOT NULL,
            academic_calendar_id TEXT NOT NULL,
            revision INTEGER NOT NULL,
            decision TEXT NOT NULL,
            reason TEXT NOT NULL,
            source_records_json TEXT NOT NULL,
            status TEXT NOT NULL,
            created_by TEXT NOT NULL,
            created_at TEXT NOT NULL,
            validated_by TEXT,
            validated_at TEXT,
            UNIQUE (tenant_id, student_id, academic_year_id, revision)
        )
    """)
