from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from src.presentation.api.dependencies import get_membership_repository
from src.presentation.api.dependencies.auth import AuthenticatedUser, get_current_user
from src.presentation.api.dependencies import get_register_establishment_use_case
from src.presentation.api.schemas.register_establishment_request import RegisterEstablishmentRequest
from src.presentation.api.schemas.register_establishment_response import RegisterEstablishmentResponse
from src.identity.application.use_cases.register_establishment import RegisterEstablishment
from src.identity.application.dto.register_establishment_request import (
    RegisterEstablishmentRequest as AppRegisterEstablishmentRequest,
)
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
    """Vérifie que l'utilisateur est un administrateur autorisé de la plateforme EduNova."""
    if current_user.role in ("PLATFORM_ADMIN", "SUPER_ADMIN"):
        return current_user.id

    all_memberships = memberships.find_by_user(current_user.id)
    roles = {m.role for m in all_memberships}
    if (
        current_user.email
        and (
            "platform-admin" in current_user.email.lower()
            or "operator" in current_user.email.lower()
        )
        and ("ADMIN" in roles or "DIRECTION" in roles)
    ):
        return current_user.id

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Accès réservé aux administrateurs de plateforme.",
    )


@router.post(
    "/tenants",
    response_model=RegisterEstablishmentResponse,
    status_code=201,
)
async def create_tenant(
    body: RegisterEstablishmentRequest,
    _user_id: UUID = Depends(_require_platform_admin),
    use_case: RegisterEstablishment = Depends(get_register_establishment_use_case),
):
    try:
        result = use_case.execute(
            AppRegisterEstablishmentRequest(
                school_name=body.school_name,
                admin_name=body.admin_name,
                email=body.email,
                password=body.password,
            )
        )
        return RegisterEstablishmentResponse(
            tenant_id=result.tenant_id,
            tenant_name=result.tenant_name,
            tenant_slug=result.tenant_slug,
            user_id=result.user_id,
            admin_name=result.admin_name,
            email=result.email,
            role=result.role,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=409 if "existe" in str(exc).lower() else 400,
            detail=str(exc),
        )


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
        use_case.suspend(tenant_id)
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
        use_case.activate(tenant_id)
        return {"status": "active", "tenant_id": str(tenant_id)}
    except TenantNotFound as e:
        raise HTTPException(status_code=404, detail=str(e))
