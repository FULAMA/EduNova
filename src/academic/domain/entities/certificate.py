from dataclasses import dataclass
from enum import Enum
from uuid import UUID


class CertificateType(str, Enum):
    SCHOOL_ENROLLMENT = "SCHOOL_ENROLLMENT"
    ATTENDANCE = "ATTENDANCE"
    RESULTS_TRANSCRIPT = "RESULTS_TRANSCRIPT"
    GOOD_CONDUCT = "GOOD_CONDUCT"


class CertificateStatus(str, Enum):
    GENERATED = "GENERATED"
    SIGNED = "SIGNED"
    REVOKED = "REVOKED"


@dataclass(frozen=True)
class Certificate:
    id: UUID
    tenant_id: UUID
    student_id: UUID
    certificate_type: CertificateType
    status: CertificateStatus
    generated_text: str
    qr_verification_code: str
    pdf_hash: str
    generated_at: str
    generated_by: UUID
    academic_year: str
    revoked_at: str | None = None
