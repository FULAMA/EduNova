from abc import ABC, abstractmethod
from uuid import UUID

from src.academic.application.dto.report_card_snapshot_context import (
    ReportCardSnapshotContext,
)


class ReportCardSnapshotContextProvider(ABC):
    @abstractmethod
    def build(
        self,
        tenant_id: UUID,
        student_id: UUID,
        academic_period_id: UUID,
        subject_ids: set[UUID],
    ) -> ReportCardSnapshotContext:
        raise NotImplementedError
