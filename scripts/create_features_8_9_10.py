"""Script to create all files for features #8, #9, #10."""
import os

BASE = r"f:\EduNova"

def write(relpath: str, content: str):
    full = os.path.join(BASE, relpath)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)
    print(f"  ✓ {relpath}")

# ============================================================================
# FEATURE #9: PLATFORM SUPER-ADMIN SAAS COCKPIT
# ============================================================================
print("\n━━━ FEATURE #9: Platform SaaS Cockpit ━━━")

# --- Domain Layer ---
write("src/platform/__init__.py", "")
write("src/platform/domain/__init__.py", "")
write("src/platform/domain/entities/__init__.py", "")

write("src/platform/domain/entities/subscription.py", '''\
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from uuid import UUID, uuid4


class SubscriptionPlan(str, Enum):
    FREE = "FREE"
    STARTER = "STARTER"
    PROFESSIONAL = "PROFESSIONAL"
    ENTERPRISE = "ENTERPRISE"


class SubscriptionStatus(str, Enum):
    ACTIVE = "ACTIVE"
    TRIAL = "TRIAL"
    SUSPENDED = "SUSPENDED"
    CANCELLED = "CANCELLED"


class BillingCycle(str, Enum):
    MONTHLY = "MONTHLY"
    YEARLY = "YEARLY"


@dataclass(frozen=True)
class Subscription:
    id: UUID
    tenant_id: UUID
    plan: SubscriptionPlan
    status: SubscriptionStatus
    billing_cycle: BillingCycle
    max_students: int
    max_users: int
    price_cents: int
    currency: str = "XAF"
    started_at: str = ""
    expires_at: str | None = None
    created_at: str = ""
    updated_at: str = ""

    def __post_init__(self):
        if self.max_students < 0:
            raise ValueError("max_students doit être positif.")
        if self.price_cents < 0:
            raise ValueError("Le prix ne peut pas être négatif.")

    @property
    def is_active(self) -> bool:
        return self.status in (SubscriptionStatus.ACTIVE, SubscriptionStatus.TRIAL)
''')

write("src/platform/domain/entities/usage_metrics.py", '''\
from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class UsageMetrics:
    tenant_id: UUID
    student_count: int
    user_count: int
    ai_requests_month: int
    storage_mb: float
    collected_at: str
''')

write("src/platform/domain/entities/platform_invoice.py", '''\
from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class PlatformInvoice:
    """Facture B2B append-only pour abonnement SaaS."""
    id: UUID
    tenant_id: UUID
    subscription_id: UUID
    amount_cents: int
    currency: str
    period_start: str
    period_end: str
    status: str  # DRAFT, SENT, PAID, OVERDUE
    issued_at: str
    paid_at: str | None = None
''')

# --- Application Layer ---
write("src/platform/application/__init__.py", "")
write("src/platform/application/interfaces/__init__.py", "")

write("src/platform/application/interfaces/subscription_repository.py", '''\
from abc import ABC, abstractmethod
from uuid import UUID

from src.platform.domain.entities.subscription import Subscription
from src.platform.domain.entities.usage_metrics import UsageMetrics
from src.platform.domain.entities.platform_invoice import PlatformInvoice


class SubscriptionRepository(ABC):
    @abstractmethod
    def get_by_tenant(self, tenant_id: UUID) -> Subscription | None: ...

    @abstractmethod
    def list_all(self) -> list[Subscription]: ...

    @abstractmethod
    def save(self, subscription: Subscription) -> None: ...

    @abstractmethod
    def get_usage_metrics(self, tenant_id: UUID) -> UsageMetrics | None: ...

    @abstractmethod
    def save_usage_metrics(self, metrics: UsageMetrics) -> None: ...

    @abstractmethod
    def list_invoices(self, tenant_id: UUID) -> list[PlatformInvoice]: ...

    @abstractmethod
    def save_invoice(self, invoice: PlatformInvoice) -> None: ...
''')

write("src/platform/application/use_cases/__init__.py", "")

write("src/platform/application/use_cases/get_platform_dashboard.py", '''\
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from src.platform.application.interfaces.subscription_repository import SubscriptionRepository
from src.tenancy.application.interfaces.tenant_repository import TenantRepository


@dataclass
class PlatformDashboardResult:
    total_tenants: int
    active_tenants: int
    suspended_tenants: int
    total_students: int
    total_revenue_cents: int
    tenants: list[dict[str, Any]]


class GetPlatformDashboard:
    def __init__(
        self,
        subscriptions: SubscriptionRepository,
        tenants: TenantRepository,
    ):
        self._subscriptions = subscriptions
        self._tenants = tenants

    def execute(self) -> PlatformDashboardResult:
        all_subs = self._subscriptions.list_all()
        all_tenants = self._tenants.list_all()

        tenant_map = {t.id: t for t in all_tenants}
        tenant_list = []
        total_students = 0
        total_revenue = 0
        active_count = 0
        suspended_count = 0

        for sub in all_subs:
            tenant = tenant_map.get(sub.tenant_id)
            metrics = self._subscriptions.get_usage_metrics(sub.tenant_id)

            students = metrics.student_count if metrics else 0
            total_students += students
            total_revenue += sub.price_cents

            if sub.is_active:
                active_count += 1
            else:
                suspended_count += 1

            tenant_list.append({
                "tenant_id": str(sub.tenant_id),
                "tenant_name": tenant.name if tenant else "Inconnu",
                "plan": sub.plan.value,
                "status": sub.status.value,
                "student_count": students,
                "user_count": metrics.user_count if metrics else 0,
                "price_cents": sub.price_cents,
                "currency": sub.currency,
            })

        return PlatformDashboardResult(
            total_tenants=len(all_tenants),
            active_tenants=active_count,
            suspended_tenants=suspended_count,
            total_students=total_students,
            total_revenue_cents=total_revenue,
            tenants=tenant_list,
        )
''')

