import sqlite3
import unicodedata
from datetime import date, datetime, timezone
from uuid import UUID

from src.academic.application.exceptions import TransferConflictError

from src.academic.application.dto.student_summary import StudentSummary
from src.academic.application.interfaces.student_repository import (
    StudentRepository,
)
from src.academic.domain.entities.student import Student, StudentStatus
from src.academic.domain.entities.student_personal_details import (
    PERSONAL_DETAIL_FIELDS, StudentPersonalDetails,
)
from src.infrastructure.persistence.database import SQLiteDatabase
from src.infrastructure.repositories.sqlite_lifecycle_audit_repository import (
    SQLiteLifecycleAuditRepository,
)


class SQLiteStudentRepository(StudentRepository):
    def __init__(self, database: SQLiteDatabase):
        self._database = database

    def list_by_tenant(self, tenant_id: UUID) -> tuple[StudentSummary, ...]:
        with self._database.connect() as connection:
            rows = connection.execute(
                """
                SELECT id, first_name, last_name, email, phone, active, registration_number, lifecycle_status
                FROM students
                WHERE tenant_id = ?
                ORDER BY last_name, first_name, id
                """,
                (str(tenant_id),),
            ).fetchall()

        return tuple(
            StudentSummary(
                id=UUID(row["id"]),
                first_name=row["first_name"],
                last_name=row["last_name"],
                email=row["email"],
                active=bool(row["active"]),
                registration_number=row["registration_number"],
                status=row["lifecycle_status"],
                phone=row["phone"],
            )
            for row in rows
        )

    def list_active_by_class_and_year(
        self, tenant_id: UUID, academic_class_id: UUID, academic_year_id: UUID,
    ) -> tuple[StudentSummary, ...]:
        with self._database.connect() as connection:
            rows = connection.execute(
                """
                SELECT s.id, s.first_name, s.last_name, s.email, s.phone, s.active, s.registration_number, s.lifecycle_status
                FROM students s
                JOIN student_assignments sa
                  ON sa.student_id = s.id AND sa.tenant_id = s.tenant_id
                WHERE s.tenant_id = ? AND sa.academic_class_id = ?
                  AND sa.academic_year_id = ? AND sa.status = 'ACTIVE'
                  AND s.active = 1
                ORDER BY s.last_name, s.first_name, s.id
                """,
                (str(tenant_id), str(academic_class_id), str(academic_year_id)),
            ).fetchall()
        return tuple(
            StudentSummary(
                id=UUID(row["id"]), first_name=row["first_name"],
                last_name=row["last_name"], email=row["email"],
                active=bool(row["active"]), registration_number=row["registration_number"],
                status=row["lifecycle_status"], phone=row["phone"],
            ) for row in rows
        )

    def get_by_id_and_tenant(
        self,
        student_id: UUID,
        tenant_id: UUID,
    ) -> StudentSummary | None:
        with self._database.connect() as connection:
            row = connection.execute(
                f"""
                SELECT id, first_name, last_name, email, phone, active, registration_number, lifecycle_status,
                       {", ".join(PERSONAL_DETAIL_FIELDS)}
                FROM students
                WHERE id = ? AND tenant_id = ?
                """,
                (str(student_id), str(tenant_id)),
            ).fetchone()

        if row is None:
            return None

        return StudentSummary(
            id=UUID(row["id"]),
            first_name=row["first_name"],
            last_name=row["last_name"],
            email=row["email"],
            active=bool(row["active"]),
            registration_number=row["registration_number"],
            status=row["lifecycle_status"],
            phone=row["phone"],
            personal_details=StudentPersonalDetails.from_record(row),
        )

    def find_by_registration_number(
        self,
        tenant_id: UUID,
        registration_number: str,
    ) -> StudentSummary | None:
        clean_reg = registration_number.strip()
        if not clean_reg:
            return None
        with self._database.connect() as connection:
            row = connection.execute(
                """
                SELECT id, first_name, last_name, email, active, registration_number
                FROM students
                WHERE tenant_id = ? AND registration_number = ?
                """,
                (str(tenant_id), clean_reg),
            ).fetchone()
        if row is None:
            return None
        return StudentSummary(
            id=UUID(row["id"]),
            first_name=row["first_name"],
            last_name=row["last_name"],
            email=row["email"],
            active=bool(row["active"]),
            registration_number=row["registration_number"],
        )

    def find_potential_duplicates(
        self,
        tenant_id: UUID,
        first_name: str,
        last_name: str,
        exclude_id: UUID | None = None,
    ) -> tuple[StudentSummary, ...]:
        def normalize(value: str) -> str:
            return " ".join(unicodedata.normalize("NFKC", value).casefold().split())

        with self._database.connect() as connection:
            rows = connection.execute(
                """
                SELECT id, first_name, last_name, email, active, registration_number
                FROM students
                WHERE tenant_id = ?
                """,
                (str(tenant_id),),
            ).fetchall()

        normalized_first = normalize(first_name)
        normalized_last = normalize(last_name)
        return tuple(
            StudentSummary(
                id=UUID(row["id"]),
                first_name=row["first_name"],
                last_name=row["last_name"],
                email=row["email"],
                active=bool(row["active"]),
                registration_number=row["registration_number"],
            )
            for row in rows
            if UUID(row["id"]) != exclude_id
            and normalize(row["first_name"]) == normalized_first
            and normalize(row["last_name"]) == normalized_last
        )

    def save(self, student: Student) -> None:
        lifecycle_status = student.status
        if lifecycle_status is None:
            raise RuntimeError("Le statut de l'élève n'a pas été initialisé.")
        with self._database.connect() as connection:
            try:
                connection.execute(
                    f"""
                    INSERT INTO students (
                        id, tenant_id, first_name, last_name, email, phone,
                        registration_number, active, lifecycle_status, {", ".join(PERSONAL_DETAIL_FIELDS)}
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, {", ".join("?" for _ in PERSONAL_DETAIL_FIELDS)})
                    """,
                    (
                        str(student.id),
                        str(student.tenant_id),
                        student.first_name,
                        student.last_name,
                        student.email,
                        student.phone,
                        student.registration_number,
                        int(student.active),
                        lifecycle_status.value,
                        *student.personal_details.database_values(),
                    ),
                )
                if student.lifecycle_event is not None:
                    SQLiteLifecycleAuditRepository.save_event(
                        student.lifecycle_event,
                        connection,
                    )
            except sqlite3.IntegrityError as exc:
                if "registration_number" in str(exc).lower() or "uq_students_tenant_registration_number" in str(exc).lower():
                    raise ValueError("Le matricule scolaire est deja attribue dans cet etablissement.") from exc
                raise

    def update(self, student: Student) -> None:
        with self._database.connect() as connection:
            try:
                cursor = connection.execute(
                    f"""
                    UPDATE students
                    SET first_name = ?, last_name = ?, email = ?, phone = ?,
                        registration_number = ?, {", ".join(f"{name} = ?" for name in PERSONAL_DETAIL_FIELDS)}
                    WHERE id = ? AND tenant_id = ?
                    """,
                    (
                        student.first_name,
                        student.last_name,
                        student.email,
                        student.phone,
                        student.registration_number,
                        *student.personal_details.database_values(),
                        str(student.id),
                        str(student.tenant_id),
                    ),
                )
                if cursor.rowcount == 0:
                    raise LookupError("Eleve introuvable.")
            except sqlite3.IntegrityError as exc:
                if "registration_number" in str(exc).lower() or "uq_students_tenant_registration_number" in str(exc).lower():
                    raise ValueError("Le matricule scolaire est deja attribue dans cet etablissement.") from exc
                raise

    def get_entity_by_id_and_tenant(
        self,
        student_id: UUID,
        tenant_id: UUID,
    ) -> Student | None:
        with self._database.connect() as connection:
            row = connection.execute(
                f"""
                SELECT id, tenant_id, first_name, last_name, email, phone,
                       registration_number, active, lifecycle_status, {", ".join(PERSONAL_DETAIL_FIELDS)}
                FROM students
                WHERE id = ? AND tenant_id = ?
                """,
                (str(student_id), str(tenant_id)),
            ).fetchone()
        if row is None:
            return None
        status = StudentStatus(row["lifecycle_status"])
        if not row["active"] and status is StudentStatus.ENROLLED:
            status = StudentStatus.SUSPENDED
        return Student(
            id=UUID(row["id"]),
            tenant_id=UUID(row["tenant_id"]),
            first_name=row["first_name"],
            last_name=row["last_name"],
            email=row["email"],
            phone=row["phone"],
            registration_number=row["registration_number"],
            active=status is StudentStatus.ENROLLED,
            status=status,
            personal_details=StudentPersonalDetails.from_record(row),
        )

    def update_status(self, student: Student) -> Student:
        lifecycle_status = student.status
        if lifecycle_status is None:
            raise RuntimeError("Le statut de l'élève n'a pas été initialisé.")
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                """
                UPDATE students
                SET active = ?, lifecycle_status = ?
                WHERE id = ? AND tenant_id = ?
                """,
                (
                    int(student.active),
                    lifecycle_status.value,
                    str(student.id),
                    str(student.tenant_id),
                ),
            )
            if cursor.rowcount == 0:
                raise LookupError("Eleve introuvable.")
            if student.lifecycle_event is not None:
                SQLiteLifecycleAuditRepository.save_event(
                    student.lifecycle_event,
                    connection,
                )
        return student

    def update_status_and_close_enrollments(
        self,
        student: Student,
        end_date: date,
    ) -> Student:
        """Persist a terminal student status and close all active school records atomically."""
        lifecycle_status = student.status
        event = student.lifecycle_event
        if lifecycle_status not in {StudentStatus.GRADUATED, StudentStatus.WITHDRAWN}:
            raise ValueError("Cette opération exige un statut terminal d'élève.")
        if event is None or event.to_status != lifecycle_status.value:
            raise ValueError("L'événement d'audit de la transition est obligatoire.")

        now = datetime.now(timezone.utc).isoformat()
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                current = connection.execute(
                    "SELECT lifecycle_status FROM students WHERE id = ? AND tenant_id = ?",
                    (str(student.id), str(student.tenant_id)),
                ).fetchone()
                if current is None:
                    raise LookupError("Eleve introuvable.")
                if current["lifecycle_status"] != event.from_status:
                    raise TransferConflictError(
                        "Le statut de l'élève a changé. Rechargez son dossier."
                    )

                enrollments = connection.execute(
                    """
                    SELECT id, academic_year_id, academic_class_id, enrollment_date
                    FROM enrollments
                    WHERE tenant_id = ? AND student_id = ? AND status = 'ACTIVE'
                    """,
                    (str(student.tenant_id), str(student.id)),
                ).fetchall()
                assignments = connection.execute(
                    """
                    SELECT id, academic_year_id, academic_class_id
                    FROM student_assignments
                    WHERE tenant_id = ? AND student_id = ? AND status = 'ACTIVE'
                    """,
                    (str(student.tenant_id), str(student.id)),
                ).fetchall()

                assignments_by_year: dict[str, list[sqlite3.Row]] = {}
                for assignment in assignments:
                    assignments_by_year.setdefault(
                        assignment["academic_year_id"], []
                    ).append(assignment)

                enrollment_years = {row["academic_year_id"] for row in enrollments}
                if set(assignments_by_year) != enrollment_years:
                    raise TransferConflictError(
                        "Les inscriptions et affectations actives ne sont pas synchronisées."
                    )

                for enrollment in enrollments:
                    year_assignments = assignments_by_year[enrollment["academic_year_id"]]
                    if (
                        len(year_assignments) != 1
                        or year_assignments[0]["academic_class_id"]
                        != enrollment["academic_class_id"]
                    ):
                        raise TransferConflictError(
                            "Une inscription ne possède pas une affectation active unique et cohérente."
                        )

                cursor = connection.execute(
                    """
                    UPDATE students
                    SET active = ?, lifecycle_status = ?
                    WHERE id = ? AND tenant_id = ? AND lifecycle_status = ?
                    """,
                    (
                        int(student.active),
                        lifecycle_status.value,
                        str(student.id),
                        str(student.tenant_id),
                        event.from_status,
                    ),
                )
                if cursor.rowcount != 1:
                    raise TransferConflictError(
                        "Le statut de l'élève a changé. Rechargez son dossier."
                    )

                for enrollment in enrollments:
                    effective_end_date = max(
                        end_date,
                        date.fromisoformat(enrollment["enrollment_date"]),
                    )
                    enrollment_cursor = connection.execute(
                        """
                        UPDATE enrollments
                        SET end_date = ?, status = ?, transfer_reason = ?
                        WHERE id = ? AND tenant_id = ? AND student_id = ?
                          AND academic_year_id = ? AND academic_class_id = ?
                          AND status = 'ACTIVE'
                        """,
                        (
                            effective_end_date.isoformat(),
                            lifecycle_status.value,
                            event.reason,
                            enrollment["id"],
                            str(student.tenant_id),
                            str(student.id),
                            enrollment["academic_year_id"],
                            enrollment["academic_class_id"],
                        ),
                    )
                    if enrollment_cursor.rowcount != 1:
                        raise TransferConflictError(
                            "Une inscription a changé pendant la clôture."
                        )

                    assignment = assignments_by_year[enrollment["academic_year_id"]][0]
                    assignment_cursor = connection.execute(
                        """
                        UPDATE student_assignments
                        SET status = 'CLOSED', updated_at = ?, closed_at = ?
                        WHERE id = ? AND tenant_id = ? AND student_id = ?
                          AND academic_year_id = ? AND academic_class_id = ?
                          AND status = 'ACTIVE'
                        """,
                        (
                            now,
                            now,
                            assignment["id"],
                            str(student.tenant_id),
                            str(student.id),
                            enrollment["academic_year_id"],
                            enrollment["academic_class_id"],
                        ),
                    )
                    if assignment_cursor.rowcount != 1:
                        raise TransferConflictError(
                            "Une affectation a changé pendant la clôture."
                        )

                SQLiteLifecycleAuditRepository.save_event(event, connection)
                connection.commit()
            except Exception:
                connection.rollback()
                raise
        return student
