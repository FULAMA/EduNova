from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status

from src.identity.application.dto.authenticated_user import AuthenticatedUser
from src.infrastructure.repositories.sqlite_issued_school_document_repository import SQLiteIssuedSchoolDocumentRepository
from src.presentation.api.container import ApplicationContainer
from src.presentation.api.dependencies import get_container
from src.presentation.api.dependencies.auth import get_current_user, get_tenant_context, require_role
from src.presentation.api.schemas.issued_school_document import IssueSchoolDocumentRequest, IssuedSchoolDocumentResponse
from src.shared.application.context.tenant_context import TenantContext

router = APIRouter(prefix="/students/{student_id}/official-documents", tags=["Official School Documents"])
_staff = [Depends(require_role("ADMIN", "DIRECTION"))]


def _repository(container: ApplicationContainer) -> SQLiteIssuedSchoolDocumentRepository:
    return SQLiteIssuedSchoolDocumentRepository(container._database)


@router.get("", response_model=list[IssuedSchoolDocumentResponse], dependencies=_staff)
def list_issued_documents(student_id: UUID, tenant: TenantContext = Depends(get_tenant_context),
                          container: ApplicationContainer = Depends(get_container)):
    try:
        return _repository(container).list_for_student(tenant.tenant_id, student_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("", response_model=IssuedSchoolDocumentResponse, status_code=status.HTTP_201_CREATED, dependencies=_staff)
def issue_document(student_id: UUID, data: IssueSchoolDocumentRequest,
                   tenant: TenantContext = Depends(get_tenant_context),
                   actor: AuthenticatedUser = Depends(get_current_user),
                   container: ApplicationContainer = Depends(get_container)):
    try:
        return _repository(container).issue(tenant.tenant_id, student_id, data.document_type, actor.id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/{document_id}/download", dependencies=_staff)
def download_document(student_id: UUID, document_id: UUID,
                      tenant: TenantContext = Depends(get_tenant_context),
                      container: ApplicationContainer = Depends(get_container)):
    try:
        result = _repository(container).get_pdf(tenant.tenant_id, student_id, document_id)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if result is None:
        raise HTTPException(status_code=404, detail="Document officiel introuvable.")
    content, digest = result
    return Response(content=content, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="edunova-{document_id}.pdf"',
        "Cache-Control": "private, no-store",
        "X-Document-SHA256": digest,
        "X-Content-Type-Options": "nosniff",
    })