write("src/platform/application/use_cases/manage_subscription.py", '''\
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID, uuid4

from src.platform.application.interfaces.subscription_repository import SubscriptionRepository
from src.platform.domain.entities.subscription import (
    BillingCycle,
    Subscription,
    SubscriptionPlan,
    SubscriptionStatus,
)


@dataclass
class CreateSubscriptionRequest:
    tenant_id: UUID
    plan: str
    billing_cycle: str
    max_students: int
    max_users: int
    price_cents: int
    currency: str = "XAF"


class ManageSubscription:
    def __init__(self, subscriptions: SubscriptionRepository):
        self._subscriptions = subscriptions

    def create(self, request: CreateSubscriptionRequest) -> Subscription:
        now = datetime.now(timezone.utc).isoformat()
        sub = Subscription(
            id=uuid4(),
            tenant_id=request.tenant_id,
            plan=SubscriptionPlan(request.plan),
            status=SubscriptionStatus.ACTIVE,
            billing_cycle=BillingCycle(request.billing_cycle),
            max_students=request.max_students,
            max_users=request.max_users,
            price_cents=request.price_cents,
            currency=request.currency,
            started_at=now,
            created_at=now,
            updated_at=now,
        )
        self._subscriptions.save(sub)
        return sub

    def get_by_tenant(self, tenant_id: UUID) -> Subscription | None:
        return self._subscriptions.get_by_tenant(tenant_id)
''')

write("src/platform/application/use_cases/suspend_tenant.py", '''\
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from src.platform.application.interfaces.subscription_repository import SubscriptionRepository
from src.platform.domain.entities.subscription import Subscription, SubscriptionStatus


class TenantNotFound(Exception):
    pass


class SuspendTenant:
    def __init__(self, subscriptions: SubscriptionRepository):
        self._subscriptions = subscriptions

    def suspend(self, tenant_id: UUID) -> Subscription:
        sub = self._subscriptions.get_by_tenant(tenant_id)
        if sub is None:
            raise TenantNotFound(f"Aucun abonnement trouvé pour le tenant {tenant_id}")

        now = datetime.now(timezone.utc).isoformat()
        updated = Subscription(
            id=sub.id,
            tenant_id=sub.tenant_id,
            plan=sub.plan,
            status=SubscriptionStatus.SUSPENDED,
            billing_cycle=sub.billing_cycle,
            max_students=sub.max_students,
            max_users=sub.max_users,
            price_cents=sub.price_cents,
            currency=sub.currency,
            started_at=sub.started_at,
            expires_at=sub.expires_at,
            created_at=sub.created_at,
            updated_at=now,
        )
        self._subscriptions.save(updated)
        return updated

    def activate(self, tenant_id: UUID) -> Subscription:
        sub = self._subscriptions.get_by_tenant(tenant_id)
        if sub is None:
            raise TenantNotFound(f"Aucun abonnement trouvé pour le tenant {tenant_id}")

        now = datetime.now(timezone.utc).isoformat()
        updated = Subscription(
            id=sub.id,
            tenant_id=sub.tenant_id,
            plan=sub.plan,
            status=SubscriptionStatus.ACTIVE,
            billing_cycle=sub.billing_cycle,
            max_students=sub.max_students,
            max_users=sub.max_users,
            price_cents=sub.price_cents,
            currency=sub.currency,
            started_at=sub.started_at,
            expires_at=sub.expires_at,
            created_at=sub.created_at,
            updated_at=now,
        )
        self._subscriptions.save(updated)
        return updated
''')

# --- Infrastructure Layer ---
write("src/platform/infrastructure/__init__.py", "")

write("src/platform/infrastructure/sqlite_subscription_repository.py", '''\
from uuid import UUID

from src.infrastructure.persistence.database import SQLiteDatabase
from src.platform.application.interfaces.subscription_repository import SubscriptionRepository
from src.platform.domain.entities.platform_invoice import PlatformInvoice
from src.platform.domain.entities.subscription import (
    BillingCycle,
    Subscription,
    SubscriptionPlan,
    SubscriptionStatus,
)
from src.platform.domain.entities.usage_metrics import UsageMetrics


class SQLiteSubscriptionRepository(SubscriptionRepository):
    def __init__(self, database: SQLiteDatabase):
        self._db = database

    def get_by_tenant(self, tenant_id: UUID) -> Subscription | None:
        row = self._db.fetch_one(
            "SELECT * FROM platform_subscriptions WHERE tenant_id = ? ORDER BY created_at DESC LIMIT 1",
            (str(tenant_id),),
        )
        if row is None:
            return None
        return self._to_entity(row)

    def list_all(self) -> list[Subscription]:
        rows = self._db.fetch_all("SELECT * FROM platform_subscriptions ORDER BY created_at DESC")
        seen: dict[str, Subscription] = {}
        for row in rows:
            tid = row["tenant_id"]
            if tid not in seen:
                seen[tid] = self._to_entity(row)
        return list(seen.values())

    def save(self, subscription: Subscription) -> None:
        self._db.execute(
            """INSERT OR REPLACE INTO platform_subscriptions
            (id, tenant_id, plan, status, billing_cycle, max_students, max_users,
             price_cents, currency, started_at, expires_at, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                str(subscription.id), str(subscription.tenant_id),
                subscription.plan.value, subscription.status.value,
                subscription.billing_cycle.value,
                subscription.max_students, subscription.max_users,
                subscription.price_cents, subscription.currency,
                subscription.started_at, subscription.expires_at,
                subscription.created_at, subscription.updated_at,
            ),
        )

    def get_usage_metrics(self, tenant_id: UUID) -> UsageMetrics | None:
        row = self._db.fetch_one(
            "SELECT * FROM platform_usage_metrics WHERE tenant_id = ? ORDER BY collected_at DESC LIMIT 1",
            (str(tenant_id),),
        )
        if row is None:
            return None
        return UsageMetrics(
            tenant_id=UUID(row["tenant_id"]),
            student_count=row["student_count"],
            user_count=row["user_count"],
            ai_requests_month=row["ai_requests_month"],
            storage_mb=row["storage_mb"],
            collected_at=row["collected_at"],
        )

    def save_usage_metrics(self, metrics: UsageMetrics) -> None:
        self._db.execute(
            """INSERT INTO platform_usage_metrics
            (tenant_id, student_count, user_count, ai_requests_month, storage_mb, collected_at)
            VALUES (?, ?, ?, ?, ?, ?)""",
            (
                str(metrics.tenant_id), metrics.student_count,
                metrics.user_count, metrics.ai_requests_month,
                metrics.storage_mb, metrics.collected_at,
            ),
        )

    def list_invoices(self, tenant_id: UUID) -> list[PlatformInvoice]:
        rows = self._db.fetch_all(
            "SELECT * FROM platform_invoices WHERE tenant_id = ? ORDER BY issued_at DESC",
            (str(tenant_id),),
        )
        return [
            PlatformInvoice(
                id=UUID(r["id"]),
                tenant_id=UUID(r["tenant_id"]),
                subscription_id=UUID(r["subscription_id"]),
                amount_cents=r["amount_cents"],
                currency=r["currency"],
                period_start=r["period_start"],
                period_end=r["period_end"],
                status=r["status"],
                issued_at=r["issued_at"],
                paid_at=r.get("paid_at"),
            )
            for r in rows
        ]

    def save_invoice(self, invoice: PlatformInvoice) -> None:
        self._db.execute(
            """INSERT INTO platform_invoices
            (id, tenant_id, subscription_id, amount_cents, currency,
             period_start, period_end, status, issued_at, paid_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                str(invoice.id), str(invoice.tenant_id),
                str(invoice.subscription_id), invoice.amount_cents,
                invoice.currency, invoice.period_start, invoice.period_end,
                invoice.status, invoice.issued_at, invoice.paid_at,
            ),
        )

    def _to_entity(self, row) -> Subscription:
        return Subscription(
            id=UUID(row["id"]),
            tenant_id=UUID(row["tenant_id"]),
            plan=SubscriptionPlan(row["plan"]),
            status=SubscriptionStatus(row["status"]),
            billing_cycle=BillingCycle(row["billing_cycle"]),
            max_students=row["max_students"],
            max_users=row["max_users"],
            price_cents=row["price_cents"],
            currency=row["currency"],
            started_at=row["started_at"],
            expires_at=row.get("expires_at"),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )
''')

