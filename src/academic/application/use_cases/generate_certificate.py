import hashlib
import io
import os
import secrets
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from src.academic.application.interfaces.certificate_repository import CertificateRepository
from src.academic.domain.entities.certificate import (
    Certificate,
    CertificateStatus,
    CertificateType,
)
from src.infrastructure.repositories.sqlite_student_repository import SQLiteStudentRepository


@dataclass
class GenerateCertificateRequest:
    tenant_id: UUID
    student_id: UUID
    certificate_type: str
    academic_year: str
    generated_by: UUID


class GenerateCertificate:
    def __init__(
        self,
        certificates: CertificateRepository,
        students: SQLiteStudentRepository,
        ai_service: Any,
    ):
        self._certificates = certificates
        self._students = students
        self._ai_service = ai_service

    def execute(self, request: GenerateCertificateRequest) -> Certificate:
        student = self._students.get_by_id(request.student_id, request.tenant_id)
        if student is None:
            raise ValueError(f"Élève {request.student_id} introuvable.")

        cert_type = CertificateType(request.certificate_type)
        student_name = f"{student.last_name} {student.first_name}"

        generated_text = self._ai_service.generate_certificate_text(
            student_name=student_name,
            certificate_type=cert_type.value,
            academic_year=request.academic_year,
            tenant_id=str(request.tenant_id),
        )

        qr_code = f"EDN-{secrets.token_urlsafe(16)}"
        pdf_content = self._generate_pdf(
            student_name, cert_type, generated_text, qr_code, request.academic_year
        )
        pdf_hash = hashlib.sha256(pdf_content).hexdigest()

        # Store PDF to disk
        pdf_dir = os.path.join("data", "certificates", str(request.tenant_id))
        os.makedirs(pdf_dir, exist_ok=True)

        cert_id = uuid4()
        pdf_path = os.path.join(pdf_dir, f"{cert_id}.pdf")
        with open(pdf_path, "wb") as f:
            f.write(pdf_content)

        now = datetime.now(timezone.utc).isoformat()
        certificate = Certificate(
            id=cert_id,
            tenant_id=request.tenant_id,
            student_id=request.student_id,
            certificate_type=cert_type,
            status=CertificateStatus.GENERATED,
            generated_text=generated_text,
            qr_verification_code=qr_code,
            pdf_hash=pdf_hash,
            generated_at=now,
            generated_by=request.generated_by,
            academic_year=request.academic_year,
        )
        self._certificates.save(certificate)
        return certificate

    def _generate_pdf(
        self, student_name: str, cert_type: CertificateType,
        text: str, qr_code: str, academic_year: str,
    ) -> bytes:
        from fpdf import FPDF

        pdf = FPDF()
        pdf.add_page()
        pdf.set_auto_page_break(auto=True, margin=15)

        # Header
        pdf.set_font("Helvetica", "B", 18)
        pdf.cell(0, 15, "REPUBLIQUE DEMOCRATIQUE DU CONGO", ln=True, align="C")
        pdf.set_font("Helvetica", "", 12)
        pdf.cell(0, 8, "Ministère de l'Enseignement", ln=True, align="C")
        pdf.ln(10)

        # Title
        title_map = {
            CertificateType.SCHOOL_ENROLLMENT: "ATTESTATION D'INSCRIPTION SCOLAIRE",
            CertificateType.ATTENDANCE: "ATTESTATION DE FREQUENTATION SCOLAIRE",
            CertificateType.RESULTS_TRANSCRIPT: "RELEVE DE NOTES",
            CertificateType.GOOD_CONDUCT: "CERTIFICAT DE BONNE CONDUITE",
        }
        pdf.set_font("Helvetica", "B", 16)
        pdf.cell(0, 12, title_map.get(cert_type, "ATTESTATION"), ln=True, align="C")
        pdf.ln(5)

        pdf.set_font("Helvetica", "", 10)
        pdf.cell(0, 6, f"Année académique : {academic_year}", ln=True, align="C")
        pdf.ln(10)

        # Body
        pdf.set_font("Helvetica", "", 11)
        pdf.multi_cell(0, 7, text)
        pdf.ln(15)

        # QR Code
        try:
            import qrcode
            qr = qrcode.make(qr_code)
            buf = io.BytesIO()
            qr.save(buf, format="PNG")
            buf.seek(0)
            pdf.image(buf, x=80, w=50)
        except ImportError:
            pdf.set_font("Helvetica", "", 8)
            pdf.cell(0, 6, f"Code de vérification : {qr_code}", ln=True, align="C")

        # Footer
        pdf.ln(10)
        pdf.set_font("Helvetica", "I", 8)
        pdf.cell(0, 5, f"Document généré automatiquement - Hash: {qr_code[:12]}...", ln=True, align="C")

        return bytes(pdf.output())
