from sqlite3 import Connection

version = "058"


def upgrade(connection: Connection) -> None:
    """Add tenant-owned, versioned academic policy profiles without rewriting existing records."""
    connection.execute("""
        CREATE TABLE academic_policy_profiles (
            id TEXT NOT NULL,
            tenant_id TEXT NOT NULL,
            name TEXT NOT NULL CHECK (length(trim(name)) > 0),
            version INTEGER NOT NULL CHECK (version > 0),
            scope_type TEXT NOT NULL CHECK (scope_type IN ('SCHOOL', 'GRADE', 'ACADEMIC_YEAR')),
            scope_id TEXT,
            scope_key TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'DRAFT' CHECK (status IN ('DRAFT', 'ACTIVE', 'ARCHIVED')),
            evaluation_mode TEXT NOT NULL CHECK (evaluation_mode IN ('NUMERIC', 'COMPETENCY', 'HYBRID')),
            grading_scale REAL,
            passing_average REAL,
            minimum_subject_average REAL,
            max_failed_subjects INTEGER,
            rounding_precision INTEGER NOT NULL DEFAULT 2 CHECK (rounding_precision BETWEEN 0 AND 6),
            competency_levels_json TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(competency_levels_json)),
            effective_from TEXT,
            effective_to TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (tenant_id, id),
            UNIQUE (tenant_id, scope_key, version),
            FOREIGN KEY (tenant_id) REFERENCES tenants (id) ON DELETE RESTRICT,
            CHECK ((scope_type = 'SCHOOL' AND scope_id IS NULL) OR
                   (scope_type IN ('GRADE', 'ACADEMIC_YEAR') AND scope_id IS NOT NULL)),
            CHECK (
                (evaluation_mode = 'COMPETENCY' AND grading_scale IS NULL
                 AND passing_average IS NULL AND minimum_subject_average IS NULL
                 AND max_failed_subjects IS NULL)
                OR
                (evaluation_mode IN ('NUMERIC', 'HYBRID') AND grading_scale > 0
                 AND passing_average BETWEEN 0 AND grading_scale
                 AND minimum_subject_average BETWEEN 0 AND grading_scale
                 AND max_failed_subjects >= 0)
            ),
            CHECK (effective_to IS NULL OR effective_from IS NULL OR effective_to >= effective_from)
        )
    """)
    connection.execute("""
        CREATE UNIQUE INDEX uq_academic_policy_one_active_per_scope
        ON academic_policy_profiles (tenant_id, scope_key) WHERE status = 'ACTIVE'
    """)
    connection.execute("""
        CREATE INDEX ix_academic_policy_tenant_scope_version
        ON academic_policy_profiles (tenant_id, scope_key, version DESC)
    """)
    connection.execute("""
        CREATE TRIGGER trg_academic_policy_scope_reference_insert
        BEFORE INSERT ON academic_policy_profiles
        WHEN (NEW.scope_type = 'GRADE' AND NOT EXISTS (
            SELECT 1 FROM academic_structure_nodes n
            JOIN academic_structure_profiles p ON p.tenant_id = n.tenant_id AND p.id = n.profile_id
            WHERE n.tenant_id = NEW.tenant_id AND n.id = NEW.scope_id
              AND n.node_type = 'GRADE' AND p.status = 'ACTIVE'
        )) OR (NEW.scope_type = 'ACADEMIC_YEAR' AND NOT EXISTS (
            SELECT 1 FROM academic_years y
            WHERE y.tenant_id = NEW.tenant_id AND y.id = NEW.scope_id
        ))
        BEGIN SELECT RAISE(ABORT, 'academic policy scope must reference a valid tenant resource'); END
    """)
    connection.execute("""
        CREATE TRIGGER trg_academic_policy_scope_reference_update
        BEFORE UPDATE OF scope_type, scope_id, tenant_id ON academic_policy_profiles
        WHEN (NEW.scope_type = 'GRADE' AND NOT EXISTS (
            SELECT 1 FROM academic_structure_nodes n
            JOIN academic_structure_profiles p ON p.tenant_id = n.tenant_id AND p.id = n.profile_id
            WHERE n.tenant_id = NEW.tenant_id AND n.id = NEW.scope_id
              AND n.node_type = 'GRADE' AND p.status = 'ACTIVE'
        )) OR (NEW.scope_type = 'ACADEMIC_YEAR' AND NOT EXISTS (
            SELECT 1 FROM academic_years y
            WHERE y.tenant_id = NEW.tenant_id AND y.id = NEW.scope_id
        ))
        BEGIN SELECT RAISE(ABORT, 'academic policy scope must reference a valid tenant resource'); END
    """)
    connection.execute("""
        CREATE TRIGGER trg_academic_policy_immutable_after_activation
        BEFORE UPDATE OF name, version, scope_type, scope_id, scope_key, evaluation_mode,
            grading_scale, passing_average, minimum_subject_average, max_failed_subjects,
            rounding_precision, competency_levels_json, effective_from, effective_to
        ON academic_policy_profiles WHEN OLD.status != 'DRAFT'
        BEGIN SELECT RAISE(ABORT, 'active or archived academic policies are immutable'); END
    """)
    connection.execute("""
        CREATE TRIGGER trg_academic_policy_no_reactivation
        BEFORE UPDATE OF status ON academic_policy_profiles
        WHEN OLD.status = 'ARCHIVED' AND NEW.status != 'ARCHIVED'
        BEGIN SELECT RAISE(ABORT, 'archived academic policies cannot be reactivated'); END
    """)
