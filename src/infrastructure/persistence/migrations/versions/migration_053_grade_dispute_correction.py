from sqlite3 import Connection


version = "053"


def upgrade(connection: Connection) -> None:
    table_names = {
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )
    }
    if "academic_grade_disputes" not in table_names:
        return

    columns = {
        row[1]
        for row in connection.execute(
            "PRAGMA table_info(academic_grade_disputes)"
        )
    }
    if "corrected_record_version" not in columns:
        connection.execute(
            "ALTER TABLE academic_grade_disputes "
            "ADD COLUMN corrected_record_version INTEGER"
        )