# --- Migration ---
write("src/infrastructure/persistence/migrations/versions/migration_048_platform_subscriptions.py", '''\
from sqlite3 import Connection


version = "048"


def upgrade(connection: Connection) -> None:
    connection.execute("""
        CREATE TABLE IF NOT EXISTS platform_subscriptions (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            plan TEXT NOT NULL DEFAULT 'FREE',
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            billing_cycle TEXT NOT NULL DEFAULT 'MONTHLY',
            max_students INTEGER NOT NULL DEFAULT 100,
            max_users INTEGER NOT NULL DEFAULT 20,
            price_cents INTEGER NOT NULL DEFAULT 0,
            currency TEXT NOT NULL DEFAULT 'XAF',
            started_at TEXT NOT NULL,
            expires_at TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (tenant_id) REFERENCES tenants(id)
        )
    """)
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_platform_subs_tenant "
        "ON platform_subscriptions(tenant_id)"
    )

    connection.execute("""
        CREATE TABLE IF NOT EXISTS platform_usage_metrics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tenant_id TEXT NOT NULL,
            student_count INTEGER NOT NULL DEFAULT 0,
            user_count INTEGER NOT NULL DEFAULT 0,
            ai_requests_month INTEGER NOT NULL DEFAULT 0,
            storage_mb REAL NOT NULL DEFAULT 0.0,
            collected_at TEXT NOT NULL,
            FOREIGN KEY (tenant_id) REFERENCES tenants(id)
        )
    """)
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_platform_usage_tenant "
        "ON platform_usage_metrics(tenant_id, collected_at)"
    )

    connection.execute("""
        CREATE TABLE IF NOT EXISTS platform_invoices (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            subscription_id TEXT NOT NULL,
            amount_cents INTEGER NOT NULL,
            currency TEXT NOT NULL DEFAULT 'XAF',
            period_start TEXT NOT NULL,
            period_end TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'DRAFT',
            issued_at TEXT NOT NULL,
            paid_at TEXT,
            FOREIGN KEY (tenant_id) REFERENCES tenants(id),
            FOREIGN KEY (subscription_id) REFERENCES platform_subscriptions(id)
        )
    """)
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_platform_inv_tenant "
        "ON platform_invoices(tenant_id, issued_at)"
    )
''')

# --- Presentation (Schemas) ---
write("src/presentation/api/schemas/platform.py", '''\
from pydantic import BaseModel


class CreateSubscriptionRequest(BaseModel):
    plan: str = "STARTER"
    billing_cycle: str = "MONTHLY"
    max_students: int = 100
    max_users: int = 20
    price_cents: int = 0
    currency: str = "XAF"


class SubscriptionResponse(BaseModel):
    id: str
    tenant_id: str
    plan: str
    status: str
    billing_cycle: str
    max_students: int
    max_users: int
    price_cents: int
    currency: str
    started_at: str
    created_at: str


class TenantUsageResponse(BaseModel):
    tenant_id: str
    tenant_name: str
    plan: str
    status: str
    student_count: int
    user_count: int
    price_cents: int
    currency: str


class PlatformDashboardResponse(BaseModel):
    total_tenants: int
    active_tenants: int
    suspended_tenants: int
    total_students: int
    total_revenue_cents: int
    tenants: list[TenantUsageResponse]
''')

# --- Presentation (Routes) ---
write("src/presentation/api/routes/platform.py", '''\
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from src.presentation.api.dependencies import get_jwt_service, get_membership_repository
from src.presentation.api.routes.auth import get_current_user_id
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
    user_id: UUID = Depends(get_current_user_id),
    memberships=Depends(get_membership_repository),
) -> UUID:
    """Vérifie que l'utilisateur est ADMIN (super-admin cross-tenant)."""
    all_memberships = memberships.list_by_user(user_id)
    roles = {m.role for m in all_memberships}
    if "ADMIN" not in roles and "DIRECTION" not in roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Accès réservé aux administrateurs de plateforme.",
        )
    return user_id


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


@router.post("/tenants/{tenant_id}/subscriptions", response_model=SubscriptionResponse, status_code=201)
async def create_subscription(
    tenant_id: UUID,
    body: CreateSubscriptionRequest,
    _user_id: UUID = Depends(_require_platform_admin),
    use_case: ManageSubscription = Depends(get_manage_subscription_use_case),
):
    sub = use_case.create(AppCreateSubRequest(
        tenant_id=tenant_id,
        plan=body.plan,
        billing_cycle=body.billing_cycle,
        max_students=body.max_students,
        max_users=body.max_users,
        price_cents=body.price_cents,
        currency=body.currency,
    ))
    return SubscriptionResponse(
        id=str(sub.id), tenant_id=str(sub.tenant_id),
        plan=sub.plan.value, status=sub.status.value,
        billing_cycle=sub.billing_cycle.value,
        max_students=sub.max_students, max_users=sub.max_users,
        price_cents=sub.price_cents, currency=sub.currency,
        started_at=sub.started_at, created_at=sub.created_at,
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
''')

