from sqlite3 import Connection

version = "061"


def upgrade(connection: Connection) -> None:
    connection.execute("""
        CREATE TABLE student_guardians (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            full_name TEXT NOT NULL CHECK (length(trim(full_name)) BETWEEN 2 AND 160),
            phone TEXT,
            email TEXT,
            created_by TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE (tenant_id, id),
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
            FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE RESTRICT
        )
    """)
    connection.execute("""
        CREATE TABLE student_guardian_relationships (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            student_id TEXT NOT NULL,
            guardian_id TEXT NOT NULL,
            relationship_type TEXT NOT NULL CHECK (
                relationship_type IN ('FATHER', 'MOTHER', 'LEGAL_GUARDIAN', 'GRANDPARENT',
                    'UNCLE_AUNT', 'SIBLING', 'OTHER')
            ),
            is_emergency_contact INTEGER NOT NULL DEFAULT 0 CHECK (is_emergency_contact IN (0, 1)),
            can_pick_up INTEGER NOT NULL DEFAULT 0 CHECK (can_pick_up IN (0, 1)),
            effective_from TEXT NOT NULL,
            effective_until TEXT,
            status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'ENDED')),
            created_by TEXT NOT NULL,
            created_at TEXT NOT NULL,
            ended_by TEXT,
            ended_at TEXT,
            FOREIGN KEY (tenant_id, student_id) REFERENCES students(tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (tenant_id, guardian_id) REFERENCES student_guardians(tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE RESTRICT,
            FOREIGN KEY (ended_by) REFERENCES users(id) ON DELETE RESTRICT,
            UNIQUE (tenant_id, student_id, guardian_id, relationship_type)
        )
    """)
    connection.execute("""
        CREATE INDEX ix_student_guardians_tenant_name
        ON student_guardians(tenant_id, full_name)
    """)
    connection.execute("""
        CREATE INDEX ix_student_guardian_relationships_student
        ON student_guardian_relationships(tenant_id, student_id, status)
    """)
    connection.execute("""
        CREATE INDEX ix_student_guardian_relationships_guardian
        ON student_guardian_relationships(tenant_id, guardian_id, status)
    """)
    connection.execute("""
        CREATE TABLE student_guardian_audit (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            student_id TEXT NOT NULL,
            guardian_id TEXT NOT NULL,
            relationship_id TEXT NOT NULL,
            actor_user_id TEXT NOT NULL,
            action TEXT NOT NULL CHECK (action IN ('LINK_CREATED', 'CONTACT_UPDATED', 'LINK_ENDED')),
            before_state TEXT,
            after_state TEXT NOT NULL,
            occurred_at TEXT NOT NULL,
            FOREIGN KEY (tenant_id, student_id) REFERENCES students(tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (tenant_id, guardian_id) REFERENCES student_guardians(tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (relationship_id) REFERENCES student_guardian_relationships(id) ON DELETE RESTRICT,
            FOREIGN KEY (actor_user_id) REFERENCES users(id) ON DELETE RESTRICT
        )
    """)
    connection.execute("""
        CREATE INDEX ix_student_guardian_audit_student_time
        ON student_guardian_audit(tenant_id, student_id, occurred_at)
    """)
    connection.execute("""
        CREATE TRIGGER trg_student_guardian_audit_no_update
        BEFORE UPDATE ON student_guardian_audit
        BEGIN SELECT RAISE(ABORT, 'audit records are immutable'); END
    """)
    connection.execute("""
        CREATE TRIGGER trg_student_guardian_audit_no_delete
        BEFORE DELETE ON student_guardian_audit
        BEGIN SELECT RAISE(ABORT, 'audit records are immutable'); END
    """)
