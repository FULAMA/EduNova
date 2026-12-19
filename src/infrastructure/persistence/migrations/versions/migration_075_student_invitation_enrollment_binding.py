from sqlite3 import Connection


version = "075"


def upgrade(connection: Connection) -> None:
    columns = {
        row[1]
        for row in connection.execute(
            "PRAGMA table_info(student_account_invitations)"
        )
    }
    if "enrollment_id" not in columns:
        connection.execute(
            "ALTER TABLE student_account_invitations ADD COLUMN enrollment_id TEXT"
        )

    # Existing invitations predate enrollment binding. Revoke them rather than
    # silently treating a student record alone as proof of current enrollment.
    connection.execute(
        """
        UPDATE student_account_invitations
        SET status = 'REVOKED', revoked_at = COALESCE(revoked_at, created_at)
        WHERE status = 'PENDING' AND enrollment_id IS NULL
        """
    )

    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_student_account_invitations_enrollment
        ON student_account_invitations (tenant_id, enrollment_id)
        """
    )

    connection.execute(
        """
        CREATE TRIGGER IF NOT EXISTS trg_student_invitation_enrollment_insert
        BEFORE INSERT ON student_account_invitations
        WHEN NEW.enrollment_id IS NULL OR NOT EXISTS (
            SELECT 1
            FROM enrollments e
            JOIN academic_years ay
              ON ay.tenant_id = e.tenant_id
             AND ay.id = e.academic_year_id
            WHERE e.tenant_id = NEW.tenant_id
              AND e.student_id = NEW.student_id
              AND e.id = NEW.enrollment_id
              AND e.status = 'ACTIVE'
              AND e.end_date IS NULL
              AND ay.status = 'ACTIVE'
        )
        BEGIN
            SELECT RAISE(ABORT, 'student invitation requires an active enrollment');
        END
        """
    )

    connection.execute(
        """
        CREATE TRIGGER IF NOT EXISTS trg_student_invitation_enrollment_update
        BEFORE UPDATE OF tenant_id, student_id, enrollment_id
        ON student_account_invitations
        WHEN NEW.enrollment_id IS NULL OR NOT EXISTS (
            SELECT 1
            FROM enrollments e
            JOIN academic_years ay
              ON ay.tenant_id = e.tenant_id
             AND ay.id = e.academic_year_id
            WHERE e.tenant_id = NEW.tenant_id
              AND e.student_id = NEW.student_id
              AND e.id = NEW.enrollment_id
              AND e.status = 'ACTIVE'
              AND e.end_date IS NULL
              AND ay.status = 'ACTIVE'
        )
        BEGIN
            SELECT RAISE(ABORT, 'student invitation requires an active enrollment');
        END
        """
    )
