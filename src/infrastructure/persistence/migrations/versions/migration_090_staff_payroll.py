from sqlite3 import Connection


version = "090"


def upgrade(connection: Connection) -> None:
    connection.execute("""
        CREATE TABLE staff_pay_runs (
            id TEXT NOT NULL,
            tenant_id TEXT NOT NULL,
            label TEXT NOT NULL,
            period_start TEXT NOT NULL,
            period_end TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('DRAFT', 'PUBLISHED')),
            created_by TEXT NOT NULL,
            created_at TEXT NOT NULL,
            published_by TEXT,
            published_at TEXT,
            PRIMARY KEY (tenant_id, id),
            UNIQUE (tenant_id, label),
            FOREIGN KEY (tenant_id) REFERENCES tenants (id),
            FOREIGN KEY (created_by) REFERENCES users (id),
            CHECK (period_end >= period_start)
        )
    """)
    connection.execute("""
        CREATE TABLE staff_pay_run_lines (
            id TEXT NOT NULL,
            tenant_id TEXT NOT NULL,
            pay_run_id TEXT NOT NULL,
            staff_profile_id TEXT NOT NULL,
            net_amount TEXT NOT NULL CHECK (CAST(net_amount AS DECIMAL) > 0),
            currency TEXT NOT NULL CHECK (currency IN ('USD', 'CDF')),
            created_at TEXT NOT NULL,
            PRIMARY KEY (tenant_id, id),
            UNIQUE (tenant_id, pay_run_id, staff_profile_id),
            FOREIGN KEY (tenant_id, pay_run_id) REFERENCES staff_pay_runs (tenant_id, id),
            FOREIGN KEY (tenant_id, staff_profile_id) REFERENCES staff_profiles (tenant_id, id)
        )
    """)
    connection.execute("""
        CREATE TABLE staff_payroll_disbursements (
            id TEXT NOT NULL,
            tenant_id TEXT NOT NULL,
            pay_run_line_id TEXT NOT NULL,
            amount TEXT NOT NULL CHECK (CAST(amount AS DECIMAL) > 0),
            currency TEXT NOT NULL CHECK (currency IN ('USD', 'CDF')),
            payment_method TEXT NOT NULL CHECK (payment_method = 'CASH'),
            idempotency_key TEXT NOT NULL,
            receipt_number TEXT NOT NULL,
            confirmed_by TEXT NOT NULL,
            confirmed_at TEXT NOT NULL,
            PRIMARY KEY (tenant_id, id),
            UNIQUE (tenant_id, idempotency_key),
            UNIQUE (tenant_id, receipt_number),
            FOREIGN KEY (tenant_id, pay_run_line_id) REFERENCES staff_pay_run_lines (tenant_id, id),
            FOREIGN KEY (confirmed_by) REFERENCES users (id)
        )
    """)
    connection.execute("""
        CREATE TABLE staff_payroll_disbursement_reversals (
            id TEXT NOT NULL,
            tenant_id TEXT NOT NULL,
            disbursement_id TEXT NOT NULL,
            reason TEXT NOT NULL,
            reversed_by TEXT NOT NULL,
            reversed_at TEXT NOT NULL,
            PRIMARY KEY (tenant_id, id),
            UNIQUE (tenant_id, disbursement_id),
            FOREIGN KEY (tenant_id, disbursement_id) REFERENCES staff_payroll_disbursements (tenant_id, id),
            FOREIGN KEY (reversed_by) REFERENCES users (id)
        )
    """)
    connection.execute("""
        CREATE TABLE staff_pay_run_line_changes (
            id TEXT NOT NULL,
            tenant_id TEXT NOT NULL,
            pay_run_line_id TEXT NOT NULL,
            previous_net_amount TEXT NOT NULL,
            previous_currency TEXT NOT NULL,
            new_net_amount TEXT NOT NULL,
            new_currency TEXT NOT NULL,
            reason TEXT NOT NULL,
            changed_by TEXT NOT NULL,
            changed_at TEXT NOT NULL,
            PRIMARY KEY (tenant_id, id),
            FOREIGN KEY (tenant_id, pay_run_line_id) REFERENCES staff_pay_run_lines (tenant_id, id),
            FOREIGN KEY (changed_by) REFERENCES users (id)
        )
    """)
    connection.execute("CREATE INDEX ix_staff_pay_runs_tenant_period ON staff_pay_runs (tenant_id, period_start DESC)")
    connection.execute("CREATE INDEX ix_staff_pay_run_lines_run ON staff_pay_run_lines (tenant_id, pay_run_id)")
    connection.execute("CREATE INDEX ix_staff_payroll_disbursements_line ON staff_payroll_disbursements (tenant_id, pay_run_line_id)")
    connection.execute("CREATE INDEX ix_staff_pay_run_line_changes_line ON staff_pay_run_line_changes (tenant_id, pay_run_line_id, changed_at)")
    connection.execute("""
        CREATE TRIGGER trg_staff_pay_run_lines_update_only_draft
        BEFORE UPDATE ON staff_pay_run_lines
        WHEN OLD.id != NEW.id OR OLD.tenant_id != NEW.tenant_id
             OR OLD.pay_run_id != NEW.pay_run_id OR OLD.staff_profile_id != NEW.staff_profile_id
             OR OLD.created_at != NEW.created_at
             OR NOT EXISTS (SELECT 1 FROM staff_pay_runs r
                            WHERE r.tenant_id = NEW.tenant_id AND r.id = NEW.pay_run_id
                              AND r.status = 'DRAFT')
        BEGIN SELECT RAISE(ABORT, 'staff pay run line may only be changed while draft'); END
    """)
    connection.execute("""
        CREATE TRIGGER trg_staff_pay_runs_publish_once
        BEFORE UPDATE ON staff_pay_runs
        WHEN OLD.status != 'DRAFT' OR NEW.status != 'PUBLISHED'
             OR NEW.id != OLD.id OR NEW.tenant_id != OLD.tenant_id
             OR NEW.label != OLD.label OR NEW.period_start != OLD.period_start
             OR NEW.period_end != OLD.period_end OR NEW.created_by != OLD.created_by
             OR NEW.created_at != OLD.created_at OR NEW.published_by IS NULL
             OR NEW.published_at IS NULL
        BEGIN SELECT RAISE(ABORT, 'staff pay run may only be published once'); END
    """)
    for table in (
        "staff_payroll_disbursements",
        "staff_payroll_disbursement_reversals",
        "staff_pay_run_line_changes",
    ):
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
    connection.execute("""
        CREATE TRIGGER trg_staff_pay_run_lines_no_delete
        BEFORE DELETE ON staff_pay_run_lines
        BEGIN SELECT RAISE(ABORT, 'staff pay run lines cannot be deleted'); END
    """)
