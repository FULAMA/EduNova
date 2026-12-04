from sqlite3 import Connection


version = "051"


def upgrade(connection: Connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS academic_policies (
            id TEXT NOT NULL,
            tenant_id TEXT NOT NULL,
            version INTEGER NOT NULL,
            grading_scale REAL NOT NULL,
            passing_average REAL NOT NULL,
            minimum_subject_average REAL NOT NULL,
            max_failed_subjects INTEGER NOT NULL,
            rounding_precision INTEGER NOT NULL,
            active INTEGER NOT NULL DEFAULT 1,
            created_by TEXT,
            created_at TEXT NOT NULL,
            PRIMARY KEY (tenant_id, id),
            UNIQUE (tenant_id, version)
        )
        """
    )

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS academic_profiles (
            id TEXT NOT NULL,
            tenant_id TEXT NOT NULL,
            level TEXT NOT NULL,
            program TEXT,
            academic_option_id TEXT,
            version INTEGER NOT NULL,
            periods_profile TEXT NOT NULL DEFAULT '{}',
            policy_id TEXT,
            active INTEGER NOT NULL DEFAULT 1,
            created_by TEXT,
            created_at TEXT NOT NULL,
            PRIMARY KEY (tenant_id, id),
            UNIQUE (tenant_id, level, program, academic_option_id, version)
        )
        """
    )

    parent_columns = {
        row[1]
        for row in connection.execute("PRAGMA table_info(parent_student_links)")
    }
    if "status" not in parent_columns:
        connection.execute(
            "ALTER TABLE parent_student_links ADD COLUMN status TEXT NOT NULL DEFAULT 'PENDING'"
        )
    if "verified_by" not in parent_columns:
        connection.execute(
            "ALTER TABLE parent_student_links ADD COLUMN verified_by TEXT"
        )
    if "verified_at" not in parent_columns:
        connection.execute(
            "ALTER TABLE parent_student_links ADD COLUMN verified_at TEXT"
        )
    if "revoked_by" not in parent_columns:
        connection.execute(
            "ALTER TABLE parent_student_links ADD COLUMN revoked_by TEXT"
        )
    if "revoked_at" not in parent_columns:
        connection.execute(
            "ALTER TABLE parent_student_links ADD COLUMN revoked_at TEXT"
        )
    if "rejection_reason" not in parent_columns:
        connection.execute(
            "ALTER TABLE parent_student_links ADD COLUMN rejection_reason TEXT"
        )

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS domain_outbox (
            id TEXT PRIMARY KEY,
            tenant_id TEXT,
            event_type TEXT NOT NULL,
            payload TEXT NOT NULL,
            occurred_at TEXT NOT NULL,
            processed_at TEXT,
            delivery_attempts INTEGER NOT NULL DEFAULT 0,
            last_error TEXT
        )
        """
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_domain_outbox_pending "
        "ON domain_outbox(processed_at, occurred_at)"
    )
