from sqlite3 import Connection

version = "078"


def upgrade(connection: Connection) -> None:
    """Create tenant-scoped individual assessments and grade entries."""
    connection.execute("""
        CREATE TABLE IF NOT EXISTS assessments (
            id TEXT NOT NULL,
            tenant_id TEXT NOT NULL,
            academic_year_id TEXT NOT NULL,
            academic_period_id TEXT NOT NULL,
            academic_class_id TEXT NOT NULL,
            subject_id TEXT NOT NULL,
            teacher_user_id TEXT NOT NULL,
            title TEXT NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 160),
            assessment_type TEXT NOT NULL CHECK (
                assessment_type IN ('QUIZ', 'HOMEWORK', 'TEST', 'EXAM', 'ORAL', 'PRACTICAL', 'PROJECT')
            ),
            assessment_date TEXT NOT NULL,
            maximum_score REAL NOT NULL CHECK (maximum_score > 0),
            weight REAL NOT NULL DEFAULT 1 CHECK (weight > 0),
            status TEXT NOT NULL DEFAULT 'DRAFT' CHECK (status IN ('DRAFT', 'PUBLISHED', 'CLOSED')),
            created_by TEXT NOT NULL,
            created_at TEXT NOT NULL,
            published_at TEXT,
            PRIMARY KEY (tenant_id, id)
        )
    """)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS assessment_grades (
            id TEXT NOT NULL,
            tenant_id TEXT NOT NULL,
            assessment_id TEXT NOT NULL,
            student_id TEXT NOT NULL,
            score REAL NOT NULL CHECK (score >= 0),
            feedback TEXT CHECK (feedback IS NULL OR length(feedback) <= 1000),
            recorded_by TEXT NOT NULL,
            recorded_at TEXT NOT NULL,
            PRIMARY KEY (tenant_id, id),
            UNIQUE (tenant_id, assessment_id, student_id),
            FOREIGN KEY (tenant_id, assessment_id)
                REFERENCES assessments (tenant_id, id) ON DELETE RESTRICT
        )
    """)
    connection.execute("""
        CREATE INDEX IF NOT EXISTS ix_assessments_teacher_period
        ON assessments (tenant_id, teacher_user_id, academic_period_id, status)
    """)
    connection.execute("""
        CREATE INDEX IF NOT EXISTS ix_assessments_class_subject
        ON assessments (tenant_id, academic_class_id, subject_id, academic_year_id)
    """)
    connection.execute("""
        CREATE INDEX IF NOT EXISTS ix_assessment_grades_student
        ON assessment_grades (tenant_id, student_id, assessment_id)
    """)
    connection.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_assessment_grade_maximum_insert
        BEFORE INSERT ON assessment_grades
        WHEN NEW.score > (
            SELECT maximum_score FROM assessments
            WHERE tenant_id = NEW.tenant_id AND id = NEW.assessment_id
        )
        BEGIN
            SELECT RAISE(ABORT, 'grade exceeds assessment maximum');
        END
    """)
    connection.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_assessment_grade_maximum_update
        BEFORE UPDATE OF score, assessment_id, tenant_id ON assessment_grades
        WHEN NEW.score > (
            SELECT maximum_score FROM assessments
            WHERE tenant_id = NEW.tenant_id AND id = NEW.assessment_id
        )
        BEGIN
            SELECT RAISE(ABORT, 'grade exceeds assessment maximum');
        END
    """)