# ============================================================================
# FEATURE #10: AI CERTIFICATE GENERATOR
# ============================================================================
print("\n━━━ FEATURE #10: AI Certificate Generator ━━━")

# --- Domain Layer ---
write("src/academic/domain/entities/certificate.py", '''\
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
''')

# --- Application Layer ---
write("src/academic/application/interfaces/certificate_repository.py", '''\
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
''')

write("src/academic/application/use_cases/generate_certificate.py", '''\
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
''')

write("src/academic/application/use_cases/verify_certificate.py", '''\
from dataclasses import dataclass
from uuid import UUID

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
''')

# --- Infrastructure ---
write("src/infrastructure/repositories/sqlite_certificate_repository.py", '''\
from uuid import UUID

from src.academic.application.interfaces.certificate_repository import CertificateRepository
from src.academic.domain.entities.certificate import (
    Certificate,
    CertificateStatus,
    CertificateType,
)
from src.infrastructure.persistence.database import SQLiteDatabase


class SQLiteCertificateRepository(CertificateRepository):
    def __init__(self, database: SQLiteDatabase):
        self._db = database

    def save(self, certificate: Certificate) -> None:
        self._db.execute(
            """INSERT OR REPLACE INTO certificates
            (id, tenant_id, student_id, certificate_type, status,
             generated_text, qr_verification_code, pdf_hash,
             generated_at, generated_by, academic_year, revoked_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                str(certificate.id), str(certificate.tenant_id),
                str(certificate.student_id), certificate.certificate_type.value,
                certificate.status.value, certificate.generated_text,
                certificate.qr_verification_code, certificate.pdf_hash,
                certificate.generated_at, str(certificate.generated_by),
                certificate.academic_year, certificate.revoked_at,
            ),
        )

    def get_by_id(self, certificate_id: UUID, tenant_id: UUID) -> Certificate | None:
        row = self._db.fetch_one(
            "SELECT * FROM certificates WHERE id = ? AND tenant_id = ?",
            (str(certificate_id), str(tenant_id)),
        )
        return self._to_entity(row) if row else None

    def get_by_qr_code(self, qr_code: str) -> Certificate | None:
        row = self._db.fetch_one(
            "SELECT * FROM certificates WHERE qr_verification_code = ?",
            (qr_code,),
        )
        return self._to_entity(row) if row else None

    def list_by_student(self, student_id: UUID, tenant_id: UUID) -> list[Certificate]:
        rows = self._db.fetch_all(
            "SELECT * FROM certificates WHERE student_id = ? AND tenant_id = ? ORDER BY generated_at DESC",
            (str(student_id), str(tenant_id)),
        )
        return [self._to_entity(r) for r in rows]

    def _to_entity(self, row) -> Certificate:
        return Certificate(
            id=UUID(row["id"]),
            tenant_id=UUID(row["tenant_id"]),
            student_id=UUID(row["student_id"]),
            certificate_type=CertificateType(row["certificate_type"]),
            status=CertificateStatus(row["status"]),
            generated_text=row["generated_text"],
            qr_verification_code=row["qr_verification_code"],
            pdf_hash=row["pdf_hash"],
            generated_at=row["generated_at"],
            generated_by=UUID(row["generated_by"]),
            academic_year=row["academic_year"],
            revoked_at=row.get("revoked_at"),
        )
''')

# --- Migration #49 ---
write("src/infrastructure/persistence/migrations/versions/migration_049_certificates.py", '''\
from sqlite3 import Connection


version = "049"


def upgrade(connection: Connection) -> None:
    connection.execute("""
        CREATE TABLE IF NOT EXISTS certificates (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            student_id TEXT NOT NULL,
            certificate_type TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'GENERATED',
            generated_text TEXT NOT NULL,
            qr_verification_code TEXT NOT NULL UNIQUE,
            pdf_hash TEXT NOT NULL,
            generated_at TEXT NOT NULL,
            generated_by TEXT NOT NULL,
            academic_year TEXT NOT NULL,
            revoked_at TEXT,
            FOREIGN KEY (tenant_id) REFERENCES tenants(id)
        )
    """)
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_certs_tenant_student "
        "ON certificates(tenant_id, student_id)"
    )
    connection.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_certs_qr "
        "ON certificates(qr_verification_code)"
    )
''')

# --- AI Service: add certificate text generation ---
# This will be patched into the existing service via edit_file later

# --- Certificate Routes ---
write("src/presentation/api/schemas/certificate.py", '''\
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
''')

write("src/presentation/api/routes/certificates.py", '''\
import os
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse

from src.presentation.api.dependencies import (
    get_jwt_service,
    get_membership_repository,
)
from src.presentation.api.routes.auth import get_current_user_id, get_tenant_context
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
    user_id: UUID = Depends(get_current_user_id),
    tenant_id: UUID = Depends(get_tenant_context),
    use_case: GenerateCertificate = Depends(get_generate_certificate_use_case),
):
    try:
        cert = use_case.execute(AppGenCertRequest(
            tenant_id=tenant_id,
            student_id=student_id,
            certificate_type=body.certificate_type,
            academic_year=body.academic_year,
            generated_by=user_id,
        ))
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
    tenant_id: UUID = Depends(get_tenant_context),
    repo=Depends(get_certificate_repository),
):
    cert = repo.get_by_id(certificate_id, tenant_id)
    if cert is None:
        raise HTTPException(status_code=404, detail="Certificat introuvable.")

    pdf_path = os.path.join("data", "certificates", str(tenant_id), f"{certificate_id}.pdf")
    if not os.path.exists(pdf_path):
        raise HTTPException(status_code=404, detail="Fichier PDF introuvable.")

    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=f"certificat_{cert.certificate_type.value}_{certificate_id}.pdf",
    )


@router.get("/certificates/verify/{qr_code}", response_model=CertificateVerificationResponse)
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
    tenant_id: UUID = Depends(get_tenant_context),
    repo=Depends(get_certificate_repository),
):
    certs = repo.list_by_student(student_id, tenant_id)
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
''')

