import base64
import binascii
import re
from pathlib import PurePath
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response

from src.identity.application.dto.authenticated_user import AuthenticatedUser
from src.infrastructure.repositories.sqlite_admission_repository import SQLiteAdmissionRepository
from src.presentation.api.dependencies import get_admissions_use_case, get_container
from src.presentation.api.dependencies.auth import (
    get_current_user,
    get_tenant_context,
    require_permission,
)
from src.presentation.api.schemas.admission import (
    AdmissionApplicationInput,
    AdmissionApplicationResponse,
    AdmissionApplicationUpdateInput,
    AdmissionConversionResponse,
    AdmissionDocumentResponse,
    AdmissionDocumentRuleInput,
    AdmissionDocumentStatusInput,
    AdmissionDocumentUploadInput,
    AdmissionIdentityResolutionInput,
    AdmissionOptionsResponse,
    AdmissionPolicyInput,
    AdmissionPolicyResponse,
    AdmissionReasonInput,
    AdmissionVersionInput,
)
from src.shared.application.context.tenant_context import TenantContext


router = APIRouter(prefix="/admissions", tags=["Admissions"])

_SIGNATURES = {
    "application/pdf": (b"%PDF-",),
    "image/jpeg": (b"\xff\xd8\xff",),
    "image/png": (b"\x89PNG\r\n\x1a\n",),
}


def _handle(call):
    try:
        return call()
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except OverflowError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Le service de chiffrement des pièces est indisponible.") from exc


def _repository(container=Depends(get_container)) -> SQLiteAdmissionRepository:
    return SQLiteAdmissionRepository(container._database)


def _application_response(application) -> AdmissionApplicationResponse:
    return AdmissionApplicationResponse.from_entity(application)


def _safe_filename(value: str) -> str:
    basename = PurePath(value.replace("\\", "/")).name
    sanitized = re.sub(r"[^A-Za-z0-9._ -]", "_", basename).strip(" .")
    if not sanitized or sanitized in {".", ".."}:
        raise HTTPException(status_code=422, detail="Nom de fichier invalide.")
    return sanitized[:180]


@router.get("/policy", response_model=AdmissionPolicyResponse | None,
            dependencies=[Depends(require_permission("admission.policy.read"))])
def get_policy(
    service=Depends(get_admissions_use_case), tenant: TenantContext = Depends(get_tenant_context),
):
    policy = service.get_policy(tenant.tenant_id)
    return AdmissionPolicyResponse.from_entity(policy) if policy else None


@router.get("/options", response_model=AdmissionOptionsResponse,
            dependencies=[Depends(require_permission("admission.policy.read"))])
def admission_options(
    service=Depends(get_admissions_use_case), tenant: TenantContext = Depends(get_tenant_context),
):
    return _handle(lambda: service.admission_options(tenant.tenant_id))


@router.put("/policy", response_model=AdmissionPolicyResponse,
            dependencies=[Depends(require_permission("admission.policy.manage"))])
