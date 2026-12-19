from abc import ABC, abstractmethod
from uuid import UUID

from src.academic.domain.entities.annual_review import AnnualReview


class AnnualReviewRepository(ABC):
    @abstractmethod
    def create_revision(self, review: AnnualReview) -> AnnualReview:
        raise NotImplementedError

    @abstractmethod
    def find_by_id(self, review_id: UUID, tenant_id: UUID) -> AnnualReview | None:
        raise NotImplementedError

    @abstractmethod
    def latest(self, student_id: UUID, year_id: UUID, tenant_id: UUID) -> AnnualReview | None:
        raise NotImplementedError

    @abstractmethod
    def validate_latest(self, review: AnnualReview, actor_id: UUID) -> AnnualReview:
        raise NotImplementedError