# ============================================================================
# FEATURE #8: PWA OFFLINE-FIRST
# ============================================================================
print("\n━━━ FEATURE #8: PWA Offline-First ━━━")

# --- Backend Sync endpoint ---
write("src/presentation/api/routes/sync.py", '''\
from uuid import UUID

from fastapi import APIRouter, Depends

from src.presentation.api.routes.auth import get_tenant_context


router = APIRouter(prefix="/sync", tags=["sync"])


def get_sync_service():
    raise NotImplementedError("Wired via dependency override")


@router.get("/manifest")
async def get_sync_manifest(
    tenant_id: UUID = Depends(get_tenant_context),
    sync_service=Depends(get_sync_service),
):
    """Retourne les timestamps de dernière modification par type de ressource."""
    manifest = sync_service.get_manifest(tenant_id)
    return manifest


@router.post("/attendance/batch", status_code=201)
async def batch_sync_attendance(
    records: list[dict],
    tenant_id: UUID = Depends(get_tenant_context),
    sync_service=Depends(get_sync_service),
):
    """Reçoit un lot d'enregistrements de présence mis en cache hors-ligne."""
    result = sync_service.batch_sync_attendance(tenant_id, records)
    return result
''')

write("src/application/sync_service.py", '''\
from datetime import datetime, timezone
from uuid import UUID

from src.infrastructure.persistence.database import SQLiteDatabase


class SyncService:
    def __init__(self, database: SQLiteDatabase):
        self._db = database

    def get_manifest(self, tenant_id: UUID) -> dict:
        """Retourne les timestamps de dernière modification par ressource."""
        resources = {}

        # Students
        row = self._db.fetch_one(
            "SELECT MAX(created_at) as last_modified FROM students WHERE tenant_id = ?",
            (str(tenant_id),),
        )
        resources["students"] = {
            "last_modified": row["last_modified"] if row and row["last_modified"] else None,
        }

        # Attendance
        row = self._db.fetch_one(
            "SELECT MAX(recorded_at) as last_modified FROM attendance WHERE tenant_id = ?",
            (str(tenant_id),),
        )
        resources["attendance"] = {
            "last_modified": row["last_modified"] if row and row["last_modified"] else None,
        }

        return {
            "tenant_id": str(tenant_id),
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "resources": resources,
        }

    def batch_sync_attendance(self, tenant_id: UUID, records: list[dict]) -> dict:
        """Synchronise un lot de présences enregistrées hors-ligne."""
        synced = 0
        errors = []

        for record in records:
            try:
                self._db.execute(
                    """INSERT OR IGNORE INTO attendance
                    (id, tenant_id, student_id, class_id, academic_year_id,
                     period_id, date, status, recorded_at, recorded_by)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        record.get("id"), str(tenant_id),
                        record.get("student_id"), record.get("class_id"),
                        record.get("academic_year_id"), record.get("period_id"),
                        record.get("date"), record.get("status"),
                        record.get("recorded_at"), record.get("recorded_by"),
                    ),
                )
                synced += 1
            except Exception as e:
                errors.append({"record_id": record.get("id"), "error": str(e)})

        return {
            "synced": synced,
            "errors": errors,
            "total": len(records),
        }
''')

# --- Frontend Offline Store ---
write("frontend/src/shared/offline/offline-store.ts", '''\
const DB_NAME = "edunova-offline"
const DB_VERSION = 1

interface PendingRecord {
  id: string
  store: string
  data: Record<string, unknown>
  timestamp: number
  synced: boolean
}

function openDB(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, DB_VERSION)

    request.onupgradeneeded = () => {
      const db = request.result
      if (!db.objectStoreNames.contains("pending_sync")) {
        const store = db.createObjectStore("pending_sync", { keyPath: "id" })
        store.createIndex("by_synced", "synced")
        store.createIndex("by_store", "store")
      }
      if (!db.objectStoreNames.contains("cached_students")) {
        db.createObjectStore("cached_students", { keyPath: "id" })
      }
      if (!db.objectStoreNames.contains("cached_attendance")) {
        db.createObjectStore("cached_attendance", { keyPath: "id" })
      }
    }

    request.onsuccess = () => resolve(request.result)
    request.onerror = () => reject(request.error)
  })
}

export async function savePendingRecord(
  store: string,
  data: Record<string, unknown>,
): Promise<void> {
  const db = await openDB()
  const record: PendingRecord = {
    id: crypto.randomUUID(),
    store,
    data,
    timestamp: Date.now(),
    synced: false,
  }
  const tx = db.transaction("pending_sync", "readwrite")
  tx.objectStore("pending_sync").add(record)
  return new Promise((resolve, reject) => {
    tx.oncomplete = () => resolve()
    tx.onerror = () => reject(tx.error)
  })
}

export async function getPendingRecords(): Promise<PendingRecord[]> {
  const db = await openDB()
  const tx = db.transaction("pending_sync", "readonly")
  const index = tx.objectStore("pending_sync").index("by_synced")
  const request = index.getAll(false)
  return new Promise((resolve, reject) => {
    request.onsuccess = () => resolve(request.result)
    request.onerror = () => reject(request.error)
  })
}

export async function markAsSynced(ids: string[]): Promise<void> {
  const db = await openDB()
  const tx = db.transaction("pending_sync", "readwrite")
  const store = tx.objectStore("pending_sync")
  for (const id of ids) {
    const req = store.get(id)
    req.onsuccess = () => {
      const record = req.result
      if (record) {
        record.synced = true
        store.put(record)
      }
    }
  }
  return new Promise((resolve, reject) => {
    tx.oncomplete = () => resolve()
    tx.onerror = () => reject(tx.error)
  })
}

export async function getPendingCount(): Promise<number> {
  const records = await getPendingRecords()
  return records.length
}

export async function cacheStudents(
  students: Record<string, unknown>[],
): Promise<void> {
  const db = await openDB()
  const tx = db.transaction("cached_students", "readwrite")
  const store = tx.objectStore("cached_students")
  store.clear()
  for (const s of students) {
    store.add(s)
  }
  return new Promise((resolve, reject) => {
    tx.oncomplete = () => resolve()
    tx.onerror = () => reject(tx.error)
  })
}

export async function getCachedStudents(): Promise<Record<string, unknown>[]> {
  const db = await openDB()
  const tx = db.transaction("cached_students", "readonly")
  const request = tx.objectStore("cached_students").getAll()
  return new Promise((resolve, reject) => {
    request.onsuccess = () => resolve(request.result)
    request.onerror = () => reject(request.error)
  })
}
''')

