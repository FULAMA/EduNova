from dataclasses import dataclass

from src.academic.application.interfaces.certificate_repository import CertificateRepository
from src.academic.domain.entities.certificate import CertificateStatus


@dataclass
class VerificationResult:
    valid: bool
    certificate_type: str | None = None
    student_name: str | None = None
    academic_year: str | None = None
    generated_at: str | None = None
    status: str | None = None
    message: str = ""


class VerifyCertificate:
    def __init__(self, certificates: CertificateRepository, students=None):
        self._certificates = certificates
        self._students = students

    def execute(self, qr_code: str) -> VerificationResult:
        cert = self._certificates.get_by_qr_code(qr_code)
        if cert is None:
            return VerificationResult(
                valid=False,
                message="Aucun certificat trouvé avec ce code de vérification.",
            )

        if cert.status == CertificateStatus.REVOKED:
            return VerificationResult(
                valid=False,
                certificate_type=cert.certificate_type.value,
                status="REVOKED",
                message="Ce certificat a été révoqué et n'est plus valide.",
            )

        student_name = None
        if self._students:
            student = self._students.get_by_id(cert.student_id, cert.tenant_id)
            if student:
                student_name = f"{student.last_name} {student.first_name}"

        return VerificationResult(
            valid=True,
            certificate_type=cert.certificate_type.value,
            student_name=student_name,
            academic_year=cert.academic_year,
            generated_at=cert.generated_at,
            status=cert.status.value,
            message="Certificat authentique et valide.",
        )
