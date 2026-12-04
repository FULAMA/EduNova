import os
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from src.presentation.api.dependencies.auth import (
    AuthenticatedUser,
    get_current_user,
    get_tenant_context,
    require_role,
)
from src.shared.application.context.tenant_context import TenantContext
from src.presentation.api.schemas.certificate import (
    CertificateResponse,
    CertificateVerificationResponse,
    GenerateCertificateRequest,
)
from src.academic.application.use_cases.generate_certificate import (
    GenerateCertificate,
    GenerateCertificateRequest as AppGenCertRequest,
)
from src.academic.application.use_cases.verify_certificate import VerifyCertificate


router = APIRouter(tags=["certificates"])
_cert_generation_roles = [Depends(require_role("ADMIN", "DIRECTION"))]
_cert_read_roles = [Depends(require_role("ADMIN", "DIRECTION", "STUDENT", "PARENT"))]


def get_generate_certificate_use_case() -> GenerateCertificate:
    raise NotImplementedError("Wired via dependency override")


def get_verify_certificate_use_case() -> VerifyCertificate:
    raise NotImplementedError("Wired via dependency override")


def get_certificate_repository():
    raise NotImplementedError("Wired via dependency override")


@router.post(
    "/students/{student_id}/certificates",
    response_model=CertificateResponse,
    status_code=201,
    dependencies=_cert_generation_roles,
)
async def generate_certificate(
    student_id: UUID,
    body: GenerateCertificateRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    tenant_context: TenantContext = Depends(get_tenant_context),
    use_case: GenerateCertificate = Depends(get_generate_certificate_use_case),
):
    try:
        cert = use_case.execute(
            AppGenCertRequest(
                tenant_id=tenant_context.tenant_id,
                student_id=student_id,
                certificate_type=body.certificate_type,
                academic_year=body.academic_year,
                generated_by=current_user.id,
            )
        )
        return CertificateResponse(
            id=str(cert.id),
            student_id=str(cert.student_id),
            certificate_type=cert.certificate_type.value,
            status=cert.status.value,
            qr_verification_code=cert.qr_verification_code,
            academic_year=cert.academic_year,
            generated_at=cert.generated_at,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get(
    "/certificates/{certificate_id}/pdf",
    dependencies=_cert_read_roles,
)
async def download_certificate_pdf(
    certificate_id: UUID,
    tenant_context: TenantContext = Depends(get_tenant_context),
    repo=Depends(get_certificate_repository),
):
    cert = repo.get_by_id(certificate_id, tenant_context.tenant_id)
    if cert is None:
        raise HTTPException(status_code=404, detail="Certificat introuvable.")

    pdf_path = os.path.join(
        "data", "certificates", str(tenant_context.tenant_id), f"{certificate_id}.pdf"
    )
    if not os.path.exists(pdf_path):
        raise HTTPException(status_code=404, detail="Fichier PDF introuvable.")

    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=f"certificat_{cert.certificate_type.value}_{certificate_id}.pdf",
    )


@router.get(
    "/certificates/verify/{qr_code}",
    response_model=CertificateVerificationResponse,
)
async def verify_certificate(
    qr_code: str,
    use_case: VerifyCertificate = Depends(get_verify_certificate_use_case),
):
    result = use_case.execute(qr_code)
    return CertificateVerificationResponse(
        valid=result.valid,
        certificate_type=result.certificate_type,
        student_name=result.student_name,
        academic_year=result.academic_year,
        generated_at=result.generated_at,
        status=result.status,
        message=result.message,
    )


@router.get(
    "/students/{student_id}/certificates",
    response_model=list[CertificateResponse],
)
async def list_student_certificates(
    student_id: UUID,
    tenant_context: TenantContext = Depends(get_tenant_context),
    repo=Depends(get_certificate_repository),
):
    certs = repo.list_by_student(student_id, tenant_context.tenant_id)
    return [
        CertificateResponse(
            id=str(c.id),
            student_id=str(c.student_id),
            certificate_type=c.certificate_type.value,
            status=c.status.value,
            qr_verification_code=c.qr_verification_code,
            academic_year=c.academic_year,
            generated_at=c.generated_at,
        )
        for c in certs
    ]
