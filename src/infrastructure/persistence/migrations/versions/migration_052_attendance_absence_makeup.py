from sqlite3 import Connection


version = "052"


def upgrade(connection: Connection) -> None:
    columns = {row[1] for row in connection.execute("PRAGMA table_info(attendance_records)")}
    if "justification_status" not in columns:
        connection.execute(
            "ALTER TABLE attendance_records ADD COLUMN justification_status TEXT "
            "NOT NULL DEFAULT 'NOT_APPLICABLE'"
        )
    if "justification_reason" not in columns:
        connection.execute(
            "ALTER TABLE attendance_records ADD COLUMN justification_reason TEXT"
        )
    if "make_up_status" not in columns:
        connection.execute(
            "ALTER TABLE attendance_records ADD COLUMN make_up_status TEXT "
            "NOT NULL DEFAULT 'NOT_REQUIRED'"
        )
    if "make_up_due_date" not in columns:
        connection.execute(
            "ALTER TABLE attendance_records ADD COLUMN make_up_due_date TEXT"
        )

    history_columns = {
        row[1]
        for row in connection.execute("PRAGMA table_info(attendance_history)")
    }
    if "previous_justification_status" not in history_columns:
        connection.execute(
            "ALTER TABLE attendance_history ADD COLUMN previous_justification_status TEXT"
        )
    if "new_justification_status" not in history_columns:
        connection.execute(
            "ALTER TABLE attendance_history ADD COLUMN new_justification_status TEXT"
        )
    if "previous_make_up_status" not in history_columns:
        connection.execute(
            "ALTER TABLE attendance_history ADD COLUMN previous_make_up_status TEXT"
        )
    if "new_make_up_status" not in history_columns:
        connection.execute(
            "ALTER TABLE attendance_history ADD COLUMN new_make_up_status TEXT"
        )
