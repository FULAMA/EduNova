from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from src.identity.application.dto.authenticated_user import AuthenticatedUser
from src.identity.application.interfaces.parent_student_link_repository import ParentStudentLinkRepository
from src.identity.application.use_cases.get_student_portal_profile import GetStudentPortalProfile
from src.infrastructure.repositories.sqlite_issued_school_document_repository import SQLiteIssuedSchoolDocumentRepository
from src.infrastructure.repositories.sqlite_school_document_request_repository import SQLiteSchoolDocumentRequestRepository
from src.presentation.api.container import ApplicationContainer
from src.presentation.api.dependencies import (
    get_container,
    get_parent_student_link_repository,
    get_student_portal_profile_use_case,
)
from src.presentation.api.dependencies.auth import (
    get_active_membership_role,
    get_current_user,
    get_tenant_context,
    require_role,
)
from src.presentation.api.schemas.school_document_request import (
    CreateSchoolDocumentRequest,
    DecideSchoolDocumentRequest,
    SchoolDocumentRequestResponse,
)
from src.shared.application.context.tenant_context import TenantContext

router = APIRouter(tags=["School Document Requests"])
_parent = [Depends(require_role("PARENT"))]
_student = [Depends(require_role("STUDENT"))]
_staff = [Depends(require_role("ADMIN", "DIRECTION"))]


def _requests(container: ApplicationContainer) -> SQLiteSchoolDocumentRequestRepository:
    return SQLiteSchoolDocumentRequestRepository(container._database)


def _issued(container: ApplicationContainer) -> SQLiteIssuedSchoolDocumentRepository:
    return SQLiteIssuedSchoolDocumentRepository(container._database)


@router.post("/parent-portal/document-requests", response_model=SchoolDocumentRequestResponse,
             status_code=status.HTTP_201_CREATED, dependencies=_parent)
def create_parent_document_request(
    data: CreateSchoolDocumentRequest,
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
    links: ParentStudentLinkRepository = Depends(get_parent_student_link_repository),
    container: ApplicationContainer = Depends(get_container),
):
    if not links.is_parent_of(tenant.tenant_id, actor.id, data.student_id):
        raise HTTPException(status_code=403, detail="Cet élève n'est pas rattaché à votre compte parent.")
    try:
        return _requests(container).create(
            tenant.tenant_id, data.student_id, actor.id, "PARENT",
            data.document_type, data.purpose,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/parent-portal/document-requests", response_model=list[SchoolDocumentRequestResponse],
            dependencies=_parent)
def list_parent_document_requests(
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
    links: ParentStudentLinkRepository = Depends(get_parent_student_link_repository),
    container: ApplicationContainer = Depends(get_container),
):
    linked_student_ids = tuple(
        link.student_id for link in links.list_by_parent(tenant.tenant_id, actor.id)
    )
    return _requests(container).list_for_requester(
        tenant.tenant_id, actor.id, linked_student_ids,
    )


@router.post("/me/student/document-requests", response_model=SchoolDocumentRequestResponse,
             status_code=status.HTTP_201_CREATED, dependencies=_student)
