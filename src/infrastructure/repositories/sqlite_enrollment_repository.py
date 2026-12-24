"""SQLite Enrollment Repository - Infrastructure Layer."""

import sqlite3
from datetime import date, datetime
from uuid import UUID, uuid4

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
        connection=None,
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

        if connection is not None:
            self._insert_enrollment_assignment(connection, enrollment, assignment)
            return enrollment
        with self._database.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                self._insert_enrollment_assignment(conn, enrollment, assignment)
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

    @staticmethod
    def _insert_enrollment_assignment(conn, enrollment: Enrollment, assignment: StudentAssignment) -> None:
        active_enrollment = conn.execute(
            """SELECT 1 FROM enrollments WHERE tenant_id=? AND student_id=?
               AND academic_year_id=? AND status=? LIMIT 1""",
            (str(enrollment.tenant_id), str(enrollment.student_id),
             str(enrollment.academic_year_id), EnrollmentStatus.ACTIVE.value),
        ).fetchone()
        active_assignment = conn.execute(
            """SELECT 1 FROM student_assignments WHERE tenant_id=? AND student_id=?
               AND academic_year_id=? AND status=? LIMIT 1""",
            (str(assignment.tenant_id), str(assignment.student_id),
             str(assignment.academic_year_id), StudentAssignmentStatus.ACTIVE.value),
        ).fetchone()
        if active_enrollment is not None or active_assignment is not None:
            raise EnrollmentConflictError(
                "Cet élève possède déjà une inscription ou une affectation active pour cette année."
            )

        conn.execute(
            """INSERT INTO enrollments
               (id,tenant_id,student_id,academic_year_id,academic_class_id,enrollment_date,end_date,
                status,previous_establishment,previous_class,transfer_reason)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (str(enrollment.id), str(enrollment.tenant_id), str(enrollment.student_id),
             str(enrollment.academic_year_id), str(enrollment.academic_class_id),
             enrollment.enrollment_date.isoformat(),
             enrollment.end_date.isoformat() if enrollment.end_date else None,
             enrollment.status.value, enrollment.previous_establishment,
             enrollment.previous_class, enrollment.transfer_reason),
        )
        conn.execute(
            """INSERT INTO student_assignments
               (id,tenant_id,student_id,academic_year_id,academic_class_id,academic_option_id,
                status,created_by,created_at,updated_at,closed_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (str(assignment.id), str(assignment.tenant_id), str(assignment.student_id),
             str(assignment.academic_year_id), str(assignment.academic_class_id),
             str(assignment.academic_option_id) if assignment.academic_option_id else None,
             assignment.status.value, str(assignment.created_by), assignment.created_at.isoformat(),
             assignment.updated_at.isoformat(), assignment.closed_at.isoformat() if assignment.closed_at else None),
        )
    insert_enrollment_assignment = _insert_enrollment_assignment

    def promote_with_assignment_atomically(
        self,
        source_enrollment: Enrollment,
        source_assignment: StudentAssignment,
        target_enrollment: Enrollment,
        target_assignment: StudentAssignment,
        annual_review_id: UUID,
        actor_id: UUID,
        occurred_at: datetime,
    ) -> tuple[Enrollment, StudentAssignment]:
        """Persist a promotion pair and its provenance in one transaction."""
        if (
            source_enrollment.status is not EnrollmentStatus.ACTIVE
            or source_enrollment.end_date is not None
            or source_assignment.status not in {
                StudentAssignmentStatus.ACTIVE, StudentAssignmentStatus.CLOSED,
            }
            or (source_assignment.status is StudentAssignmentStatus.ACTIVE
                and source_assignment.closed_at is not None)
            or (source_assignment.status is StudentAssignmentStatus.CLOSED
                and source_assignment.closed_at is None)
            or target_enrollment.status is not EnrollmentStatus.ACTIVE
            or target_enrollment.end_date is not None
            or target_assignment.status is not StudentAssignmentStatus.ACTIVE
            or target_assignment.closed_at is not None
            or source_enrollment.tenant_id != source_assignment.tenant_id
            or source_enrollment.student_id != source_assignment.student_id
            or source_enrollment.academic_year_id != source_assignment.academic_year_id
            or source_enrollment.academic_class_id != source_assignment.academic_class_id
            or target_enrollment.tenant_id != target_assignment.tenant_id
            or target_enrollment.student_id != target_assignment.student_id
            or target_enrollment.academic_year_id != target_assignment.academic_year_id
            or target_enrollment.academic_class_id != target_assignment.academic_class_id
            or source_enrollment.tenant_id != target_enrollment.tenant_id
            or source_enrollment.student_id != target_enrollment.student_id
            or source_enrollment.academic_year_id == target_enrollment.academic_year_id
        ):
            raise ValueError("Les inscriptions et affectations de la promotion sont incohérentes.")

        tenant_id = source_enrollment.tenant_id

        def record_audit(target_enrollment_id: str, target_assignment_id: str) -> None:
            connection.execute(
                """INSERT INTO student_annual_promotion_audit (
                    id, tenant_id, student_id, annual_review_id,
                    source_enrollment_id, source_assignment_id,
                    target_enrollment_id, target_assignment_id,
                    source_year_id, target_year_id, source_class_id, target_class_id,
                    source_option_id, target_option_id, actor_user_id, occurred_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (str(uuid4()), str(tenant_id), str(source_enrollment.student_id),
                 str(annual_review_id), str(source_enrollment.id), str(source_assignment.id),
                 target_enrollment_id, target_assignment_id,
                 str(source_enrollment.academic_year_id), str(target_enrollment.academic_year_id),
                 str(source_enrollment.academic_class_id), str(target_enrollment.academic_class_id),
                 str(source_assignment.academic_option_id) if source_assignment.academic_option_id else None,
                 str(target_assignment.academic_option_id) if target_assignment.academic_option_id else None,
                 str(actor_id), occurred_at.isoformat()),
            )

        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                source_enrollment_row = connection.execute(
                    """SELECT * FROM enrollments
                       WHERE id=? AND tenant_id=? AND student_id=? AND academic_year_id=?
                         AND academic_class_id=?""",
                    (str(source_enrollment.id), str(tenant_id), str(source_enrollment.student_id),
                     str(source_enrollment.academic_year_id), str(source_enrollment.academic_class_id)),
                ).fetchone()
                source_assignment_row = connection.execute(
                    """SELECT * FROM student_assignments
                       WHERE id=? AND tenant_id=? AND student_id=? AND academic_year_id=?
                         AND academic_class_id=?""",
                    (str(source_assignment.id), str(tenant_id), str(source_assignment.student_id),
                     str(source_assignment.academic_year_id), str(source_assignment.academic_class_id)),
                ).fetchone()
                if source_enrollment_row is None or source_assignment_row is None:
                    raise EnrollmentConflictError(
                        "L'inscription ou l'affectation source a changé avant la promotion."
                    )

                audit = connection.execute(
                    """SELECT * FROM student_annual_promotion_audit
                       WHERE tenant_id=? AND annual_review_id=?""",
                    (str(tenant_id), str(annual_review_id)),
                ).fetchone()

                if audit is not None:
                    same_command = (
                        audit["student_id"] == str(source_enrollment.student_id)
                        and audit["source_enrollment_id"] == str(source_enrollment.id)
                        and audit["source_assignment_id"] == str(source_assignment.id)
                        and audit["target_year_id"] == str(target_enrollment.academic_year_id)
                        and audit["target_class_id"] == str(target_enrollment.academic_class_id)
                        and audit["target_option_id"] == (str(target_assignment.academic_option_id) if target_assignment.academic_option_id else None)
                    )
                    target_enrollment_row = connection.execute(
                        "SELECT * FROM enrollments WHERE id=? AND tenant_id=?",
                        (audit["target_enrollment_id"], str(tenant_id)),
                    ).fetchone()
                    target_assignment_row = connection.execute(
                        "SELECT * FROM student_assignments WHERE id=? AND tenant_id=?",
                        (audit["target_assignment_id"], str(tenant_id)),
                    ).fetchone()
                    if (
                        not same_command
                        or target_enrollment_row is None
                        or target_assignment_row is None
                        or target_enrollment_row["status"] != EnrollmentStatus.ACTIVE.value
                        or target_enrollment_row["end_date"] is not None
                        or target_assignment_row["status"] != StudentAssignmentStatus.ACTIVE.value
                        or target_assignment_row["closed_at"] is not None
                        or target_enrollment_row["student_id"] != str(source_enrollment.student_id)
                        or target_assignment_row["student_id"] != str(source_enrollment.student_id)
                        or target_enrollment_row["academic_year_id"] != audit["target_year_id"]
                        or target_enrollment_row["academic_class_id"] != audit["target_class_id"]
                        or target_enrollment_row["academic_year_id"] != target_assignment_row["academic_year_id"]
                        or target_enrollment_row["academic_class_id"] != target_assignment_row["academic_class_id"]
                        or target_assignment_row["academic_option_id"] != audit["target_option_id"]
                    ):
                        raise EnrollmentConflictError(
                            "La promotion existe déjà, mais son inscription et son affectation ne concordent pas."
                        )
                    # Reconcile promotions created before the source assignment was
                    # closed transactionally. The source enrollment remains as the
                    # historical record for its school year.
                    if source_assignment_row["status"] == StudentAssignmentStatus.ACTIVE.value:
                        connection.execute(
                            """UPDATE student_assignments
                               SET status='CLOSED', updated_at=?, closed_at=?
                               WHERE id=? AND tenant_id=? AND status='ACTIVE' AND closed_at IS NULL""",
                            (occurred_at.isoformat(), occurred_at.isoformat(),
                             str(source_assignment.id), str(tenant_id)),
                        )
                    elif source_assignment_row["status"] != StudentAssignmentStatus.CLOSED.value:
                        raise EnrollmentConflictError(
                            "L'affectation source n'est plus dans un état compatible avec la promotion."
                        )
                    connection.commit()
                    return self._row_to_entity(target_enrollment_row), self._assignment_from_row(target_assignment_row)

                if (
                    source_enrollment_row["status"] != EnrollmentStatus.ACTIVE.value
                    or source_enrollment_row["end_date"] is not None
                    or source_assignment_row["status"] != StudentAssignmentStatus.ACTIVE.value
                    or source_assignment_row["closed_at"] is not None
                ):
                    raise EnrollmentConflictError(
                        "L'inscription ou l'affectation source n'est plus active pour une nouvelle promotion."
                    )

                active_enrollment = connection.execute(
                    """SELECT * FROM enrollments
                       WHERE tenant_id=? AND student_id=? AND academic_year_id=?
                         AND status='ACTIVE' AND end_date IS NULL""",
                    (str(tenant_id), str(target_enrollment.student_id), str(target_enrollment.academic_year_id)),
                ).fetchone()
                active_assignment = connection.execute(
                    """SELECT * FROM student_assignments
                       WHERE tenant_id=? AND student_id=? AND academic_year_id=?
                         AND status='ACTIVE' AND closed_at IS NULL""",
                    (str(tenant_id), str(target_assignment.student_id), str(target_assignment.academic_year_id)),
                ).fetchone()
                if active_enrollment is not None or active_assignment is not None:
                    pair_matches = (
                        active_enrollment is not None
                        and active_assignment is not None
                        and active_enrollment["academic_class_id"] == str(target_enrollment.academic_class_id)
                        and active_assignment["academic_class_id"] == str(target_assignment.academic_class_id)
                        and active_enrollment["academic_year_id"] == str(target_enrollment.academic_year_id)
                        and active_assignment["academic_year_id"] == str(target_assignment.academic_year_id)
                        and active_enrollment["student_id"] == str(target_enrollment.student_id)
                        and active_assignment["student_id"] == str(target_assignment.student_id)
                        and active_assignment["academic_option_id"] == (
                            str(target_assignment.academic_option_id)
                            if target_assignment.academic_option_id else None
                        )
                    )
                    if pair_matches:
                        connection.execute(
                            """UPDATE student_assignments
                               SET status='CLOSED', updated_at=?, closed_at=?
                               WHERE id=? AND tenant_id=? AND status='ACTIVE' AND closed_at IS NULL""",
                            (occurred_at.isoformat(), occurred_at.isoformat(),
                             str(source_assignment.id), str(tenant_id)),
                        )
                        record_audit(active_enrollment["id"], active_assignment["id"])
                        connection.commit()
                        return self._row_to_entity(active_enrollment), self._assignment_from_row(active_assignment)
                    raise EnrollmentConflictError(
                        "Une inscription ou une affectation cible existe sans paire cohérente pour cette promotion."
                    )

                connection.execute(
                    """UPDATE student_assignments
                       SET status='CLOSED', updated_at=?, closed_at=?
                       WHERE id=? AND tenant_id=? AND status='ACTIVE' AND closed_at IS NULL""",
                    (occurred_at.isoformat(), occurred_at.isoformat(),
                     str(source_assignment.id), str(tenant_id)),
                )
                connection.execute(
                    """INSERT INTO enrollments (
                        id, tenant_id, student_id, academic_year_id, academic_class_id,
                        enrollment_date, end_date, status, previous_establishment,
                        previous_class, transfer_reason
                    ) VALUES (?, ?, ?, ?, ?, ?, NULL, 'ACTIVE', NULL, ?, NULL)""",
                    (str(target_enrollment.id), str(tenant_id), str(target_enrollment.student_id),
                     str(target_enrollment.academic_year_id), str(target_enrollment.academic_class_id),
                     target_enrollment.enrollment_date.isoformat(), str(source_enrollment.academic_class_id)),
                )
                connection.execute(
                    """INSERT INTO student_assignments (
                        id, tenant_id, student_id, academic_year_id, academic_class_id,
                        academic_option_id, status, created_by, created_at, updated_at, closed_at
                    ) VALUES (?, ?, ?, ?, ?, ?, 'ACTIVE', ?, ?, ?, NULL)""",
                    (str(target_assignment.id), str(tenant_id), str(target_assignment.student_id),
                     str(target_assignment.academic_year_id), str(target_assignment.academic_class_id),
                     str(target_assignment.academic_option_id) if target_assignment.academic_option_id else None,
                     str(actor_id), target_assignment.created_at.isoformat(), target_assignment.updated_at.isoformat()),
                )
                record_audit(str(target_enrollment.id), str(target_assignment.id))
                connection.commit()
            except sqlite3.IntegrityError as exc:
                connection.rollback()
                raise EnrollmentConflictError(
                    "La promotion entre en conflit avec une inscription, une affectation ou une décision existante."
                ) from exc
            except Exception:
                connection.rollback()
                raise
        return target_enrollment, target_assignment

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

    @staticmethod
    def _assignment_from_row(row: sqlite3.Row) -> StudentAssignment:
        return StudentAssignment(
            id=UUID(row["id"]), tenant_id=UUID(row["tenant_id"]),
            student_id=UUID(row["student_id"]), academic_year_id=UUID(row["academic_year_id"]),
            academic_class_id=UUID(row["academic_class_id"]),
            academic_option_id=UUID(row["academic_option_id"]) if row["academic_option_id"] else None,
            status=StudentAssignmentStatus(row["status"]), created_by=UUID(row["created_by"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
            closed_at=datetime.fromisoformat(row["closed_at"]) if row["closed_at"] else None,
        )
