from uuid import UUID

from fpdf import FPDF
from fastapi import APIRouter, Depends, HTTPException, Response, status

from src.identity.application.dto.authenticated_user import AuthenticatedUser
from src.infrastructure.repositories.sqlite_school_profile_repository import SQLiteSchoolProfileRepository
from src.infrastructure.repositories.sqlite_staff_payroll_repository import SQLiteStaffPayrollRepository
from src.infrastructure.rendering.pdf_branding import add_school_logo
from src.presentation.api.dependencies import get_container
from src.presentation.api.dependencies.auth import (
    get_current_user,
    get_tenant_context,
    require_finance_entry_role,
    require_finance_manager_role,
)
from src.presentation.api.schemas.payroll import (
    PayrollCorrectionRequest,
    PayrollDisbursementRequest,
    StaffPayRunCreateRequest,
    StaffPayRunLineUpdateRequest,
)
from src.shared.application.context.tenant_context import TenantContext


router = APIRouter(prefix="/payroll", tags=["Staff Payroll"])


def _repository(container=Depends(get_container)) -> SQLiteStaffPayrollRepository:
    return SQLiteStaffPayrollRepository(container._database)


def _handle(call):
    try:
        return call()
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/staff", dependencies=[Depends(require_finance_entry_role())])
def list_active_staff(repo: SQLiteStaffPayrollRepository = Depends(_repository), tenant: TenantContext = Depends(get_tenant_context)):
    return repo.list_staff(tenant.tenant_id)


@router.get("/runs", dependencies=[Depends(require_finance_entry_role())])
def list_pay_runs(repo: SQLiteStaffPayrollRepository = Depends(_repository), tenant: TenantContext = Depends(get_tenant_context)):
    return repo.list_runs(tenant.tenant_id)


