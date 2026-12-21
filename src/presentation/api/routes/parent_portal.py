from uuid import UUID
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Response, status

from src.academic.application.interfaces.report_card_renderer import ReportCardRenderer

from src.academic.application.use_cases.get_student_report_card import GetStudentReportCard
from src.academic.application.use_cases.list_student_attendance import ListStudentAttendance
from src.academic.application.use_cases.list_academic_periods import ListAcademicPeriods
from src.academic.application.use_cases.list_student_report_cards import ListStudentReportCards
from src.identity.application.dto.authenticated_user import AuthenticatedUser
from src.identity.application.interfaces.parent_student_link_repository import (
    ParentStudentLinkRepository,
)
from src.identity.application.use_cases.link_parent_student import LinkParentStudent
from src.identity.application.use_cases.list_parent_children import ListParentChildren
from src.infrastructure.repositories.sqlite_guardian_account_invitation_repository import (
    SQLiteGuardianAccountInvitationRepository,
)
from src.presentation.api.schemas.guardian_account_invitation import (
    GuardianAccountInvitationAcceptRequest,
    GuardianAccountLinkResponse,
)
from src.billing.application.service import BillingService
from src.presentation.api.dependencies import (
    get_container,
    get_billing_service,
    get_list_student_attendance_use_case,
    get_list_academic_periods_use_case,
    get_link_parent_student_use_case,
    get_list_parent_children_use_case,
    get_list_student_report_cards_use_case,
    get_parent_student_link_repository,
    get_report_card_renderer,
    get_student_report_card_use_case,
)
from src.presentation.api.dependencies.auth import (
    get_current_user,
    get_tenant_context,
    require_role,
)
from src.presentation.api.schemas.parent_portal import (
    LinkParentStudentRequest,
    ParentAcademicPeriodResponse,
    ParentChildAttendanceResponse,
    ParentChildBillingResponse,
    ParentChildResponse,
    ParentStudentLinkResponse,
)
from src.presentation.api.schemas.report_card import ReportCardResponse
from src.presentation.api.schemas.student import StudentSummaryResponse
from src.shared.application.context.tenant_context import TenantContext


router = APIRouter(tags=["Parent Portal"])
_admin_or_direction = [Depends(require_role("ADMIN", "DIRECTION"))]
_parent_only = [Depends(require_role("PARENT"))]


def _report_card_response(rc) -> ReportCardResponse:
    return ReportCardResponse(
        id=rc.id,
        student_id=rc.student_id,
        academic_period_id=rc.academic_period_id,
        deliberation_id=rc.deliberation_id,
        deliberation_version=rc.deliberation_version,
        record_version=rc.record_version,
        report_version=rc.report_version,
        status=rc.status.value,
        snapshot=rc.snapshot,
        snapshot_hash=rc.snapshot_hash,
        created_at=rc.created_at,
        issued_at=rc.issued_at,
    )


@router.post(
    "/parent-links",
    response_model=ParentStudentLinkResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=_admin_or_direction,
)
def link_parent_student(
    data: LinkParentStudentRequest,
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    use_case: LinkParentStudent = Depends(get_link_parent_student_use_case),
):
    try:
        link = use_case.execute(
            tenant_id=tenant.tenant_id,
            parent_user_id=data.parent_user_id,
            student_id=data.student_id,
            relationship_type=data.relationship_type,
            actor_id=current_user.id,
        )
        return ParentStudentLinkResponse(
            tenant_id=link.tenant_id,
            parent_user_id=link.parent_user_id,
            student_id=link.student_id,
            relationship_type=link.relationship_type.value,
            created_by=link.created_by,
            created_at=link.created_at,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get(
    "/parent-portal/students",
    response_model=list[ParentChildResponse],
    dependencies=_parent_only,
)
def list_parent_children(
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    use_case: ListParentChildren = Depends(get_list_parent_children_use_case),
):
    children = use_case.execute(tenant.tenant_id, current_user.id)
    return [
        ParentChildResponse(
            student=StudentSummaryResponse(
                id=c.student.id,
                first_name=c.student.first_name,
                last_name=c.student.last_name,
                email=c.student.email,
                registration_number=c.student.registration_number,
                active=c.student.active,
            ),
            relationship_type=c.relationship_type.value,
        )
        for c in children
    ]


@router.get(
    "/parent-portal/students/{student_id}/report-cards",
    response_model=list[ReportCardResponse],
    dependencies=_parent_only,
)
def list_child_report_cards(
    student_id: UUID,
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    link_repo: ParentStudentLinkRepository = Depends(get_parent_student_link_repository),
    cards_use_case: ListStudentReportCards = Depends(get_list_student_report_cards_use_case),
):
    # PAR-REL-06 : Vérification stricte du rattachement
    if not link_repo.is_parent_of(tenant.tenant_id, current_user.id, student_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acces refuse : cet eleve n est pas associe a votre compte parent.",
        )

    # Bulletins officiellement publiés (ISSUED) uniquement
    cards = cards_use_case.execute(tenant.tenant_id, student_id)
    return [_report_card_response(c) for c in cards]


@router.get(
    "/parent-portal/students/{student_id}/report-cards/{report_card_id}/pdf",
    dependencies=_parent_only,
)
def download_child_report_card_pdf(
    student_id: UUID,
    report_card_id: UUID,
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    link_repo: ParentStudentLinkRepository = Depends(get_parent_student_link_repository),
    get_card_use_case: GetStudentReportCard = Depends(get_student_report_card_use_case),
    renderer: ReportCardRenderer = Depends(get_report_card_renderer),
):
    if not link_repo.is_parent_of(tenant.tenant_id, current_user.id, student_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acces refuse : cet eleve n est pas associe a votre compte parent.",
        )

    try:
        report_card = get_card_use_case.execute(report_card_id, tenant.tenant_id, student_id)
        content = renderer.render(report_card)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Bulletin introuvable.") from exc

    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="bulletin-{report_card.id}.pdf"'},
    )