def configure_policy(
    data: AdmissionPolicyInput,
    service=Depends(get_admissions_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    policy = _handle(lambda: service.configure_policy(
        tenant.tenant_id, actor.id,
        required_fields=tuple(data.required_fields),
        document_rules=tuple(item.model_dump(mode="json") for item in data.document_rules),
        allowed_year_ids=tuple(data.allowed_year_ids),
        allowed_class_ids=tuple(data.allowed_class_ids),
        review_days=data.review_days, complement_days=data.complement_days,
        expiration_days=data.expiration_days,
    ))
    return AdmissionPolicyResponse.from_entity(policy)


@router.post("/applications/expire-overdue", dependencies=[Depends(require_permission("admission.application.expire"))])
def expire_overdue(
    service=Depends(get_admissions_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    return {"expired_count": _handle(lambda: service.expire_overdue(tenant.tenant_id, actor.id))}


@router.get("/applications", response_model=list[AdmissionApplicationResponse],
            dependencies=[Depends(require_permission("admission.application.read"))])
def list_applications(
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    service=Depends(get_admissions_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
):
    items = _handle(lambda: service.list_applications(tenant.tenant_id, status_filter, limit, offset))
    return [_application_response(item) for item in items]


@router.post("/applications", response_model=AdmissionApplicationResponse,
            status_code=status.HTTP_201_CREATED,
            dependencies=[Depends(require_permission("admission.application.create"))])
def create_application(
    data: AdmissionApplicationInput,
    service=Depends(get_admissions_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    application = _handle(lambda: service.create_application(
        tenant.tenant_id, actor.id, first_name=data.first_name,
        last_name=data.last_name, candidate_data=data.candidate_data.model_dump(mode="json", exclude_none=True),
        target_year_id=data.target_year_id, target_class_id=data.target_class_id,
        target_option_id=data.target_option_id,
    ))
    return _application_response(application)


@router.get("/applications/{application_id}", response_model=AdmissionApplicationResponse,
            dependencies=[Depends(require_permission("admission.application.read"))])
def get_application(
    application_id: UUID, service=Depends(get_admissions_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
):
    return _application_response(_handle(lambda: service.get_application(tenant.tenant_id, application_id)))


@router.patch("/applications/{application_id}", response_model=AdmissionApplicationResponse,
              dependencies=[Depends(require_permission("admission.application.update"))])
def edit_application(
    application_id: UUID, data: AdmissionApplicationUpdateInput,
    service=Depends(get_admissions_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
    actor: AuthenticatedUser = Depends(get_current_user),
):
    application = _handle(lambda: service.edit_draft(
        tenant.tenant_id, application_id, actor.id, data.version,
        first_name=data.first_name, last_name=data.last_name,
        candidate_data=data.candidate_data.model_dump(mode="json", exclude_none=True),
        target_year_id=data.target_year_id, target_class_id=data.target_class_id,
        target_option_id=data.target_option_id,
    ))
    return _application_response(application)


@router.post("/applications/{application_id}/submit", response_model=AdmissionApplicationResponse,
             dependencies=[Depends(require_permission("admission.application.submit"))])
def submit_application(application_id: UUID, data: AdmissionVersionInput,
                       service=Depends(get_admissions_use_case), tenant: TenantContext = Depends(get_tenant_context),
                       actor: AuthenticatedUser = Depends(get_current_user)):
    return _application_response(_handle(lambda: service.submit(
        tenant.tenant_id, application_id, actor.id, data.version)))


@router.post("/applications/{application_id}/review", response_model=AdmissionApplicationResponse,
             dependencies=[Depends(require_permission("admission.application.update"))])
def start_review(application_id: UUID, data: AdmissionVersionInput,
                 service=Depends(get_admissions_use_case), tenant: TenantContext = Depends(get_tenant_context),
                 actor: AuthenticatedUser = Depends(get_current_user)):
    return _application_response(_handle(lambda: service.start_review(
        tenant.tenant_id, application_id, actor.id, data.version)))


@router.post("/applications/{application_id}/complement", response_model=AdmissionApplicationResponse,
             dependencies=[Depends(require_permission("admission.complement.request"))])
def request_complement(application_id: UUID, data: AdmissionReasonInput,
                       service=Depends(get_admissions_use_case), tenant: TenantContext = Depends(get_tenant_context),
                       actor: AuthenticatedUser = Depends(get_current_user)):
    return _application_response(_handle(lambda: service.request_complement(
        tenant.tenant_id, application_id, actor.id, data.version, data.reason)))


@router.post("/applications/{application_id}/resume-review", response_model=AdmissionApplicationResponse,
             dependencies=[Depends(require_permission("admission.application.update"))])
def resume_review(application_id: UUID, data: AdmissionVersionInput,
                  service=Depends(get_admissions_use_case), tenant: TenantContext = Depends(get_tenant_context),
                  actor: AuthenticatedUser = Depends(get_current_user)):
    return _application_response(_handle(lambda: service.resume_review(
        tenant.tenant_id, application_id, actor.id, data.version)))


@router.post("/applications/{application_id}/prepare-decision", response_model=AdmissionApplicationResponse,
             dependencies=[Depends(require_permission("admission.application.prepare_decision"))])
def prepare_decision(application_id: UUID, data: AdmissionVersionInput,
                     service=Depends(get_admissions_use_case), tenant: TenantContext = Depends(get_tenant_context),
                     actor: AuthenticatedUser = Depends(get_current_user)):
    return _application_response(_handle(lambda: service.prepare_decision(
        tenant.tenant_id, application_id, actor.id, data.version)))


@router.post("/applications/{application_id}/accept", response_model=AdmissionApplicationResponse,
             dependencies=[Depends(require_permission("admission.application.accept"))])
def accept_application(application_id: UUID, data: AdmissionReasonInput,
                       service=Depends(get_admissions_use_case), tenant: TenantContext = Depends(get_tenant_context),
                       actor: AuthenticatedUser = Depends(get_current_user)):
    return _application_response(_handle(lambda: service.decide(
        tenant.tenant_id, application_id, actor.id, data.version, accept=True, reason=data.reason)))


@router.post("/applications/{application_id}/refuse", response_model=AdmissionApplicationResponse,
             dependencies=[Depends(require_permission("admission.application.refuse"))])
def refuse_application(application_id: UUID, data: AdmissionReasonInput,
                       service=Depends(get_admissions_use_case), tenant: TenantContext = Depends(get_tenant_context),
                       actor: AuthenticatedUser = Depends(get_current_user)):
    return _application_response(_handle(lambda: service.decide(
        tenant.tenant_id, application_id, actor.id, data.version, accept=False, reason=data.reason)))


@router.post("/applications/{application_id}/cancel", response_model=AdmissionApplicationResponse,
             dependencies=[Depends(require_permission("admission.application.update"))])
def cancel_application(application_id: UUID, data: AdmissionReasonInput,
                       service=Depends(get_admissions_use_case), tenant: TenantContext = Depends(get_tenant_context),
                       actor: AuthenticatedUser = Depends(get_current_user)):
    return _application_response(_handle(lambda: service.cancel(
        tenant.tenant_id, application_id, actor.id, data.version, data.reason)))


@router.post("/applications/{application_id}/resolve-identity", response_model=AdmissionApplicationResponse,
             dependencies=[Depends(require_permission("admission.application.convert"))])
def resolve_identity(application_id: UUID, data: AdmissionIdentityResolutionInput,
                     service=Depends(get_admissions_use_case), tenant: TenantContext = Depends(get_tenant_context),
                     actor: AuthenticatedUser = Depends(get_current_user)):
    return _application_response(_handle(lambda: service.resolve_student(
        tenant.tenant_id, application_id, actor.id, data.version,
        student_id=data.student_id, confirm_new_student=data.confirm_new_student,
        reason=data.reason)))


@router.post("/applications/{application_id}/convert", response_model=AdmissionConversionResponse,
             dependencies=[Depends(require_permission("admission.application.convert"))])
def convert_application(application_id: UUID, data: AdmissionVersionInput,
                        service=Depends(get_admissions_use_case), tenant: TenantContext = Depends(get_tenant_context),
                        actor: AuthenticatedUser = Depends(get_current_user)):
    result = _handle(lambda: service.convert(tenant.tenant_id, application_id, actor.id, data.version))
    return AdmissionConversionResponse(
        application=_application_response(result.application), student_id=result.student_id,
        enrollment_id=result.enrollment_id, assignment_id=result.assignment_id,
        already_converted=result.already_converted,
    )


@router.get("/applications/{application_id}/documents", response_model=list[AdmissionDocumentResponse],
            dependencies=[Depends(require_permission("admission.documents.read"))])
def list_documents(application_id: UUID, service=Depends(get_admissions_use_case),
                   tenant: TenantContext = Depends(get_tenant_context)):
    return _handle(lambda: service.list_documents(tenant.tenant_id, application_id))


@router.get("/applications/{application_id}/document-rules", response_model=list[AdmissionDocumentRuleInput],
            dependencies=[Depends(require_permission("admission.documents.read"))])
def list_document_rules(application_id: UUID, service=Depends(get_admissions_use_case),
                        tenant: TenantContext = Depends(get_tenant_context)):
    return _handle(lambda: service.document_rules(tenant.tenant_id, application_id))


@router.get("/applications/{application_id}/history",
            dependencies=[Depends(require_permission("admission.application.read"))])
def application_history(application_id: UUID, service=Depends(get_admissions_use_case),
                        tenant: TenantContext = Depends(get_tenant_context)):
    return _handle(lambda: service.history(tenant.tenant_id, application_id))


@router.post("/applications/{application_id}/documents", response_model=AdmissionDocumentResponse,
             status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(require_permission("admission.documents.upload"))])
def upload_document(application_id: UUID, data: AdmissionDocumentUploadInput,
                    service=Depends(get_admissions_use_case), tenant: TenantContext = Depends(get_tenant_context),
                    actor: AuthenticatedUser = Depends(get_current_user)):
    try:
        content = base64.b64decode(data.content_base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(status_code=422, detail="Contenu base64 invalide.") from exc
    if not content or not any(content.startswith(signature) for signature in _SIGNATURES[data.mime_type]):
        raise HTTPException(status_code=415, detail="Le contenu ne correspond pas au format déclaré.")
    document = _handle(lambda: service.upload_document(
        tenant.tenant_id, application_id, actor.id, category=data.category,
        title=data.title, filename=_safe_filename(data.filename), mime_type=data.mime_type,
        content=content, replaces_document_id=data.replaces_document_id,
    ))
    return document


@router.get("/applications/{application_id}/documents/{document_id}/download",
            dependencies=[Depends(require_permission("admission.documents.read"))])
def download_document(application_id: UUID, document_id: UUID,
                      repository: SQLiteAdmissionRepository = Depends(_repository),
                      tenant: TenantContext = Depends(get_tenant_context),
                      actor: AuthenticatedUser = Depends(get_current_user)):
    metadata, content = _handle(lambda: repository.get_document_content(
        tenant.tenant_id, application_id, document_id, actor.id))
    return Response(content=content, media_type=metadata["mime_type"], headers={
        "Content-Disposition": f"attachment; filename=\"document\"; filename*=UTF-8''{quote(metadata['filename'])}",
        "X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store",
    })


@router.post("/applications/{application_id}/documents/{document_id}/status",
             response_model=AdmissionDocumentResponse,
             dependencies=[Depends(require_permission("admission.documents.verify"))])
def update_document_status(application_id: UUID, document_id: UUID, data: AdmissionDocumentStatusInput,
                           service=Depends(get_admissions_use_case), tenant: TenantContext = Depends(get_tenant_context),
                           actor: AuthenticatedUser = Depends(get_current_user)):
    return _handle(lambda: service.update_document_status(
        tenant.tenant_id, application_id, document_id, actor.id, data.status, data.reason))
