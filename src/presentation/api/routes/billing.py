from datetime import date
from uuid import UUID

from fpdf import FPDF
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from src.billing.application.service import BillingService
from src.presentation.api.dependencies import get_billing_service, get_container
from src.presentation.api.dependencies.auth import (
    get_active_membership_role,
    get_current_user,
    get_tenant_context,
    require_finance_entry_role,
    require_finance_manager_role,
    require_finance_role,
    require_role,
)
from src.presentation.api.schemas.billing import (
    ArrearItemResponse,
    ArrearListResponse,
    BillingSummaryResponse,
    CurrencyBalanceResponse,
    ChargeCloseRequest,
    ChargeCreateRequest,
    ChargeResponse,
    PaymentCreateRequest,
    PaymentListResponse,
    PaymentResponse,
    CounterEntryResponse,
    PaymentCorrectionRequest,
    FeeTypeCreateRequest,
    FeeTypeResponse,
    FeeAssignmentRequest,
    FeeAssignmentResponse,
    ClassFeeAssignmentRequest,
    ClassFeeAssignmentResponse,
    FeeExemptionRequest,
    FeeExemptionResponse,
    FeeReportItemResponse,
    CreateArrearReminderRequest,
    ArrearReminderResponse,
)
from src.shared.application.context.tenant_context import TenantContext
from src.identity.application.dto.authenticated_user import AuthenticatedUser
from src.infrastructure.repositories.sqlite_school_profile_repository import SQLiteSchoolProfileRepository
from src.infrastructure.rendering.pdf_branding import add_school_logo


router = APIRouter(prefix="/billing", tags=["Billing"])
_finance = [Depends(require_finance_role())]
_finance_entry = [Depends(require_finance_entry_role())]


def _charge_response(charge) -> ChargeResponse:
    return ChargeResponse(id=charge.id, student_id=charge.student_id, description=charge.description,
                          amount=charge.amount.amount, currency=charge.amount.currency,
                          due_date=charge.due_date, status=charge.status)


def _payment_response(payment) -> PaymentResponse:
    receipt_status = getattr(payment.receipt_status, "value", payment.receipt_status)
    if receipt_status == "AMENDED":
        receipt_status = "REVERSED"
    return PaymentResponse(id=payment.id, charge_id=payment.charge_id, student_id=payment.student_id,
                           amount=payment.amount.amount, currency=payment.amount.currency,
                           idempotency_key=payment.idempotency_key, status=payment.status,
                           recorded_by=payment.recorded_by, recorded_at=payment.recorded_at,
                           receipt_number=payment.receipt_number, receipt_status=receipt_status,
                           payment_method=getattr(payment, "payment_method", "UNSPECIFIED"))


def _fee_type_response(item) -> FeeTypeResponse:
    status_value = getattr(item.status, "value", item.status)
    status_value = {"ACTIVE": "PUBLISHED", "SUPERSEDED": "ARCHIVED"}.get(
        status_value, status_value
    )
    return FeeTypeResponse(id=item.id, name=item.name, description=item.description, category=item.category,
                           amount=item.amount.amount, currency=item.amount.currency,
                           academic_period_id=item.academic_period_id, target_class_id=item.target_class_id, applicability=item.applicability,
                           due_date=item.due_date, status=status_value, version=item.version, created_by=item.created_by,
                           created_at=item.created_at, updated_at=item.updated_at)


def _fee_assignment_response(item) -> FeeAssignmentResponse:
    return FeeAssignmentResponse(id=item.id, fee_type_id=item.fee_type_id, fee_type_version=item.fee_type_version,
                                 student_id=item.student_id, academic_period_id=item.academic_period_id, snapshot_class_id=item.snapshot_class_id,
                                 charge_id=item.charge_id, amount=item.amount.amount, currency=item.amount.currency,
                                 created_by=item.created_by, created_at=item.created_at)


