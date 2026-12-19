from sqlite3 import Connection

version = "068"


def upgrade(connection: Connection) -> None:
    connection.execute("""
        CREATE TABLE finance_reconciliation_batches (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            imported_by TEXT NOT NULL,
            source_name TEXT NOT NULL,
            source_sha256 TEXT NOT NULL,
            row_count INTEGER NOT NULL CHECK (row_count BETWEEN 1 AND 500),
            matched_count INTEGER NOT NULL DEFAULT 0,
            unmatched_count INTEGER NOT NULL DEFAULT 0,
            mismatch_count INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            UNIQUE (tenant_id, source_sha256),
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
            FOREIGN KEY (imported_by) REFERENCES users(id) ON DELETE RESTRICT
        )
    """)
    connection.execute("CREATE INDEX ix_finance_reconciliation_tenant_date ON finance_reconciliation_batches(tenant_id,created_at DESC)")
    connection.execute("""
        CREATE TABLE finance_reconciliation_items (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            batch_id TEXT NOT NULL,
            row_number INTEGER NOT NULL,
            external_reference TEXT,
            amount TEXT NOT NULL,
            currency TEXT NOT NULL,
            transaction_date TEXT NOT NULL,
            description TEXT,
            match_status TEXT NOT NULL CHECK (match_status IN (
                'MATCHED','MATCHED_BY_AMOUNT_DATE','UNMATCHED','AMBIGUOUS',
                'AMOUNT_MISMATCH','CURRENCY_MISMATCH','DATE_MISMATCH','ALREADY_RECONCILED'
            )),
            matched_payment_id TEXT,
            match_reason TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE (batch_id,row_number),
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
            FOREIGN KEY (batch_id) REFERENCES finance_reconciliation_batches(id) ON DELETE RESTRICT,
            FOREIGN KEY (tenant_id,matched_payment_id) REFERENCES billing_payments(tenant_id,id) ON DELETE RESTRICT
        )
    """)
    connection.execute("CREATE INDEX ix_finance_reconciliation_items_batch ON finance_reconciliation_items(tenant_id,batch_id,match_status)")
    connection.execute("""
        CREATE TABLE finance_reconciliation_audit (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            batch_id TEXT NOT NULL,
            actor_user_id TEXT NOT NULL,
            action TEXT NOT NULL,
            details_json TEXT,
            occurred_at TEXT NOT NULL,
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
            FOREIGN KEY (batch_id) REFERENCES finance_reconciliation_batches(id) ON DELETE RESTRICT,
            FOREIGN KEY (actor_user_id) REFERENCES users(id) ON DELETE RESTRICT
        )
    """)
    connection.execute("""
        CREATE TRIGGER trg_finance_reconciliation_audit_no_update
        BEFORE UPDATE ON finance_reconciliation_audit
        BEGIN SELECT RAISE(ABORT, 'finance reconciliation audit is append-only'); END
    """)
    connection.execute("""
        CREATE TRIGGER trg_finance_reconciliation_audit_no_delete
        BEFORE DELETE ON finance_reconciliation_audit
        BEGIN SELECT RAISE(ABORT, 'finance reconciliation audit is append-only'); END
    """)
