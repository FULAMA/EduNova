from sqlite3 import Connection

version = "063"


def upgrade(connection: Connection) -> None:
    connection.execute("""
        CREATE TABLE issued_school_documents (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            student_id TEXT NOT NULL,
            enrollment_id TEXT NOT NULL,
            academic_year_id TEXT NOT NULL,
            document_type TEXT NOT NULL CHECK (document_type IN ('ENROLLMENT_CERTIFICATE', 'SCHOOLING_CERTIFICATE')),
            sequence_number INTEGER NOT NULL CHECK (sequence_number > 0),
            document_number TEXT NOT NULL,
            issued_at TEXT NOT NULL,
            issued_by TEXT NOT NULL,
            template_version TEXT NOT NULL,
            snapshot_json BLOB NOT NULL,
            snapshot_nonce BLOB NOT NULL CHECK (length(snapshot_nonce) = 12),
            pdf_content BLOB NOT NULL,
            pdf_nonce BLOB NOT NULL CHECK (length(pdf_nonce) = 12),
            encryption_key_version TEXT NOT NULL DEFAULT 'v1',
            pdf_sha256 TEXT NOT NULL CHECK (length(pdf_sha256) = 64),
            UNIQUE (tenant_id, document_number),
            UNIQUE (tenant_id, academic_year_id, sequence_number),
            FOREIGN KEY (tenant_id, student_id) REFERENCES students(tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (tenant_id, enrollment_id) REFERENCES enrollments(tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (tenant_id, academic_year_id) REFERENCES academic_years(tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (issued_by) REFERENCES users(id) ON DELETE RESTRICT
        )
    """)
    connection.execute("CREATE INDEX ix_issued_school_documents_student ON issued_school_documents(tenant_id, student_id, issued_at DESC)")
    connection.execute("CREATE TRIGGER trg_issued_school_documents_no_update BEFORE UPDATE ON issued_school_documents BEGIN SELECT RAISE(ABORT, 'issued documents are immutable'); END")
    connection.execute("CREATE TRIGGER trg_issued_school_documents_no_delete BEFORE DELETE ON issued_school_documents BEGIN SELECT RAISE(ABORT, 'issued documents are immutable'); END")
