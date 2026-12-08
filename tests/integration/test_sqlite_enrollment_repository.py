from datetime import date
from uuid import uuid4

from src.academic.domain.entities.academic_class import AcademicClass
from src.academic.domain.entities.academic_year import AcademicYear, AcademicYearStatus
from src.academic.domain.entities.enrollment import Enrollment, EnrollmentStatus
from src.academic.domain.entities.student import Student
from src.infrastructure.persistence.database import SQLiteDatabase
from src.infrastructure.repositories.sqlite_academic_class_repository import (
    SQLiteAcademicClassRepository,
)
from src.infrastructure.repositories.sqlite_academic_year_repository import (
    SQLiteAcademicYearRepository,
)
from src.infrastructure.repositories.sqlite_enrollment_repository import (
    SQLiteEnrollmentRepository,
)
from src.infrastructure.repositories.sqlite_student_repository import (
    SQLiteStudentRepository,
)
from src.tenancy.domain.entities.tenant import Tenant
from src.tenancy.infrastructure.repositories.sqlite_tenant_repository import (
    SQLiteTenantRepository,
)


def _seed_tenant_context(database: SQLiteDatabase):
    tenant_id = uuid4()
    SQLiteTenantRepository(database).save(
        Tenant(id=tenant_id, name=f"Ecole {tenant_id.hex[:6]}", slug=f"ecole-{tenant_id.hex[:6]}", active=True)
    )
    student = Student(
        id=uuid4(),
        tenant_id=tenant_id,
        first_name="Amina",
        last_name="Mbala",
    )
    SQLiteStudentRepository(database).save(student)
    year = AcademicYear(
        id=uuid4(),
        tenant_id=tenant_id,
        label="2026-2027",
        start_date=date(2026, 9, 1),
        end_date=date(2027, 6, 30),
        status=AcademicYearStatus.ACTIVE,
    )
    SQLiteAcademicYearRepository(database).save(year)
    academic_class = AcademicClass(
        id=uuid4(),
        tenant_id=tenant_id,
        name="5eme Scientifique",
    )
    SQLiteAcademicClassRepository(database).save(academic_class)
    other_class = AcademicClass(
        id=uuid4(),
        tenant_id=tenant_id,
        name="5eme Litteraire",
    )
    SQLiteAcademicClassRepository(database).save(other_class)
    return tenant_id, student.id, year.id, academic_class.id, other_class.id


def test_sqlite_enrollment_repository_crud_queries_and_tenant_isolation():
    database = SQLiteDatabase(":memory:")
    database.initialize()
    repo = SQLiteEnrollmentRepository(database)

    tenant_a, student_a, year_a, class_a1, class_a2 = _seed_tenant_context(database)
    tenant_b, student_b, year_b, class_b1, _ = _seed_tenant_context(database)

    enrollment = Enrollment(
        id=uuid4(),
        tenant_id=tenant_a,
        student_id=student_a,
        academic_year_id=year_a,
        academic_class_id=class_a1,
        enrollment_date=date(2026, 9, 2),
        status=EnrollmentStatus.ACTIVE,
    )
    repo.save(enrollment)

    enrollment_b = Enrollment(
        id=uuid4(),
        tenant_id=tenant_b,
        student_id=student_b,
        academic_year_id=year_b,
        academic_class_id=class_b1,
        enrollment_date=date(2026, 9, 3),
        status=EnrollmentStatus.ACTIVE,
    )
    repo.save(enrollment_b)

    assert repo.find_by_id(enrollment.id) == enrollment
    assert repo.find_by_id(enrollment.id, tenant_a) == enrollment
    assert repo.find_by_id(enrollment.id, tenant_b) is None

    assert repo.find_by_student(student_a, tenant_a) == [enrollment]
    assert repo.find_by_student(student_a, tenant_b) == []

    assert repo.find_by_class(class_a1, tenant_a) == [enrollment]
    assert repo.find_by_class(class_a1, tenant_a, year_a) == [enrollment]
    assert repo.find_by_class(class_a1, tenant_b) == []
    assert repo.find_by_academic_year(year_a, tenant_a) == [enrollment]
    assert repo.find_active_by_student(student_a, tenant_a, year_a) == enrollment
    assert repo.find_active_by_class(class_a1, tenant_a, year_a) == [enrollment]
    assert repo.get_students_in_class(class_a1, tenant_a, year_a) == [student_a]
    assert repo.count_by_class(class_a1, tenant_a, year_a) == 1
    assert repo.has_active_enrollment(student_a, year_a, tenant_a) is True

    updated = Enrollment(
        id=enrollment.id,
        tenant_id=tenant_a,
        student_id=student_a,
        academic_year_id=year_a,
        academic_class_id=class_a2,
        enrollment_date=enrollment.enrollment_date,
        end_date=date(2026, 10, 15),
        status=EnrollmentStatus.TRANSFERRED,
        previous_establishment="Lycee Pilot",
        previous_class="5eme Scientifique",
        transfer_reason="Changement de filiere",
    )
    repo.save(updated)

    assert repo.find_by_id(enrollment.id, tenant_a) == updated
    assert repo.has_active_enrollment(student_a, year_a, tenant_a) is False
    assert repo.find_active_by_student(student_a, tenant_a, year_a) is None
    assert repo.find_active_by_class(class_a2, tenant_a) == []
    assert repo.count_by_class(class_a2, tenant_a) == 1

    # Cross-tenant delete fails safely
    assert repo.delete(enrollment.id, tenant_b) is False
    assert repo.find_by_id(enrollment.id, tenant_a) == updated

    assert repo.delete(enrollment.id, tenant_a) is True
    assert repo.find_by_id(enrollment.id, tenant_a) is None


