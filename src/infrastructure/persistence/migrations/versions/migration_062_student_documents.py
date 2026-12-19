from sqlite3 import Connection

version = "062"


def upgrade(connection: Connection) -> None:
    connection.execute("""
        CREATE TABLE student_documents (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            student_id TEXT NOT NULL,
            document_type TEXT NOT NULL CHECK (document_type IN (
                'BIRTH_CERTIFICATE', 'IDENTITY_DOCUMENT', 'PHOTO', 'MEDICAL_CERTIFICATE',
                'PREVIOUS_REPORT_CARD', 'TRANSFER_CERTIFICATE', 'ENROLLMENT_FORM',
                'PARENT_AUTHORIZATION', 'OTHER'
            )),
            title TEXT NOT NULL CHECK (length(trim(title)) BETWEEN 2 AND 160),
            original_filename TEXT NOT NULL CHECK (length(original_filename) BETWEEN 1 AND 180),
            mime_type TEXT NOT NULL CHECK (mime_type IN ('application/pdf', 'image/jpeg', 'image/png')),
            file_size INTEGER NOT NULL CHECK (file_size BETWEEN 1 AND 5242880),
            sha256 TEXT NOT NULL CHECK (length(sha256) = 64),
            content BLOB NOT NULL,
            content_nonce BLOB NOT NULL CHECK (length(content_nonce) = 12),
            encryption_key_version TEXT NOT NULL DEFAULT 'v1',
            issued_on TEXT,
            expires_on TEXT,
            description TEXT CHECK (description IS NULL OR length(description) <= 1000),
            status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'ARCHIVED')),
            uploaded_by TEXT NOT NULL,
            uploaded_at TEXT NOT NULL,
            archived_by TEXT,
            archived_at TEXT,
            UNIQUE (tenant_id, id),
            FOREIGN KEY (tenant_id, student_id) REFERENCES students(tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (uploaded_by) REFERENCES users(id) ON DELETE RESTRICT,
            FOREIGN KEY (archived_by) REFERENCES users(id) ON DELETE RESTRICT
        )
    """)
    connection.execute("""
        CREATE INDEX ix_student_documents_student_date
        ON student_documents(tenant_id, student_id, uploaded_at DESC)
    """)
    connection.execute("""
        CREATE INDEX ix_student_documents_type_status
        ON student_documents(tenant_id, student_id, document_type, status)
    """)
    connection.execute("""
        CREATE TABLE student_document_audit (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            student_id TEXT NOT NULL,
            document_id TEXT NOT NULL,
            actor_user_id TEXT NOT NULL,
            action TEXT NOT NULL CHECK (action IN ('UPLOADED', 'DOWNLOADED', 'ARCHIVED')),
            details TEXT NOT NULL,
            occurred_at TEXT NOT NULL,
            FOREIGN KEY (tenant_id, student_id) REFERENCES students(tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (tenant_id, document_id) REFERENCES student_documents(tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (actor_user_id) REFERENCES users(id) ON DELETE RESTRICT
        )
    """)
    connection.execute("""
        CREATE INDEX ix_student_document_audit_student_time
        ON student_document_audit(tenant_id, student_id, occurred_at DESC)
    """)
    connection.execute("""
        CREATE TRIGGER trg_student_document_audit_no_update
        BEFORE UPDATE ON student_document_audit
        BEGIN SELECT RAISE(ABORT, 'audit records are immutable'); END
    """)
    connection.execute("""
        CREATE TRIGGER trg_student_document_audit_no_delete
        BEFORE DELETE ON student_document_audit
        BEGIN SELECT RAISE(ABORT, 'audit records are immutable'); END
    """)
