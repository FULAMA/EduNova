from abc import ABC, abstractmethod
from uuid import UUID

from src.academic.domain.entities.certificate import Certificate


class CertificateRepository(ABC):
    @abstractmethod
    def save(self, certificate: Certificate) -> None: ...

    @abstractmethod
    def get_by_id(self, certificate_id: UUID, tenant_id: UUID) -> Certificate | None: ...

    @abstractmethod
    def get_by_qr_code(self, qr_code: str) -> Certificate | None: ...

    @abstractmethod
    def list_by_student(self, student_id: UUID, tenant_id: UUID) -> list[Certificate]: ...
