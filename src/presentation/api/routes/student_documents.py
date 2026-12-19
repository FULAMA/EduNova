import base64
import binascii
import hashlib
import re
from pathlib import PurePath
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response

from src.infrastructure.repositories.sqlite_student_document_repository import SQLiteStudentDocumentRepository
from src.presentation.api.dependencies import get_container
from src.presentation.api.dependencies.auth import get_current_user, get_tenant_context, require_role
from src.presentation.api.schemas.student_document import (
    StudentDossierTimelineResponse, StudentDocumentResponse, StudentDocumentUploadRequest,
)
from src.shared.application.context.tenant_context import TenantContext
from src.identity.application.dto.authenticated_user import AuthenticatedUser


router = APIRouter(prefix="/students/{student_id}/documents", tags=["Student Documents"])
MAX_DOCUMENT_BYTES = 5 * 1024 * 1024
MIME_SIGNATURES = {
    "application/pdf": (b"%PDF-",),
    "image/jpeg": (b"\xff\xd8\xff",),
    "image/png": (b"\x89PNG\r\n\x1a\n",),
}


def _repository(container=Depends(get_container)) -> SQLiteStudentDocumentRepository:
    return SQLiteStudentDocumentRepository(container._database)


def _safe_filename(value: str) -> str:
    name = PurePath(value.replace("\\", "/")).name
    name = re.sub(r"[^A-Za-z0-9._ -]", "_", name).strip(" .")
    if not name or name in {".", ".."}:
        raise HTTPException(status_code=422, detail="Nom de fichier invalide.")
    return name[:180]


@router.get("", response_model=list[StudentDocumentResponse],
            dependencies=[Depends(require_role("ADMIN", "DIRECTION"))])
def list_documents(
    student_id: UUID, tenant: TenantContext = Depends(get_tenant_context),
    repository: SQLiteStudentDocumentRepository = Depends(_repository),
):
    try:
        return repository.list_by_student(tenant.tenant_id, student_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("", response_model=StudentDocumentResponse, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(require_role("ADMIN", "DIRECTION"))])
def upload_document(
    student_id: UUID, data: StudentDocumentUploadRequest,
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
    repository: SQLiteStudentDocumentRepository = Depends(_repository),
):
    try:
        content = base64.b64decode(data.content_base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(status_code=422, detail="Contenu base64 invalide.") from exc
    if not content or len(content) > MAX_DOCUMENT_BYTES:
        raise HTTPException(status_code=413, detail="Le fichier doit peser au maximum 5 Mo.")
    if not any(content.startswith(signature) for signature in MIME_SIGNATURES[data.mime_type]):
        raise HTTPException(status_code=415, detail="Le contenu ne correspond pas au format déclaré.")
    filename = _safe_filename(data.filename)
    payload = {
        "document_type": data.document_type, "title": data.title.strip(),
        "filename": filename, "mime_type": data.mime_type, "content": content,
        "file_size": len(content), "sha256": hashlib.sha256(content).hexdigest(),
        "issued_on": data.issued_on.isoformat() if data.issued_on else None,
        "expires_on": data.expires_on.isoformat() if data.expires_on else None,
        "description": data.description.strip() if data.description else None,
    }
    try:
        return repository.add(tenant.tenant_id, student_id, actor.id, payload)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except OverflowError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Le chiffrement documentaire n'est pas configuré.") from exc


@router.get("/{document_id}/download")
def download_document(
    student_id: UUID, document_id: UUID,
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
    repository: SQLiteStudentDocumentRepository = Depends(_repository),
    _authorized=Depends(require_role("ADMIN", "DIRECTION")),
):
    try:
        metadata, content = repository.get_content(tenant.tenant_id, student_id, document_id, actor.id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Déchiffrement documentaire indisponible : vérifiez la clé de chiffrement.") from exc
    filename = metadata["filename"]
    return Response(
        content=content, media_type=metadata["mime_type"],
        headers={
            "Content-Disposition": f"attachment; filename=\"document\"; filename*=UTF-8''{quote(filename)}",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@router.post("/{document_id}/archive", status_code=status.HTTP_204_NO_CONTENT,
             dependencies=[Depends(require_role("ADMIN", "DIRECTION"))])
def archive_document(
    student_id: UUID, document_id: UUID,
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
    repository: SQLiteStudentDocumentRepository = Depends(_repository),
):
    try:
        repository.archive(tenant.tenant_id, student_id, document_id, actor.id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/timeline", response_model=list[StudentDossierTimelineResponse],
            dependencies=[Depends(require_role("ADMIN", "DIRECTION"))])
def list_document_audit(
    student_id: UUID, tenant: TenantContext = Depends(get_tenant_context),
    repository: SQLiteStudentDocumentRepository = Depends(_repository),
):
    try:
        return repository.list_timeline(tenant.tenant_id, student_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
