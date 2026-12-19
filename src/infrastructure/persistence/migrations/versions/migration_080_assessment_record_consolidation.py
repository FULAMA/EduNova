from sqlite3 import Connection


version = "080"


def upgrade(connection: Connection) -> None:
    """Track gradebook-to-record synchronization and its append-only audit."""
    grade_columns = {
        row[1] for row in connection.execute("PRAGMA table_info(assessment_grades)").fetchall()
    }
    if "subject_coefficient_snapshot" not in grade_columns:
        connection.execute(
            "ALTER TABLE assessment_grades ADD COLUMN subject_coefficient_snapshot REAL"
        )
    connection.execute("""
        CREATE TABLE IF NOT EXISTS assessment_record_subject_sync (
            tenant_id TEXT NOT NULL,
            student_id TEXT NOT NULL,
            academic_period_id TEXT NOT NULL,
            subject_id TEXT NOT NULL,
            source_assessment_ids_json TEXT NOT NULL,
            average REAL NOT NULL,
            grading_scale REAL NOT NULL,
            coefficient REAL NOT NULL,
            graded_assessments INTEGER NOT NULL,
            total_assessments INTEGER NOT NULL,
            coverage_percent REAL NOT NULL,
            last_record_version INTEGER NOT NULL,
            synchronized_at TEXT NOT NULL,
            PRIMARY KEY (tenant_id, student_id, academic_period_id, subject_id),
            FOREIGN KEY (tenant_id, student_id, academic_period_id)
                REFERENCES student_academic_records (tenant_id, student_id, academic_period_id)
                ON DELETE RESTRICT
        )
    """)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS assessment_record_consolidation_audit (
            id TEXT NOT NULL PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            student_id TEXT NOT NULL,
            academic_period_id TEXT NOT NULL,
            subject_id TEXT NOT NULL,
            action TEXT NOT NULL CHECK (action IN ('CONSOLIDATED', 'RECONCILED')),
            source_assessment_ids_json TEXT NOT NULL,
            previous_average REAL,
            new_average REAL NOT NULL,
            coefficient REAL NOT NULL,
            coverage_percent REAL NOT NULL,
            previous_record_version INTEGER NOT NULL,
            new_record_version INTEGER NOT NULL,
            actor_user_id TEXT NOT NULL,
            occurred_at TEXT NOT NULL,
            FOREIGN KEY (tenant_id, student_id, academic_period_id)
                REFERENCES student_academic_records (tenant_id, student_id, academic_period_id)
                ON DELETE RESTRICT
        )
    """)
    connection.execute("""
        CREATE INDEX IF NOT EXISTS ix_assessment_record_consolidation_audit
        ON assessment_record_consolidation_audit
            (tenant_id, student_id, academic_period_id, subject_id, occurred_at)
    """)
    connection.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_assessment_record_consolidation_audit_no_update
        BEFORE UPDATE ON assessment_record_consolidation_audit
        BEGIN SELECT RAISE(ABORT, 'assessment record consolidation audit is append-only'); END
    """)
    connection.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_assessment_record_consolidation_audit_no_delete
        BEFORE DELETE ON assessment_record_consolidation_audit
        BEGIN SELECT RAISE(ABORT, 'assessment record consolidation audit is append-only'); END
    """)
