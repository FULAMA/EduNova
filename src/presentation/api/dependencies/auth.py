from datetime import datetime, timezone
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src.identity.application.interfaces.jwt_service import JwtService
from src.identity.application.interfaces.user_repository import UserRepository
from src.tenancy.application.interfaces.membership_repository import MembershipRepository
from src.tenancy.application.interfaces.tenant_repository import TenantRepository
from src.presentation.api.dependencies import (
    get_jwt_service,
    get_membership_repository,
    get_tenant_repository,
    get_user_repository,
    get_subscription_repository,
    get_database,
)
from src.shared.application.context.tenant_context import TenantContext
from src.identity.application.dto.authenticated_user import AuthenticatedUser
from src.platform.domain.entities.subscription import Subscription


FINANCE_ROLES = ("ADMIN", "DIRECTION", "ACCOUNTANT", "CASHIER")
FINANCE_MANAGEMENT_ROLES = ("ADMIN", "DIRECTION")


bearer_scheme = HTTPBearer()



def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    user_repository: UserRepository = Depends(get_user_repository),
    jwt_service: JwtService = Depends(get_jwt_service),
) -> AuthenticatedUser:

    token = credentials.credentials


    try:
        payload = jwt_service.decode_token(token)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token invalide.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token d acces requis.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("sub")

    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token invalide.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        user_uuid = UUID(user_id)
    except (ValueError, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Identifiant utilisateur invalide.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = user_repository.find_by_id(user_uuid)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Utilisateur introuvable.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Compte desactive.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return AuthenticatedUser(
        id=user.id,
        email=user.public_email,
        login_identifier=user.login_identifier,
        role=user.role,
        is_active=user.is_active,
        two_factor_enabled=user.two_factor_enabled,
    )

def get_tenant_context(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    jwt_service: JwtService = Depends(get_jwt_service),
    tenant_repository: TenantRepository = Depends(get_tenant_repository),
    membership_repository: MembershipRepository = Depends(get_membership_repository),
) -> TenantContext:
    try:
        payload = jwt_service.decode_token(credentials.credentials)

        if payload.get("type") != "access":
            raise ValueError("Access token requis.")

        user_id = UUID(payload["sub"])
        tenant_id = UUID(payload["tenant_id"])

    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Tenant JWT invalide.",
        ) from exc

    tenant = tenant_repository.find_by_id(tenant_id)

    membership = (
        membership_repository.find_by_user_and_tenant(user_id, tenant_id)
    )

    if (
        tenant is None
        or not tenant.active
        or membership is None
        or not membership.active
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acces tenant refuse.",
        )

    return TenantContext(tenant_id)


def require_role(*allowed_roles: str):
    if not allowed_roles:
        raise ValueError("Au moins un role est requis.")

    def role_dependency(
        current_user: AuthenticatedUser = Depends(get_current_user),
        tenant_context: TenantContext = Depends(get_tenant_context),
        membership_repository: MembershipRepository = Depends(get_membership_repository),
    ) -> AuthenticatedUser:
        membership = (
            membership_repository.find_by_user_and_tenant(
                current_user.id,
                tenant_context.tenant_id,
            )
        )

        if membership is None or not membership.active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Acces tenant refuse.",
            )

        if membership.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Acces interdit.",
            )

        return current_user

    return role_dependency


def require_finance_role():
    return require_role(*FINANCE_ROLES)


def require_finance_manager_role():
    return require_role(*FINANCE_MANAGEMENT_ROLES)


def _is_expired(expires_at: str | None) -> bool:
    if not expires_at:
        return False
    try:
        expiry = datetime.fromisoformat(expires_at)
    except ValueError:
        return False
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    return expiry < datetime.now(timezone.utc)


def get_subscription_gate():
    """Choke point SaaS : un tenant avec un abonnement SUSPENDED/CANCELLED ou
    expire est refuse. Sans abonnement (clients historiques / compatibilite),
    l'acces reste possible."""
    def subscription_dependency(
        tenant_context: TenantContext = Depends(get_tenant_context),
        subscription_repository=Depends(get_subscription_repository),
    ) -> Subscription:
        subscription = subscription_repository.get_by_tenant(tenant_context.tenant_id)
        if subscription is not None:
            if not subscription.is_active:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Abonnement de l'etablissement inactif. Contactez l'operateur EduNova.",
                )
            if _is_expired(subscription.expires_at):
                raise HTTPException(
                    status_code=status.HTTP_402_PAYMENT_REQUIRED,
                    detail="Abonnement de l'etablissement expire. Contactez l'operateur EduNova.",
                )
        return subscription
    return subscription_dependency


def enforce_plan_quota(resource: str):
    """Verifie le quota max_students / max_users de l'abonnement du tenant."""
    if resource not in ("students", "users"):
        raise ValueError("Ressource de quota inconnue.")

    def quota_dependency(
        tenant_context: TenantContext = Depends(get_tenant_context),
        subscription_repository=Depends(get_subscription_repository),
        database=Depends(get_database),
    ) -> None:
        subscription = subscription_repository.get_by_tenant(tenant_context.tenant_id)
        if subscription is None:
            return
        table = "students" if resource == "students" else "users"
        limit = subscription.max_students if resource == "students" else subscription.max_users
        if limit <= 0:
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail="Quota indisponible pour votre abonnement.",
            )
        row = database.fetch_one(
            f"SELECT COUNT(*) AS total FROM {table} WHERE tenant_id = ?",  # noqa: S608 - table fixe par constante
            (str(tenant_context.tenant_id),),
        )
        total = row["total"] if row is not None else 0
        if total >= limit:
            label = "eleves" if resource == "students" else "utilisateurs"
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail=(f"Quota de {label} atteint ({total}/{limit}) "
                        "pour votre abonnement. Mettez a niveau ou contactez l'operateur EduNova."),
            )
    return quota_dependency
