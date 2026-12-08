from sqlite3 import Connection


version = "052"


def _columns(connection: Connection, table: str) -> set[str]:
    return {
        row[1]
        for row in connection.execute(f"PRAGMA table_info({table})")
    }


def upgrade(connection: Connection) -> None:
    """Ajoute le cycle de vie révocable et l'audit immuable des affectations enseignants.

    Les affectations existantes restent actives après migration. Les événements historiques
    sont initialisés à partir des affectations déjà présentes.
    """
    columns = _columns(connection, "teacher_assignments")
    if "revoked_at" not in columns:
        connection.execute(
            "ALTER TABLE teacher_assignments ADD COLUMN revoked_at TEXT"
        )
    if "revoked_by" not in columns:
        connection.execute(
            "ALTER TABLE teacher_assignments ADD COLUMN revoked_by TEXT "
            "REFERENCES users (id)"
        )
    if "revocation_reason" not in columns:
        connection.execute(
            "ALTER TABLE teacher_assignments ADD COLUMN revocation_reason TEXT"
        )

    connection.execute("""
        CREATE INDEX IF NOT EXISTS idx_teacher_assignments_active_lookup
        ON teacher_assignments (
            tenant_id, teacher_user_id, academic_year_id, revoked_at
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS teacher_assignment_events (
            event_id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            teacher_user_id TEXT NOT NULL,
            academic_class_id TEXT NOT NULL,
            subject_id TEXT NOT NULL,
            academic_year_id TEXT NOT NULL,
            event_type TEXT NOT NULL CHECK (event_type IN ('ASSIGNED', 'REVOKED')),
            actor_id TEXT NOT NULL,
            reason TEXT,
            occurred_at TEXT NOT NULL,
            FOREIGN KEY (tenant_id) REFERENCES tenants (id),
            FOREIGN KEY (teacher_user_id) REFERENCES users (id),
            FOREIGN KEY (actor_id) REFERENCES users (id),
            FOREIGN KEY (tenant_id, academic_class_id)
                REFERENCES academic_classes (tenant_id, id),
            FOREIGN KEY (tenant_id, subject_id)
                REFERENCES subjects (tenant_id, id),
            FOREIGN KEY (tenant_id, academic_year_id)
                REFERENCES academic_years (tenant_id, id)
        )
    """)
    connection.execute("""
        CREATE INDEX IF NOT EXISTS idx_teacher_assignment_events_lookup
        ON teacher_assignment_events (
            tenant_id, teacher_user_id, academic_year_id, occurred_at
        )
    """)

    connection.execute("""
        INSERT INTO teacher_assignment_events (
            event_id, tenant_id, teacher_user_id, academic_class_id,
            subject_id, academic_year_id, event_type, actor_id, reason, occurred_at
        )
        SELECT
            'legacy-assigned:' || tenant_id || ':' || teacher_user_id || ':' ||
                academic_class_id || ':' || subject_id || ':' || academic_year_id,
            tenant_id, teacher_user_id, academic_class_id, subject_id,
            academic_year_id, 'ASSIGNED', assigned_by,
            'Affectation préexistante lors de la migration 052', assigned_at
        FROM teacher_assignments
        WHERE NOT EXISTS (
            SELECT 1 FROM teacher_assignment_events e
            WHERE e.event_id = 'legacy-assigned:' || teacher_assignments.tenant_id || ':' ||
                teacher_assignments.teacher_user_id || ':' ||
                teacher_assignments.academic_class_id || ':' ||
                teacher_assignments.subject_id || ':' ||
                teacher_assignments.academic_year_id
        )
    """)

    connection.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_teacher_assignment_events_no_update
        BEFORE UPDATE ON teacher_assignment_events
        BEGIN
            SELECT RAISE(ABORT, 'teacher assignment events are immutable');
        END
    """)
    connection.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_teacher_assignment_events_no_delete
        BEFORE DELETE ON teacher_assignment_events
        BEGIN
            SELECT RAISE(ABORT, 'teacher assignment events are immutable');
        END
    """)