@router.get(
    "/parent-portal/students/{student_id}/periods",
    response_model=list[ParentAcademicPeriodResponse],
    dependencies=_parent_only,
)
def list_child_academic_periods(
    student_id: UUID,
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    link_repo: ParentStudentLinkRepository = Depends(get_parent_student_link_repository),
    periods: ListAcademicPeriods = Depends(get_list_academic_periods_use_case),
):
    """Périodes de l'établissement pour le relevé de présence d'un enfant associé."""
    if not link_repo.is_parent_of(tenant.tenant_id, current_user.id, student_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acces refuse : cet eleve n est pas associe a votre compte parent.",
        )
    return [
        {
            "id": period.id,
            "name": period.name,
            "start_date": period.start_date,
            "end_date": period.end_date,
        }
        for period in sorted(
            periods.execute(tenant.tenant_id),
            key=lambda item: item.start_date,
            reverse=True,
        )
        if getattr(period.status, "value", period.status) != "DRAFT"
    ]


@router.get(
    "/parent-portal/students/{student_id}/attendance",
    response_model=list[ParentChildAttendanceResponse],
    dependencies=_parent_only,
)
def list_child_attendance(
    student_id: UUID,
    academic_period_id: UUID,
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    link_repo: ParentStudentLinkRepository = Depends(get_parent_student_link_repository),
    attendance_use_case: ListStudentAttendance = Depends(get_list_student_attendance_use_case),
):
    """Presences de l'enfant (RB-PORT-001) — rattachement verifie."""
    if not link_repo.is_parent_of(tenant.tenant_id, current_user.id, student_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acces refuse : cet eleve n est pas associe a votre compte parent.",
        )
    records = attendance_use_case.execute(tenant.tenant_id, student_id, academic_period_id)
    return [
        ParentChildAttendanceResponse(
            id=record.id,
            attendance_date=record.attendance_date,
            status=record.status.value,
            justified=record.justified,
        )
        for record in records
    ]


@router.get(
    "/parent-portal/students/{student_id}/billing/summary",
    response_model=ParentChildBillingResponse,
    dependencies=_parent_only,
)
def get_child_billing_summary(
    student_id: UUID,
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    link_repo: ParentStudentLinkRepository = Depends(get_parent_student_link_repository),
    billing: BillingService = Depends(get_billing_service),
):
    """Situation financiere de l'enfant (RB-PORT-001) — rattachement verifie."""
    if not link_repo.is_parent_of(tenant.tenant_id, current_user.id, student_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acces refuse : cet eleve n est pas associe a votre compte parent.",
        )
    try:
        billing.summary(tenant.tenant_id, student_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    items = billing.list_finance_items(tenant.tenant_id, student_id=student_id)
    totals: dict[str, dict[str, Decimal]] = {}
    for item in items:
        bucket = totals.setdefault(item["currency"], {"charged": Decimal("0"), "paid": Decimal("0"), "remaining": Decimal("0")})
        bucket["charged"] += Decimal(item["amount_due"])
        bucket["paid"] += Decimal(item["amount_paid"])
        bucket["remaining"] += Decimal(item["amount_remaining"])
    return ParentChildBillingResponse(
        balances=[
            {
                "currency": currency,
                "total_charged": str(values["charged"]),
                "total_paid": str(values["paid"]),
                "outstanding": str(values["remaining"]),
            }
            for currency, values in totals.items()
        ],
        items=items,
    )


@router.post(
    "/parent-portal/guardian-invitations/accept",
    response_model=GuardianAccountLinkResponse,
    dependencies=_parent_only,
)
def accept_guardian_account_invitation(
    data: GuardianAccountInvitationAcceptRequest,
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    container=Depends(get_container),
):
    repository = SQLiteGuardianAccountInvitationRepository(container._database)
    try:
        result = repository.consume(tenant.tenant_id, data.token, current_user.id)
        return GuardianAccountLinkResponse(
            student_id=result["student_id"],
            relationship_type=result["relationship_type"],
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
