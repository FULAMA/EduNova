from sqlite3 import Connection

version = "069"


def upgrade(connection: Connection) -> None:
    connection.execute("""
        CREATE TABLE student_support_interventions (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            student_id TEXT NOT NULL,
            academic_period_id TEXT NOT NULL,
            assigned_to TEXT NOT NULL,
            created_by TEXT NOT NULL,
            intervention_type TEXT NOT NULL CHECK (intervention_type IN (
                'ACADEMIC','ATTENDANCE','FAMILY_SUPPORT','WELLBEING','OTHER'
            )),
            priority TEXT NOT NULL CHECK (priority IN ('LOW','MEDIUM','HIGH','URGENT')),
            objective TEXT NOT NULL,
            action_plan_json TEXT NOT NULL,
            source_risk_level TEXT,
            source_risk_score INTEGER CHECK (source_risk_score IS NULL OR source_risk_score BETWEEN 0 AND 100),
            follow_up_date TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('PLANNED','IN_PROGRESS','COMPLETED','CANCELLED')),
            outcome TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE RESTRICT,
            FOREIGN KEY (tenant_id,academic_period_id) REFERENCES academic_periods(tenant_id,id) ON DELETE RESTRICT,
            FOREIGN KEY (assigned_to) REFERENCES users(id) ON DELETE RESTRICT,
            FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE RESTRICT
        )
    """)
    connection.execute("CREATE INDEX ix_student_support_assignee ON student_support_interventions(tenant_id,assigned_to,status,follow_up_date)")
    connection.execute("CREATE INDEX ix_student_support_student ON student_support_interventions(tenant_id,student_id,academic_period_id,created_at DESC)")
    connection.execute("""
        CREATE TABLE student_support_intervention_events (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            intervention_id TEXT NOT NULL,
            actor_user_id TEXT NOT NULL,
            event_type TEXT NOT NULL,
            details_json TEXT,
            occurred_at TEXT NOT NULL,
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
            FOREIGN KEY (intervention_id) REFERENCES student_support_interventions(id) ON DELETE RESTRICT,
            FOREIGN KEY (actor_user_id) REFERENCES users(id) ON DELETE RESTRICT
        )
    """)
    connection.execute("""
        CREATE TRIGGER trg_student_support_events_no_update
        BEFORE UPDATE ON student_support_intervention_events
        BEGIN SELECT RAISE(ABORT, 'student support events are append-only'); END
    """)
    connection.execute("""
        CREATE TRIGGER trg_student_support_events_no_delete
        BEFORE DELETE ON student_support_intervention_events
        BEGIN SELECT RAISE(ABORT, 'student support events are append-only'); END
    """)
