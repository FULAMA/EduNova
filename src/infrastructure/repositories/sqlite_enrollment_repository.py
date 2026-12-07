"""SQLite Enrollment Repository - Infrastructure Layer."""

import sqlite3
from datetime import date
from uuid import UUID

from src.academic.application.interfaces.enrollment_repository import (
    EnrollmentRepository,
)
from src.academic.domain.entities.enrollment import Enrollment, EnrollmentStatus
from src.infrastructure.persistence.database import SQLiteDatabase


class SQLiteEnrollmentRepository(EnrollmentRepository):
    """SQLite implementation for EnrollmentRepository."""

    def __init__(self, database: SQLiteDatabase) -> None:
        self._database = database

    def save(self, enrollment: Enrollment) -> Enrollment:
        """Save or update an enrollment in the database."""
        with self._database.connect() as conn:
            existing = conn.execute(
                "SELECT 1 FROM enrollments WHERE id = ? AND tenant_id = ?",
                (str(enrollment.id), str(enrollment.tenant_id)),
            ).fetchone()

            if existing is not None:
                conn.execute(
                    """
                    UPDATE enrollments SET
                        student_id = ?,
                        academic_year_id = ?,
                        academic_class_id = ?,
                        enrollment_date = ?,
                        end_date = ?,
                        status = ?,
                        previous_establishment = ?,
                        previous_class = ?,
                        transfer_reason = ?
                    WHERE id = ? AND tenant_id = ?
                    """,
                    (
                        str(enrollment.student_id),
                        str(enrollment.academic_year_id),
                        str(enrollment.academic_class_id),
                        enrollment.enrollment_date.isoformat(),
                        enrollment.end_date.isoformat() if enrollment.end_date else None,
                        enrollment.status.value,
                        enrollment.previous_establishment,
                        enrollment.previous_class,
                        enrollment.transfer_reason,
                        str(enrollment.id),
                        str(enrollment.tenant_id),
                    ),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO enrollments (
                        id, tenant_id, student_id, academic_year_id,
                        academic_class_id, enrollment_date, end_date,
                        status, previous_establishment, previous_class,
                        transfer_reason
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(enrollment.id),
                        str(enrollment.tenant_id),
                        str(enrollment.student_id),
                        str(enrollment.academic_year_id),
                        str(enrollment.academic_class_id),
                        enrollment.enrollment_date.isoformat(),
                        enrollment.end_date.isoformat() if enrollment.end_date else None,
                        enrollment.status.value,
                        enrollment.previous_establishment,
                        enrollment.previous_class,
                        enrollment.transfer_reason,
                    ),
                )

            conn.commit()
        return enrollment

    def find_by_id(
        self,
        enrollment_id: UUID,
        tenant_id: UUID | None = None,
    ) -> Enrollment | None:
        """Find an enrollment by its ID (optionally scoped by tenant)."""
        tenant_param = str(tenant_id) if tenant_id is not None else None
        with self._database.connect() as conn:
            row = conn.execute(
                """
                SELECT id, tenant_id, student_id, academic_year_id,
                       academic_class_id, enrollment_date, end_date,
                       status, previous_establishment, previous_class,
                       transfer_reason
                FROM enrollments
                WHERE id = ?
                  AND (? IS NULL OR tenant_id = ?)
                """,
                (str(enrollment_id), tenant_param, tenant_param),
            ).fetchone()

        return self._row_to_entity(row) if row is not None else None

    def find_by_student(
        self,
        student_id: UUID,
        tenant_id: UUID,
    ) -> list[Enrollment]:
        """Find all enrollments for a specific student."""
        with self._database.connect() as conn:
            rows = conn.execute(
                """
                SELECT id, tenant_id, student_id, academic_year_id,
                       academic_class_id, enrollment_date, end_date,
                       status, previous_establishment, previous_class,
                       transfer_reason
                FROM enrollments
                WHERE student_id = ? AND tenant_id = ?
                ORDER BY enrollment_date DESC
                """,
                (str(student_id), str(tenant_id)),
            ).fetchall()
        return [self._row_to_entity(row) for row in rows]

    def find_by_class(
        self,
        academic_class_id: UUID,
        tenant_id: UUID,
        academic_year_id: UUID | None = None,
    ) -> list[Enrollment]:
        """Find all enrollments for a specific class."""
        year_param = str(academic_year_id) if academic_year_id is not None else None
        with self._database.connect() as conn:
            rows = conn.execute(
                """
                SELECT id, tenant_id, student_id, academic_year_id,
                       academic_class_id, enrollment_date, end_date,
                       status, previous_establishment, previous_class,
                       transfer_reason
                FROM enrollments
                WHERE academic_class_id = ?
                  AND tenant_id = ?
                  AND (? IS NULL OR academic_year_id = ?)
                ORDER BY enrollment_date DESC
                """,
                (str(academic_class_id), str(tenant_id), year_param, year_param),
            ).fetchall()
        return [self._row_to_entity(row) for row in rows]

    def find_by_academic_year(
        self,
        academic_year_id: UUID,
        tenant_id: UUID,
    ) -> list[Enrollment]:
        """Find all enrollments for a specific academic year."""
        with self._database.connect() as conn:
            rows = conn.execute(
                """
                SELECT id, tenant_id, student_id, academic_year_id,
                       academic_class_id, enrollment_date, end_date,
                       status, previous_establishment, previous_class,
                       transfer_reason
                FROM enrollments
                WHERE academic_year_id = ? AND tenant_id = ?
                ORDER BY enrollment_date DESC
                """,
                (str(academic_year_id), str(tenant_id)),
            ).fetchall()
        return [self._row_to_entity(row) for row in rows]

    def find_active_by_student(
        self,
        student_id: UUID,
        tenant_id: UUID,
        academic_year_id: UUID | None = None,
    ) -> Enrollment | None:
        """Find the currently active enrollment for a student."""
        year_param = str(academic_year_id) if academic_year_id is not None else None
        with self._database.connect() as conn:
            row = conn.execute(
                """
                SELECT id, tenant_id, student_id, academic_year_id,
                       academic_class_id, enrollment_date, end_date,
                       status, previous_establishment, previous_class,
                       transfer_reason
                FROM enrollments
                WHERE student_id = ?
                  AND tenant_id = ?
                  AND status = ?
                  AND (? IS NULL OR academic_year_id = ?)
                ORDER BY enrollment_date DESC
                LIMIT 1
                """,
                (
                    str(student_id),
                    str(tenant_id),
                    EnrollmentStatus.ACTIVE.value,
                    year_param,
                    year_param,
                ),
            ).fetchone()
        return self._row_to_entity(row) if row is not None else None

    def find_active_by_class(
        self,
        academic_class_id: UUID,
        tenant_id: UUID,
        academic_year_id: UUID | None = None,
    ) -> list[Enrollment]:
        """Find all active enrollments for a class."""
        year_param = str(academic_year_id) if academic_year_id is not None else None
        with self._database.connect() as conn:
            rows = conn.execute(
                """
                SELECT id, tenant_id, student_id, academic_year_id,
                       academic_class_id, enrollment_date, end_date,
                       status, previous_establishment, previous_class,
                       transfer_reason
                FROM enrollments
                WHERE academic_class_id = ?
                  AND tenant_id = ?
                  AND status = ?
                  AND (? IS NULL OR academic_year_id = ?)
                """,
                (
                    str(academic_class_id),
                    str(tenant_id),
                    EnrollmentStatus.ACTIVE.value,
                    year_param,
                    year_param,
                ),
            ).fetchall()
        return [self._row_to_entity(row) for row in rows]

    def get_students_in_class(
        self,
        academic_class_id: UUID,
        tenant_id: UUID,
        academic_year_id: UUID | None = None,
    ) -> list[UUID]:
        """Get list of student IDs enrolled in a class."""
        enrollments = self.find_by_class(
            academic_class_id, tenant_id, academic_year_id
        )
        return [e.student_id for e in enrollments]

    def count_by_class(
        self,
        academic_class_id: UUID,
        tenant_id: UUID,
        academic_year_id: UUID | None = None,
    ) -> int:
        """Count the number of students enrolled in a class."""
        year_param = str(academic_year_id) if academic_year_id is not None else None
        with self._database.connect() as conn:
            row = conn.execute(
                """
                SELECT COUNT(*)
                FROM enrollments
                WHERE academic_class_id = ?
                  AND tenant_id = ?
                  AND (? IS NULL OR academic_year_id = ?)
                """,
                (str(academic_class_id), str(tenant_id), year_param, year_param),
            ).fetchone()
        return int(row[0]) if row is not None else 0

    def has_active_enrollment(
        self,
        student_id: UUID,
        academic_year_id: UUID,
        tenant_id: UUID,
    ) -> bool:
        """Check if a student has an active enrollment for a given academic year."""
        with self._database.connect() as conn:
            row = conn.execute(
                """
                SELECT COUNT(*)
                FROM enrollments
                WHERE student_id = ?
                  AND tenant_id = ?
                  AND academic_year_id = ?
                  AND status = ?
                """,
                (
                    str(student_id),
                    str(tenant_id),
                    str(academic_year_id),
                    EnrollmentStatus.ACTIVE.value,
                ),
            ).fetchone()
        return bool(row is not None and int(row[0]) > 0)

    def delete(self, enrollment_id: UUID, tenant_id: UUID) -> bool:
        """Delete an enrollment from the database."""
        with self._database.connect() as conn:
            cursor = conn.execute(
                "DELETE FROM enrollments WHERE id = ? AND tenant_id = ?",
                (str(enrollment_id), str(tenant_id)),
            )
            conn.commit()
            return cursor.rowcount > 0

    @staticmethod
    def _row_to_entity(row: sqlite3.Row) -> Enrollment:
        """Convert a database row to an Enrollment entity."""
        return Enrollment(
            id=UUID(row["id"]),
            tenant_id=UUID(row["tenant_id"]),
            student_id=UUID(row["student_id"]),
            academic_year_id=UUID(row["academic_year_id"]),
            academic_class_id=UUID(row["academic_class_id"]),
            enrollment_date=date.fromisoformat(row["enrollment_date"]),
            end_date=date.fromisoformat(row["end_date"]) if row["end_date"] else None,
            status=EnrollmentStatus(row["status"]),
            previous_establishment=row["previous_establishment"],
            previous_class=row["previous_class"],
            transfer_reason=row["transfer_reason"],
        )