@router.post("/runs", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_finance_manager_role())])
def create_pay_run(
    data: StaffPayRunCreateRequest,
    repo: SQLiteStaffPayrollRepository = Depends(_repository),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    return _handle(lambda: repo.create_run(
        tenant.tenant_id, actor.id, data.model_dump(mode="json")
    ))


@router.post("/runs/{run_id}/publish", dependencies=[Depends(require_finance_manager_role())])
def publish_pay_run(
    run_id: UUID,
    repo: SQLiteStaffPayrollRepository = Depends(_repository),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    return _handle(lambda: repo.publish_run(tenant.tenant_id, run_id, actor.id))


@router.put("/lines/{line_id}", dependencies=[Depends(require_finance_manager_role())])
def update_draft_pay_line(
    line_id: UUID,
    data: StaffPayRunLineUpdateRequest,
    repo: SQLiteStaffPayrollRepository = Depends(_repository),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    return _handle(lambda: repo.update_draft_line(
        tenant.tenant_id, line_id, data.net_amount, data.currency, data.reason, actor.id,
    ))


@router.post("/lines/{line_id}/disbursements", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_finance_entry_role())])
def confirm_cash_disbursement(
    line_id: UUID,
    data: PayrollDisbursementRequest,
    repo: SQLiteStaffPayrollRepository = Depends(_repository),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    return _handle(lambda: repo.record_disbursement(
        tenant.tenant_id, line_id, data.amount, data.currency,
        data.idempotency_key, actor.id,
    ))


@router.post("/disbursements/{disbursement_id}/correction", dependencies=[Depends(require_finance_manager_role())])
def correct_cash_disbursement(
    disbursement_id: UUID,
    data: PayrollCorrectionRequest,
    repo: SQLiteStaffPayrollRepository = Depends(_repository),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    return _handle(lambda: repo.reverse_disbursement(
        tenant.tenant_id, disbursement_id, data.reason, actor.id,
    ))


def _text(value: object, max_chars: int = 90) -> str:
    return str(value or "—").replace("\n", " ").encode("latin-1", "replace").decode("latin-1")[:max_chars]


def _add_branding(pdf: FPDF, tenant_id: UUID, container) -> str:
    profile = SQLiteSchoolProfileRepository(container._database).find_by_tenant(tenant_id)
    has_logo = add_school_logo(pdf, profile.logo_url if profile else None, x=9, y=8, width=19)
    text_x = (pdf.l_margin + 23) if has_logo else pdf.l_margin
    pdf.set_font("Helvetica", "B", 15)
    pdf.set_xy(text_x, 8)
    pdf.cell(0, 9, _text(profile.display_name if profile else "EduNova"))
    pdf.set_font("Helvetica", size=8)
    pdf.set_xy(text_x, 17)
    pdf.cell(0, 5, _text(f"ID établissement : {tenant_id}"))
    pdf.set_y(30 if has_logo else 22)
    return profile.display_name if profile else "EduNova"


@router.get("/runs/{run_id}/report.pdf", dependencies=[Depends(require_finance_entry_role())])
def download_payroll_report(
    run_id: UUID,
    repo: SQLiteStaffPayrollRepository = Depends(_repository),
    tenant: TenantContext = Depends(get_tenant_context),
    container=Depends(get_container),
):
    run = _handle(lambda: repo.get_run(tenant.tenant_id, run_id))
    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_margins(8, 8, 8)
    pdf.set_auto_page_break(auto=True, margin=10)
    pdf.add_page()
    _add_branding(pdf, tenant.tenant_id, container)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, _text(f"Paie : {run['label']} ({run['period_start']} au {run['period_end']})"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=8)
    pdf.cell(0, 6, _text("Montants nets saisis par l’administration; aucune retenue légale n’est calculée automatiquement."), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    columns = [("Code", 24), ("Employé", 48), ("Fonction", 44), ("Net à payer", 32), ("Déjà versé", 32), ("Reste", 32), ("Devise", 20), ("État", 35)]
    def headers():
        pdf.set_font("Helvetica", "B", 8)
        pdf.set_fill_color(231, 240, 243)
        for label, width in columns:
            pdf.cell(width, 8, _text(label), border=1, align="C", fill=True)
        pdf.ln()
    headers()
    pdf.set_font("Helvetica", size=8)
    statuses = {"A_PAYER": "A payer", "PARTIELLEMENT_PAYE": "Partiellement paye", "EN_ORDRE": "En ordre"}
    for line in run["lines"]:
        if pdf.get_y() > 185:
            pdf.add_page()
            headers()
            pdf.set_font("Helvetica", size=8)
        values = [line["staff_code"], f"{line['first_name']} {line['last_name']}", line["position"], line["net_amount"], line["amount_paid"], line["amount_remaining"], line["currency"], statuses.get(line["payment_status"], line["payment_status"])]
        for (label, width), value in zip(columns, values):
            pdf.cell(width, 7, _text(value, 52), border=1, align="R" if label in {"Net à payer", "Déjà versé", "Reste"} else "L")
        pdf.ln()
    return Response(content=bytes(pdf.output()), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="paie-{run_id}.pdf"'})


@router.get("/runs/{run_id}/lines/{line_id}/payslip.pdf", dependencies=[Depends(require_finance_entry_role())])
def download_payslip(
    run_id: UUID,
    line_id: UUID,
    repo: SQLiteStaffPayrollRepository = Depends(_repository),
    tenant: TenantContext = Depends(get_tenant_context),
    container=Depends(get_container),
):
    run = _handle(lambda: repo.get_run(tenant.tenant_id, run_id))
    line = next((item for item in run["lines"] if item["id"] == str(line_id)), None)
    if line is None:
        raise HTTPException(status_code=404, detail="Fiche de paie introuvable.")
    pdf = FPDF(unit="mm", format="A4")
    pdf.set_margins(15, 15, 15)
    pdf.add_page()
    _add_branding(pdf, tenant.tenant_id, container)
    pdf.ln(12)
    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(0, 10, "FICHE DE PAIE", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=11)
    pdf.cell(0, 8, _text(f"Période : {run['label']} ({run['period_start']} au {run['period_end']})"), new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 8, _text(f"Employé : {line['first_name']} {line['last_name']}"), new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 8, _text(f"Matricule : {line['staff_code']} · Fonction : {line['position']}"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(55, 10, "Net dû", border=1)
    pdf.cell(45, 10, _text(line["net_amount"]), border=1)
    pdf.cell(25, 10, line["currency"], border=1, new_x="LMARGIN", new_y="NEXT")
    pdf.cell(55, 10, "Total versé", border=1)
    pdf.cell(45, 10, _text(line["amount_paid"]), border=1)
    pdf.cell(25, 10, line["currency"], border=1, new_x="LMARGIN", new_y="NEXT")
    pdf.cell(55, 10, "Solde", border=1)
    pdf.cell(45, 10, _text(line["amount_remaining"]), border=1)
    pdf.cell(25, 10, line["currency"], border=1, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(8)
    pdf.set_font("Helvetica", size=9)
    pdf.multi_cell(0, 6, _text("Montant net saisi par l'administration pour cette periode. Aucune retenue legale n'a ete calculee automatiquement."))
    return Response(content=bytes(pdf.output()), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="fiche-paie-{line_id}.pdf"'})