@router.post("/charges", response_model=ChargeResponse, status_code=status.HTTP_201_CREATED, dependencies=_finance_entry)
def create_charge(data: ChargeCreateRequest, service: BillingService = Depends(get_billing_service), tenant: TenantContext = Depends(get_tenant_context)):
    try:
        return _charge_response(service.create_charge(tenant.tenant_id, data.student_id, data.description, data.amount, data.currency, data.due_date))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Eleve introuvable dans cet etablissement.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/charges/{charge_id}/cancel",
    response_model=ChargeResponse,
    dependencies=[Depends(require_role("ADMIN", "DIRECTION"))],
)
def cancel_charge(
    charge_id: UUID,
    data: ChargeCloseRequest,
    service: BillingService = Depends(get_billing_service),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    actor_role: str = Depends(get_active_membership_role),
) -> ChargeResponse:
    try:
        return _charge_response(
            service.cancel_charge(
                tenant.tenant_id, charge_id, data.reason, current_user.id, actor_role
            )
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post(
    "/charges/{charge_id}/write-off",
    response_model=ChargeResponse,
    dependencies=[Depends(require_role("ADMIN", "DIRECTION"))],
)
def write_off_charge(
    charge_id: UUID,
    data: ChargeCloseRequest,
    service: BillingService = Depends(get_billing_service),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    actor_role: str = Depends(get_active_membership_role),
) -> ChargeResponse:
    try:
        return _charge_response(
            service.write_off_charge(
                tenant.tenant_id, charge_id, data.reason, current_user.id, actor_role
            )
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/payments", response_model=PaymentResponse, dependencies=_finance)
def record_payment(data: PaymentCreateRequest, service: BillingService = Depends(get_billing_service), tenant: TenantContext = Depends(get_tenant_context), current_user: AuthenticatedUser = Depends(get_current_user), actor_role: str = Depends(get_active_membership_role)):
    try:
        return _payment_response(service.record_payment(
            tenant.tenant_id, data.charge_id, data.amount, data.currency,
            data.idempotency_key, current_user.id, actor_role, data.payment_method
        ))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Frais introuvables dans cet etablissement.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=409 if "idempotence" in str(exc) or "solde" in str(exc) or "devise" in str(exc) else 400, detail=str(exc)) from exc


@router.get("/payments", response_model=PaymentListResponse, dependencies=_finance)
def list_payments(
    student_id: UUID | None = Query(default=None),
    class_id: UUID | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status", max_length=40),
    recorded_from: date | None = Query(default=None),
    recorded_to: date | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    service: BillingService = Depends(get_billing_service),
    tenant: TenantContext = Depends(get_tenant_context),
) -> PaymentListResponse:
    try:
        page = service.list_payments(
            tenant.tenant_id,
            student_id=student_id,
            class_id=class_id,
            status=status_filter,
            recorded_from=recorded_from,
            recorded_to=recorded_to,
            limit=limit,
            offset=offset,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Eleve introuvable dans cet etablissement.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return PaymentListResponse(
        items=[_payment_response(item) for item in page.items],
        total=page.total,
        limit=page.limit,
        offset=page.offset,
    )


@router.get("/arrears", response_model=ArrearListResponse, dependencies=_finance)
def list_arrears(
    student_id: UUID | None = Query(default=None),
    class_id: UUID | None = Query(default=None),
    as_of: date | None = Query(default=None),
    overdue_only: bool = Query(default=True),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    service: BillingService = Depends(get_billing_service),
    tenant: TenantContext = Depends(get_tenant_context),
) -> ArrearListResponse:
    try:
        page = service.list_arrears(
            tenant.tenant_id,
            student_id=student_id,
            class_id=class_id,
            as_of=as_of,
            overdue_only=overdue_only,
            limit=limit,
            offset=offset,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Eleve introuvable dans cet etablissement.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ArrearListResponse(
        items=[
            ArrearItemResponse(
                charge_id=item.charge_id,
                student_id=item.student_id,
                description=item.description,
                currency=item.currency,
                amount_due=item.amount_due,
                amount_paid=item.amount_paid,
                amount_remaining=item.amount_remaining,
                due_date=item.due_date,
                charge_status=item.charge_status,
                overdue=item.overdue,
                class_id=item.class_id,
            )
            for item in page.items
        ],
        total=page.total,
        limit=page.limit,
        offset=page.offset,
    )


@router.get("/students/{student_id}/summary", response_model=BillingSummaryResponse, dependencies=_finance)
def get_billing_summary(student_id: UUID, service: BillingService = Depends(get_billing_service), tenant: TenantContext = Depends(get_tenant_context)):
    try:
        summary = service.summary(tenant.tenant_id, student_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Eleve introuvable dans cet etablissement.") from exc
    balances = service.calculate_balances(summary)
    return BillingSummaryResponse(
        charges=[_charge_response(item) for item in summary.charges],
        payments=[_payment_response(item) for item in summary.payments],
        balances=[
            CurrencyBalanceResponse(
                currency=item.currency,
                total_charged=item.total_charged,
                total_paid=item.total_paid,
                total_waived=item.total_waived,
                outstanding=item.outstanding,
            )
            for item in balances
        ],
        items=[FeeReportItemResponse(**item) for item in service.list_finance_items(
            tenant.tenant_id, student_id=student_id
        )],
    )


@router.get("/fee-types", response_model=list[FeeTypeResponse], dependencies=_finance)
def list_fee_types(service: BillingService = Depends(get_billing_service), tenant: TenantContext = Depends(get_tenant_context)):
    return [_fee_type_response(item) for item in service.list_fee_types(tenant.tenant_id)]


@router.post("/fee-types", response_model=FeeTypeResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_finance_manager_role())])
def create_fee_type(data: FeeTypeCreateRequest, service: BillingService = Depends(get_billing_service), tenant: TenantContext = Depends(get_tenant_context), current_user: AuthenticatedUser = Depends(get_current_user)):
    try:
        item = service.create_fee_type(tenant.tenant_id, data.name, data.description, data.category, data.amount, data.currency, data.academic_period_id, data.applicability, current_user.id, data.target_class_id, data.due_date)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _fee_type_response(item)


@router.post("/fee-types/{fee_type_id}/publish", response_model=FeeTypeResponse, dependencies=[Depends(require_finance_manager_role())])
def publish_fee_type(fee_type_id: UUID, service: BillingService = Depends(get_billing_service), tenant: TenantContext = Depends(get_tenant_context), current_user: AuthenticatedUser = Depends(get_current_user), actor_role: str = Depends(get_active_membership_role)):
    try:
        return _fee_type_response(service.change_fee_type_status(
            tenant.tenant_id, fee_type_id, "PUBLISHED", current_user.id,
            actor_role
        ))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Type de frais introuvable dans cet etablissement.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/fee-types/{fee_type_id}/archive", response_model=FeeTypeResponse, dependencies=[Depends(require_finance_manager_role())])
def archive_fee_type(fee_type_id: UUID, service: BillingService = Depends(get_billing_service), tenant: TenantContext = Depends(get_tenant_context), current_user: AuthenticatedUser = Depends(get_current_user), actor_role: str = Depends(get_active_membership_role)):
    try:
        return _fee_type_response(service.change_fee_type_status(
            tenant.tenant_id, fee_type_id, "ARCHIVED", current_user.id,
            actor_role
        ))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Type de frais introuvable dans cet etablissement.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/fee-types/{fee_type_id}/assign", response_model=FeeAssignmentResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_finance_manager_role())])
def assign_fee_type(fee_type_id: UUID, data: FeeAssignmentRequest, service: BillingService = Depends(get_billing_service), tenant: TenantContext = Depends(get_tenant_context), current_user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return _fee_assignment_response(service.assign_fee_type(tenant.tenant_id, fee_type_id, data.student_id, data.academic_period_id, current_user.id))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc




@router.post(
    "/fee-types/{fee_type_id}/assign-class",
    response_model=ClassFeeAssignmentResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_finance_manager_role())],
)
def assign_fee_type_to_class(
    fee_type_id: UUID,
    data: ClassFeeAssignmentRequest,
    service: BillingService = Depends(get_billing_service),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        result = service.assign_fee_type_to_class(
            tenant.tenant_id,
            fee_type_id,
            data.class_id,
            data.academic_period_id,
            current_user.id,
        )
        return ClassFeeAssignmentResponse(
            fee_type_id=result.fee_type_id,
            class_id=result.class_id,
            academic_period_id=result.academic_period_id,
            total_eligible_students=result.total_eligible_students,
            assigned_count=result.assigned_count,
            already_assigned_count=result.already_assigned_count,
            assignments=[_fee_assignment_response(item) for item in result.assignments],
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409 if "publie" in str(exc) or "cible" in str(exc) else 400, detail=str(exc)) from exc


@router.post(
    "/charges/{charge_id}/exemptions",
    response_model=FeeExemptionResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_finance_manager_role())],
)
def exempt_charge(
    charge_id: UUID,
    data: FeeExemptionRequest,
    service: BillingService = Depends(get_billing_service),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        row = service.grant_fee_exemption(tenant.tenant_id, charge_id, data.reason, current_user.id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return FeeExemptionResponse(
        id=row["id"], tenant_id=row["tenant_id"], charge_id=row["charge_id"],
        amount=row["amount"], reason=row["reason"], granted_by=row["granted_by"],
        granted_at=row["granted_at"],
    )


@router.post(
    "/exemptions/{exemption_id}/revoke",
    dependencies=[Depends(require_finance_manager_role())],
)
def revoke_charge_exemption(
    exemption_id: UUID,
    data: FeeExemptionRequest,
    service: BillingService = Depends(get_billing_service),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        service.reverse_fee_exemption(tenant.tenant_id, exemption_id, data.reason, current_user.id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"status": "REVOKED"}


def _pdf_text(value: object, max_chars: int = 64) -> str:
    text = str(value or "—").replace("\n", " ").replace("\r", " ")
    text = text.encode("latin-1", "replace").decode("latin-1")
    return text[:max_chars]


@router.get("/report.pdf", dependencies=_finance)
def download_fee_report(
    academic_year_id: UUID | None = Query(default=None),
    academic_period_id: UUID | None = Query(default=None),
    class_id: UUID | None = Query(default=None),
    fee_type_id: UUID | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    currency: str | None = Query(default=None, pattern="^(USD|CDF)$"),
    registration_number: str | None = Query(default=None, max_length=80),
    service: BillingService = Depends(get_billing_service),
    tenant: TenantContext = Depends(get_tenant_context),
    container=Depends(get_container),
):
    try:
        items = service.list_finance_items(
            tenant.tenant_id,
            academic_year_id=academic_year_id,
            academic_period_id=academic_period_id,
            class_id=class_id,
            fee_type_id=fee_type_id,
            status=status_filter,
            currency=currency,
            registration_number=registration_number,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    profile = SQLiteSchoolProfileRepository(container._database).find_by_tenant(tenant.tenant_id)
    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_margins(7, 7, 7)
    pdf.set_auto_page_break(auto=True, margin=9)
    pdf.add_page()
    has_logo = add_school_logo(pdf, profile.logo_url if profile else None, x=7, y=7, width=18)
    text_x = 29 if has_logo else 7
    pdf.set_font("Helvetica", "B", 14)
    pdf.set_xy(text_x, 7)
    pdf.cell(0, 8, _pdf_text(profile.display_name if profile else "EduNova"))
    pdf.set_font("Helvetica", size=8)
    pdf.set_xy(text_x, 15)
    pdf.cell(0, 5, _pdf_text(f"ID établissement : {tenant.tenant_id}"))
    pdf.set_xy(text_x, 20)
    pdf.cell(0, 5, _pdf_text(f"État des frais scolaires — {date.today().isoformat()}"))
    pdf.set_y(25)
    pdf.ln(3)

    columns = [
        ("Matricule", 20), ("Élève", 32), ("Classe", 24), ("Frais", 28),
        ("Année", 22), ("Période", 21), ("Devise", 11), ("Dû", 18),
        ("Payé", 18), ("Exonéré", 18), ("Reste", 18), ("Statut", 28),
    ]
    def draw_headers():
        pdf.set_font("Helvetica", "B", 7)
        pdf.set_fill_color(231, 240, 243)
        for label, width in columns:
            pdf.cell(width, 7, _pdf_text(label, 24), border=1, align="C", fill=True)
        pdf.ln()

    draw_headers()
    pdf.set_font("Helvetica", size=7)
    for item in items:
        if pdf.get_y() > 188:
            pdf.add_page()
            draw_headers()
            pdf.set_font("Helvetica", size=7)
        values = [
            item["registration_number"], item["student_name"], item["class_name"],
            item["fee_name"], item["academic_year_label"], item["period_name"],
            item["currency"], item["amount_due"], item["amount_paid"],
            item["amount_waived"], item["amount_remaining"], item["status"],
        ]
        for (label, width), value in zip(columns, values):
            pdf.cell(width, 6.5, _pdf_text(value, 36), border=1, align="R" if label in {"Dû", "Payé", "Exonéré", "Reste"} else "L")
        pdf.ln()
    if not items:
        pdf.cell(0, 9, "Aucun frais ne correspond aux filtres selectionnes.", new_x="LMARGIN", new_y="NEXT")
    return Response(
        content=bytes(pdf.output()),
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="rapport-frais-edunova.pdf"'},
    )


@router.get("/report/filters", dependencies=_finance)
def get_fee_report_filters(
    service: BillingService = Depends(get_billing_service),
    tenant: TenantContext = Depends(get_tenant_context),
):
    return service.finance_report_filters(tenant.tenant_id)


@router.post("/payments/{payment_id}/correction", response_model=CounterEntryResponse, dependencies=_finance_entry)
def correct_payment(data: PaymentCorrectionRequest, payment_id: UUID, service: BillingService = Depends(get_billing_service), tenant: TenantContext = Depends(get_tenant_context), current_user: AuthenticatedUser = Depends(get_current_user), actor_role: str = Depends(get_active_membership_role)):
    try:
        entry = service.reverse_payment(
            tenant.tenant_id, payment_id, data.reason, current_user.id,
            actor_role
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Paiement introuvable dans cet etablissement.") from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return CounterEntryResponse(id=entry.id, original_payment_id=entry.original_payment_id, amount=entry.amount.amount, currency=entry.amount.currency, reason=entry.reason, recorded_by=entry.recorded_by, recorded_at=entry.recorded_at)


@router.get("/receipts/{receipt_number}/pdf", dependencies=_finance)
def get_receipt_pdf(
    receipt_number: str,
    service: BillingService = Depends(get_billing_service),
    tenant: TenantContext = Depends(get_tenant_context),
    container=Depends(get_container),
):
    try:
        row = service.receipt_pdf(tenant.tenant_id, receipt_number)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Recu introuvable dans cet etablissement.") from exc
    profile = SQLiteSchoolProfileRepository(container._database).find_by_tenant(tenant.tenant_id)
    pdf = FPDF(orientation="P", unit="mm", format="A5")
    pdf.set_margins(12, 10, 12)
    pdf.set_auto_page_break(auto=True, margin=12)
    pdf.set_compression(False)
    pdf.add_page()
    has_logo = add_school_logo(pdf, profile.logo_url if profile else None, x=12, y=10, width=18)
    text_x = 34 if has_logo else 12
    pdf.set_xy(text_x, 10)
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 7, _pdf_text(profile.display_name if profile else "EduNova", 80))
    pdf.set_xy(text_x, 18)
    pdf.set_font("Helvetica", size=8)
    pdf.cell(0, 5, _pdf_text(f"ID établissement : {tenant.tenant_id}", 80))
    if profile and profile.address:
        pdf.set_xy(text_x, 23)
        pdf.cell(0, 5, _pdf_text(profile.address, 80))

    pdf.set_y(36 if has_logo else 30)
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 9, "RECU DE PAIEMENT", new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.set_font("Helvetica", size=10)
    pdf.cell(0, 7, _pdf_text(f"Numero : {row['number']}", 80), new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 7, _pdf_text(f"Date : {row['issued_at']}", 80), new_x="LMARGIN", new_y="NEXT")
    student_name = " ".join(filter(None, (row["student_first_name"], row["student_last_name"])))
    pdf.ln(3)
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(0, 7, "Eleve", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=10)
    pdf.cell(0, 7, _pdf_text(student_name, 80), new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 7, _pdf_text(f"Matricule : {row['registration_number'] or '—'}", 80), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(0, 7, "Paiement", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=10)
    pdf.multi_cell(0, 7, _pdf_text(f"Motif : {row['charge_description']}", 120))
    pdf.cell(0, 7, _pdf_text(f"Montant recu : {row['amount']} {row['currency']}", 80), new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 7, _pdf_text(f"Mode : {row['payment_method']}", 80), new_x="LMARGIN", new_y="NEXT")
    receipt_status = "ANNULE" if row["status"] == "REVERSED" else "VALIDE"
    pdf.cell(0, 7, f"Statut : {receipt_status}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(8)
    pdf.set_font("Helvetica", "I", 8)
    pdf.multi_cell(0, 5, "Ce recu confirme l'encaissement indique ci-dessus. Toute correction conserve une trace dans le compte de l'etablissement.")
    return Response(
        content=bytes(pdf.output()),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="receipt-{receipt_number}.pdf"'},
    )



@router.post(
    "/arrears/{charge_id}/reminders",
    response_model=ArrearReminderResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=_finance,
)
def record_arrear_reminder(
    charge_id: UUID,
    data: CreateArrearReminderRequest,
    service: BillingService = Depends(get_billing_service),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        reminder = service.record_arrear_reminder(
            tenant.tenant_id,
            charge_id,
            data.channel,
            data.recipient,
            data.notes,
            current_user.id,
        )
        return ArrearReminderResponse(
            id=reminder.id,
            tenant_id=reminder.tenant_id,
            charge_id=reminder.charge_id,
            student_id=reminder.student_id,
            channel=reminder.channel,
            recipient=reminder.recipient,
            notes=reminder.notes,
            sent_at=reminder.sent_at,
            sent_by=reminder.sent_by,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get(
    "/arrears/{charge_id}/reminders",
    response_model=list[ArrearReminderResponse],
    dependencies=_finance,
)
def list_arrear_reminders(
    charge_id: UUID,
    service: BillingService = Depends(get_billing_service),
    tenant: TenantContext = Depends(get_tenant_context),
):
    try:
        reminders = service.list_arrear_reminders(tenant.tenant_id, charge_id)
        return [
            ArrearReminderResponse(
                id=r.id,
                tenant_id=r.tenant_id,
                charge_id=r.charge_id,
                student_id=r.student_id,
                channel=r.channel,
                recipient=r.recipient,
                notes=r.notes,
                sent_at=r.sent_at,
                sent_by=r.sent_by,
            )
            for r in reminders
        ]
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
