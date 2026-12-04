from sqlite3 import Connection


version = "051"


def _table_exists(connection: Connection, table: str) -> bool:
    return connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
        (table,),
    ).fetchone() is not None


def _add_column(connection: Connection, table: str, definition: str) -> None:
    column = definition.split()[0]
    columns = {
        row[1] for row in connection.execute(f"PRAGMA table_info({table})")
    }
    if column not in columns:
        connection.execute(f"ALTER TABLE {table} ADD COLUMN {definition}")


def upgrade(connection: Connection) -> None:
    if _table_exists(connection, "users"):
        _add_column(
            connection,
            "users",
            "lifecycle_status TEXT NOT NULL DEFAULT 'ACTIVE' "
            "CHECK (lifecycle_status IN ('PENDING', 'ACTIVE', 'SUSPENDED', 'DEACTIVATED'))",
        )
        connection.execute(
            "UPDATE users SET lifecycle_status = "
            "CASE WHEN is_active = 1 THEN 'ACTIVE' ELSE 'SUSPENDED' END"
        )

    if _table_exists(connection, "memberships"):
        _add_column(
            connection,
            "memberships",
            "lifecycle_status TEXT NOT NULL DEFAULT 'ACTIVE' "
            "CHECK (lifecycle_status IN ('PENDING', 'ACTIVE', 'SUSPENDED', 'REVOKED'))",
        )
        connection.execute(
            "UPDATE memberships SET lifecycle_status = "
            "CASE WHEN active = 1 THEN 'ACTIVE' ELSE 'SUSPENDED' END"
        )

    if _table_exists(connection, "tenants"):
        _add_column(
            connection,
            "tenants",
            "lifecycle_status TEXT NOT NULL DEFAULT 'ACTIVE' "
            "CHECK (lifecycle_status IN ('PROVISIONING', 'ACTIVE', 'SUSPENDED', 'CLOSED'))",
        )
        connection.execute(
            "UPDATE tenants SET lifecycle_status = "
            "CASE WHEN active = 1 THEN 'ACTIVE' ELSE 'SUSPENDED' END"
        )

    _add_column(
        connection,
        "students",
        "lifecycle_status TEXT NOT NULL DEFAULT 'ENROLLED' "
        "CHECK (lifecycle_status IN ('ENROLLED', 'SUSPENDED', 'GRADUATED', 'WITHDRAWN'))",
    )
    connection.execute(
        "UPDATE students SET lifecycle_status = "
        "CASE WHEN active = 1 THEN 'ENROLLED' ELSE 'SUSPENDED' END"
    )

    _add_column(
        connection,
        "academic_periods",
        "status TEXT NOT NULL DEFAULT 'DRAFT' "
        "CHECK (status IN ('DRAFT', 'ACTIVE', 'CLOSED'))",
    )
    _add_column(
        connection,
        "academic_deliberations",
        "lifecycle_status TEXT NOT NULL DEFAULT 'PREPARED' "
        "CHECK (lifecycle_status IN ('PREPARED', 'VALIDATED', 'ISSUED', 'REJECTED'))",
    )
    connection.execute(
        "UPDATE academic_deliberations SET lifecycle_status = "
        "CASE status WHEN 'VALIDATED' THEN 'VALIDATED' "
        "WHEN 'SUPERSEDED' THEN 'ISSUED' ELSE 'PREPARED' END"
    )
    _add_column(connection, "academic_deliberations", "rejected_by TEXT")
    _add_column(connection, "academic_deliberations", "rejected_at TEXT")
    _add_column(connection, "academic_deliberations", "rejection_reason TEXT")
    _add_column(connection, "academic_deliberations", "report_card_id TEXT")

    _add_column(
        connection,
        "billing_charges",
        "lifecycle_status TEXT NOT NULL DEFAULT 'OPEN' "
        "CHECK (lifecycle_status IN ('OPEN', 'PARTIALLY_PAID', 'SETTLED', 'CANCELLED', 'WRITTEN_OFF'))",
    )
    connection.execute("""
        UPDATE billing_charges
        SET lifecycle_status = CASE
            WHEN status = 'CANCELLED' THEN 'CANCELLED'
            WHEN COALESCE((
                SELECT SUM(CAST(p.amount AS DECIMAL))
                FROM billing_payments p
                WHERE p.tenant_id = billing_charges.tenant_id
                  AND p.charge_id = billing_charges.id
                  AND p.status = 'CONFIRMED'
            ), 0) - COALESCE((
                SELECT SUM(CAST(e.amount AS DECIMAL))
                FROM billing_counter_entries e
                JOIN billing_payments p
                  ON p.tenant_id = e.tenant_id
                 AND p.id = e.original_payment_id
                WHERE e.tenant_id = billing_charges.tenant_id
                  AND p.charge_id = billing_charges.id
            ), 0) >= CAST(billing_charges.amount AS DECIMAL) THEN 'SETTLED'
            WHEN COALESCE((
                SELECT SUM(CAST(p.amount AS DECIMAL))
                FROM billing_payments p
                WHERE p.tenant_id = billing_charges.tenant_id
                  AND p.charge_id = billing_charges.id
                  AND p.status = 'CONFIRMED'
            ), 0) - COALESCE((
                SELECT SUM(CAST(e.amount AS DECIMAL))
                FROM billing_counter_entries e
                JOIN billing_payments p
                  ON p.tenant_id = e.tenant_id
                 AND p.id = e.original_payment_id
                WHERE e.tenant_id = billing_charges.tenant_id
                  AND p.charge_id = billing_charges.id
            ), 0) > 0 THEN 'PARTIALLY_PAID'
            ELSE 'OPEN'
        END
    """)

    connection.execute("DROP TRIGGER IF EXISTS trg_billing_payments_no_update")
    _add_column(
        connection,
        "billing_payments",
        "lifecycle_status TEXT NOT NULL DEFAULT 'CONFIRMED' "
        "CHECK (lifecycle_status IN ('PENDING', 'CONFIRMED', 'CORRECTED', 'REJECTED'))",
    )
    connection.execute(
        "UPDATE billing_payments SET lifecycle_status = "
        "CASE status WHEN 'CANCELLED' THEN 'CORRECTED' ELSE 'CONFIRMED' END"
    )
    connection.execute("""
        CREATE TRIGGER trg_billing_payments_no_update
        BEFORE UPDATE ON billing_payments
        BEGIN
            SELECT RAISE(ABORT, 'billing payments are immutable; use a counter-entry');
        END
    """)

    _add_column(
        connection,
        "billing_fee_types",
        "lifecycle_status TEXT NOT NULL DEFAULT 'DRAFT' "
        "CHECK (lifecycle_status IN ('DRAFT', 'ACTIVE', 'SUPERSEDED', 'INACTIVE'))",
    )
    connection.execute(
        "UPDATE billing_fee_types SET lifecycle_status = "
        "CASE status WHEN 'PUBLISHED' THEN 'ACTIVE' "
        "WHEN 'ARCHIVED' THEN 'SUPERSEDED' ELSE 'DRAFT' END"
    )

    connection.execute("""
        CREATE TABLE IF NOT EXISTS lifecycle_audit_events (
            event_id TEXT PRIMARY KEY,
            aggregate_type TEXT NOT NULL,
            aggregate_id TEXT NOT NULL,
            tenant_id TEXT,
            from_status TEXT NOT NULL,
            to_status TEXT NOT NULL,
            actor_id TEXT NOT NULL,
            actor_role TEXT NOT NULL,
            reason TEXT,
            occurred_at TEXT NOT NULL
        )
    """)
    connection.execute("""
        CREATE INDEX IF NOT EXISTS ix_lifecycle_audit_aggregate
        ON lifecycle_audit_events (tenant_id, aggregate_type, aggregate_id, occurred_at)
    """)
    connection.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_lifecycle_audit_events_no_update
        BEFORE UPDATE ON lifecycle_audit_events
        BEGIN
            SELECT RAISE(ABORT, 'lifecycle audit events are immutable');
        END
    """)
    connection.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_lifecycle_audit_events_no_delete
        BEFORE DELETE ON lifecycle_audit_events
        BEGIN
            SELECT RAISE(ABORT, 'lifecycle audit events are immutable');
        END
    """)
