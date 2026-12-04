from abc import ABC, abstractmethod
from uuid import UUID

from src.academic.domain.entities.academic_policy_version import AcademicPolicyVersion
from src.academic.domain.entities.academic_profile import AcademicProfile


class AcademicGovernanceRepository(ABC):
    @abstractmethod
    def save_policy(self, policy: AcademicPolicyVersion) -> AcademicPolicyVersion: ...

    @abstractmethod
    def get_active_policy(self, tenant_id: UUID) -> AcademicPolicyVersion | None: ...

    @abstractmethod
    def list_policies(self, tenant_id: UUID) -> tuple[AcademicPolicyVersion, ...]: ...

    @abstractmethod
    def save_profile(self, profile: AcademicProfile) -> AcademicProfile: ...

    @abstractmethod
    def get_profile(self, tenant_id: UUID, level: str, program: str | None, academic_option_id: UUID | None) -> AcademicProfile | None: ...
