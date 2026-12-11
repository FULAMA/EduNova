from datetime import datetime
from uuid import UUID, uuid4

from src.academic.application.interfaces.teacher_assignment_repository import (
    TeacherAssignmentRepository,
)
from src.academic.domain.entities.teacher_assignment import TeacherAssignment
from src.infrastructure.persistence.database import SQLiteDatabase


class SQLiteTeacherAssignmentRepository(TeacherAssignmentRepository):
    def __init__(self, database: SQLiteDatabase):
        self._database = database

    def save(self, assignment: TeacherAssignment) -> TeacherAssignment:
        with self._database.connect() as connection:
            connection.execute(
                """
                INSERT INTO teacher_assignments (
                    tenant_id, teacher_user_id, academic_class_id, subject_id,
                    academic_year_id, assigned_by, assigned_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (tenant_id, teacher_user_id, academic_class_id, subject_id, academic_year_id)
                DO UPDATE SET
                    assigned_by = excluded.assigned_by,
                    assigned_at = excluded.assigned_at,
                    revoked_at = NULL,
                    revoked_by = NULL,
                    revocation_reason = NULL
                """,
                (
                    str(assignment.tenant_id),
                    str(assignment.teacher_user_id),
                    str(assignment.academic_class_id),
                    str(assignment.subject_id),
                    str(assignment.academic_year_id),
                    str(assignment.assigned_by),
                    assignment.assigned_at.isoformat(),
                ),
            )
            connection.execute(
                """
                INSERT INTO teacher_assignment_events (
                    event_id, tenant_id, teacher_user_id, academic_class_id,
                    subject_id, academic_year_id, event_type, actor_id, reason, occurred_at
                ) VALUES (?, ?, ?, ?, ?, ?, 'ASSIGNED', ?, NULL, ?)
                """,
                (
                    str(uuid4()), str(assignment.tenant_id),
                    str(assignment.teacher_user_id), str(assignment.academic_class_id),
                    str(assignment.subject_id), str(assignment.academic_year_id),
                    str(assignment.assigned_by), assignment.assigned_at.isoformat(),
                ),
            )
        return assignment

    def revoke(
        self,
        tenant_id: UUID,
        teacher_user_id: UUID,
        academic_class_id: UUID,
        subject_id: UUID,
        academic_year_id: UUID,
        revoked_by: UUID,
        reason: str,
        revoked_at: datetime,
    ) -> bool:
        with self._database.connect() as connection:
            cursor = connection.execute(
                """
                UPDATE teacher_assignments
                SET revoked_at = ?, revoked_by = ?, revocation_reason = ?
                WHERE tenant_id = ? AND teacher_user_id = ?
                  AND academic_class_id = ? AND subject_id = ?
                  AND academic_year_id = ? AND revoked_at IS NULL
                """,
                (
                    revoked_at.isoformat(), str(revoked_by), reason.strip(),
                    str(tenant_id), str(teacher_user_id), str(academic_class_id),
                    str(subject_id), str(academic_year_id),
                ),
            )
            revoked = cursor.rowcount == 1
            if revoked:
                connection.execute(
                    """
                    INSERT INTO teacher_assignment_events (
                        event_id, tenant_id, teacher_user_id, academic_class_id,
                        subject_id, academic_year_id, event_type, actor_id, reason, occurred_at
                    ) VALUES (?, ?, ?, ?, ?, ?, 'REVOKED', ?, ?, ?)
                    """,
                    (
                        str(uuid4()), str(tenant_id), str(teacher_user_id),
                        str(academic_class_id), str(subject_id), str(academic_year_id),
                        str(revoked_by), reason.strip(), revoked_at.isoformat(),
                    ),
                )
        return revoked

    def list_by_teacher(
        self, tenant_id: UUID, teacher_user_id: UUID, academic_year_id: UUID | None = None,
    ) -> tuple[TeacherAssignment, ...]:
        query = """
            SELECT tenant_id, teacher_user_id, academic_class_id, subject_id,
                   academic_year_id, assigned_by, assigned_at,
                   revoked_at, revoked_by, revocation_reason
            FROM teacher_assignments
            WHERE tenant_id = ? AND teacher_user_id = ? AND revoked_at IS NULL
        """
        params: list[str] = [str(tenant_id), str(teacher_user_id)]
        if academic_year_id is not None:
            query += " AND academic_year_id = ?"
            params.append(str(academic_year_id))
        query += " ORDER BY assigned_at DESC"

        with self._database.connect() as connection:
            rows = connection.execute(query, params).fetchall()
        return tuple(self._map_row(r) for r in rows)

    def list_by_class(
        self, tenant_id: UUID, academic_class_id: UUID, academic_year_id: UUID | None = None,
    ) -> tuple[TeacherAssignment, ...]:
        query = """
            SELECT tenant_id, teacher_user_id, academic_class_id, subject_id,
                   academic_year_id, assigned_by, assigned_at,
                   revoked_at, revoked_by, revocation_reason
            FROM teacher_assignments
            WHERE tenant_id = ? AND academic_class_id = ? AND revoked_at IS NULL
        """
        params: list[str] = [str(tenant_id), str(academic_class_id)]
        if academic_year_id is not None:
            query += " AND academic_year_id = ?"
            params.append(str(academic_year_id))
        query += " ORDER BY assigned_at DESC"

        with self._database.connect() as connection:
            rows = connection.execute(query, params).fetchall()
        return tuple(self._map_row(r) for r in rows)

    def is_teacher_assigned_to_student_for_period(
        self,
        tenant_id: UUID,
        teacher_user_id: UUID,
        student_id: UUID,
        academic_period_id: UUID,
        subject_id: UUID,
    ) -> bool:
        with self._database.connect() as connection:
            row = connection.execute(
                """
                SELECT 1
                FROM teacher_assignments ta
                JOIN student_assignments sa
                  ON sa.tenant_id = ta.tenant_id
                 AND sa.academic_class_id = ta.academic_class_id
                 AND sa.academic_year_id = ta.academic_year_id
                JOIN academic_periods ap
                  ON ap.tenant_id = ta.tenant_id
                 AND ap.academic_year_id = ta.academic_year_id
                JOIN academic_years ay
                  ON ay.tenant_id = ta.tenant_id
                 AND ay.id = ta.academic_year_id
                WHERE ta.tenant_id = ?
                  AND ta.teacher_user_id = ?
                  AND ta.subject_id = ?
                  AND ta.revoked_at IS NULL
                  AND sa.student_id = ?
                  AND sa.status = 'ACTIVE'
                  AND ap.id = ?
                  AND ap.status = 'ACTIVE'
                  AND ay.status = 'ACTIVE'
                LIMIT 1
                """,
                (
                    str(tenant_id),
                    str(teacher_user_id),
                    str(subject_id),
                    str(student_id),
                    str(academic_period_id),
                ),
            ).fetchone()
        return row is not None

    def is_teacher_assigned(
        self,
        tenant_id: UUID,
        teacher_user_id: UUID,
        academic_class_id: UUID,
        subject_id: UUID,
        academic_year_id: UUID | None = None,
    ) -> bool:
        query = """
            SELECT 1 FROM teacher_assignments
            WHERE tenant_id = ? AND teacher_user_id = ?
              AND academic_class_id = ? AND subject_id = ?
              AND revoked_at IS NULL
        """
        params: list[str] = [
            str(tenant_id),
            str(teacher_user_id),
            str(academic_class_id),
            str(subject_id),
        ]
        if academic_year_id is not None:
            query += " AND academic_year_id = ?"
            params.append(str(academic_year_id))

        with self._database.connect() as connection:
            row = connection.execute(query, params).fetchone()
        return row is not None

    @staticmethod
    def _map_row(row) -> TeacherAssignment:
        return TeacherAssignment(
            tenant_id=UUID(row["tenant_id"]),
            teacher_user_id=UUID(row["teacher_user_id"]),
            academic_class_id=UUID(row["academic_class_id"]),
            subject_id=UUID(row["subject_id"]),
            academic_year_id=UUID(row["academic_year_id"]),
            assigned_by=UUID(row["assigned_by"]),
            assigned_at=datetime.fromisoformat(row["assigned_at"]),
            revoked_at=(
                datetime.fromisoformat(row["revoked_at"])
                if row["revoked_at"] else None
            ),
            revoked_by=UUID(row["revoked_by"]) if row["revoked_by"] else None,
            revocation_reason=row["revocation_reason"],
        )
