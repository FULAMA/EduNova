from uuid import UUID, uuid4

from src.academic.application.dto.student_summary import (
    StudentDuplicateCandidate,
    StudentSummary,
)
from src.academic.application.interfaces.student_repository import StudentRepository
from src.academic.domain.entities.student import Student
from src.academic.domain.entities.student_personal_details import StudentPersonalDetails


def _optional_text(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


class CreateStudent:
    def __init__(self, repository: StudentRepository):
        self._repository = repository

    def execute(
        self,
        tenant_id: UUID,
        first_name: str,
        last_name: str,
        email: str | None = None,
        phone: str | None = None,
        registration_number: str | None = None,
        personal_details: StudentPersonalDetails | None = None,
    ) -> StudentSummary:
        clean_first_name = first_name.strip()
        clean_last_name = last_name.strip()
        if not clean_first_name:
            raise ValueError("Le prenom ne peut pas etre vide.")
        if not clean_last_name:
            raise ValueError("Le nom ne peut pas etre vide.")

        clean_reg = _optional_text(registration_number)
        if clean_reg:
            existing = self._repository.find_by_registration_number(tenant_id, clean_reg)
            if existing is not None:
                raise ValueError("Le matricule scolaire est deja attribue dans cet etablissement.")

        candidates = self._repository.find_potential_duplicates(
            tenant_id, clean_first_name, clean_last_name
        )
        student = Student(
            id=uuid4(),
            tenant_id=tenant_id,
            first_name=clean_first_name,
            last_name=clean_last_name,
            email=_optional_text(email),
            phone=_optional_text(phone),
            registration_number=clean_reg,
            personal_details=personal_details or StudentPersonalDetails(),
        )
        self._repository.save(student)
        return StudentSummary(
            id=student.id,
            first_name=student.first_name,
            last_name=student.last_name,
            email=student.email,
            active=student.active,
            registration_number=student.registration_number,
            status=student.status.value if student.status else "ENROLLED",
            phone=student.phone,
            personal_details=student.personal_details,
            potential_duplicates=tuple(
                StudentDuplicateCandidate(
                    id=candidate.id,
                    first_name=candidate.first_name,
                    last_name=candidate.last_name,
                    registration_number=candidate.registration_number,
                )
                for candidate in candidates
            ),
        )
