from sqlite3 import Connection


version = "057"


def upgrade(connection: Connection) -> None:
    """Add tenant-owned, versioned school structures without reclassifying legacy classes."""
    connection.execute("""
        CREATE TABLE academic_structure_profiles (
            id TEXT NOT NULL,
            tenant_id TEXT NOT NULL,
            name TEXT NOT NULL CHECK (length(trim(name)) > 0),
            version INTEGER NOT NULL CHECK (version > 0),
            status TEXT NOT NULL DEFAULT 'DRAFT'
                CHECK (status IN ('DRAFT', 'ACTIVE', 'ARCHIVED')),
            template_key TEXT,
            template_version TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (tenant_id, id),
            UNIQUE (tenant_id, name, version),
            FOREIGN KEY (tenant_id) REFERENCES tenants (id) ON DELETE RESTRICT
        )
    """)
    connection.execute("""
        CREATE UNIQUE INDEX uq_academic_structure_one_active_per_tenant
        ON academic_structure_profiles (tenant_id)
        WHERE status = 'ACTIVE'
    """)
    connection.execute("""
        CREATE TABLE academic_structure_nodes (
            id TEXT NOT NULL,
            tenant_id TEXT NOT NULL,
            profile_id TEXT NOT NULL,
            parent_node_id TEXT,
            node_type TEXT NOT NULL
                CHECK (node_type IN ('CYCLE', 'PATHWAY', 'GRADE')),
            code TEXT NOT NULL CHECK (length(trim(code)) > 0),
            name TEXT NOT NULL CHECK (length(trim(name)) > 0),
            sort_order INTEGER NOT NULL DEFAULT 0,
            duration_years INTEGER CHECK (duration_years IS NULL OR duration_years > 0),
            official_reference TEXT,
            reference_status TEXT NOT NULL DEFAULT 'CUSTOM'
                CHECK (reference_status IN ('OFFICIAL', 'ORIENTATION', 'EXAMPLE', 'CUSTOM')),
            metadata_json TEXT NOT NULL DEFAULT '{}'
                CHECK (json_valid(metadata_json)),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (tenant_id, id),
            UNIQUE (tenant_id, profile_id, code),
            FOREIGN KEY (tenant_id, profile_id)
                REFERENCES academic_structure_profiles (tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (tenant_id, parent_node_id)
                REFERENCES academic_structure_nodes (tenant_id, id) ON DELETE RESTRICT
        )
    """)
    connection.execute("""
        CREATE INDEX ix_academic_structure_nodes_profile_order
        ON academic_structure_nodes (tenant_id, profile_id, parent_node_id, sort_order)
    """)
    connection.execute("""
        CREATE TABLE academic_class_structure_assignments (
            tenant_id TEXT NOT NULL,
            academic_class_id TEXT NOT NULL,
            profile_id TEXT NOT NULL,
            grade_node_id TEXT NOT NULL,
            assigned_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (tenant_id, academic_class_id, profile_id),
            FOREIGN KEY (tenant_id, academic_class_id)
                REFERENCES academic_classes (tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (tenant_id, profile_id)
                REFERENCES academic_structure_profiles (tenant_id, id) ON DELETE RESTRICT,
            FOREIGN KEY (tenant_id, grade_node_id)
                REFERENCES academic_structure_nodes (tenant_id, id) ON DELETE RESTRICT
        )
    """)
    connection.execute("""
        CREATE TRIGGER trg_academic_structure_assignment_grade_insert
        BEFORE INSERT ON academic_class_structure_assignments
        WHEN NOT EXISTS (
            SELECT 1 FROM academic_structure_nodes n
            WHERE n.tenant_id = NEW.tenant_id
              AND n.id = NEW.grade_node_id
              AND n.profile_id = NEW.profile_id
              AND n.node_type = 'GRADE'
        )
        BEGIN
            SELECT RAISE(ABORT, 'class structure assignment must reference a grade in the selected profile');
        END
    """)
    connection.execute("""
        CREATE TRIGGER trg_academic_structure_nodes_no_insert_active
        BEFORE INSERT ON academic_structure_nodes
        WHEN EXISTS (
            SELECT 1 FROM academic_structure_profiles p
            WHERE p.tenant_id = NEW.tenant_id
              AND p.id = NEW.profile_id
              AND p.status != 'DRAFT'
        )
        BEGIN
            SELECT RAISE(ABORT, 'only draft academic structures can be modified');
        END
    """)
    connection.execute("""
        CREATE TRIGGER trg_academic_structure_nodes_no_update_active
        BEFORE UPDATE ON academic_structure_nodes
        WHEN EXISTS (
            SELECT 1 FROM academic_structure_profiles p
            WHERE p.tenant_id = OLD.tenant_id
              AND p.id = OLD.profile_id
              AND p.status != 'DRAFT'
        ) OR EXISTS (
            SELECT 1 FROM academic_structure_profiles p
            WHERE p.tenant_id = NEW.tenant_id
              AND p.id = NEW.profile_id
              AND p.status != 'DRAFT'
        )
        BEGIN
            SELECT RAISE(ABORT, 'only draft academic structures can be modified');
        END
    """)
    connection.execute("""
        CREATE TRIGGER trg_academic_structure_nodes_parent_insert
        BEFORE INSERT ON academic_structure_nodes
        WHEN NEW.parent_node_id IS NOT NULL AND NOT EXISTS (
            SELECT 1 FROM academic_structure_nodes parent
            WHERE parent.tenant_id = NEW.tenant_id
              AND parent.id = NEW.parent_node_id
              AND parent.profile_id = NEW.profile_id
        )
        BEGIN
            SELECT RAISE(ABORT, 'parent node must belong to the same structure profile');
        END
    """)
    connection.execute("""
        CREATE TRIGGER trg_academic_structure_nodes_parent_update
        BEFORE UPDATE OF parent_node_id, profile_id, tenant_id ON academic_structure_nodes
        WHEN NEW.parent_node_id IS NOT NULL AND NOT EXISTS (
            SELECT 1 FROM academic_structure_nodes parent
            WHERE parent.tenant_id = NEW.tenant_id
              AND parent.id = NEW.parent_node_id
              AND parent.profile_id = NEW.profile_id
              AND parent.id != NEW.id
        )
        BEGIN
            SELECT RAISE(ABORT, 'parent node must belong to the same structure profile');
        END
    """)
    connection.execute("""
        CREATE TRIGGER trg_academic_structure_profile_activation_guard
        BEFORE UPDATE OF status ON academic_structure_profiles
        WHEN OLD.status = 'DRAFT' AND NEW.status = 'ACTIVE'
          AND NOT EXISTS (
              SELECT 1 FROM academic_structure_nodes n
              WHERE n.tenant_id = NEW.tenant_id
                AND n.profile_id = NEW.id
                AND n.node_type = 'GRADE'
          )
        BEGIN
            SELECT RAISE(ABORT, 'an academic structure needs at least one grade before activation');
        END
    """)
    connection.execute("""
        CREATE TRIGGER trg_academic_structure_profile_metadata_immutable
        BEFORE UPDATE OF name, version, template_key, template_version ON academic_structure_profiles
        WHEN OLD.status != 'DRAFT'
        BEGIN
            SELECT RAISE(ABORT, 'active or archived academic structure metadata is immutable');
        END
    """)
    connection.execute("""
        CREATE TRIGGER trg_academic_structure_nodes_no_delete_active
        BEFORE DELETE ON academic_structure_nodes
        WHEN EXISTS (
            SELECT 1 FROM academic_structure_profiles p
            WHERE p.tenant_id = OLD.tenant_id
              AND p.id = OLD.profile_id
              AND p.status != 'DRAFT'
        )
        BEGIN
            SELECT RAISE(ABORT, 'only draft academic structures can be modified');
        END
    """)
    connection.execute("""
        CREATE TRIGGER trg_academic_structure_profile_no_reactivation
        BEFORE UPDATE OF status ON academic_structure_profiles
        WHEN OLD.status = 'ARCHIVED' AND NEW.status != 'ARCHIVED'
        BEGIN
            SELECT RAISE(ABORT, 'archived academic structures cannot be reactivated');
        END
    """)
