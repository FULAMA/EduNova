from uuid import UUID
import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.academic.application.use_cases.create_subject import CreateSubject
from src.academic.application.use_cases.create_academic_option import CreateAcademicOption
from src.academic.application.use_cases.list_academic_options import ListAcademicOptions
from src.academic.application.use_cases.create_academic_period import CreateAcademicPeriod
from src.academic.application.use_cases.change_academic_period_status import ChangeAcademicPeriodStatus
from src.academic.application.use_cases.list_academic_periods import ListAcademicPeriods
from src.academic.application.use_cases.list_subjects import ListSubjects
from src.academic.application.use_cases.update_subject import UpdateSubject
from src.presentation.api.dependencies import (
    get_create_subject_use_case,
    get_create_academic_option_use_case,
    get_list_academic_options_use_case,
    get_list_academic_periods_use_case,
    get_list_subjects_use_case,
    get_update_subject_use_case,
    get_create_academic_period_use_case,
    get_change_academic_period_status_use_case,
)
from src.presentation.api.dependencies.auth import get_active_membership_role, get_current_user, get_tenant_context, require_role
from src.identity.application.dto.authenticated_user import AuthenticatedUser
from src.presentation.api.schemas.subject import (
    AcademicPeriodResponse,
    SubjectInput,
    SubjectResponse,
    SubjectUpdateInput,
    AcademicPeriodInput,
)
from src.shared.application.context.tenant_context import TenantContext
from src.presentation.api.schemas.academic_option import (
    AcademicOptionInput,
    AcademicOptionResponse,
)
router = APIRouter(prefix="/academic-catalogues", tags=["Academic Catalogues"])


@router.get("/subjects", response_model=list[SubjectResponse], dependencies=[Depends(require_role("ADMIN"))])
def list_subjects(
    search: str | None = Query(default=None, max_length=100),
    use_case: ListSubjects = Depends(get_list_subjects_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
):
    return use_case.execute(tenant.tenant_id, search)


@router.post("/subjects", response_model=SubjectResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_role("ADMIN"))])
def create_subject(
    data: SubjectInput,
    use_case: CreateSubject = Depends(get_create_subject_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
):
    try:
        return use_case.execute(tenant.tenant_id, data.name, data.code, data.coefficient)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="Le code de cette matière existe déjà dans l’établissement.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.put("/subjects/{subject_id}", response_model=SubjectResponse, dependencies=[Depends(require_role("ADMIN"))])
def update_subject(
    subject_id: UUID,
    data: SubjectUpdateInput,
    use_case: UpdateSubject = Depends(get_update_subject_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
):
    try:
        return use_case.execute(tenant.tenant_id, subject_id, data.name, data.code)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="Le code de cette matière existe déjà dans l’établissement.") from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Matière introuvable.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/periods", response_model=list[AcademicPeriodResponse], response_model_exclude_none=True, dependencies=[Depends(require_role("ADMIN", "DIRECTION"))])
def list_periods(
    use_case: ListAcademicPeriods = Depends(get_list_academic_periods_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
):
    return use_case.execute(tenant.tenant_id)


@router.post("/periods", response_model=AcademicPeriodResponse, response_model_exclude_none=True, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(require_role("ADMIN"))])
def create_period(
    data: AcademicPeriodInput,
    use_case: CreateAcademicPeriod = Depends(get_create_academic_period_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
):
    try:
        return use_case.execute(tenant.tenant_id, data.academic_year_id, data.name,
                                data.start_date, data.end_date, data.academic_calendar_id)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="Cette periode existe deja pour cette annee scolaire.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/periods/{period_id}/activate",
    response_model=AcademicPeriodResponse,
    dependencies=[Depends(require_role("ADMIN", "DIRECTION"))],
)
def activate_period(
    period_id: UUID,
    use_case: ChangeAcademicPeriodStatus = Depends(
        get_change_academic_period_status_use_case
    ),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    actor_role: str = Depends(get_active_membership_role),
):
    try:
        return use_case.activate(
            period_id,
            tenant.tenant_id,
            current_user.id,
            actor_role,
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.post(
    "/periods/{period_id}/close",
    response_model=AcademicPeriodResponse,
    dependencies=[Depends(require_role("ADMIN", "DIRECTION"))],
)
def close_period(
    period_id: UUID,
    use_case: ChangeAcademicPeriodStatus = Depends(
        get_change_academic_period_status_use_case
    ),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
    actor_role: str = Depends(get_active_membership_role),
):
    try:
        return use_case.close(
            period_id,
            tenant.tenant_id,
            current_user.id,
            actor_role,
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

@router.get(
    "/options",
    response_model=list[AcademicOptionResponse],
    dependencies=[Depends(require_role("ADMIN", "DIRECTION"))],
)
def list_academic_options(
    use_case: ListAcademicOptions = Depends(get_list_academic_options_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
) -> list[AcademicOptionResponse]:
    return [
        AcademicOptionResponse(
            id=item.id,
            name=item.name,
            code=item.code,
            active=item.active,
        )
        for item in use_case.execute(tenant.tenant_id)
    ]


@router.post(
    "/options",
    response_model=AcademicOptionResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_role("ADMIN"))],
)
def create_academic_option(
    data: AcademicOptionInput,
    use_case: CreateAcademicOption = Depends(get_create_academic_option_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
) -> AcademicOptionResponse:
    try:
        item = use_case.execute(tenant.tenant_id, data.name, data.code)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ce code d'option existe déjà dans l'établissement.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    return AcademicOptionResponse(
        id=item.id,
        name=item.name,
        code=item.code,
        active=item.active,
    )
