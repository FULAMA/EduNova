from sqlite3 import Connection


version = "076"


def upgrade(connection: Connection) -> None:
    columns = {
        row[1] for row in connection.execute("PRAGMA table_info(parent_student_links)")
    }
    if "status" not in columns:
        connection.execute(
            """
            ALTER TABLE parent_student_links
            ADD COLUMN status TEXT NOT NULL DEFAULT 'ACTIVE'
            CHECK (status IN ('ACTIVE', 'REVOKED'))
            """
        )
    if "guardian_relationship_id" not in columns:
        connection.execute(
            "ALTER TABLE parent_student_links ADD COLUMN guardian_relationship_id TEXT"
        )

    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_parent_student_links_active_scope
        ON parent_student_links (tenant_id, parent_user_id, student_id, status)
        """
    )
    connection.execute(
        """
        CREATE TABLE guardian_account_invitations (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            student_id TEXT NOT NULL,
            guardian_id TEXT NOT NULL,
            relationship_id TEXT NOT NULL,
            target_email TEXT NOT NULL,
            token_hash TEXT NOT NULL UNIQUE,
            status TEXT NOT NULL CHECK (
                status IN ('PENDING', 'CONSUMED', 'EXPIRED', 'REVOKED')
            ),
            created_by TEXT NOT NULL,
            created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            consumed_at TEXT,
            consumed_by TEXT,
            revoked_at TEXT,
            FOREIGN KEY (tenant_id, student_id)
                REFERENCES students (tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (tenant_id, guardian_id)
                REFERENCES student_guardians (tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (relationship_id)
                REFERENCES student_guardian_relationships (id) ON DELETE RESTRICT,
            FOREIGN KEY (created_by) REFERENCES users (id) ON DELETE RESTRICT,
            FOREIGN KEY (consumed_by) REFERENCES users (id) ON DELETE RESTRICT
        )
        """
    )
    connection.execute(
        """
        CREATE UNIQUE INDEX uq_guardian_invitation_pending_relationship
        ON guardian_account_invitations (tenant_id, relationship_id)
        WHERE status = 'PENDING'
        """
    )
    connection.execute(
        """
        CREATE INDEX ix_guardian_invitation_expiry
        ON guardian_account_invitations (status, expires_at)
        """
    )
    connection.execute(
        """
        CREATE TRIGGER trg_guardian_invitation_insert_requires_active_relation
        BEFORE INSERT ON guardian_account_invitations
        WHEN NOT EXISTS (
            SELECT 1
            FROM student_guardian_relationships rel
            JOIN student_guardians g
              ON g.tenant_id = rel.tenant_id AND g.id = rel.guardian_id
            WHERE rel.tenant_id = NEW.tenant_id
              AND rel.student_id = NEW.student_id
              AND rel.guardian_id = NEW.guardian_id
              AND rel.id = NEW.relationship_id
              AND rel.status = 'ACTIVE'
              AND g.email IS NOT NULL
              AND LOWER(TRIM(g.email)) = NEW.target_email
        )
        BEGIN
            SELECT RAISE(ABORT, 'guardian invitation requires an active school-recorded contact');
        END
        """
    )
