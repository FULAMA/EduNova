from dataclasses import replace
from uuid import UUID

from src.school.application.interfaces.school_profile_repository import SchoolProfileRepository
from src.school.domain.entities.school_profile import SchoolProfile


class UpdateSchoolProfile:
    def __init__(self, profiles: SchoolProfileRepository) -> None:
        self._profiles = profiles

    def execute(
        self, tenant_id: UUID, actor_user_id: UUID, legal_name: str, display_name: str,
        address: str | None = None, phone: str | None = None,
        email: str | None = None, website: str | None = None,
        logo_url: str | None = None,
    ) -> SchoolProfile:
        previous = self._profiles.find_by_tenant(tenant_id)
        profile = SchoolProfile(
            tenant_id=tenant_id, legal_name=legal_name, display_name=display_name,
            address=address, phone=phone, email=email, website=website,
            logo_url=logo_url,
            **({
                "platform_name": previous.platform_name,
                "primary_color": previous.primary_color,
                "accent_color": previous.accent_color,
            } if previous else {}),
        )
        return self._profiles.save(profile, actor_user_id)

    def update_branding(
        self, tenant_id: UUID, actor_user_id: UUID, display_name: str,
        platform_name: str, logo_url: str | None, primary_color: str, accent_color: str,
    ) -> SchoolProfile:
        previous = self._profiles.find_by_tenant(tenant_id)
        if previous is None:
            raise ValueError("Établissement introuvable.")
        profile = replace(
            previous, display_name=display_name, platform_name=platform_name,
            logo_url=logo_url, primary_color=primary_color, accent_color=accent_color,
        )
        return self._profiles.save(profile, actor_user_id)
