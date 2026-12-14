from sqlite3 import Connection


version = "056"


def upgrade(connection: Connection) -> None:
    """Create tenant-scoped timetable sessions and immutable lifecycle events."""
    connection.execute("""
        CREATE TABLE timetable_sessions (
            id TEXT NOT NULL,
            tenant_id TEXT NOT NULL,
            academic_class_id TEXT NOT NULL,
            academic_option_id TEXT,
            subject_id TEXT NOT NULL,
            teacher_user_id TEXT NOT NULL,
            academic_year_id TEXT NOT NULL,
            session_date TEXT NOT NULL,
            starts_at TEXT NOT NULL,
            ends_at TEXT NOT NULL,
            room TEXT,
            status TEXT NOT NULL CHECK (
                status IN ('DRAFT', 'PUBLISHED', 'HELD', 'POSTPONED', 'CANCELLED', 'CLOSED')
            ),
            created_by TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
            PRIMARY KEY (tenant_id, id),
            CHECK (length(session_date) = 10),
            CHECK (length(starts_at) = 5 AND substr(starts_at, 1, 2) BETWEEN '00' AND '23' AND substr(starts_at, 4, 2) BETWEEN '00' AND '59'),
            CHECK (length(ends_at) = 5 AND substr(ends_at, 1, 2) BETWEEN '00' AND '23' AND substr(ends_at, 4, 2) BETWEEN '00' AND '59'),
            CHECK (starts_at < ends_at),
            FOREIGN KEY (tenant_id) REFERENCES tenants (id),
            FOREIGN KEY (tenant_id, academic_class_id)
                REFERENCES academic_classes (tenant_id, id),
            FOREIGN KEY (tenant_id, academic_option_id)
                REFERENCES academic_options (tenant_id, id),
            FOREIGN KEY (tenant_id, subject_id)
                REFERENCES subjects (tenant_id, id),
            FOREIGN KEY (tenant_id, academic_year_id)
                REFERENCES academic_years (tenant_id, id),
            FOREIGN KEY (
                tenant_id, teacher_user_id, academic_class_id, subject_id, academic_year_id
            ) REFERENCES teacher_assignments (
                tenant_id, teacher_user_id, academic_class_id, subject_id, academic_year_id
            ),
            FOREIGN KEY (created_by) REFERENCES users (id)
        )
    """)
    connection.execute("""
        CREATE INDEX ix_timetable_tenant_date_class
        ON timetable_sessions (tenant_id, session_date, academic_class_id, starts_at)
    """)
    connection.execute("""
        CREATE INDEX ix_timetable_tenant_teacher_date
        ON timetable_sessions (tenant_id, teacher_user_id, session_date, starts_at)
    """)
    connection.execute("""
        CREATE INDEX ix_timetable_tenant_room_date
        ON timetable_sessions (tenant_id, room, session_date, starts_at)
    """)
    connection.execute("""
        CREATE TABLE timetable_session_events (
            event_id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            session_id TEXT NOT NULL,
            event_type TEXT NOT NULL CHECK (
                event_type IN ('CREATED', 'PUBLISHED', 'HELD', 'POSTPONED', 'CANCELLED', 'CLOSED')
            ),
            actor_id TEXT NOT NULL,
            reason TEXT,
            occurred_at TEXT NOT NULL,
            FOREIGN KEY (tenant_id, session_id)
                REFERENCES timetable_sessions (tenant_id, id),
            FOREIGN KEY (actor_id) REFERENCES users (id)
        )
    """)
    connection.execute("""
        CREATE INDEX ix_timetable_events_lookup
        ON timetable_session_events (tenant_id, session_id, occurred_at)
    """)
    connection.execute("""
        CREATE TRIGGER trg_timetable_events_no_update
        BEFORE UPDATE ON timetable_session_events
        BEGIN
            SELECT RAISE(ABORT, 'timetable session events are immutable');
        END
    """)
    connection.execute("""
        CREATE TRIGGER trg_timetable_events_no_delete
        BEFORE DELETE ON timetable_session_events
        BEGIN
            SELECT RAISE(ABORT, 'timetable session events are immutable');
        END
    """)
    connection.execute("""
        CREATE TRIGGER trg_timetable_validate_year_insert
        BEFORE INSERT ON timetable_sessions
        WHEN NOT EXISTS (
            SELECT 1 FROM academic_years ay
            WHERE ay.tenant_id = NEW.tenant_id
              AND ay.id = NEW.academic_year_id
              AND NEW.session_date BETWEEN ay.start_date AND ay.end_date
              AND ay.status != 'CLOSED'
        )
        BEGIN
            SELECT RAISE(ABORT, 'timetable session date must be inside an open academic year');
        END
    """)
    connection.execute("""
        CREATE TRIGGER trg_timetable_validate_option_insert
        BEFORE INSERT ON timetable_sessions
        WHEN NEW.academic_option_id IS NOT NULL AND NOT EXISTS (
            SELECT 1 FROM class_options co
            WHERE co.tenant_id = NEW.tenant_id
              AND co.academic_class_id = NEW.academic_class_id
              AND co.academic_option_id = NEW.academic_option_id
              AND co.active = 1
        )
        BEGIN
            SELECT RAISE(ABORT, 'academic option must be active for the selected class');
        END
    """)
    connection.execute("""
        CREATE TRIGGER trg_timetable_validate_subject_insert
        BEFORE INSERT ON timetable_sessions
        WHEN NOT EXISTS (
            SELECT 1 FROM class_subjects cs
            WHERE cs.tenant_id = NEW.tenant_id
              AND cs.academic_class_id = NEW.academic_class_id
              AND cs.subject_id = NEW.subject_id
              AND cs.active = 1
              AND (
                (NEW.academic_option_id IS NULL AND cs.academic_option_id IS NULL)
                OR (NEW.academic_option_id IS NOT NULL AND (
                    cs.academic_option_id IS NULL OR cs.academic_option_id = NEW.academic_option_id
                ))
              )
        )
        BEGIN
            SELECT RAISE(ABORT, 'subject must be active for the selected class');
        END
    """)
    connection.execute("""
        CREATE TRIGGER trg_timetable_validate_teacher_insert
        BEFORE INSERT ON timetable_sessions
        WHEN NOT EXISTS (
            SELECT 1 FROM teacher_assignments ta
            WHERE ta.tenant_id = NEW.tenant_id
              AND ta.teacher_user_id = NEW.teacher_user_id
              AND ta.academic_class_id = NEW.academic_class_id
              AND ta.subject_id = NEW.subject_id
              AND ta.academic_year_id = NEW.academic_year_id
              AND ta.revoked_at IS NULL
        )
        BEGIN
            SELECT RAISE(ABORT, 'teacher must have an active assignment for the class and subject');
        END
    """)
