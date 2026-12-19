from enum import Enum
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src.identity.application.interfaces.jwt_service import JwtService
from src.identity.application.interfaces.user_repository import UserRepository
from src.tenancy.application.interfaces.membership_repository import MembershipRepository
from src.tenancy.application.interfaces.tenant_repository import TenantRepository
from src.presentation.api.dependencies import (
    get_jwt_service,
    get_container,
    get_membership_repository,
    get_tenant_repository,
    get_user_repository,
)
from src.shared.application.context.tenant_context import TenantContext
from src.identity.application.dto.authenticated_user import AuthenticatedUser


FINANCE_ROLES = ("ADMIN", "DIRECTION", "ACCOUNTANT", "CASHIER")
FINANCE_ENTRY_ROLES = ("ADMIN", "DIRECTION", "ACCOUNTANT")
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
        email=user.email,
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


def require_role(
    *allowed_roles: str,
    require_active_enrollment: bool = True,
):
    if not allowed_roles:
        raise ValueError("Au moins un role est requis.")
    normalized_allowed_roles = {
        "PROF" if role.strip().upper() == "TEACHER" else role.strip().upper()
        for role in allowed_roles
    }

    def role_dependency(
        current_user: AuthenticatedUser = Depends(get_current_user),
        tenant_context: TenantContext = Depends(get_tenant_context),
        membership_repository: MembershipRepository = Depends(get_membership_repository),
        container=Depends(get_container),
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

        membership_role = str(getattr(membership.role, "value", membership.role)).strip().upper()
        if membership_role == "TEACHER":
            membership_role = "PROF"
        if membership_role not in normalized_allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Acces interdit.",
            )

        if membership_role == "STUDENT" and require_active_enrollment:
            with container._database.connect() as connection:
                student_link = connection.execute(
                    """
                    SELECT student_id FROM student_user_links
                    WHERE tenant_id = ? AND user_id = ?
                    LIMIT 1
                    """,
                    (str(tenant_context.tenant_id), str(current_user.id)),
                ).fetchone()
                active_enrollment = None
                if student_link is not None:
                    active_enrollment = connection.execute(
                        """
                        SELECT 1
                        FROM students s
                        JOIN enrollments e
                          ON e.tenant_id = s.tenant_id AND e.student_id = s.id
                        JOIN academic_years ay
                          ON ay.tenant_id = e.tenant_id AND ay.id = e.academic_year_id
                        WHERE s.tenant_id = ? AND s.id = ?
                          AND s.active = 1 AND s.lifecycle_status = 'ENROLLED'
                          AND e.status = 'ACTIVE' AND e.end_date IS NULL
                          AND ay.status = 'ACTIVE'
                        LIMIT 1
                        """,
                        (str(tenant_context.tenant_id), student_link["student_id"]),
                    ).fetchone()
            if student_link is not None and active_enrollment is None:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Acces eleve suspendu : aucune inscription active dans cet etablissement.",
                )

        return current_user

    return role_dependency


def require_permission(permission_key: str):
    from src.infrastructure.repositories.sqlite_permission_repository import SQLitePermissionRepository

    def permission_dependency(
        current_user: AuthenticatedUser = Depends(get_current_user),
        tenant_context: TenantContext = Depends(get_tenant_context),
        container=Depends(get_container),
    ) -> AuthenticatedUser:
        repository = SQLitePermissionRepository(container._database)
        if not repository.has_permission(tenant_context.tenant_id, current_user.id, permission_key):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Permission insuffisante.",
            )
        return current_user

    return permission_dependency


def require_finance_role():
    return require_role(*FINANCE_ROLES)


def require_finance_entry_role():
    return require_role(*FINANCE_ENTRY_ROLES)


def require_finance_manager_role():
    return require_role(*FINANCE_MANAGEMENT_ROLES)


def get_active_membership_role(
    current_user: AuthenticatedUser = Depends(get_current_user),
    tenant_context: TenantContext = Depends(get_tenant_context),
    membership_repository: MembershipRepository = Depends(get_membership_repository),
) -> str:
    membership = membership_repository.find_by_user_and_tenant(
        current_user.id,
        tenant_context.tenant_id,
    )
    if membership is None or not membership.active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acces tenant refuse.",
        )
    if isinstance(membership.role, Enum):
        return str(membership.role.value)
    return membership.role
