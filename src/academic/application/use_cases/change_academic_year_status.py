from uuid import UUID

from src.academic.application.exceptions import ActiveConflictError
from src.academic.application.interfaces.academic_period_repository import (
    AcademicPeriodRepository,
)
from src.academic.application.interfaces.academic_year_repository import AcademicYearRepository
from src.academic.domain.entities.academic_period import AcademicPeriodStatus
from src.academic.domain.entities.academic_year import AcademicYear, AcademicYearStatus


class ChangeAcademicYearStatus:
    def __init__(
        self,
        repository: AcademicYearRepository,
        periods: AcademicPeriodRepository | None = None,
    ):
        self._repository = repository
        self._periods = periods

    def activate(self, year_id: UUID, tenant_id: UUID) -> AcademicYear:
        year = self._get(year_id, tenant_id)
        existing_years = self._repository.list_by_tenant(tenant_id)
        if any(y.status is AcademicYearStatus.ACTIVE and y.id != year.id for y in existing_years):
            raise ActiveConflictError("Une autre annee scolaire est deja active dans cet etablissement.")
        active = year.activate()
        self._repository.update_status(active)
        return active

    def close(self, year_id: UUID, tenant_id: UUID) -> AcademicYear:
        year = self._get(year_id, tenant_id)
        if self._periods is None:
            raise RuntimeError("Le repository des periodes academiques n'est pas configure.")
        if any(
            period.academic_year_id == year.id
            and period.status is not AcademicPeriodStatus.CLOSED
            for period in self._periods.list_by_tenant(tenant_id)
        ):
            raise ValueError("Toutes les periodes doivent etre cloturees avant l'annee scolaire.")
        closed = year.close()
        self._repository.update_status(closed)
        return closed

    def _get(self, year_id: UUID, tenant_id: UUID) -> AcademicYear:
        year = self._repository.find_by_id(year_id, tenant_id)
        if year is None:
            raise ValueError("Annee scolaire introuvable.")
        if year.status is AcademicYearStatus.CLOSED:
            raise ValueError("Une annee cloturee ne peut pas etre rouverte.")
        return year
