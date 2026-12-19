from sqlite3 import Connection


version = "077"


def upgrade(connection: Connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS parent_student_link_audit (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            parent_user_id TEXT NOT NULL,
            student_id TEXT NOT NULL,
            actor_user_id TEXT NOT NULL,
            action TEXT NOT NULL CHECK (
                action IN ('CREATED', 'ADMIN_REAPPROVED')
            ),
            before_state TEXT,
            after_state TEXT NOT NULL,
            occurred_at TEXT NOT NULL,
            FOREIGN KEY (tenant_id) REFERENCES tenants (id) ON DELETE RESTRICT,
            FOREIGN KEY (parent_user_id) REFERENCES users (id) ON DELETE RESTRICT,
            FOREIGN KEY (student_id) REFERENCES students (id) ON DELETE RESTRICT,
            FOREIGN KEY (actor_user_id) REFERENCES users (id) ON DELETE RESTRICT
        )
        """
    )
    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_parent_student_link_audit_scope
        ON parent_student_link_audit (tenant_id, student_id, occurred_at)
        """
    )
