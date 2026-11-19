import pathlib

BASE = pathlib.Path(r"f:\EduNova")

# 1. Update platform.py
platform_path = BASE / "src/presentation/api/routes/platform.py"
platform_code = """from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from src.presentation.api.dependencies import get_membership_repository
from src.presentation.api.dependencies.auth import AuthenticatedUser, get_current_user
from src.presentation.api.schemas.platform import (
    CreateSubscriptionRequest,
    PlatformDashboardResponse,
    SubscriptionResponse,
    TenantUsageResponse,
)
from src.platform.application.use_cases.get_platform_dashboard import GetPlatformDashboard
from src.platform.application.use_cases.manage_subscription import (
    CreateSubscriptionRequest as AppCreateSubRequest,
    ManageSubscription,
)
from src.platform.application.use_cases.suspend_tenant import SuspendTenant, TenantNotFound


router = APIRouter(prefix="/platform", tags=["platform"])


def get_platform_dashboard_use_case() -> GetPlatformDashboard:
    raise NotImplementedError("Wired via dependency override")


def get_manage_subscription_use_case() -> ManageSubscription:
    raise NotImplementedError("Wired via dependency override")


def get_suspend_tenant_use_case() -> SuspendTenant:
    raise NotImplementedError("Wired via dependency override")


async def _require_platform_admin(
    current_user: AuthenticatedUser = Depends(get_current_user),
    memberships=Depends(get_membership_repository),
) -> UUID:
    \"\"\"Vérifie que l'utilisateur est ADMIN (super-admin cross-tenant).\"\"\"
    all_memberships = memberships.list_by_user(current_user.id)
    roles = {m.role for m in all_memberships}
    if (
        "ADMIN" not in roles
        and "DIRECTION" not in roles
        and current_user.role not in ("ADMIN", "DIRECTION", "PLATFORM_ADMIN")
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Accès réservé aux administrateurs de plateforme.",
        )
    return current_user.id


@router.get("/dashboard", response_model=PlatformDashboardResponse)
async def get_dashboard(
    _user_id: UUID = Depends(_require_platform_admin),
    use_case: GetPlatformDashboard = Depends(get_platform_dashboard_use_case),
):
    result = use_case.execute()
    return PlatformDashboardResponse(
        total_tenants=result.total_tenants,
        active_tenants=result.active_tenants,
        suspended_tenants=result.suspended_tenants,
        total_students=result.total_students,
        total_revenue_cents=result.total_revenue_cents,
        tenants=[TenantUsageResponse(**t) for t in result.tenants],
    )


@router.post(
    "/tenants/{tenant_id}/subscriptions",
    response_model=SubscriptionResponse,
    status_code=201,
)
async def create_subscription(
    tenant_id: UUID,
    body: CreateSubscriptionRequest,
    _user_id: UUID = Depends(_require_platform_admin),
    use_case: ManageSubscription = Depends(get_manage_subscription_use_case),
):
    sub = use_case.create(
        AppCreateSubRequest(
            tenant_id=tenant_id,
            plan=body.plan,
            billing_cycle=body.billing_cycle,
            max_students=body.max_students,
            max_users=body.max_users,
            price_cents=body.price_cents,
            currency=body.currency,
        )
    )
    return SubscriptionResponse(
        id=str(sub.id),
        tenant_id=str(sub.tenant_id),
        plan=sub.plan.value,
        status=sub.status.value,
        billing_cycle=sub.billing_cycle.value,
        max_students=sub.max_students,
        max_users=sub.max_users,
        price_cents=sub.price_cents,
        currency=sub.currency,
        started_at=sub.started_at,
        created_at=sub.created_at,
    )


@router.post("/tenants/{tenant_id}/suspend", status_code=200)
async def suspend_tenant(
    tenant_id: UUID,
    _user_id: UUID = Depends(_require_platform_admin),
    use_case: SuspendTenant = Depends(get_suspend_tenant_use_case),
):
    try:
        sub = use_case.suspend(tenant_id)
        return {"status": "suspended", "tenant_id": str(tenant_id)}
    except TenantNotFound as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/tenants/{tenant_id}/activate", status_code=200)
async def activate_tenant(
    tenant_id: UUID,
    _user_id: UUID = Depends(_require_platform_admin),
    use_case: SuspendTenant = Depends(get_suspend_tenant_use_case),
):
    try:
        sub = use_case.activate(tenant_id)
        return {"status": "active", "tenant_id": str(tenant_id)}
    except TenantNotFound as e:
        raise HTTPException(status_code=404, detail=str(e))
"""
platform_path.write_text(platform_code, encoding="utf-8")
print("Updated platform.py")

# 2. Update certificates.py
cert_path = BASE / "src/presentation/api/routes/certificates.py"
cert_code = """import os
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from src.presentation.api.dependencies.auth import (
    AuthenticatedUser,
    get_current_user,
    get_tenant_context,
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


@router.get("/certificates/{certificate_id}/pdf")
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
"""
cert_path.write_text(cert_code, encoding="utf-8")
print("Updated certificates.py")

# 3. Update sync.py
sync_path = BASE / "src/presentation/api/routes/sync.py"
sync_code = """from fastapi import APIRouter, Depends

from src.presentation.api.dependencies.auth import get_tenant_context
from src.shared.application.context.tenant_context import TenantContext


router = APIRouter(prefix="/sync", tags=["sync"])


def get_sync_service():
    raise NotImplementedError("Wired via dependency override")


@router.get("/manifest")
async def get_sync_manifest(
    tenant_context: TenantContext = Depends(get_tenant_context),
    sync_service=Depends(get_sync_service),
):
    \"\"\"Retourne les timestamps de dernière modification par type de ressource.\"\"\"
    manifest = sync_service.get_manifest(tenant_context.tenant_id)
    return manifest


@router.post("/attendance/batch", status_code=201)
async def batch_sync_attendance(
    records: list[dict],
    tenant_context: TenantContext = Depends(get_tenant_context),
    sync_service=Depends(get_sync_service),
):
    \"\"\"Reçoit un lot d'enregistrements de présence mis en cache hors-ligne.\"\"\"
    result = sync_service.batch_sync_attendance(tenant_context.tenant_id, records)
    return result
"""
sync_path.write_text(sync_code, encoding="utf-8")
print("Updated sync.py")
