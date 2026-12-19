from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from src.academic.application.use_cases.manage_annual_reviews import ManageAnnualReviews
from src.academic.domain.entities.annual_review import AnnualReviewStatus
from src.academic.domain.entities.deliberation import DeliberationDecision
from src.identity.application.dto.authenticated_user import AuthenticatedUser
from src.presentation.api.dependencies import get_annual_review_service
from src.presentation.api.dependencies.auth import get_current_user, get_tenant_context, require_role
from src.shared.application.context.tenant_context import TenantContext


router = APIRouter(
    prefix="/annual-reviews", tags=["Annual reviews"],
    dependencies=[Depends(require_role("ADMIN", "DIRECTION"))],
)


class AnnualReviewInput(BaseModel):
    student_id: UUID
    academic_year_id: UUID
    academic_calendar_id: UUID
    decision: DeliberationDecision
    reason: str = Field(min_length=1, max_length=1000)


class AnnualReviewResponse(BaseModel):
    id: UUID
    student_id: UUID
    academic_year_id: UUID
    academic_calendar_id: UUID
    revision: int
    decision: DeliberationDecision
    reason: str
    source_records: tuple[tuple[UUID, int], ...]
    status: AnnualReviewStatus
    created_at: datetime
    validated_at: datetime | None


class CalendarOption(BaseModel):
    id: UUID
    name: str


class AnnualReviewOptions(BaseModel):
    year_closed: bool
    calendars: list[CalendarOption]
    review: AnnualReviewResponse | None


@router.get("", response_model=AnnualReviewOptions)
def annual_review_options(
    student_id: UUID, academic_year_id: UUID,
    service: ManageAnnualReviews = Depends(get_annual_review_service),
    tenant: TenantContext = Depends(get_tenant_context),
):
    try:
        return service.options(tenant.tenant_id, student_id, academic_year_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("", response_model=AnnualReviewResponse, status_code=status.HTTP_201_CREATED)
def prepare_annual_review(
    data: AnnualReviewInput,
    service: ManageAnnualReviews = Depends(get_annual_review_service),
    tenant: TenantContext = Depends(get_tenant_context),
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return service.prepare(
            tenant.tenant_id, data.student_id, data.academic_year_id, data.academic_calendar_id,
            data.decision, data.reason, user.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/{review_id}/validate", response_model=AnnualReviewResponse)
def validate_annual_review(
    review_id: UUID,
    service: ManageAnnualReviews = Depends(get_annual_review_service),
    tenant: TenantContext = Depends(get_tenant_context),
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return service.validate(tenant.tenant_id, review_id, user.id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
