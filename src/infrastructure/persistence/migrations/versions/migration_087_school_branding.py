from sqlite3 import Connection


version = "087"


def upgrade(connection: Connection) -> None:
    existing = {row[1] for row in connection.execute("PRAGMA table_info(school_profiles)")}
    columns = {
        "platform_name": "TEXT NOT NULL DEFAULT 'EduNova'",
        "primary_color": "TEXT NOT NULL DEFAULT '#284D43'",
        "accent_color": "TEXT NOT NULL DEFAULT '#507866'",
    }
    for name, definition in columns.items():
        if name not in existing:
            connection.execute(f"ALTER TABLE school_profiles ADD COLUMN {name} {definition}")
