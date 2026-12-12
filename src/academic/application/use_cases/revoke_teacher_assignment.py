from datetime import datetime, timezone
from uuid import UUID

from src.academic.application.interfaces.teacher_assignment_repository import (
    TeacherAssignmentRepository,
)


class RevokeTeacherAssignment:
    def __init__(self, assignments: TeacherAssignmentRepository):
        self._assignments = assignments

    def execute(
        self,
        tenant_id: UUID,
        teacher_user_id: UUID,
        academic_class_id: UUID,
        subject_id: UUID,
        academic_year_id: UUID,
        revoked_by: UUID,
        reason: str,
    ) -> None:
        normalized_reason = reason.strip()
        if not normalized_reason:
            raise ValueError("La raison de révocation est obligatoire.")
        if len(normalized_reason) > 500:
            raise ValueError("La raison de révocation ne peut dépasser 500 caractères.")

        revoked = self._assignments.revoke(
            tenant_id=tenant_id,
            teacher_user_id=teacher_user_id,
            academic_class_id=academic_class_id,
            subject_id=subject_id,
            academic_year_id=academic_year_id,
            revoked_by=revoked_by,
            reason=normalized_reason,
            revoked_at=datetime.now(timezone.utc),
        )
        if not revoked:
            raise ValueError("Aucune affectation active correspondante n'a été trouvée.")
