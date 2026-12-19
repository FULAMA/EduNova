from datetime import date
from uuid import UUID

from src.academic.application.interfaces.academic_policy_repository import AcademicPolicyRepository
from src.academic.domain.policies.academic_policy_profile import AcademicPolicyProfile


class ManageAcademicPolicies:
    def __init__(self, repository: AcademicPolicyRepository):
        self._repository = repository

    def list_profiles(self, tenant_id: UUID) -> list[dict]:
        return self._repository.list_profiles(tenant_id)

    def resolve_effective_policy(
        self, tenant_id: UUID, academic_class_id: UUID, academic_year_id: UUID, effective_date: str,
    ) -> dict | None:
        return self._repository.resolve_effective_policy(
            tenant_id, academic_class_id, academic_year_id, effective_date,
        )

    def get_profile(self, tenant_id: UUID, profile_id: UUID) -> dict:
        profile = self._repository.get_profile(tenant_id, profile_id)
        if profile is None:
            raise LookupError("Politique académique introuvable.")
        return profile

    def create_profile(self, tenant_id: UUID, data: dict) -> dict:
        profile = AcademicPolicyProfile(
            name=data["name"], scope_type=data["scope_type"],
            scope_id=str(data["scope_id"]) if data.get("scope_id") else None,
            evaluation_mode=data["evaluation_mode"],
            grading_scale=data.get("grading_scale"), passing_average=data.get("passing_average"),
            minimum_subject_average=data.get("minimum_subject_average"),
            max_failed_subjects=data.get("max_failed_subjects"),
            rounding_precision=data["rounding_precision"],
            competency_levels=tuple(data.get("competency_levels", [])),
            effective_from=date.fromisoformat(data["effective_from"]) if data.get("effective_from") else None,
            effective_to=date.fromisoformat(data["effective_to"]) if data.get("effective_to") else None,
        )
        return self._repository.create_profile(tenant_id, {
            **data, "scope_id": profile.scope_id,
            "competency_levels": list(profile.competency_levels),
        })

    def update_draft_profile(self, tenant_id: UUID, profile_id: UUID, data: dict) -> dict:
        current = self.get_profile(tenant_id, profile_id)
        if current["status"] != "DRAFT":
            raise ValueError("Seules les politiques en brouillon peuvent être modifiées.")
        if current["scope_type"] != data["scope_type"] or current["scope_id"] != (str(data["scope_id"]) if data.get("scope_id") else None):
            raise ValueError("Le périmètre d'une politique créée est immuable ; créez une nouvelle version pour le changer.")
        profile = AcademicPolicyProfile(
            name=data["name"], scope_type=data["scope_type"],
            scope_id=str(data["scope_id"]) if data.get("scope_id") else None,
            evaluation_mode=data["evaluation_mode"],
            grading_scale=data.get("grading_scale"), passing_average=data.get("passing_average"),
            minimum_subject_average=data.get("minimum_subject_average"),
            max_failed_subjects=data.get("max_failed_subjects"),
            rounding_precision=data["rounding_precision"],
            competency_levels=tuple(data.get("competency_levels", [])),
            effective_from=date.fromisoformat(data["effective_from"]) if data.get("effective_from") else None,
            effective_to=date.fromisoformat(data["effective_to"]) if data.get("effective_to") else None,
        )
        return self._repository.update_draft_profile(tenant_id, profile_id, {
            **data, "scope_id": profile.scope_id,
            "competency_levels": list(profile.competency_levels),
        })

    def activate(self, tenant_id: UUID, profile_id: UUID) -> dict:
        return self._repository.change_status(tenant_id, profile_id, "ACTIVE")

    def archive(self, tenant_id: UUID, profile_id: UUID) -> dict:
        return self._repository.change_status(tenant_id, profile_id, "ARCHIVED")