def test_sqlite_enrollment_rejects_cross_tenant_foreign_key():
    import sqlite3
    import pytest

    database = SQLiteDatabase(":memory:")
    database.initialize()
    repo = SQLiteEnrollmentRepository(database)

    tenant_a, student_a, year_a, class_a1, _ = _seed_tenant_context(database)
    _, _, _, class_b1, _ = _seed_tenant_context(database)

    cross_tenant_enrollment = Enrollment(
        id=uuid4(),
        tenant_id=tenant_a,
        student_id=student_a,
        academic_year_id=year_a,
        academic_class_id=class_b1,
        enrollment_date=date(2026, 9, 2),
        status=EnrollmentStatus.ACTIVE,
    )
    with pytest.raises(sqlite3.IntegrityError):
        repo.save(cross_tenant_enrollment)
    assert repo.find_by_class(class_a1, tenant_a) == []


def test_internal_transfer_is_atomic_and_preserves_both_enrollment_records():
    database = SQLiteDatabase(":memory:")
    database.initialize()
    repo = SQLiteEnrollmentRepository(database)
    tenant_id, student_id, year_id, source_class, target_class = _seed_tenant_context(database)
    current = Enrollment(
        id=uuid4(), tenant_id=tenant_id, student_id=student_id,
        academic_year_id=year_id, academic_class_id=source_class,
        enrollment_date=date(2026, 9, 2), status=EnrollmentStatus.ACTIVE,
    )
    repo.save(current)
    closed = Enrollment(
        id=current.id, tenant_id=tenant_id, student_id=student_id,
        academic_year_id=year_id, academic_class_id=source_class,
        enrollment_date=current.enrollment_date, end_date=date(2026, 10, 15),
        status=EnrollmentStatus.TRANSFERRED, transfer_reason="Changement de classe",
    )
    successor = current.transfer(
        new_class_id=target_class, end_date=date(2026, 10, 15),
        new_establishment="Interne", reason="Changement de classe",
    )

    saved = repo.transfer_atomically(closed, successor)

    assert saved == successor
    assert repo.find_by_id(current.id, tenant_id) == closed
    assert repo.find_active_by_student(student_id, tenant_id, year_id) == successor


def test_internal_transfer_rolls_back_source_closure_when_successor_insert_fails():
    import sqlite3
    import pytest

    database = SQLiteDatabase(":memory:")
    database.initialize()
    repo = SQLiteEnrollmentRepository(database)
    tenant_id, student_id, year_id, source_class, target_class = _seed_tenant_context(database)
    current = Enrollment(
        id=uuid4(), tenant_id=tenant_id, student_id=student_id,
        academic_year_id=year_id, academic_class_id=source_class,
        enrollment_date=date(2026, 9, 2), status=EnrollmentStatus.ACTIVE,
    )
    repo.save(current)
    closed = Enrollment(
        id=current.id, tenant_id=tenant_id, student_id=student_id,
        academic_year_id=year_id, academic_class_id=source_class,
        enrollment_date=current.enrollment_date, end_date=date(2026, 10, 15),
        status=EnrollmentStatus.TRANSFERRED, transfer_reason="Test transaction",
    )
    successor = current.transfer(
        new_class_id=target_class, end_date=date(2026, 10, 15),
        new_establishment="Interne", reason="Test transaction",
    )
    with database.connect() as connection:
        connection.execute(
            """
            CREATE TRIGGER reject_successor_enrollment
            BEFORE INSERT ON enrollments
            WHEN NEW.id = ?
            BEGIN
                SELECT RAISE(ABORT, 'simulated successor failure');
            END;
            """,
            (str(successor.id),),
        )

    with pytest.raises(sqlite3.IntegrityError, match="simulated successor failure"):
        repo.transfer_atomically(closed, successor)

    assert repo.find_by_id(current.id, tenant_id) == current
    assert repo.find_active_by_student(student_id, tenant_id, year_id) == current
    assert repo.find_by_id(successor.id, tenant_id) is None
