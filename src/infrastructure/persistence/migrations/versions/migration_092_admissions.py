from sqlite3 import Connection


version = "092"


def upgrade(connection: Connection) -> None:
    connection.execute("""
        CREATE TABLE admission_policies (
            tenant_id TEXT NOT NULL,
            version INTEGER NOT NULL CHECK (version > 0),
            settings_json TEXT NOT NULL,
            created_by TEXT NOT NULL,
            created_at TEXT NOT NULL,
            PRIMARY KEY (tenant_id, version),
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
            FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE RESTRICT
        )
    """)
    connection.execute("""
        CREATE TRIGGER trg_admission_policies_no_update
        BEFORE UPDATE ON admission_policies
        BEGIN SELECT RAISE(ABORT, 'admission policy versions are immutable'); END
    """)
    connection.execute("""
        CREATE TRIGGER trg_admission_policies_no_delete
        BEFORE DELETE ON admission_policies
        BEGIN SELECT RAISE(ABORT, 'admission policy versions are immutable'); END
    """)
    connection.execute("""
        CREATE TABLE admission_applications (
            id TEXT NOT NULL,
            tenant_id TEXT NOT NULL,
            first_name TEXT NOT NULL CHECK (length(trim(first_name)) BETWEEN 1 AND 100),
            last_name TEXT NOT NULL CHECK (length(trim(last_name)) BETWEEN 1 AND 100),
            candidate_data_json TEXT NOT NULL,
            target_year_id TEXT,
            target_class_id TEXT,
            target_option_id TEXT,
            status TEXT NOT NULL CHECK (status IN (
                'DRAFT','SUBMITTED','UNDER_REVIEW','INCOMPLETE','READY_FOR_DECISION',
                'ACCEPTED','REFUSED','CANCELLED','EXPIRED'
            )),
            created_by TEXT NOT NULL,
            updated_by TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
            submitted_at TEXT,
            review_due_at TEXT,
            complement_due_at TEXT,
            reviewer_id TEXT,
            decision_by TEXT,
            decision_at TEXT,
            decision_reason TEXT,
            policy_version INTEGER,
            policy_snapshot_json TEXT,
            matched_student_id TEXT,
            create_new_confirmed_by TEXT,
            duplicate_resolution_reason TEXT,
            converted_student_id TEXT,
            converted_enrollment_id TEXT,
            converted_assignment_id TEXT,
            converted_at TEXT,
            PRIMARY KEY (tenant_id, id),
            CHECK ((target_year_id IS NULL) = (target_class_id IS NULL)),
            CHECK (
                (converted_at IS NULL AND converted_student_id IS NULL
                 AND converted_enrollment_id IS NULL AND converted_assignment_id IS NULL)
                OR
                (converted_at IS NOT NULL AND status = 'ACCEPTED'
                 AND converted_student_id IS NOT NULL AND converted_enrollment_id IS NOT NULL
                 AND converted_assignment_id IS NOT NULL)
            ),
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
            FOREIGN KEY (tenant_id, policy_version)
                REFERENCES admission_policies(tenant_id, version) ON DELETE RESTRICT,
            FOREIGN KEY (tenant_id, target_year_id)
                REFERENCES academic_years(tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (tenant_id, target_class_id)
                REFERENCES academic_classes(tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (tenant_id, target_option_id)
                REFERENCES academic_options(tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (tenant_id, matched_student_id)
                REFERENCES students(tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (tenant_id, converted_student_id)
                REFERENCES students(tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (tenant_id, converted_enrollment_id)
                REFERENCES enrollments(tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (tenant_id, converted_assignment_id)
                REFERENCES student_assignments(tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE RESTRICT,
            FOREIGN KEY (updated_by) REFERENCES users(id) ON DELETE RESTRICT,
            FOREIGN KEY (reviewer_id) REFERENCES users(id) ON DELETE RESTRICT,
            FOREIGN KEY (decision_by) REFERENCES users(id) ON DELETE RESTRICT,
            FOREIGN KEY (create_new_confirmed_by) REFERENCES users(id) ON DELETE RESTRICT
        )
    """)
    connection.execute("""
        CREATE INDEX ix_admission_applications_queue
        ON admission_applications(tenant_id, status, updated_at DESC, id)
    """)
    connection.execute("""
        CREATE INDEX ix_admission_applications_candidate
        ON admission_applications(tenant_id, last_name, first_name)
    """)
    connection.execute("""
        CREATE INDEX ix_admission_applications_duplicate_scan
        ON admission_applications(tenant_id, target_year_id, status, last_name, first_name)
    """)
    connection.execute("""
        CREATE UNIQUE INDEX uq_admission_converted_enrollment
        ON admission_applications(tenant_id, converted_enrollment_id)
        WHERE converted_enrollment_id IS NOT NULL
    """)
    connection.execute("""
        CREATE UNIQUE INDEX uq_admission_converted_assignment
        ON admission_applications(tenant_id, converted_assignment_id)
        WHERE converted_assignment_id IS NOT NULL
    """)
    connection.execute("""
        CREATE TABLE admission_application_audit (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            application_id TEXT NOT NULL,
            actor_user_id TEXT NOT NULL,
            action TEXT NOT NULL,
            from_status TEXT,
            to_status TEXT,
            reason TEXT,
            details_json TEXT NOT NULL DEFAULT '{}',
            application_version INTEGER NOT NULL CHECK (application_version > 0),
            occurred_at TEXT NOT NULL,
            FOREIGN KEY (tenant_id, application_id)
                REFERENCES admission_applications(tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (actor_user_id) REFERENCES users(id) ON DELETE RESTRICT
        )
    """)
    connection.execute("""
        CREATE INDEX ix_admission_application_audit_timeline
        ON admission_application_audit(tenant_id, application_id, occurred_at DESC, id)
    """)
    connection.execute("""
        CREATE TRIGGER trg_admission_application_audit_no_update
        BEFORE UPDATE ON admission_application_audit
        BEGIN SELECT RAISE(ABORT, 'admission audit is append-only'); END
    """)
    connection.execute("""
        CREATE TRIGGER trg_admission_application_audit_no_delete
        BEFORE DELETE ON admission_application_audit
        BEGIN SELECT RAISE(ABORT, 'admission audit is append-only'); END
    """)
    connection.execute("""
        CREATE TABLE admission_documents (
            id TEXT NOT NULL,
            tenant_id TEXT NOT NULL,
            application_id TEXT NOT NULL,
            category TEXT NOT NULL CHECK (length(trim(category)) BETWEEN 1 AND 60),
            title TEXT NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 160),
            original_filename TEXT NOT NULL CHECK (length(original_filename) BETWEEN 1 AND 180),
            mime_type TEXT NOT NULL CHECK (mime_type IN ('application/pdf','image/jpeg','image/png')),
            file_size INTEGER NOT NULL CHECK (file_size BETWEEN 1 AND 5242880),
            sha256 TEXT NOT NULL CHECK (length(sha256) = 64),
            content BLOB NOT NULL,
            content_nonce BLOB NOT NULL CHECK (length(content_nonce) = 12),
            encryption_key_version TEXT NOT NULL DEFAULT 'v1',
            status TEXT NOT NULL DEFAULT 'PENDING'
                CHECK (status IN ('PENDING','VERIFIED','REJECTED','REPLACEMENT_REQUESTED','SUPERSEDED','ARCHIVED')),
            verification_reason TEXT,
            uploaded_by TEXT NOT NULL,
            uploaded_at TEXT NOT NULL,
            verified_by TEXT,
            verified_at TEXT,
            replaces_document_id TEXT,
            PRIMARY KEY (tenant_id, id),
            FOREIGN KEY (tenant_id, application_id)
                REFERENCES admission_applications(tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (tenant_id, replaces_document_id)
                REFERENCES admission_documents(tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (uploaded_by) REFERENCES users(id) ON DELETE RESTRICT,
            FOREIGN KEY (verified_by) REFERENCES users(id) ON DELETE RESTRICT
        )
    """)
    connection.execute("""
        CREATE INDEX ix_admission_documents_application
        ON admission_documents(tenant_id, application_id, category, uploaded_at DESC)
    """)
    connection.execute("""
        CREATE TABLE admission_document_audit (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            application_id TEXT NOT NULL,
            document_id TEXT NOT NULL,
            actor_user_id TEXT NOT NULL,
            action TEXT NOT NULL CHECK (action IN (
                'UPLOADED','DOWNLOADED','VERIFIED','REJECTED','REPLACEMENT_REQUESTED',
                'SUPERSEDED','ARCHIVED'
            )),
            details_json TEXT NOT NULL DEFAULT '{}',
            occurred_at TEXT NOT NULL,
            FOREIGN KEY (tenant_id, application_id)
                REFERENCES admission_applications(tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (tenant_id, document_id)
                REFERENCES admission_documents(tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (actor_user_id) REFERENCES users(id) ON DELETE RESTRICT
        )
    """)
    connection.execute("""
        CREATE INDEX ix_admission_document_audit_timeline
        ON admission_document_audit(tenant_id, application_id, occurred_at DESC)
    """)
    connection.execute("""
        CREATE TRIGGER trg_admission_document_audit_no_update
        BEFORE UPDATE ON admission_document_audit
        BEGIN SELECT RAISE(ABORT, 'admission document audit is append-only'); END
    """)
    connection.execute("""
        CREATE TRIGGER trg_admission_document_audit_no_delete
        BEFORE DELETE ON admission_document_audit
        BEGIN SELECT RAISE(ABORT, 'admission document audit is append-only'); END
    """)
    connection.execute("""
        CREATE TABLE staff_invitations_with_secretariat (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            email TEXT NOT NULL,
            role TEXT NOT NULL CHECK (role IN ('ADMIN','DIRECTION','PROF','ACCOUNTANT','CASHIER','SECRETARIAT')),
            token_hash TEXT NOT NULL UNIQUE,
            status TEXT NOT NULL CHECK (status IN ('PENDING','ACCEPTED','REVOKED','EXPIRED')),
            expires_at TEXT NOT NULL,
            created_by TEXT NOT NULL,
            created_at TEXT NOT NULL,
            accepted_by TEXT,
            accepted_at TEXT,
            revoked_at TEXT,
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
            FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE RESTRICT,
            FOREIGN KEY (accepted_by) REFERENCES users(id) ON DELETE RESTRICT
        )
    """)
    connection.execute("""
        INSERT INTO staff_invitations_with_secretariat
        (id,tenant_id,email,role,token_hash,status,expires_at,created_by,created_at,
         accepted_by,accepted_at,revoked_at)
        SELECT id,tenant_id,email,role,token_hash,status,expires_at,created_by,created_at,
               accepted_by,accepted_at,revoked_at FROM staff_invitations
    """)
    connection.execute("DROP TABLE staff_invitations")
    connection.execute("ALTER TABLE staff_invitations_with_secretariat RENAME TO staff_invitations")
    connection.execute("""
        CREATE UNIQUE INDEX uq_staff_invitation_pending_email
        ON staff_invitations(tenant_id, LOWER(email)) WHERE status='PENDING'
    """)
    connection.execute("""
        CREATE INDEX ix_staff_invitations_tenant_status
        ON staff_invitations(tenant_id,status,created_at DESC)
    """)
