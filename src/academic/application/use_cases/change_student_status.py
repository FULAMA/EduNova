from datetime import date
from uuid import UUID

from src.academic.application.interfaces.student_repository import StudentRepository
from src.academic.domain.entities.student import Student


class ChangeStudentStatus:
    """Coordinate audited lifecycle transitions for a tenant student (DM-017)."""

    def __init__(self, repository: StudentRepository):
        self._repository = repository

    def suspend(
        self,
        tenant_id: UUID,
        student_id: UUID,
        actor_id: UUID,
        actor_role: str,
        reason: str,
    ) -> Student:
        student = self._get(tenant_id, student_id)
        transitioned = student.suspend(actor_id, actor_role, reason)
        return self._repository.update_status(transitioned)

    def reactivate(
        self,
        tenant_id: UUID,
        student_id: UUID,
        actor_id: UUID,
        actor_role: str,
    ) -> Student:
        student = self._get(tenant_id, student_id)
        transitioned = student.reactivate(actor_id, actor_role)
        return self._repository.update_status(transitioned)

    def graduate(
        self,
        tenant_id: UUID,
        student_id: UUID,
        actor_id: UUID,
        actor_role: str,
    ) -> Student:
        student = self._get(tenant_id, student_id)
        transitioned = student.graduate(actor_id, actor_role)
        return self._repository.update_status_and_close_enrollments(
            transitioned, date.today()
        )

    def withdraw(
        self,
        tenant_id: UUID,
        student_id: UUID,
        actor_id: UUID,
        actor_role: str,
    ) -> Student:
        student = self._get(tenant_id, student_id)
        transitioned = student.withdraw(actor_id, actor_role)
        return self._repository.update_status_and_close_enrollments(
            transitioned, date.today()
        )

    def _get(self, tenant_id: UUID, student_id: UUID) -> Student:
        student = self._repository.get_entity_by_id_and_tenant(student_id, tenant_id)
        if student is None:
            raise LookupError("Eleve introuvable.")
        return student
