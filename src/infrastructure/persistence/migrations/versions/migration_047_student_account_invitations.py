from sqlite3 import Connection


version = "047"


def upgrade(connection: Connection) -> None:
    table_names = {
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )
    }
    if "users" not in table_names:
        return

    columns = {row[1] for row in connection.execute("PRAGMA table_info(users)")}
    if "login_identifier" not in columns:
        connection.execute("ALTER TABLE users ADD COLUMN login_identifier TEXT")
    connection.execute(
        "UPDATE users SET login_identifier = 'EN-' || upper(hex(randomblob(8))) "
        "WHERE role = 'STUDENT' AND id IN (SELECT user_id FROM student_user_links)"
    )
    connection.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_users_login_identifier "
        "ON users(login_identifier) WHERE login_identifier IS NOT NULL"
    )
    connection.execute(
        """CREATE TABLE IF NOT EXISTS student_account_invitations (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            student_id TEXT NOT NULL,
            token_hash TEXT NOT NULL UNIQUE,
            expires_at TEXT NOT NULL,
            created_at TEXT NOT NULL,
            created_by TEXT NOT NULL,
            revoked_at TEXT,
            claimed_at TEXT,
            login_identifier TEXT,
            FOREIGN KEY (tenant_id, student_id) REFERENCES students(tenant_id, id),
            FOREIGN KEY (created_by) REFERENCES users(id)
        )"""
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_student_invites_target "
        "ON student_account_invitations(tenant_id, student_id, created_at)"
    )