write("frontend/src/shared/offline/sync-manager.ts", '''\
import { getPendingRecords, markAsSynced } from "./offline-store"
import { apiRequest } from "../api/client"

export type SyncStatus = "idle" | "syncing" | "error" | "success"

let currentStatus: SyncStatus = "idle"
const listeners: Set<(status: SyncStatus) => void> = new Set()

function notify(status: SyncStatus) {
  currentStatus = status
  listeners.forEach((fn) => fn(status))
}

export function onSyncStatusChange(fn: (status: SyncStatus) => void): () => void {
  listeners.add(fn)
  return () => listeners.delete(fn)
}

export function getSyncStatus(): SyncStatus {
  return currentStatus
}

export async function syncPendingRecords(): Promise<{ synced: number; errors: number }> {
  const pending = await getPendingRecords()
  if (pending.length === 0) {
    notify("idle")
    return { synced: 0, errors: 0 }
  }

  notify("syncing")
  let synced = 0
  let errors = 0

  // Group by store type
  const attendanceRecords = pending.filter((r) => r.store === "attendance")

  if (attendanceRecords.length > 0) {
    try {
      const response = await apiRequest("/sync/attendance/batch", {
        method: "POST",
        body: JSON.stringify(attendanceRecords.map((r) => r.data)),
      })
      if (response.ok) {
        const result = await response.json()
        synced += result.synced || 0
        errors += result.errors?.length || 0
        await markAsSynced(attendanceRecords.map((r) => r.id))
      } else {
        errors += attendanceRecords.length
      }
    } catch {
      errors += attendanceRecords.length
    }
  }

  notify(errors > 0 ? "error" : "success")
  return { synced, errors }
}

export function startPeriodicSync(intervalMs = 30000): () => void {
  const id = setInterval(() => {
    if (navigator.onLine) {
      syncPendingRecords()
    }
  }, intervalMs)
  return () => clearInterval(id)
}
''')

# --- Frontend connectivity hook ---
write("frontend/src/shared/hooks/useOnlineStatus.ts", '''\
import { useEffect, useState } from "react"

export function useOnlineStatus(): boolean {
  const [online, setOnline] = useState(navigator.onLine)

  useEffect(() => {
    const goOnline = () => setOnline(true)
    const goOffline = () => setOnline(false)
    window.addEventListener("online", goOnline)
    window.addEventListener("offline", goOffline)
    return () => {
      window.removeEventListener("online", goOnline)
      window.removeEventListener("offline", goOffline)
    }
  }, [])

  return online
}
''')

write("frontend/src/shared/hooks/usePendingSync.ts", '''\
import { useEffect, useState } from "react"
import { getPendingCount } from "../offline/offline-store"
import { onSyncStatusChange, type SyncStatus } from "../offline/sync-manager"

export function usePendingSync() {
  const [count, setCount] = useState(0)
  const [status, setStatus] = useState<SyncStatus>("idle")

  useEffect(() => {
    getPendingCount().then(setCount)
    const interval = setInterval(() => {
      getPendingCount().then(setCount)
    }, 5000)

    const unsub = onSyncStatusChange(setStatus)

    return () => {
      clearInterval(interval)
      unsub()
    }
  }, [])

  return { pendingCount: count, syncStatus: status }
}
''')

# --- Frontend Offline Indicator Component ---
write("frontend/src/shared/components/OfflineIndicator/OfflineIndicator.tsx", '''\
import { useOnlineStatus } from "../../hooks/useOnlineStatus"
import { usePendingSync } from "../../hooks/usePendingSync"
import styles from "./OfflineIndicator.module.css"

export function OfflineIndicator() {
  const online = useOnlineStatus()
  const { pendingCount, syncStatus } = usePendingSync()

  if (online && pendingCount === 0) return null

  return (
    <div className={styles.container} data-testid="offline-indicator">
      {!online && (
        <div className={styles.offlineBadge}>
          <span className={styles.dot} />
          Mode hors-ligne
        </div>
      )}
      {pendingCount > 0 && (
        <div className={styles.syncBadge} data-testid="pending-sync-badge">
          {syncStatus === "syncing" ? "⟳ " : ""}
          {pendingCount} en attente de synchronisation
        </div>
      )}
    </div>
  )
}
''')

write("frontend/src/shared/components/OfflineIndicator/OfflineIndicator.module.css", '''\
.container {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 4px 12px;
  font-size: 12px;
}

.offlineBadge {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  background: #fef3c7;
  color: #92400e;
  border-radius: 12px;
  font-weight: 600;
}

.dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #f59e0b;
  animation: pulse 2s infinite;
}

.syncBadge {
  padding: 4px 10px;
  background: #dbeafe;
  color: #1e40af;
  border-radius: 12px;
  font-weight: 500;
}

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.4; }
}
''')

# --- Frontend Certificate Service ---
write("frontend/src/features/certificates/certificate.service.ts", '''\
import { apiRequest } from "../../shared/api/client"

export interface CertificateResponse {
  id: string
  student_id: string
  certificate_type: string
  status: string
  qr_verification_code: string
  academic_year: string
  generated_at: string
}

export interface CertificateVerification {
  valid: boolean
  certificate_type: string | null
  student_name: string | null
  academic_year: string | null
  generated_at: string | null
  status: string | null
  message: string
}

export async function generateCertificate(
  studentId: string,
  certificateType: string,
  academicYear: string,
): Promise<CertificateResponse> {
  const res = await apiRequest(`/students/${studentId}/certificates`, {
    method: "POST",
    body: JSON.stringify({
      certificate_type: certificateType,
      academic_year: academicYear,
    }),
  })
  if (!res.ok) throw new Error("Échec de la génération du certificat")
  return res.json()
}

export async function listStudentCertificates(
  studentId: string,
): Promise<CertificateResponse[]> {
  const res = await apiRequest(`/students/${studentId}/certificates`)
  if (!res.ok) throw new Error("Échec du chargement des certificats")
  return res.json()
}

export async function verifyCertificate(
  qrCode: string,
): Promise<CertificateVerification> {
  const res = await apiRequest(`/certificates/verify/${qrCode}`)
  if (!res.ok) throw new Error("Échec de la vérification")
  return res.json()
}

export function getCertificatePdfUrl(certificateId: string): string {
  return `/certificates/${certificateId}/pdf`
}
''')