def create_student_document_request(
    data: CreateSchoolDocumentRequest,
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
    profile: GetStudentPortalProfile = Depends(get_student_portal_profile_use_case),
    container: ApplicationContainer = Depends(get_container),
):
    try:
        student = profile.execute(actor.id, tenant.tenant_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if student.student.id != data.student_id:
        raise HTTPException(status_code=403, detail="Vous ne pouvez demander un document que pour votre propre dossier.")
    try:
        return _requests(container).create(
            tenant.tenant_id, student.student.id, actor.id, "STUDENT",
            data.document_type, data.purpose,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/me/student/document-requests", response_model=list[SchoolDocumentRequestResponse],
            dependencies=_student)
def list_student_document_requests(
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
    profile: GetStudentPortalProfile = Depends(get_student_portal_profile_use_case),
    container: ApplicationContainer = Depends(get_container),
):
    try:
        student = profile.execute(actor.id, tenant.tenant_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return _requests(container).list_for_requester(
        tenant.tenant_id, actor.id, (student.student.id,),
    )


@router.get("/parent-portal/document-requests/{request_id}/download", dependencies=_parent)
def download_parent_requested_document(
    request_id: UUID,
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
    links: ParentStudentLinkRepository = Depends(get_parent_student_link_repository),
    container: ApplicationContainer = Depends(get_container),
):
    try:
        request = _requests(container).get(tenant.tenant_id, request_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Demande introuvable.") from exc
    if request["requester_user_id"] != str(actor.id) or request["requester_role"] != "PARENT" or not links.is_parent_of(tenant.tenant_id, actor.id, UUID(str(request["student_id"]))):
        raise HTTPException(status_code=404, detail="Demande introuvable.")
    if request["status"] != "ISSUED" or not request["issued_document_id"]:
        raise HTTPException(status_code=409, detail="Le document n'a pas encore été émis.")
    try:
        result = _issued(container).get_pdf(
            tenant.tenant_id, UUID(str(request["student_id"])), UUID(str(request["issued_document_id"])),
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if result is None:
        raise HTTPException(status_code=404, detail="Document émis introuvable.")
    content, digest = result
    return Response(content=content, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="edunova-{request["issued_document_id"]}.pdf"',
        "Cache-Control": "private, no-store",
        "X-Document-SHA256": digest,
        "X-Content-Type-Options": "nosniff",
    })


@router.get("/me/student/document-requests/{request_id}/download", dependencies=_student)
def download_student_requested_document(
    request_id: UUID,
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
    profile: GetStudentPortalProfile = Depends(get_student_portal_profile_use_case),
    container: ApplicationContainer = Depends(get_container),
):
    try:
        request = _requests(container).get(tenant.tenant_id, request_id)
        student = profile.execute(actor.id, tenant.tenant_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Demande introuvable.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Demande introuvable.") from exc
    if request["requester_user_id"] != str(actor.id) or request["requester_role"] != "STUDENT" or request["student_id"] != str(student.student.id):
        raise HTTPException(status_code=404, detail="Demande introuvable.")
    if request["status"] != "ISSUED" or not request["issued_document_id"]:
        raise HTTPException(status_code=409, detail="Le document n'a pas encore été émis.")
    try:
        result = _issued(container).get_pdf(
            tenant.tenant_id, UUID(str(request["student_id"])), UUID(str(request["issued_document_id"])),
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if result is None:
        raise HTTPException(status_code=404, detail="Document émis introuvable.")
    content, digest = result
    return Response(content=content, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="edunova-{request["issued_document_id"]}.pdf"',
        "Cache-Control": "private, no-store",
        "X-Document-SHA256": digest,
        "X-Content-Type-Options": "nosniff",
    })


@router.get("/students/{student_id}/document-requests",
            response_model=list[SchoolDocumentRequestResponse], dependencies=_staff)
def list_student_document_requests_for_staff(
    student_id: UUID,
    tenant: TenantContext = Depends(get_tenant_context),
    container: ApplicationContainer = Depends(get_container),
):
    try:
        return _requests(container).list_for_student(tenant.tenant_id, student_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/document-requests", response_model=list[SchoolDocumentRequestResponse],
            dependencies=_staff)
def list_document_request_queue(
    request_status: str | None = Query(default=None, alias="status"),
    document_type: str | None = Query(default=None),
    search: str | None = Query(default=None, max_length=120),
    created_from: str | None = Query(default=None),
    created_to: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    tenant: TenantContext = Depends(get_tenant_context),
    container: ApplicationContainer = Depends(get_container),
):
    try:
        return _requests(container).list_queue(
            tenant.tenant_id, request_status, document_type, search,
            created_from, created_to, limit, offset,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/document-requests/{request_id}/decision",
             response_model=SchoolDocumentRequestResponse, dependencies=_staff)
def decide_document_request(
    request_id: UUID,
    data: DecideSchoolDocumentRequest,
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
    actor_role: str = Depends(get_active_membership_role),
    container: ApplicationContainer = Depends(get_container),
):
    try:
        return _requests(container).decide(
            tenant.tenant_id, request_id, actor.id, actor_role,
            data.decision, data.reason,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/document-requests/{request_id}/issue",
             response_model=SchoolDocumentRequestResponse, dependencies=_staff)
def issue_approved_document_request(
    request_id: UUID,
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
    actor_role: str = Depends(get_active_membership_role),
    container: ApplicationContainer = Depends(get_container),
):
    try:
        request = _requests(container).get(tenant.tenant_id, request_id)
        _issued(container).issue(
            tenant.tenant_id, UUID(str(request["student_id"])),
            request["document_type"], actor.id, request_id, actor_role,
        )
        return _requests(container).get(tenant.tenant_id, request_id)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
