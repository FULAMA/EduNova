from abc import ABC, abstractmethod
from datetime import date
from uuid import UUID

from src.academic.application.dto.student_summary import StudentSummary
from src.academic.domain.entities.student import Student


class StudentRepository(ABC):
    @abstractmethod
    def list_by_tenant(self, tenant_id: UUID) -> tuple[StudentSummary, ...]:
        raise NotImplementedError

    def list_active_by_class_and_year(
        self, tenant_id: UUID, academic_class_id: UUID, academic_year_id: UUID,
    ) -> tuple[StudentSummary, ...]:
        """List active students assigned to a class in one academic year."""
        raise NotImplementedError

    @abstractmethod
    def get_by_id_and_tenant(
        self,
        student_id: UUID,
        tenant_id: UUID,
    ) -> StudentSummary | None:
        raise NotImplementedError

    @abstractmethod
    def find_by_registration_number(
        self,
        tenant_id: UUID,
        registration_number: str,
    ) -> StudentSummary | None:
        raise NotImplementedError

    @abstractmethod
    def find_potential_duplicates(
        self,
        tenant_id: UUID,
        first_name: str,
        last_name: str,
        exclude_id: UUID | None = None,
    ) -> tuple[StudentSummary, ...]:
        raise NotImplementedError

    @abstractmethod
    def save(self, student: Student) -> None:
        raise NotImplementedError

    @abstractmethod
    def update(self, student: Student) -> None:
        raise NotImplementedError

    def get_entity_by_id_and_tenant(
        self,
        student_id: UUID,
        tenant_id: UUID,
    ) -> Student | None:
        raise NotImplementedError

    def update_status(self, student: Student) -> Student:
        raise NotImplementedError

    def update_status_and_close_enrollments(
        self,
        student: Student,
        end_date: date,
    ) -> Student:
        """Atomically persist terminal student status and close active enrollments."""
        raise NotImplementedError