# --- Frontend Certificate Component ---
write("frontend/src/features/certificates/CertificateGeneratorPanel.tsx", '''\
import { useState } from "react"
import { generateCertificate, listStudentCertificates, type CertificateResponse } from "./certificate.service"
import styles from "./CertificateGeneratorPanel.module.css"

interface Props {
  studentId: string
}

const CERTIFICATE_TYPES = [
  { value: "SCHOOL_ENROLLMENT", label: "Attestation d\'inscription" },
  { value: "ATTENDANCE", label: "Attestation de fréquentation" },
  { value: "RESULTS_TRANSCRIPT", label: "Relevé de notes" },
  { value: "GOOD_CONDUCT", label: "Certificat de bonne conduite" },
]

export function CertificateGeneratorPanel({ studentId }: Props) {
  const [certType, setCertType] = useState("SCHOOL_ENROLLMENT")
  const [academicYear, setAcademicYear] = useState("2024-2025")
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<CertificateResponse | null>(null)
  const [certificates, setCertificates] = useState<CertificateResponse[]>([])
  const [error, setError] = useState("")
  const [showHistory, setShowHistory] = useState(false)

  async function handleGenerate() {
    setLoading(true)
    setError("")
    setResult(null)
    try {
      const cert = await generateCertificate(studentId, certType, academicYear)
      setResult(cert)
    } catch (e) {
      setError(e instanceof Error ? e.message : "Erreur inconnue")
    } finally {
      setLoading(false)
    }
  }

  async function handleLoadHistory() {
    try {
      const certs = await listStudentCertificates(studentId)
      setCertificates(certs)
      setShowHistory(true)
    } catch {
      setError("Impossible de charger l\'historique")
    }
  }

  return (
    <div className={styles.panel} data-testid="certificate-generator-panel">
      <h3 className={styles.title}>🎓 Génération de certificats IA</h3>

      <div className={styles.form}>
        <label className={styles.label}>
          Type de certificat
          <select
            value={certType}
            onChange={(e) => setCertType(e.target.value)}
            className={styles.select}
          >
            {CERTIFICATE_TYPES.map((t) => (
              <option key={t.value} value={t.value}>{t.label}</option>
            ))}
          </select>
        </label>

        <label className={styles.label}>
          Année académique
          <input
            type="text"
            value={academicYear}
            onChange={(e) => setAcademicYear(e.target.value)}
            className={styles.input}
            placeholder="2024-2025"
          />
        </label>

        <button
          onClick={handleGenerate}
          disabled={loading}
          className={styles.generateBtn}
          data-testid="generate-certificate-btn"
        >
          {loading ? "Génération en cours..." : "Générer le certificat"}
        </button>
      </div>

      {error && <div className={styles.error}>{error}</div>}

      {result && (
        <div className={styles.result} data-testid="certificate-result">
          <p>✅ Certificat généré avec succès</p>
          <p><strong>Type :</strong> {result.certificate_type}</p>
          <p><strong>QR Code :</strong> {result.qr_verification_code}</p>
          <a
            href={`/certificates/${result.id}/pdf`}
            target="_blank"
            rel="noopener noreferrer"
            className={styles.downloadLink}
          >
            📄 Télécharger le PDF
          </a>
        </div>
      )}

      <button onClick={handleLoadHistory} className={styles.historyBtn}>
        {showHistory ? "Masquer" : "Voir"} l\'historique
      </button>

      {showHistory && certificates.length > 0 && (
        <ul className={styles.historyList}>
          {certificates.map((c) => (
            <li key={c.id} className={styles.historyItem}>
              <span>{c.certificate_type}</span>
              <span>{c.academic_year}</span>
              <span>{c.generated_at.slice(0, 10)}</span>
              <a href={`/certificates/${c.id}/pdf`} target="_blank" rel="noopener noreferrer">
                PDF
              </a>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
''')

write("frontend/src/features/certificates/CertificateGeneratorPanel.module.css", '''\
.panel {
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  padding: 20px;
  margin-top: 16px;
}

.title {
  font-size: 16px;
  font-weight: 700;
  margin-bottom: 16px;
  color: #1a202c;
}

.form {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-bottom: 16px;
}

.label {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 13px;
  font-weight: 600;
  color: #4a5568;
}

.select, .input {
  padding: 8px 12px;
  border: 1px solid #cbd5e0;
  border-radius: 8px;
  font-size: 14px;
}

.generateBtn {
  padding: 10px 20px;
  background: #3182ce;
  color: white;
  border: none;
  border-radius: 8px;
  font-weight: 600;
  cursor: pointer;
}

.generateBtn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.error {
  color: #e53e3e;
  font-size: 13px;
  padding: 8px;
  background: #fff5f5;
  border-radius: 8px;
  margin-bottom: 12px;
}

.result {
  background: #f0fff4;
  border: 1px solid #c6f6d5;
  border-radius: 8px;
  padding: 12px;
  margin-bottom: 12px;
}

.downloadLink {
  color: #2b6cb0;
  font-weight: 600;
  text-decoration: none;
}

.historyBtn {
  padding: 6px 14px;
  background: #edf2f7;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  font-size: 13px;
  cursor: pointer;
}

.historyList {
  list-style: none;
  padding: 0;
  margin-top: 12px;
}

.historyItem {
  display: flex;
  justify-content: space-between;
  padding: 8px 0;
  border-bottom: 1px solid #edf2f7;
  font-size: 13px;
}
''')

