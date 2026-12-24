from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, List
from uuid import UUID

from src.academic.domain.entities.enrollment import Enrollment
from src.academic.domain.entities.student import Student
from src.academic.domain.entities.student_assignment import StudentAssignment
from src.admissions.domain.entities.admission_application import AdmissionApplication
from src.admissions.domain.entities.admission_policy import AdmissionPolicy


@dataclass(frozen=True)
class AdmissionConversionResult:
    application: AdmissionApplication
    student_id: UUID
    enrollment_id: UUID
    assignment_id: UUID
    already_converted: bool


class AdmissionRepository(ABC):
    @abstractmethod
    def current_policy(self, tenant_id: UUID) -> AdmissionPolicy | None: ...

    @abstractmethod
    def save_policy(self, policy: AdmissionPolicy) -> AdmissionPolicy: ...

    @abstractmethod
    def create(self, application: AdmissionApplication) -> AdmissionApplication: ...

    @abstractmethod
    def get(self, tenant_id: UUID, application_id: UUID) -> AdmissionApplication | None: ...

    @abstractmethod
    def list(self, tenant_id: UUID, status: str | None, limit: int, offset: int) -> list[AdmissionApplication]: ...

    @abstractmethod
    def list_audit_events(self, tenant_id: UUID, application_id: UUID) -> List[dict[str, Any]]: ...

    @abstractmethod
    def save(
        self, application: AdmissionApplication, *, expected_version: int,
        action: str, actor_id: UUID, from_status: str | None,
        reason: str | None = None, details: dict[str, Any] | None = None,
    ) -> AdmissionApplication: ...

    @abstractmethod
    def list_documents(self, tenant_id: UUID, application_id: UUID) -> List[dict[str, Any]]: ...

    @abstractmethod
    def add_document(self, tenant_id: UUID, application_id: UUID, actor_id: UUID, payload: dict[str, Any]) -> dict[str, Any]: ...

    @abstractmethod
    def get_document_content(self, tenant_id: UUID, application_id: UUID, document_id: UUID, actor_id: UUID) -> tuple[dict[str, Any], bytes]: ...

    @abstractmethod
    def update_document_status(
        self, tenant_id: UUID, application_id: UUID, document_id: UUID,
        actor_id: UUID, target_status: str, reason: str | None = None,
    ) -> dict[str, Any]: ...

    @abstractmethod
    def convert_atomically(
        self, application: AdmissionApplication, student: Student | None,
        enrollment: Enrollment, assignment: StudentAssignment, actor_id: UUID,
    ) -> AdmissionConversionResult: ...
