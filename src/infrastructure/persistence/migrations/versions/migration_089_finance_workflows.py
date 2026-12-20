from sqlite3 import Connection


version = "089"


def upgrade(connection: Connection) -> None:
    connection.execute("ALTER TABLE billing_fee_types ADD COLUMN due_date TEXT")
    connection.execute(
        "ALTER TABLE billing_payments ADD COLUMN payment_method TEXT NOT NULL DEFAULT 'UNSPECIFIED'"
    )
    connection.execute("""
        CREATE TABLE billing_fee_exemptions (
            id TEXT NOT NULL,
            tenant_id TEXT NOT NULL,
            charge_id TEXT NOT NULL,
            amount TEXT NOT NULL CHECK (CAST(amount AS DECIMAL) > 0),
            reason TEXT NOT NULL,
            granted_by TEXT NOT NULL,
            granted_at TEXT NOT NULL,
            PRIMARY KEY (tenant_id, id),
            FOREIGN KEY (tenant_id, charge_id) REFERENCES billing_charges (tenant_id, id),
            FOREIGN KEY (granted_by) REFERENCES users (id)
        )
    """)
    connection.execute("""
        CREATE TABLE billing_fee_exemption_reversals (
            id TEXT NOT NULL,
            tenant_id TEXT NOT NULL,
            exemption_id TEXT NOT NULL,
            reason TEXT NOT NULL,
            reversed_by TEXT NOT NULL,
            reversed_at TEXT NOT NULL,
            PRIMARY KEY (tenant_id, id),
            UNIQUE (tenant_id, exemption_id),
            FOREIGN KEY (tenant_id, exemption_id) REFERENCES billing_fee_exemptions (tenant_id, id),
            FOREIGN KEY (reversed_by) REFERENCES users (id)
        )
    """)
    for table in ("billing_fee_exemptions", "billing_fee_exemption_reversals"):
        connection.execute(f"""
            CREATE TRIGGER trg_{table}_no_update
            BEFORE UPDATE ON {table}
            BEGIN SELECT RAISE(ABORT, '{table} is append-only'); END
        """)
        connection.execute(f"""
            CREATE TRIGGER trg_{table}_no_delete
            BEFORE DELETE ON {table}
            BEGIN SELECT RAISE(ABORT, '{table} is append-only'); END
        """)
