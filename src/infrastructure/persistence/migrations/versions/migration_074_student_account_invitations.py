from sqlite3 import Connection


version = "074"


def upgrade(connection: Connection) -> None:
    """Store one-time, tenant-bound student portal activation invitations."""
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS student_account_invitations (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            student_id TEXT NOT NULL,
            token_hash TEXT NOT NULL UNIQUE,
            status TEXT NOT NULL CHECK (
                status IN ('PENDING', 'CONSUMED', 'EXPIRED', 'REVOKED')
            ),
            created_by TEXT NOT NULL,
            created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            consumed_at TEXT,
            revoked_at TEXT,
            FOREIGN KEY (tenant_id, student_id)
                REFERENCES students (tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (created_by) REFERENCES users (id) ON DELETE RESTRICT
        )
        """
    )
    connection.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS uq_student_account_invitation_pending
        ON student_account_invitations (tenant_id, student_id)
        WHERE status = 'PENDING'
        """
    )
    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_student_account_invitations_expiry
        ON student_account_invitations (tenant_id, expires_at, status)
        """
    )
