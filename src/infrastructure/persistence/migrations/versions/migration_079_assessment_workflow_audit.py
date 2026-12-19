from sqlite3 import Connection


version = "079"


def upgrade(connection: Connection) -> None:
    """Add review workflow and append-only grade correction history."""
    columns = {
        row[1] for row in connection.execute("PRAGMA table_info(assessments)").fetchall()
    }
    additions = {
        "review_status": "TEXT NOT NULL DEFAULT 'DRAFT' CHECK (review_status IN ('DRAFT', 'SUBMITTED', 'APPROVED', 'CHANGES_REQUESTED'))",
        "submitted_by": "TEXT",
        "submitted_at": "TEXT",
        "reviewed_by": "TEXT",
        "reviewed_at": "TEXT",
        "review_note": "TEXT",
        "version": "INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1)",
        "policy_profile_id": "TEXT",
        "policy_version": "INTEGER",
        "policy_snapshot_json": "TEXT",
    }
    for name, definition in additions.items():
        if name not in columns:
            connection.execute(f"ALTER TABLE assessments ADD COLUMN {name} {definition}")

    grade_columns = {
        row[1] for row in connection.execute("PRAGMA table_info(assessment_grades)").fetchall()
    }
    if "version" not in grade_columns:
        connection.execute(
            "ALTER TABLE assessment_grades ADD COLUMN version INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1)"
        )

    connection.execute("""
        CREATE TABLE IF NOT EXISTS assessment_grade_audit (
            id TEXT NOT NULL PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            assessment_id TEXT NOT NULL,
            student_id TEXT NOT NULL,
            grade_id TEXT NOT NULL,
            action TEXT NOT NULL CHECK (action IN ('CORRECTED')),
            before_score REAL NOT NULL,
            after_score REAL NOT NULL,
            before_feedback TEXT,
            after_feedback TEXT,
            reason TEXT NOT NULL CHECK (length(trim(reason)) BETWEEN 1 AND 1000),
            actor_user_id TEXT NOT NULL,
            occurred_at TEXT NOT NULL,
            previous_version INTEGER NOT NULL,
            new_version INTEGER NOT NULL,
            FOREIGN KEY (tenant_id, assessment_id)
                REFERENCES assessments (tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (tenant_id, grade_id)
                REFERENCES assessment_grades (tenant_id, id) ON DELETE RESTRICT
        )
    """)
    connection.execute("""
        CREATE INDEX IF NOT EXISTS ix_assessment_grade_audit_history
        ON assessment_grade_audit (tenant_id, assessment_id, student_id, occurred_at)
    """)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS assessment_workflow_audit (
            id TEXT NOT NULL PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            assessment_id TEXT NOT NULL,
            action TEXT NOT NULL CHECK (action IN ('SUBMITTED', 'PUBLISHED', 'CHANGES_REQUESTED', 'CLOSED')),
            before_status TEXT NOT NULL,
            after_status TEXT NOT NULL,
            actor_user_id TEXT NOT NULL,
            reason TEXT,
            occurred_at TEXT NOT NULL,
            previous_version INTEGER NOT NULL,
            new_version INTEGER NOT NULL,
            FOREIGN KEY (tenant_id, assessment_id)
                REFERENCES assessments (tenant_id, id) ON DELETE RESTRICT
        )
    """)
    connection.execute("""
        CREATE INDEX IF NOT EXISTS ix_assessment_workflow_audit_history
        ON assessment_workflow_audit (tenant_id, assessment_id, occurred_at)
    """)
    connection.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_assessment_workflow_audit_no_update
        BEFORE UPDATE ON assessment_workflow_audit
        BEGIN SELECT RAISE(ABORT, 'assessment workflow audit is append-only'); END
    """)
    connection.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_assessment_workflow_audit_no_delete
        BEFORE DELETE ON assessment_workflow_audit
        BEGIN SELECT RAISE(ABORT, 'assessment workflow audit is append-only'); END
    """)
    connection.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_assessment_grade_audit_no_update
        BEFORE UPDATE ON assessment_grade_audit
        BEGIN SELECT RAISE(ABORT, 'assessment grade audit is append-only'); END
    """)
    connection.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_assessment_grade_audit_no_delete
        BEFORE DELETE ON assessment_grade_audit
        BEGIN SELECT RAISE(ABORT, 'assessment grade audit is append-only'); END
    """)
