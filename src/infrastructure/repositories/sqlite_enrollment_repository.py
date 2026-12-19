"""SQLite Enrollment Repository - Infrastructure Layer."""

import sqlite3
from datetime import date
from uuid import UUID

from src.academic.application.interfaces.enrollment_repository import (
    EnrollmentRepository,
)
from src.academic.domain.entities.enrollment import Enrollment, EnrollmentStatus
from src.academic.domain.entities.student_assignment import StudentAssignment, StudentAssignmentStatus
from src.academic.application.exceptions import TransferConflictError, EnrollmentConflictError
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

    def enroll_with_assignment_atomically(
        self,
        enrollment: Enrollment,
        assignment: StudentAssignment,
    ) -> Enrollment:
        """Persist an admission and its active assignment in one SQLite transaction."""
        if (
            enrollment.status is not EnrollmentStatus.ACTIVE
            or enrollment.end_date is not None
            or assignment.status is not StudentAssignmentStatus.ACTIVE
            or assignment.closed_at is not None
            or enrollment.tenant_id != assignment.tenant_id
            or enrollment.student_id != assignment.student_id
            or enrollment.academic_year_id != assignment.academic_year_id
            or enrollment.academic_class_id != assignment.academic_class_id
        ):
            raise ValueError("L'inscription et l'affectation de l'admission sont incohérentes.")

        with self._database.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                active_enrollment = conn.execute(
                    """
                    SELECT 1 FROM enrollments
                    WHERE tenant_id = ? AND student_id = ?
                      AND academic_year_id = ? AND status = ?
                    LIMIT 1
                    """,
                    (
                        str(enrollment.tenant_id),
                        str(enrollment.student_id),
                        str(enrollment.academic_year_id),
                        EnrollmentStatus.ACTIVE.value,
                    ),
                ).fetchone()
                active_assignment = conn.execute(
                    """
                    SELECT 1 FROM student_assignments
                    WHERE tenant_id = ? AND student_id = ?
                      AND academic_year_id = ? AND status = ?
                    LIMIT 1
                    """,
                    (
                        str(assignment.tenant_id),
                        str(assignment.student_id),
                        str(assignment.academic_year_id),
                        StudentAssignmentStatus.ACTIVE.value,
                    ),
                ).fetchone()
                if active_enrollment is not None or active_assignment is not None:
                    raise EnrollmentConflictError(
                        "Cet élève possède déjà une inscription ou une affectation active pour cette année."
                    )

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
                        str(enrollment.id), str(enrollment.tenant_id),
                        str(enrollment.student_id), str(enrollment.academic_year_id),
                        str(enrollment.academic_class_id), enrollment.enrollment_date.isoformat(),
                        enrollment.end_date.isoformat() if enrollment.end_date else None,
                        enrollment.status.value, enrollment.previous_establishment,
                        enrollment.previous_class, enrollment.transfer_reason,
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO student_assignments (
                        id, tenant_id, student_id, academic_year_id,
                        academic_class_id, academic_option_id, status,
                        created_by, created_at, updated_at, closed_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(assignment.id), str(assignment.tenant_id),
                        str(assignment.student_id), str(assignment.academic_year_id),
                        str(assignment.academic_class_id),
                        str(assignment.academic_option_id) if assignment.academic_option_id else None,
                        assignment.status.value, str(assignment.created_by),
                        assignment.created_at.isoformat(), assignment.updated_at.isoformat(),
                        assignment.closed_at.isoformat() if assignment.closed_at else None,
                    ),
                )
                conn.commit()
            except sqlite3.IntegrityError as exc:
                conn.rollback()
                if "unique constraint failed" in str(exc).lower():
                    raise EnrollmentConflictError(
                        "L'admission entre en conflit avec un dossier ou une affectation existante."
                    ) from exc
                raise
            except Exception:
                conn.rollback()
                raise
        return enrollment

    def transfer_atomically(
        self, closed_previous: Enrollment, next_enrollment: Enrollment
    ) -> Enrollment:
        """Persist both sides of an internal transfer atomically."""
        if (
            closed_previous.tenant_id != next_enrollment.tenant_id
            or closed_previous.student_id != next_enrollment.student_id
            or closed_previous.academic_year_id != next_enrollment.academic_year_id
            or closed_previous.id == next_enrollment.id
            or closed_previous.status is not EnrollmentStatus.INTERNAL_TRANSFER
            or closed_previous.end_date is None
            or next_enrollment.status is not EnrollmentStatus.ACTIVE
        ):
            raise ValueError("Les inscriptions du transfert sont incoherentes.")

        with self._database.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                cursor = conn.execute(
                    """
                    UPDATE enrollments
                    SET end_date = ?, status = ?, transfer_reason = ?
                    WHERE id = ? AND tenant_id = ? AND status = ?
                    """,
                    (
                        closed_previous.end_date.isoformat()
                        if closed_previous.end_date else None,
                        closed_previous.status.value,
                        closed_previous.transfer_reason,
                        str(closed_previous.id),
                        str(closed_previous.tenant_id),
                        EnrollmentStatus.ACTIVE.value,
                    ),
                )
                if cursor.rowcount != 1:
                    raise ValueError(
                        "L'inscription active a change. Rechargez le dossier avant le transfert."
                    )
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
                        str(next_enrollment.id),
                        str(next_enrollment.tenant_id),
                        str(next_enrollment.student_id),
                        str(next_enrollment.academic_year_id),
                        str(next_enrollment.academic_class_id),
                        next_enrollment.enrollment_date.isoformat(),
                        next_enrollment.end_date.isoformat()
                        if next_enrollment.end_date else None,
                        next_enrollment.status.value,
                        next_enrollment.previous_establishment,
                        next_enrollment.previous_class,
                        next_enrollment.transfer_reason,
                    ),
                )
                conn.commit()
            except Exception:
                conn.rollback()
                raise
        return next_enrollment

    def close_with_assignment_atomically(
        self,
        closed_enrollment: Enrollment,
        closed_assignment: StudentAssignment,
    ) -> Enrollment:
        """Close enrollment and operational assignment as one optimistic transaction."""
        if (
            closed_enrollment.status not in {
                EnrollmentStatus.WITHDRAWN,
                EnrollmentStatus.GRADUATED,
            }
            or closed_enrollment.end_date is None
            or closed_assignment.status is not StudentAssignmentStatus.CLOSED
            or closed_enrollment.tenant_id != closed_assignment.tenant_id
            or closed_enrollment.student_id != closed_assignment.student_id
            or closed_enrollment.academic_year_id != closed_assignment.academic_year_id
            or closed_enrollment.academic_class_id != closed_assignment.academic_class_id
        ):
            raise ValueError("Les données de clôture de l'inscription sont incohérentes.")

        with self._database.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                enrollment_cursor = conn.execute(
                    """
                    UPDATE enrollments
                    SET end_date = ?, status = ?, transfer_reason = ?
                    WHERE id = ? AND tenant_id = ? AND student_id = ?
                      AND academic_year_id = ? AND academic_class_id = ?
                      AND status = ?
                    """,
                    (
                        closed_enrollment.end_date.isoformat(),
                        closed_enrollment.status.value,
                        closed_enrollment.transfer_reason,
                        str(closed_enrollment.id),
                        str(closed_enrollment.tenant_id),
                        str(closed_enrollment.student_id),
                        str(closed_enrollment.academic_year_id),
                        str(closed_enrollment.academic_class_id),
                        EnrollmentStatus.ACTIVE.value,
                    ),
                )
                if enrollment_cursor.rowcount != 1:
                    raise TransferConflictError(
                        "L'inscription a changé. Rechargez le dossier avant sa clôture."
                    )

                assignment_cursor = conn.execute(
                    """
                    UPDATE student_assignments
                    SET status = ?, updated_at = ?, closed_at = ?
                    WHERE id = ? AND tenant_id = ? AND student_id = ?
                      AND academic_year_id = ? AND academic_class_id = ?
                      AND status = ?
                    """,
                    (
                        closed_assignment.status.value,
                        closed_assignment.updated_at.isoformat(),
                        closed_assignment.closed_at.isoformat() if closed_assignment.closed_at else None,
                        str(closed_assignment.id),
                        str(closed_assignment.tenant_id),
                        str(closed_assignment.student_id),
                        str(closed_assignment.academic_year_id),
                        str(closed_assignment.academic_class_id),
                        StudentAssignmentStatus.ACTIVE.value,
                    ),
                )
                if assignment_cursor.rowcount != 1:
                    raise TransferConflictError(
                        "L'affectation a changé. Rechargez le dossier avant sa clôture."
                    )
                conn.commit()
            except Exception:
                conn.rollback()
                raise
        return closed_enrollment

    def transfer_out_with_assignment_atomically(
        self,
        transferred_enrollment: Enrollment,
        closed_assignment: StudentAssignment,
    ) -> Enrollment:
        """Close the enrollment and operational assignment in one transaction."""
        if (
            transferred_enrollment.status is not EnrollmentStatus.TRANSFERRED
            or transferred_enrollment.end_date is None
            or closed_assignment.status is not StudentAssignmentStatus.CLOSED
            or transferred_enrollment.tenant_id != closed_assignment.tenant_id
            or transferred_enrollment.student_id != closed_assignment.student_id
            or transferred_enrollment.academic_year_id != closed_assignment.academic_year_id
            or transferred_enrollment.academic_class_id != closed_assignment.academic_class_id
        ):
            raise ValueError("Les données du transfert externe sont incohérentes.")

        with self._database.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                enrollment_cursor = conn.execute(
                    """
                    UPDATE enrollments
                    SET end_date = ?, status = ?, previous_establishment = ?,
                        previous_class = ?, transfer_reason = ?
                    WHERE id = ? AND tenant_id = ? AND student_id = ?
                      AND academic_year_id = ? AND academic_class_id = ?
                      AND status = ?
                    """,
                    (
                        transferred_enrollment.end_date.isoformat(),
                        transferred_enrollment.status.value,
                        transferred_enrollment.previous_establishment,
                        transferred_enrollment.previous_class,
                        transferred_enrollment.transfer_reason,
                        str(transferred_enrollment.id),
                        str(transferred_enrollment.tenant_id),
                        str(transferred_enrollment.student_id),
                        str(transferred_enrollment.academic_year_id),
                        str(transferred_enrollment.academic_class_id),
                        EnrollmentStatus.ACTIVE.value,
                    ),
                )
                if enrollment_cursor.rowcount != 1:
                    raise TransferConflictError(
                        "L'inscription source a changé. Rechargez le dossier avant le transfert externe."
                    )

                assignment_cursor = conn.execute(
                    """
                    UPDATE student_assignments
                    SET status = ?, updated_at = ?, closed_at = ?
                    WHERE id = ? AND tenant_id = ? AND student_id = ?
                      AND academic_year_id = ? AND academic_class_id = ?
                      AND status = ?
                    """,
                    (
                        closed_assignment.status.value,
                        closed_assignment.updated_at.isoformat(),
                        closed_assignment.closed_at.isoformat() if closed_assignment.closed_at else None,
                        str(closed_assignment.id),
                        str(closed_assignment.tenant_id),
                        str(closed_assignment.student_id),
                        str(closed_assignment.academic_year_id),
                        str(closed_assignment.academic_class_id),
                        StudentAssignmentStatus.ACTIVE.value,
                    ),
                )
                if assignment_cursor.rowcount != 1:
                    raise TransferConflictError(
                        "L'affectation source a changé. Rechargez le dossier avant le transfert externe."
                    )
                conn.commit()
            except Exception:
                conn.rollback()
                raise
        return transferred_enrollment

    def transfer_with_assignment_atomically(
        self,
        closed_previous: Enrollment,
        next_enrollment: Enrollment,
        closed_assignment: StudentAssignment,
        next_assignment: StudentAssignment,
    ) -> Enrollment:
        """Synchronize enrollment history and operational assignments atomically."""

        if (
            closed_previous.tenant_id != next_enrollment.tenant_id
            or closed_previous.student_id != next_enrollment.student_id
            or closed_previous.academic_year_id != next_enrollment.academic_year_id
            or closed_previous.id == next_enrollment.id
            or closed_previous.status is not EnrollmentStatus.INTERNAL_TRANSFER
            or next_enrollment.status is not EnrollmentStatus.ACTIVE
            or closed_assignment.status is not StudentAssignmentStatus.CLOSED
            or next_assignment.status is not StudentAssignmentStatus.ACTIVE
            or closed_assignment.tenant_id != closed_previous.tenant_id
            or next_assignment.tenant_id != next_enrollment.tenant_id
            or closed_assignment.student_id != closed_previous.student_id
            or next_assignment.student_id != next_enrollment.student_id
            or closed_assignment.academic_year_id != closed_previous.academic_year_id
            or next_assignment.academic_year_id != next_enrollment.academic_year_id
            or closed_assignment.academic_class_id != closed_previous.academic_class_id
            or next_assignment.academic_class_id != next_enrollment.academic_class_id
        ):
            raise ValueError("Les inscriptions et affectations du transfert sont incoherentes.")

        with self._database.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                enrollment_cursor = conn.execute(
                    """
                    UPDATE enrollments
                    SET end_date = ?, status = ?, transfer_reason = ?
                    WHERE id = ? AND tenant_id = ? AND student_id = ?
                      AND academic_year_id = ? AND academic_class_id = ?
                      AND status = ?
                    """,
                    (
                        closed_previous.end_date.isoformat() if closed_previous.end_date else None,
                        closed_previous.status.value,
                        closed_previous.transfer_reason,
                        str(closed_previous.id),
                        str(closed_previous.tenant_id),
                        str(closed_previous.student_id),
                        str(closed_previous.academic_year_id),
                        str(closed_previous.academic_class_id),
                        EnrollmentStatus.ACTIVE.value,
                    ),
                )
                if enrollment_cursor.rowcount != 1:
                    raise TransferConflictError("L'inscription source a change. Rechargez le dossier avant le transfert.")

                assignment_cursor = conn.execute(
                    """
                    UPDATE student_assignments
                    SET status = ?, updated_at = ?, closed_at = ?
                    WHERE id = ? AND tenant_id = ? AND student_id = ?
                      AND academic_year_id = ? AND academic_class_id = ?
                      AND status = ?
                    """,
                    (
                        closed_assignment.status.value,
                        closed_assignment.updated_at.isoformat(),
                        closed_assignment.closed_at.isoformat() if closed_assignment.closed_at else None,
                        str(closed_assignment.id),
                        str(closed_assignment.tenant_id),
                        str(closed_assignment.student_id),
                        str(closed_assignment.academic_year_id),
                        str(closed_assignment.academic_class_id),
                        StudentAssignmentStatus.ACTIVE.value,
                    ),
                )
                if assignment_cursor.rowcount != 1:
                    raise TransferConflictError("L'affectation source a change. Rechargez le dossier avant le transfert.")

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
                        str(next_enrollment.id),
                        str(next_enrollment.tenant_id),
                        str(next_enrollment.student_id),
                        str(next_enrollment.academic_year_id),
                        str(next_enrollment.academic_class_id),
                        next_enrollment.enrollment_date.isoformat(),
                        next_enrollment.end_date.isoformat() if next_enrollment.end_date else None,
                        next_enrollment.status.value,
                        next_enrollment.previous_establishment,
                        next_enrollment.previous_class,
                        next_enrollment.transfer_reason,
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO student_assignments (
                        id, tenant_id, student_id, academic_year_id,
                        academic_class_id, academic_option_id, status,
                        created_by, created_at, updated_at, closed_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(next_assignment.id),
                        str(next_assignment.tenant_id),
                        str(next_assignment.student_id),
                        str(next_assignment.academic_year_id),
                        str(next_assignment.academic_class_id),
                        str(next_assignment.academic_option_id) if next_assignment.academic_option_id else None,
                        next_assignment.status.value,
                        str(next_assignment.created_by),
                        next_assignment.created_at.isoformat(),
                        next_assignment.updated_at.isoformat(),
                        next_assignment.closed_at.isoformat() if next_assignment.closed_at else None,
                    ),
                )
                conn.commit()
            except Exception:
                conn.rollback()
                raise
        return next_enrollment

    def find_by_id(
        self,
        enrollment_id: UUID,
        tenant_id: UUID,
    ) -> Enrollment | None:
        """Find an enrollment by its ID within one mandatory tenant boundary."""
        with self._database.connect() as conn:
            row = conn.execute(
                """
                SELECT id, tenant_id, student_id, academic_year_id,
                       academic_class_id, enrollment_date, end_date,
                       status, previous_establishment, previous_class,
                       transfer_reason
                FROM enrollments
                WHERE id = ? AND tenant_id = ?
                """,
                (str(enrollment_id), str(tenant_id)),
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
