import sqlite3
from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.identity.application.dto.authenticated_user import AuthenticatedUser
from src.presentation.api.dependencies import (
    get_create_timetable_session_use_case,
    get_list_timetable_sessions_use_case,
    get_list_timetable_class_options_use_case,
    get_publish_timetable_session_use_case,
)
from src.presentation.api.dependencies.auth import (
    get_current_user,
    get_tenant_context,
    require_role,
)
from src.presentation.api.schemas.timetable_session import (
    CreateTimetableSessionInput,
    TimetableSessionListResponse,
    TimetableSessionResponse,
    TimetableClassOptionResponse,
)
from src.shared.application.context.tenant_context import TenantContext
from src.timetable.application.use_cases.create_timetable_session import CreateTimetableSession
from src.timetable.application.use_cases.list_timetable_sessions import ListTimetableSessions
from src.timetable.application.use_cases.list_timetable_class_options import ListTimetableClassOptions
from src.timetable.application.use_cases.publish_timetable_session import (
    PublishTimetableSession,
    TimetableSessionConflictError,
)


router = APIRouter(prefix="/timetable/sessions", tags=["Timetable"])
class_options_router = APIRouter(prefix="/timetable/class-options", tags=["Timetable"])
_admin_or_direction = [Depends(require_role("ADMIN", "DIRECTION"))]
_teacher = [Depends(require_role("PROF", "TEACHER"))]


@class_options_router.get(
    "",
    response_model=list[TimetableClassOptionResponse],
    dependencies=_admin_or_direction,
)
def list_timetable_class_options(
    academic_class_id: UUID = Query(...),
    use_case: ListTimetableClassOptions = Depends(get_list_timetable_class_options_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
) -> list[TimetableClassOptionResponse]:
    return [
        TimetableClassOptionResponse(id=option.id, name=option.name)
        for option in use_case.execute(tenant.tenant_id, academic_class_id)
    ]


@router.post(
    "",
    response_model=TimetableSessionResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=_admin_or_direction,
)
def create_timetable_session(
    data: CreateTimetableSessionInput,
    use_case: CreateTimetableSession = Depends(get_create_timetable_session_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TimetableSessionResponse:
    try:
        session = use_case.execute(
            tenant_id=tenant.tenant_id,
            academic_class_id=data.academic_class_id,
            academic_option_id=data.academic_option_id,
            subject_id=data.subject_id,
            teacher_user_id=data.teacher_user_id,
            academic_year_id=data.academic_year_id,
            session_date=data.session_date,
            starts_at=data.starts_at,
            ends_at=data.ends_at,
            room=data.room,
            actor_id=current_user.id,
        )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="La séance viole une contrainte d'intégrité.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return TimetableSessionResponse(**session.__dict__)


@router.post(
    "/{session_id}/publish",
    response_model=TimetableSessionResponse,
    dependencies=_admin_or_direction,
)
def publish_timetable_session(
    session_id: UUID,
    use_case: PublishTimetableSession = Depends(get_publish_timetable_session_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TimetableSessionResponse:
    try:
        session = use_case.execute(tenant.tenant_id, session_id, current_user.id)
    except TimetableSessionConflictError as exc:
        raise HTTPException(
            status_code=409,
            detail={
                "message": str(exc),
                "conflicting_session_ids": list(exc.session_ids),
            },
        ) from exc
    except ValueError as exc:
        code = 404 if "introuvable" in str(exc).lower() else 409
        raise HTTPException(status_code=code, detail=str(exc)) from exc
    return TimetableSessionResponse(**session.__dict__)


@router.get(
    "",
    response_model=TimetableSessionListResponse,
    dependencies=_admin_or_direction,
)
def list_timetable_sessions(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    academic_class_id: UUID | None = Query(default=None),
    teacher_user_id: UUID | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    use_case: ListTimetableSessions = Depends(get_list_timetable_sessions_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
) -> TimetableSessionListResponse:
    try:
        sessions = use_case.execute(
            tenant.tenant_id, date_from, date_to, academic_class_id, teacher_user_id,
            limit=limit, offset=offset,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    items = [TimetableSessionResponse(**session.__dict__) for session in sessions]
    return TimetableSessionListResponse(items=items, total=len(items))


@router.get(
    "/mine",
    response_model=TimetableSessionListResponse,
    dependencies=_teacher,
)
def list_my_timetable_sessions(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    use_case: ListTimetableSessions = Depends(get_list_timetable_sessions_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TimetableSessionListResponse:
    try:
        sessions = use_case.execute(
            tenant.tenant_id, date_from, date_to,
            teacher_user_id=current_user.id, limit=limit, offset=offset,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    published_sessions = [session for session in sessions if session.status.value != "DRAFT"]
    items = [TimetableSessionResponse(**session.__dict__) for session in published_sessions]
    return TimetableSessionListResponse(items=items, total=len(items))
