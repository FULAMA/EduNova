from sqlite3 import Connection

from src.academic.domain.entities.student_personal_details import PERSONAL_DETAIL_FIELDS

version = "086"


def upgrade(connection: Connection) -> None:
    existing = {row[1] for row in connection.execute("PRAGMA table_info(students)")}
    for name in PERSONAL_DETAIL_FIELDS:
        if name not in existing:
            connection.execute(f"ALTER TABLE students ADD COLUMN {name} TEXT")
