from sqlite3 import Connection

version = "065"


def upgrade(connection: Connection) -> None:
    connection.execute("""
        CREATE TABLE staff_profiles (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            user_id TEXT NOT NULL,
            first_name TEXT NOT NULL,
            last_name TEXT NOT NULL,
            professional_phone TEXT,
            staff_code TEXT,
            position TEXT NOT NULL,
            department TEXT,
            hire_date TEXT,
            employment_status TEXT NOT NULL CHECK (employment_status IN ('ACTIVE','ON_LEAVE','SUSPENDED','ENDED')),
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE (tenant_id, id),
            UNIQUE (tenant_id, user_id),
            UNIQUE (tenant_id, staff_code),
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT
        )
    """)
    connection.execute("CREATE INDEX ix_staff_profiles_tenant_status ON staff_profiles(tenant_id, employment_status, last_name)")
    connection.execute("""
        CREATE TABLE staff_contracts (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            staff_profile_id TEXT NOT NULL,
            contract_type TEXT NOT NULL CHECK (contract_type IN ('PERMANENT','FIXED_TERM','PROBATION','CONSULTANCY','INTERNSHIP','VOLUNTEER')),
            reference TEXT,
            start_date TEXT NOT NULL,
            end_date TEXT,
            status TEXT NOT NULL CHECK (status IN ('DRAFT','ACTIVE','EXPIRED','TERMINATED')),
            notes TEXT,
            created_by TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (tenant_id, staff_profile_id) REFERENCES staff_profiles(tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE RESTRICT
        )
    """)
    connection.execute("CREATE INDEX ix_staff_contracts_tenant_staff ON staff_contracts(tenant_id, staff_profile_id, start_date DESC)")
    connection.execute("""
        CREATE TABLE staff_assignments (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            staff_profile_id TEXT NOT NULL,
            assignment_type TEXT NOT NULL CHECK (assignment_type IN ('DEPARTMENT','POSITION','CLASS','SUBJECT','DUTY')),
            target_id TEXT,
            label TEXT NOT NULL,
            start_date TEXT NOT NULL,
            end_date TEXT,
            status TEXT NOT NULL CHECK (status IN ('ACTIVE','ENDED')),
            assigned_by TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (tenant_id, staff_profile_id) REFERENCES staff_profiles(tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (assigned_by) REFERENCES users(id) ON DELETE RESTRICT
        )
    """)
    connection.execute("CREATE INDEX ix_staff_assignments_tenant_staff ON staff_assignments(tenant_id, staff_profile_id, status)")
    connection.execute("""
        CREATE TABLE staff_leave_requests (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            staff_profile_id TEXT NOT NULL,
            leave_type TEXT NOT NULL CHECK (leave_type IN ('ANNUAL','SICK','MATERNITY','PATERNITY','FAMILY','UNPAID','OTHER')),
            start_date TEXT NOT NULL,
            end_date TEXT NOT NULL,
            reason TEXT,
            status TEXT NOT NULL CHECK (status IN ('PENDING','APPROVED','REJECTED','CANCELLED')),
            decision_reason TEXT,
            requested_at TEXT NOT NULL,
            reviewed_by TEXT,
            reviewed_at TEXT,
            FOREIGN KEY (tenant_id, staff_profile_id) REFERENCES staff_profiles(tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (reviewed_by) REFERENCES users(id) ON DELETE RESTRICT,
            CHECK (end_date >= start_date)
        )
    """)
    connection.execute("CREATE INDEX ix_staff_leave_queue ON staff_leave_requests(tenant_id, status, start_date)")
    connection.execute("""
        CREATE TABLE staff_invitations (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            email TEXT NOT NULL,
            role TEXT NOT NULL CHECK (role IN ('ADMIN','DIRECTION','PROF','ACCOUNTANT','CASHIER')),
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
    connection.execute("CREATE UNIQUE INDEX uq_staff_invitation_pending_email ON staff_invitations(tenant_id, LOWER(email)) WHERE status='PENDING'")
    connection.execute("CREATE INDEX ix_staff_invitations_tenant_status ON staff_invitations(tenant_id, status, created_at DESC)")
    connection.execute("""
        CREATE TABLE staff_hr_audit (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            actor_user_id TEXT NOT NULL,
            action TEXT NOT NULL,
            aggregate_type TEXT NOT NULL,
            aggregate_id TEXT NOT NULL,
            details_json TEXT,
            occurred_at TEXT NOT NULL,
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
            FOREIGN KEY (actor_user_id) REFERENCES users(id) ON DELETE RESTRICT
        )
    """)
    connection.execute("CREATE INDEX ix_staff_hr_audit_tenant_time ON staff_hr_audit(tenant_id, occurred_at DESC)")
    connection.execute("""
        CREATE TRIGGER trg_staff_hr_audit_no_update
        BEFORE UPDATE ON staff_hr_audit
        BEGIN SELECT RAISE(ABORT, 'staff HR audit is append-only'); END
    """)
    connection.execute("""
        CREATE TRIGGER trg_staff_hr_audit_no_delete
        BEFORE DELETE ON staff_hr_audit
        BEGIN SELECT RAISE(ABORT, 'staff HR audit is append-only'); END
    """)
