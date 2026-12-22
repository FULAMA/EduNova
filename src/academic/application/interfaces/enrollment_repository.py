"""
Enrollment Repository Interface - Application Layer

Defines the contract for persistence operations on Enrollment entities.
This follows the repository pattern to abstract data access.
"""

from abc import ABC, abstractmethod
from typing import List, Optional
from uuid import UUID

from src.academic.domain.entities.enrollment import Enrollment
from src.academic.domain.entities.student_assignment import StudentAssignment


class EnrollmentRepository(ABC):
    """
    Repository interface for Enrollment entities.
    
    Provides methods to:
    - Create, read, update enrollments
    - Find enrollments by various criteria
    - Manage student transfers (D12)
    """

    @abstractmethod
    def save(self, enrollment: Enrollment) -> Enrollment:
        """Save an enrollment to the repository."""
        pass

    @abstractmethod
    def find_by_id(self, enrollment_id: UUID, tenant_id: UUID) -> Optional[Enrollment]:
        """Find an enrollment by its ID."""
        pass

    @abstractmethod
    def find_by_student(
        self,
        student_id: UUID,
        tenant_id: UUID,
    ) -> List[Enrollment]:
        """Find all enrollments for a specific student."""
        pass

    @abstractmethod
    def find_by_class(
        self,
        academic_class_id: UUID,
        tenant_id: UUID,
        academic_year_id: Optional[UUID] = None,
    ) -> List[Enrollment]:
        """Find all enrollments for a specific class."""
        pass

    @abstractmethod
    def find_by_academic_year(
        self,
        academic_year_id: UUID,
        tenant_id: UUID,
    ) -> List[Enrollment]:
        """Find all enrollments for a specific academic year."""
        pass

    @abstractmethod
    def find_active_by_student(
        self,
        student_id: UUID,
        tenant_id: UUID,
        academic_year_id: Optional[UUID] = None,
    ) -> Optional[Enrollment]:
        """
        Find the currently active enrollment for a student.
        
        Returns None if no active enrollment exists.
        """
        pass

    @abstractmethod
    def find_active_by_class(
        self,
        academic_class_id: UUID,
        tenant_id: UUID,
        academic_year_id: Optional[UUID] = None,
    ) -> List[Enrollment]:
        """Find all active enrollments for a class."""
        pass

    @abstractmethod
    def get_students_in_class(
        self,
        academic_class_id: UUID,
        tenant_id: UUID,
        academic_year_id: Optional[UUID] = None,
    ) -> List[UUID]:
        """Get list of student IDs enrolled in a class."""
        pass

    @abstractmethod
    def count_by_class(
        self,
        academic_class_id: UUID,
        tenant_id: UUID,
        academic_year_id: Optional[UUID] = None,
    ) -> int:
        """Count the number of students enrolled in a class."""
        pass

    @abstractmethod
    def has_active_enrollment(
        self,
        student_id: UUID,
        academic_year_id: UUID,
        tenant_id: UUID,
    ) -> bool:
        """Check if a student has an active enrollment for a given academic year."""
        pass

    def enroll_with_assignment_atomically(
        self,
        enrollment: Enrollment,
        assignment: StudentAssignment,
    ) -> Enrollment:
        """Create an active enrollment and its operational assignment atomically."""
        raise NotImplementedError(
            "Le dépôt doit garantir l’atomicité de l’admission et de l’affectation."
        )

    def promote_with_assignment_atomically(
        self,
        source_enrollment: Enrollment,
        source_assignment: StudentAssignment,
        target_enrollment: Enrollment,
        target_assignment: StudentAssignment,
        annual_review_id: UUID,
        actor_id: UUID,
        occurred_at,
    ) -> tuple[Enrollment, StudentAssignment]:
        """Create an annual enrollment and its class assignment as one operation.

        A repeated command may return the existing pair only when the stored
        promotion audit proves that both objects came from the same review and
        match the requested destination.
        """
        raise NotImplementedError(
            "Le dépôt doit garantir l’atomicité de la promotion annuelle."
        )

    def transfer_atomically(
        self,
        closed_previous: Enrollment,
        next_enrollment: Enrollment,
    ) -> Enrollment:
        """Persist both sides of an internal transfer as one atomic operation."""
        raise NotImplementedError(
            "Le dépôt doit garantir l'atomicité du transfert d'inscription."
        )

    def close_with_assignment_atomically(
        self,
        closed_enrollment: Enrollment,
        closed_assignment: StudentAssignment,
    ) -> Enrollment:
        """Atomically close an enrollment and its active operational assignment."""
        raise NotImplementedError(
            "Le dépôt doit garantir l'atomicité de la clôture d'inscription."
        )

    def transfer_out_with_assignment_atomically(
        self,
        transferred_enrollment: Enrollment,
        closed_assignment: StudentAssignment,
    ) -> Enrollment:
        """Atomically record an external exit and close its operational assignment."""
        raise NotImplementedError(
            "Le dépôt doit garantir l'atomicité du transfert externe."
        )

    def transfer_with_assignment_atomically(
        self,
        closed_previous: Enrollment,
        next_enrollment: Enrollment,
        closed_assignment: StudentAssignment,
        next_assignment: StudentAssignment,
    ) -> Enrollment:
        """Atomically synchronize enrollment history and operational assignments.

        The source assignment must be active and match the source enrollment;
        the target assignment is inserted as active in the same transaction.
        """
        raise NotImplementedError(
            "Le dépôt doit garantir l'atomicité du transfert scolaire complet."
        )

    @abstractmethod
    def delete(self, enrollment_id: UUID, tenant_id: UUID) -> bool:
        """Delete an enrollment from the repository."""
        pass
