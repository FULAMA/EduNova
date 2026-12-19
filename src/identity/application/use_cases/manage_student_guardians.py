from uuid import UUID

from src.identity.application.interfaces.student_guardian_repository import StudentGuardianRepository


class ManageStudentGuardians:
    def __init__(self, repository: StudentGuardianRepository):
        self._repository = repository

    def list(self, tenant_id: UUID, student_id: UUID):
        return self._repository.list_by_student(tenant_id, student_id)

    def add(self, tenant_id: UUID, student_id: UUID, payload: dict, actor_id: UUID):
        return self._repository.create_link(
            tenant_id, student_id, payload["full_name"], payload.get("phone"),
            payload.get("email"), payload["relationship_type"],
            payload.get("is_emergency_contact", False), payload.get("can_pick_up", False),
            actor_id, payload.get("guardian_id"),
        )

    def update(self, tenant_id: UUID, student_id: UUID, relationship_id: UUID, payload: dict, actor_id: UUID):
        return self._repository.update_contact(
            tenant_id, student_id, relationship_id, payload["full_name"],
            payload.get("phone"), payload.get("email"), actor_id,
        )

    def end(self, tenant_id: UUID, student_id: UUID, relationship_id: UUID, actor_id: UUID):
        self._repository.end_link(tenant_id, student_id, relationship_id, actor_id)
