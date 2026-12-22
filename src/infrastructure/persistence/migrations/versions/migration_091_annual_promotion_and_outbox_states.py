from sqlite3 import Connection

version = "091"


_OUTBOX_COLUMNS = (
    "event_id, tenant_id, event_type, schema_version, aggregate_type, aggregate_id, "
    "occurred_at, payload_json, correlation_id, causation_id, actor_id, status, "
    "attempt_count, available_at, delivered_at, last_error, created_at"
)


def upgrade(connection: Connection) -> None:
    connection.execute("DROP TRIGGER IF EXISTS trg_integration_outbox_payload_immutable")
    connection.execute("DROP INDEX IF EXISTS ix_integration_outbox_ready")
    connection.execute("DROP INDEX IF EXISTS ix_integration_outbox_tenant")
    connection.execute("DROP INDEX IF EXISTS ix_integration_outbox_aggregate")
    connection.execute("""
        CREATE TABLE integration_outbox_new (
            event_id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            event_type TEXT NOT NULL,
            schema_version INTEGER NOT NULL CHECK (schema_version > 0),
            aggregate_type TEXT NOT NULL,
            aggregate_id TEXT NOT NULL,
            occurred_at TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            correlation_id TEXT,
            causation_id TEXT,
            actor_id TEXT,
            status TEXT NOT NULL DEFAULT 'PENDING'
                CHECK (status IN (
                    'PENDING','PROCESSING','RETRY','NO_CONSUMER',
                    'UNKNOWN_TYPE','DELIVERED','DEAD'
                )),
            attempt_count INTEGER NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
            available_at TEXT NOT NULL,
            delivered_at TEXT,
            last_error TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT
        )
    """)
    connection.execute(
        f"INSERT INTO integration_outbox_new ({_OUTBOX_COLUMNS}) "
        "SELECT event_id, tenant_id, event_type, schema_version, aggregate_type, "
        "aggregate_id, occurred_at, payload_json, NULL, NULL, NULL, status, "
        "attempt_count, available_at, delivered_at, last_error, created_at "
        "FROM integration_outbox"
    )
    connection.execute("DROP TABLE integration_outbox")
    connection.execute("ALTER TABLE integration_outbox_new RENAME TO integration_outbox")
    connection.execute("""
        UPDATE integration_outbox
        SET status='NO_CONSUMER', last_error='NO_CONSUMER'
        WHERE status='PENDING'
          AND event_type IN ('academic.subject_result_added', 'academic.subject_result_consolidated')
    """)
    connection.execute("CREATE INDEX ix_integration_outbox_ready ON integration_outbox(status, available_at, created_at)")
    connection.execute("CREATE INDEX ix_integration_outbox_tenant ON integration_outbox(tenant_id, created_at DESC)")
    connection.execute("CREATE INDEX ix_integration_outbox_aggregate ON integration_outbox(tenant_id, aggregate_type, aggregate_id, occurred_at)")
    connection.execute("""
        CREATE TRIGGER trg_integration_outbox_payload_immutable
        BEFORE UPDATE OF event_id, tenant_id, event_type, schema_version,
            aggregate_type, aggregate_id, occurred_at, payload_json, created_at
        ON integration_outbox
        BEGIN
            SELECT RAISE(ABORT, 'integration outbox event payload is immutable');
        END
    """)

    connection.execute("""
        CREATE TABLE student_annual_promotion_audit (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            student_id TEXT NOT NULL,
            annual_review_id TEXT NOT NULL,
            source_enrollment_id TEXT NOT NULL,
            source_assignment_id TEXT NOT NULL,
            target_enrollment_id TEXT NOT NULL,
            target_assignment_id TEXT NOT NULL,
            source_year_id TEXT NOT NULL,
            target_year_id TEXT NOT NULL,
            source_class_id TEXT NOT NULL,
            target_class_id TEXT NOT NULL,
            source_option_id TEXT,
            target_option_id TEXT,
            actor_user_id TEXT NOT NULL,
            occurred_at TEXT NOT NULL,
            UNIQUE (tenant_id, annual_review_id),
            UNIQUE (tenant_id, target_enrollment_id),
            UNIQUE (tenant_id, target_assignment_id),
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT
        )
    """)
    connection.execute("CREATE INDEX ix_student_annual_promotion_student ON student_annual_promotion_audit(tenant_id, student_id, occurred_at)")
    connection.execute("""
        CREATE TRIGGER trg_student_annual_promotion_audit_append_only_update
        BEFORE UPDATE ON student_annual_promotion_audit
        BEGIN
            SELECT RAISE(ABORT, 'annual promotion audit is append-only');
        END
    """)
    connection.execute("""
        CREATE TRIGGER trg_student_annual_promotion_audit_append_only_delete
        BEFORE DELETE ON student_annual_promotion_audit
        BEGIN
            SELECT RAISE(ABORT, 'annual promotion audit is append-only');
        END
    """)
