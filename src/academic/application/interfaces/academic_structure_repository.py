from typing import Protocol
from uuid import UUID


class AcademicStructureRepository(Protocol):
    def list_profiles(self, tenant_id: UUID) -> list[dict]: ...

    def create_profile(
        self,
        tenant_id: UUID,
        name: str,
        template_key: str | None,
        template_version: str | None,
        nodes: list[dict],
    ) -> dict: ...

    def get_profile(self, tenant_id: UUID, profile_id: UUID) -> dict | None: ...

    def add_node(
        self, tenant_id: UUID, profile_id: UUID, node: dict
    ) -> dict: ...

    def update_node(
        self, tenant_id: UUID, profile_id: UUID, node_id: UUID, node: dict
    ) -> dict: ...

    def delete_node(self, tenant_id: UUID, profile_id: UUID, node_id: UUID) -> None: ...

    def change_status(
        self, tenant_id: UUID, profile_id: UUID, status: str
    ) -> dict: ...

    def assign_class(
        self, tenant_id: UUID, profile_id: UUID, class_id: UUID, grade_node_id: UUID
    ) -> dict: ...

    def list_class_assignments(
        self, tenant_id: UUID, profile_id: UUID
    ) -> list[dict]: ...
