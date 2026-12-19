from sqlite3 import Connection

version = "064"


def upgrade(connection: Connection) -> None:
    connection.execute("""
        CREATE TABLE school_document_requests (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            student_id TEXT NOT NULL,
            requester_user_id TEXT NOT NULL,
            requester_role TEXT NOT NULL CHECK (requester_role IN ('PARENT', 'STUDENT')),
            document_type TEXT NOT NULL CHECK (document_type IN ('ENROLLMENT_CERTIFICATE', 'SCHOOLING_CERTIFICATE')),
            purpose TEXT,
            status TEXT NOT NULL CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED', 'ISSUED')),
            created_at TEXT NOT NULL,
            reviewed_by TEXT,
            reviewed_at TEXT,
            decision_reason TEXT,
            issued_document_id TEXT,
            FOREIGN KEY (tenant_id, student_id) REFERENCES students(tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (requester_user_id) REFERENCES users(id) ON DELETE RESTRICT,
            FOREIGN KEY (reviewed_by) REFERENCES users(id) ON DELETE RESTRICT,
            FOREIGN KEY (issued_document_id) REFERENCES issued_school_documents(id) ON DELETE RESTRICT,
            UNIQUE (tenant_id, id)
        )
    """)
    connection.execute("""
        CREATE INDEX ix_school_document_requests_queue
        ON school_document_requests(tenant_id, status, created_at)
    """)
    connection.execute("""
        CREATE INDEX ix_school_document_requests_requester
        ON school_document_requests(tenant_id, requester_user_id, created_at DESC)
    """)
    connection.execute("""
        CREATE TABLE school_document_request_audit (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            request_id TEXT NOT NULL,
            action TEXT NOT NULL CHECK (action IN ('SUBMITTED', 'APPROVED', 'REJECTED', 'ISSUED')),
            actor_user_id TEXT NOT NULL,
            actor_role TEXT NOT NULL,
            details TEXT,
            occurred_at TEXT NOT NULL,
            FOREIGN KEY (tenant_id, request_id) REFERENCES school_document_requests(tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (actor_user_id) REFERENCES users(id) ON DELETE RESTRICT
        )
    """)
    connection.execute("""
        CREATE INDEX ix_school_document_request_audit_request
        ON school_document_request_audit(tenant_id, request_id, occurred_at)
    """)
    connection.execute("""
        CREATE TRIGGER trg_school_document_request_audit_no_update
        BEFORE UPDATE ON school_document_request_audit
        BEGIN SELECT RAISE(ABORT, 'document request audit is append-only'); END
    """)
    connection.execute("""
        CREATE TRIGGER trg_school_document_request_audit_no_delete
        BEFORE DELETE ON school_document_request_audit
        BEGIN SELECT RAISE(ABORT, 'document request audit is append-only'); END
    """)
    connection.execute("""
        ALTER TABLE issued_school_documents ADD COLUMN request_id TEXT
    """)
    connection.execute("""
        CREATE UNIQUE INDEX uq_issued_school_documents_request
        ON issued_school_documents(tenant_id, request_id)
        WHERE request_id IS NOT NULL
    """)