# --- Frontend Platform Dashboard ---
write("frontend/src/features/platform/platform.service.ts", '''\
import { apiRequest } from "../../shared/api/client"

export interface TenantUsage {
  tenant_id: string
  tenant_name: string
  plan: string
  status: string
  student_count: number
  user_count: number
  price_cents: number
  currency: string
}

export interface PlatformDashboard {
  total_tenants: number
  active_tenants: number
  suspended_tenants: number
  total_students: number
  total_revenue_cents: number
  tenants: TenantUsage[]
}

export async function fetchPlatformDashboard(): Promise<PlatformDashboard> {
  const res = await apiRequest("/platform/dashboard")
  if (!res.ok) throw new Error("Échec du chargement du dashboard plateforme")
  return res.json()
}

export async function suspendTenant(tenantId: string): Promise<void> {
  const res = await apiRequest(`/platform/tenants/${tenantId}/suspend`, { method: "POST" })
  if (!res.ok) throw new Error("Échec de la suspension du tenant")
}

export async function activateTenant(tenantId: string): Promise<void> {
  const res = await apiRequest(`/platform/tenants/${tenantId}/activate`, { method: "POST" })
  if (!res.ok) throw new Error("Échec de l\'activation du tenant")
}
''')

write("frontend/src/features/platform/PlatformDashboardPage.tsx", '''\
import { useEffect, useState } from "react"
import {
  fetchPlatformDashboard,
  suspendTenant,
  activateTenant,
  type PlatformDashboard,
} from "./platform.service"
import styles from "./PlatformDashboardPage.module.css"

export default function PlatformDashboardPage() {
  const [dashboard, setDashboard] = useState<PlatformDashboard | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")

  useEffect(() => {
    fetchPlatformDashboard()
      .then(setDashboard)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false))
  }, [])

  async function handleSuspend(tenantId: string) {
    try {
      await suspendTenant(tenantId)
      const updated = await fetchPlatformDashboard()
      setDashboard(updated)
    } catch (e) {
      setError(e instanceof Error ? e.message : "Erreur")
    }
  }

  async function handleActivate(tenantId: string) {
    try {
      await activateTenant(tenantId)
      const updated = await fetchPlatformDashboard()
      setDashboard(updated)
    } catch (e) {
      setError(e instanceof Error ? e.message : "Erreur")
    }
  }

  if (loading) return <div>Chargement du cockpit SaaS...</div>
  if (error) return <div className={styles.error}>{error}</div>
  if (!dashboard) return null

  return (
    <div className={styles.page} data-testid="platform-dashboard">
      <h1 className={styles.title}>🏢 Cockpit Super-Admin SaaS</h1>

      <div className={styles.statsGrid}>
        <div className={styles.statCard}>
          <span className={styles.statValue}>{dashboard.total_tenants}</span>
          <span className={styles.statLabel}>Établissements</span>
        </div>
        <div className={styles.statCard}>
          <span className={styles.statValue}>{dashboard.active_tenants}</span>
          <span className={styles.statLabel}>Actifs</span>
        </div>
        <div className={styles.statCard}>
          <span className={styles.statValue}>{dashboard.suspended_tenants}</span>
          <span className={styles.statLabel}>Suspendus</span>
        </div>
        <div className={styles.statCard}>
          <span className={styles.statValue}>{dashboard.total_students}</span>
          <span className={styles.statLabel}>Élèves total</span>
        </div>
        <div className={styles.statCard}>
          <span className={styles.statValue}>
            {(dashboard.total_revenue_cents / 100).toLocaleString("fr-FR")} {dashboard.tenants[0]?.currency || "XAF"}
          </span>
          <span className={styles.statLabel}>Revenu mensuel</span>
        </div>
      </div>

      <h2 className={styles.subtitle}>Établissements abonnés</h2>
      <table className={styles.table}>
        <thead>
          <tr>
            <th>Établissement</th>
            <th>Plan</th>
            <th>Statut</th>
            <th>Élèves</th>
            <th>Utilisateurs</th>
            <th>Prix</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          {dashboard.tenants.map((t) => (
            <tr key={t.tenant_id}>
              <td>{t.tenant_name}</td>
              <td><span className={styles.planBadge}>{t.plan}</span></td>
              <td>
                <span className={t.status === "ACTIVE" ? styles.activeBadge : styles.suspendedBadge}>
                  {t.status}
                </span>
              </td>
              <td>{t.student_count}</td>
              <td>{t.user_count}</td>
              <td>{(t.price_cents / 100).toLocaleString("fr-FR")} {t.currency}</td>
              <td>
                {t.status === "ACTIVE" ? (
                  <button onClick={() => handleSuspend(t.tenant_id)} className={styles.suspendBtn}>
                    Suspendre
                  </button>
                ) : (
                  <button onClick={() => handleActivate(t.tenant_id)} className={styles.activateBtn}>
                    Activer
                  </button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
''')

write("frontend/src/features/platform/PlatformDashboardPage.module.css", '''\
.page { padding: 24px; }
.title { font-size: 24px; font-weight: 700; margin-bottom: 24px; }
.subtitle { font-size: 18px; font-weight: 600; margin: 24px 0 16px; }
.error { color: #e53e3e; padding: 12px; background: #fff5f5; border-radius: 8px; }

.statsGrid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 16px;
  margin-bottom: 24px;
}

.statCard {
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  padding: 20px;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.statValue { font-size: 28px; font-weight: 700; color: #2d3748; }
.statLabel { font-size: 13px; color: #718096; margin-top: 4px; }

.table {
  width: 100%;
  border-collapse: collapse;
  background: white;
  border-radius: 12px;
  overflow: hidden;
  border: 1px solid #e2e8f0;
}

.table th, .table td {
  padding: 12px 16px;
  text-align: left;
  border-bottom: 1px solid #edf2f7;
  font-size: 14px;
}

.table th {
  background: #f7fafc;
  font-weight: 600;
  color: #4a5568;
}

.planBadge {
  padding: 2px 8px;
  background: #ebf8ff;
  color: #2b6cb0;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 600;
}

.activeBadge {
  padding: 2px 8px;
  background: #f0fff4;
  color: #276749;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 600;
}

.suspendedBadge {
  padding: 2px 8px;
  background: #fff5f5;
  color: #c53030;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 600;
}

.suspendBtn {
  padding: 4px 12px;
  background: #fed7d7;
  color: #c53030;
  border: none;
  border-radius: 6px;
  cursor: pointer;
  font-size: 12px;
  font-weight: 600;
}

.activateBtn {
  padding: 4px 12px;
  background: #c6f6d5;
  color: #276749;
  border: none;
  border-radius: 6px;
  cursor: pointer;
  font-size: 12px;
  font-weight: 600;
}
''')

# --- Enhanced Service Worker ---
# Will be done via edit_file on the existing sw.js

print("\n━━━ ALL FILES CREATED ━━━")
