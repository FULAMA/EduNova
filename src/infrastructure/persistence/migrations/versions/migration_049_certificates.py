from sqlite3 import Connection


version = "049"


def upgrade(connection: Connection) -> None:
    connection.execute("""
        CREATE TABLE IF NOT EXISTS certificates (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            student_id TEXT NOT NULL,
            certificate_type TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'GENERATED',
            generated_text TEXT NOT NULL,
            qr_verification_code TEXT NOT NULL UNIQUE,
            pdf_hash TEXT NOT NULL,
            generated_at TEXT NOT NULL,
            generated_by TEXT NOT NULL,
            academic_year TEXT NOT NULL,
            revoked_at TEXT,
            FOREIGN KEY (tenant_id) REFERENCES tenants(id)
        )
    """)
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_certs_tenant_student "
        "ON certificates(tenant_id, student_id)"
    )
    connection.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_certs_qr "
        "ON certificates(qr_verification_code)"
    )
