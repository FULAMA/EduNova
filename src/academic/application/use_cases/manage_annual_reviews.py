from datetime import datetime, timezone
from uuid import UUID, uuid4

from src.academic.application.interfaces.academic_calendar_repository import AcademicCalendarRepository
from src.academic.application.interfaces.academic_period_repository import AcademicPeriodRepository
from src.academic.application.interfaces.academic_year_repository import AcademicYearRepository
from src.academic.application.interfaces.annual_review_repository import AnnualReviewRepository
from src.academic.application.interfaces.student_academic_record_repository import StudentAcademicRecordRepository
from src.academic.application.interfaces.student_assignment_repository import StudentAssignmentRepository
from src.academic.domain.entities.academic_period import AcademicPeriodStatus
from src.academic.domain.entities.academic_year import AcademicYearStatus
from src.academic.domain.entities.annual_review import AnnualReview, AnnualReviewStatus
from src.academic.domain.entities.deliberation import DeliberationDecision
from src.academic.domain.entities.student_academic_record import AcademicRecordStatus
from src.academic.domain.entities.student_assignment import StudentAssignmentStatus


class ManageAnnualReviews:
    """Record a school decision against the complete, validated period records."""

    def __init__(
        self, reviews: AnnualReviewRepository, years: AcademicYearRepository,
        calendars: AcademicCalendarRepository, periods: AcademicPeriodRepository,
        records: StudentAcademicRecordRepository, assignments: StudentAssignmentRepository,
    ):
        self._reviews = reviews
        self._years = years
        self._calendars = calendars
        self._periods = periods
        self._records = records
        self._assignments = assignments

    def options(self, tenant_id: UUID, student_id: UUID, year_id: UUID) -> dict:
        self._check_assignment(tenant_id, student_id, year_id)
        year = self._years.find_by_id(year_id, tenant_id)
        if year is None:
            raise ValueError("Année scolaire introuvable.")
        periods = [
            period for period in self._periods.list_by_tenant(tenant_id)
            if period.academic_year_id == year_id and period.academic_calendar_id is not None
        ]
        calendars = []
        for calendar_id in dict.fromkeys(period.academic_calendar_id for period in periods):
            if calendar_id is None:
                continue
            calendar = self._calendars.find_by_id(calendar_id, tenant_id)
            if calendar is not None:
                calendars.append({"id": calendar.id, "name": calendar.name})
        return {
            "year_closed": year.status is AcademicYearStatus.CLOSED,
            "calendars": calendars,
            "review": self._reviews.latest(student_id, year_id, tenant_id),
        }

    def prepare(
        self, tenant_id: UUID, student_id: UUID, year_id: UUID, calendar_id: UUID,
        decision: DeliberationDecision, reason: str, actor_id: UUID,
    ) -> AnnualReview:
        reason = reason.strip()
        if not reason or len(reason) > 1000:
            raise ValueError("Le motif de la décision annuelle doit contenir de 1 à 1 000 caractères.")
        sources = self._sources(tenant_id, student_id, year_id, calendar_id)
        return self._reviews.create_revision(AnnualReview(
            id=uuid4(), tenant_id=tenant_id, student_id=student_id, academic_year_id=year_id,
            academic_calendar_id=calendar_id, revision=0, decision=decision, reason=reason,
            source_records=sources, status=AnnualReviewStatus.PREPARED,
            created_by=actor_id, created_at=datetime.now(timezone.utc),
        ))

    def validate(self, tenant_id: UUID, review_id: UUID, actor_id: UUID) -> AnnualReview:
        review = self._reviews.find_by_id(review_id, tenant_id)
        if review is None:
            raise ValueError("Décision annuelle introuvable.")
        if review.status is not AnnualReviewStatus.PREPARED:
            raise ValueError("Seule une décision annuelle préparée peut être validée.")
        self._check_sources(review)
        return self._reviews.validate_latest(review, actor_id)

    def require_validated(
        self, tenant_id: UUID, review_id: UUID, student_id: UUID, year_id: UUID,
    ) -> AnnualReview:
        review = self._reviews.find_by_id(review_id, tenant_id)
        if review is None or review.student_id != student_id or review.academic_year_id != year_id:
            raise ValueError("Décision annuelle introuvable ou incompatible avec l’année source.")
        latest = self._reviews.latest(student_id, year_id, tenant_id)
        if latest is None or latest.id != review.id or review.status is not AnnualReviewStatus.VALIDATED:
            raise ValueError("La dernière décision annuelle doit être validée.")
        self._check_sources(review)
        return review

    def _check_sources(self, review: AnnualReview) -> None:
        current = self._sources(
            review.tenant_id, review.student_id, review.academic_year_id, review.academic_calendar_id,
        )
        if current != review.source_records:
            raise ValueError("Les dossiers sources ont changé. Préparez une nouvelle décision annuelle.")

    def _check_assignment(self, tenant_id: UUID, student_id: UUID, year_id: UUID) -> None:
        if not any(
            item.academic_year_id == year_id
            and item.status in {StudentAssignmentStatus.ACTIVE, StudentAssignmentStatus.CLOSED}
            for item in self._assignments.list_by_student(student_id, tenant_id)
        ):
            raise ValueError("Aucune affectation ne correspond à l’année source.")

    def _sources(
        self, tenant_id: UUID, student_id: UUID, year_id: UUID, calendar_id: UUID,
    ) -> tuple[tuple[UUID, int], ...]:
        self._check_assignment(tenant_id, student_id, year_id)
        year = self._years.find_by_id(year_id, tenant_id)
        if year is None or year.status is not AcademicYearStatus.CLOSED:
            raise ValueError("Clôturez l’année source avant la décision annuelle.")
        if self._calendars.find_by_id(calendar_id, tenant_id) is None:
            raise ValueError("Calendrier introuvable.")
        periods = sorted(
            (period for period in self._periods.list_by_tenant(tenant_id)
             if period.academic_year_id == year_id and period.academic_calendar_id == calendar_id),
            key=lambda period: (period.start_date, period.end_date, str(period.id)),
        )
        if not periods or any(period.status is not AcademicPeriodStatus.CLOSED for period in periods):
            raise ValueError("Toutes les périodes du calendrier doivent être clôturées.")
        sources = []
        for period in periods:
            record = self._records.find_by_student_and_period(student_id, period.id, tenant_id)
            if record is None or record.status is not AcademicRecordStatus.VALIDATED:
                raise ValueError(f"Le dossier de la période « {period.name} » doit être validé.")
            sources.append((period.id, record.version))
        return tuple(sources)
