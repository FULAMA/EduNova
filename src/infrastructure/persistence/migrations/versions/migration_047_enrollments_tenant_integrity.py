from sqlite3 import Connection


version = "047"


def upgrade(connection: Connection) -> None:
    """Repair enrollments foreign keys to enforce tenant-scoped composite references."""
    connection.execute("DROP TABLE IF EXISTS enrollments_new")
    connection.execute(
        """
        CREATE TABLE enrollments_new (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            student_id TEXT NOT NULL,
            academic_year_id TEXT NOT NULL,
            academic_class_id TEXT NOT NULL,
            enrollment_date TEXT NOT NULL,
            end_date TEXT,
            status TEXT NOT NULL,
            previous_establishment TEXT,
            previous_class TEXT,
            transfer_reason TEXT,
            UNIQUE (tenant_id, id),
            UNIQUE (tenant_id, student_id, academic_year_id),
            FOREIGN KEY (tenant_id)
                REFERENCES tenants (id),
            FOREIGN KEY (tenant_id, student_id)
                REFERENCES students (tenant_id, id),
            FOREIGN KEY (tenant_id, academic_year_id)
                REFERENCES academic_years (tenant_id, id),
            FOREIGN KEY (tenant_id, academic_class_id)
                REFERENCES academic_classes (tenant_id, id)
        )
        """
    )

    has_old = (
        connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'enrollments'"
        ).fetchone()
        is not None
    )
    if has_old:
        connection.execute(
            """
            INSERT INTO enrollments_new (
                id,
                tenant_id,
                student_id,
                academic_year_id,
                academic_class_id,
                enrollment_date,
                end_date,
                status,
                previous_establishment,
                previous_class,
                transfer_reason
            )
            SELECT
                id,
                tenant_id,
                student_id,
                academic_year_id,
                academic_class_id,
                enrollment_date,
                end_date,
                status,
                previous_establishment,
                previous_class,
                transfer_reason
            FROM enrollments
            """
        )
        connection.execute("DROP TABLE enrollments")

    connection.execute("ALTER TABLE enrollments_new RENAME TO enrollments")
    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_enrollments_tenant_class_year
        ON enrollments (tenant_id, academic_class_id, academic_year_id)
        """
    )
