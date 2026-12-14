from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from src.communications.application.use_cases.create_announcement import CreateAnnouncement
from src.communications.application.use_cases.lifecycle_announcement import (
    ArchiveAnnouncement,
    PublishAnnouncement,
)
from src.communications.application.use_cases.list_announcements import (
    ListAllAnnouncements,
    ListPublishedAnnouncements,
)
from src.communications.domain.entities.announcement import Announcement
from src.identity.application.dto.authenticated_user import AuthenticatedUser
from src.presentation.api.dependencies import (
    get_archive_announcement_use_case,
    get_create_announcement_use_case,
    get_list_all_announcements_use_case,
    get_list_published_announcements_use_case,
    get_publish_announcement_use_case,
)
from src.presentation.api.dependencies.auth import (
    get_active_membership_role,
    get_current_user,
    get_tenant_context,
    require_role,
)
from src.presentation.api.schemas.communications import (
    AnnouncementInput,
    AnnouncementResponse,
)
from src.shared.application.context.tenant_context import TenantContext


router = APIRouter(prefix="/announcements", tags=["Communications"])
_admin_or_direction = [Depends(require_role("ADMIN", "DIRECTION"))]


def _response(announcement: Announcement) -> AnnouncementResponse:
    return AnnouncementResponse(
        id=announcement.id,
        tenant_id=announcement.tenant_id,
        title=announcement.title,
        body=announcement.body,
        audience=announcement.audience,
        status=announcement.status.value,
        created_by=announcement.created_by,
        created_at=announcement.created_at,
        published_by=announcement.published_by,
        published_at=announcement.published_at,
        archived_by=announcement.archived_by,
        archived_at=announcement.archived_at,
    )


@router.post("", response_model=AnnouncementResponse, status_code=status.HTTP_201_CREATED,
             dependencies=_admin_or_direction)
def create_announcement(
    data: AnnouncementInput,
    use_case: CreateAnnouncement = Depends(get_create_announcement_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    announcement = use_case.execute(
        tenant.tenant_id, data.title, data.body, data.audience, current_user.id,
    )
    return _response(announcement)


@router.post("/{announcement_id}/publish", response_model=AnnouncementResponse,
             dependencies=_admin_or_direction)
def publish_announcement(
    announcement_id: UUID,
    use_case: PublishAnnouncement = Depends(get_publish_announcement_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        announcement = use_case.execute(tenant.tenant_id, announcement_id, current_user.id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _response(announcement)


@router.post("/{announcement_id}/archive", response_model=AnnouncementResponse,
             dependencies=_admin_or_direction)
def archive_announcement(
    announcement_id: UUID,
    use_case: ArchiveAnnouncement = Depends(get_archive_announcement_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        announcement = use_case.execute(tenant.tenant_id, announcement_id, current_user.id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _response(announcement)


@router.get("", response_model=list[AnnouncementResponse], dependencies=_admin_or_direction)
def list_announcements(
    use_case: ListAllAnnouncements = Depends(get_list_all_announcements_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
):
    return [_response(announcement) for announcement in use_case.execute(tenant.tenant_id)]


@router.get("/published", response_model=list[AnnouncementResponse])
def list_published_announcements(
    use_case: ListPublishedAnnouncements = Depends(get_list_published_announcements_use_case),
    tenant: TenantContext = Depends(get_tenant_context),
    membership_role: str = Depends(get_active_membership_role),
):
    """Annonces publiées visibles selon le rôle actif dans le tenant."""
    return [_response(announcement) for announcement in
            use_case.execute(tenant.tenant_id, membership_role)]
