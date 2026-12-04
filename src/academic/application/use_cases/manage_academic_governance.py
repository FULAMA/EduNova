from datetime import datetime, timezone
from uuid import UUID, uuid4

from src.academic.application.interfaces.academic_governance_repository import AcademicGovernanceRepository
from src.academic.domain.entities.academic_policy_version import AcademicPolicyVersion
from src.academic.domain.entities.academic_profile import AcademicProfile
from src.academic.domain.policies.academic_policy import AcademicPolicy


class ManageAcademicGovernance:
    def __init__(self, repository: AcademicGovernanceRepository):
        self._repository = repository

    def create_policy(
        self,
        tenant_id: UUID,
        actor_id: UUID,
        policy: AcademicPolicy,
        version: int,
    ) -> AcademicPolicyVersion:
        if version <= 0:
            raise ValueError("La version de la politique doit etre positive.")
        record = AcademicPolicyVersion(
            id=uuid4(),
            tenant_id=tenant_id,
            version=version,
            policy=policy,
            active=True,
            created_by=actor_id,
            created_at=datetime.now(timezone.utc),
        )
        return self._repository.save_policy(record)

    def create_profile(
        self,
        tenant_id: UUID,
        actor_id: UUID,
        level: str,
        program: str | None,
        academic_option_id: UUID | None,
        version: int,
        periods_profile: dict,
        policy_id: UUID | None,
    ) -> AcademicProfile:
        profile = AcademicProfile(
            id=uuid4(),
            tenant_id=tenant_id,
            level=level.strip(),
            program=program.strip() if program else None,
            academic_option_id=academic_option_id,
            version=version,
            periods_profile=periods_profile,
            policy_id=policy_id,
            active=True,
            created_by=actor_id,
            created_at=datetime.now(timezone.utc),
        )
        return self._repository.save_profile(profile)
