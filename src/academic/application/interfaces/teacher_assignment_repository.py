from abc import ABC, abstractmethod
from datetime import datetime
from uuid import UUID

from src.academic.domain.entities.teacher_assignment import TeacherAssignment


class TeacherAssignmentRepository(ABC):
    @abstractmethod
    def save(self, assignment: TeacherAssignment) -> TeacherAssignment:
        """Enregistre une affectation d'enseignant. Lève ValueError si doublon."""
        ...

    @abstractmethod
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
        """Révoque une affectation active et journalise l'opération."""
        ...

    @abstractmethod
    def list_by_teacher(
        self, tenant_id: UUID, teacher_user_id: UUID, academic_year_id: UUID | None = None,
    ) -> tuple[TeacherAssignment, ...]:
        """Retourne les affectations d'un enseignant au sein d'un établissement."""
        ...

    @abstractmethod
    def list_by_class(
        self, tenant_id: UUID, academic_class_id: UUID, academic_year_id: UUID | None = None,
    ) -> tuple[TeacherAssignment, ...]:
        """Retourne les affectations d'une classe au sein d'un établissement."""
        ...

    @abstractmethod
    def is_teacher_assigned_to_student_for_period(
        self,
        tenant_id: UUID,
        teacher_user_id: UUID,
        student_id: UUID,
        academic_period_id: UUID,
        subject_id: UUID,
    ) -> bool:
        """Vérifie une affectation active sur l'élève, la matière et la période."""
        ...

    @abstractmethod
    def is_teacher_assigned(
        self,
        tenant_id: UUID,
        teacher_user_id: UUID,
        academic_class_id: UUID,
        subject_id: UUID,
        academic_year_id: UUID | None = None,
    ) -> bool:
        """Vérifie si l'enseignant est affecté à la classe et matière spécifiées."""
        ...
