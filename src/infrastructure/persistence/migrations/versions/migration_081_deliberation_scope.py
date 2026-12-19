from sqlite3 import Connection


version = "081"


def upgrade(connection: Connection) -> None:
    columns = {
        row[1] for row in connection.execute("PRAGMA table_info(academic_deliberations)").fetchall()
    }
    if "scope" not in columns:
        connection.execute("""
            ALTER TABLE academic_deliberations
            ADD COLUMN scope TEXT NOT NULL DEFAULT 'PERIOD'
            CHECK (scope IN ('PERIOD', 'SEMESTER', 'ANNUAL'))
        """)
