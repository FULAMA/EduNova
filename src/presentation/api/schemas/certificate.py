from pydantic import BaseModel


class GenerateCertificateRequest(BaseModel):
    certificate_type: str
    academic_year: str


class CertificateResponse(BaseModel):
    id: str
    student_id: str
    certificate_type: str
    status: str
    qr_verification_code: str
    academic_year: str
    generated_at: str


class CertificateVerificationResponse(BaseModel):
    valid: bool
    certificate_type: str | None = None
    student_name: str | None = None
    academic_year: str | None = None
    generated_at: str | None = None
    status: str | None = None
    message: str
