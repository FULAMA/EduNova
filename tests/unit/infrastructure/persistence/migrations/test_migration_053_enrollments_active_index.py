import sqlite3

import pytest

from src.infrastructure.persistence.database import SQLiteDatabase


def test_migration_053_allows_historical_enrollments_but_single_active():
    database = SQLiteDatabase(":memory:")
    database.initialize()

    with database.connect() as conn:
        conn.execute(
            "INSERT INTO tenants (id, name, slug, active) VALUES ('t1', 'School', 'school', 1)"
        )
        conn.execute(
            "INSERT INTO students (id, tenant_id, first_name, last_name, active) "
            "VALUES ('s1', 't1', 'Ada', 'Lovelace', 1)"
        )
        conn.execute(
            "INSERT INTO academic_years (id, tenant_id, label, start_date, end_date, status) "
            "VALUES ('y1', 't1', '2026-2027', '2026-09-01', '2027-06-30', 'ACTIVE')"
        )
        conn.execute(
            "INSERT INTO academic_classes (id, tenant_id, name) VALUES ('c1', 't1', '6e A')"
        )
        conn.execute(
            "INSERT INTO academic_classes (id, tenant_id, name) VALUES ('c2', 't1', '6e B')"
        )
        conn.execute(
            """
            INSERT INTO enrollments (
                id, tenant_id, student_id, academic_year_id, academic_class_id,
                enrollment_date, end_date, status
            ) VALUES ('e1', 't1', 's1', 'y1', 'c1', '2026-09-01', '2026-10-01', 'WITHDRAWN')
            """
        )
        conn.execute(
            """
            INSERT INTO enrollments (
                id, tenant_id, student_id, academic_year_id, academic_class_id,
                enrollment_date, end_date, status, transfer_reason
            ) VALUES (
                'e0', 't1', 's1', 'y1', 'c1',
                '2026-08-30', '2026-09-01', 'INTERNAL_TRANSFER', 'Changement de classe'
            )
            """
        )
        conn.execute(
            """
            INSERT INTO enrollments (
                id, tenant_id, student_id, academic_year_id, academic_class_id,
                enrollment_date, status, previous_establishment, previous_class
            ) VALUES ('e2', 't1', 's1', 'y1', 'c2', '2026-10-02', 'ACTIVE', 'Interne', 'c1')
            """
        )
        assert conn.execute(
            "SELECT status FROM enrollments WHERE id = 'e0'"
        ).fetchone()[0] == "INTERNAL_TRANSFER"

        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO enrollments (
                    id, tenant_id, student_id, academic_year_id, academic_class_id,
                    enrollment_date, status
                ) VALUES ('e3', 't1', 's1', 'y1', 'c1', '2026-10-03', 'ACTIVE')
                """
            )
