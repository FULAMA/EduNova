from sqlite3 import Connection


version = "054"


def upgrade(connection: Connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS billing_cash_closures (
            id TEXT NOT NULL,
            tenant_id TEXT NOT NULL,
            closure_date TEXT NOT NULL,
            usd_declared TEXT NOT NULL,
            cdf_declared TEXT NOT NULL,
            usd_net TEXT NOT NULL,
            cdf_net TEXT NOT NULL,
            usd_difference TEXT NOT NULL,
            cdf_difference TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('BALANCED', 'DIFFERENCE')),
            created_by TEXT NOT NULL,
            created_at TEXT NOT NULL,
            PRIMARY KEY (tenant_id, id),
            UNIQUE (tenant_id, closure_date)
        )
        """
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_billing_cash_closures_lookup "
        "ON billing_cash_closures(tenant_id, closure_date)"
    )
