import json
from datetime import datetime, timezone
from uuid import UUID

from src.academic.application.interfaces.annual_review_repository import AnnualReviewRepository
from src.academic.domain.entities.annual_review import AnnualReview, AnnualReviewStatus
from src.academic.domain.entities.deliberation import DeliberationDecision
from src.infrastructure.persistence.database import SQLiteDatabase


class SQLiteAnnualReviewRepository(AnnualReviewRepository):
    def __init__(self, database: SQLiteDatabase):
        self._database = database

    def create_revision(self, review: AnnualReview) -> AnnualReview:
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT COALESCE(MAX(revision), 0) + 1 AS next_revision FROM annual_reviews "
                "WHERE tenant_id = ? AND student_id = ? AND academic_year_id = ?",
                (str(review.tenant_id), str(review.student_id), str(review.academic_year_id)),
            ).fetchone()
            revision = row["next_revision"]
            connection.execute(
                """INSERT INTO annual_reviews
                (id, tenant_id, student_id, academic_year_id, academic_calendar_id, revision,
                 decision, reason, source_records_json, status, created_by, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (str(review.id), str(review.tenant_id), str(review.student_id),
                 str(review.academic_year_id), str(review.academic_calendar_id), revision,
                 review.decision.value, review.reason,
                 json.dumps([(str(period), version) for period, version in review.source_records]),
                 review.status.value, str(review.created_by), review.created_at.isoformat()),
            )
            saved = connection.execute("SELECT * FROM annual_reviews WHERE id = ?", (str(review.id),)).fetchone()
        return self._from_row(saved)

    def find_by_id(self, review_id: UUID, tenant_id: UUID) -> AnnualReview | None:
        with self._database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM annual_reviews WHERE id = ? AND tenant_id = ?",
                (str(review_id), str(tenant_id)),
            ).fetchone()
        return self._from_row(row) if row else None

    def latest(self, student_id: UUID, year_id: UUID, tenant_id: UUID) -> AnnualReview | None:
        with self._database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM annual_reviews WHERE tenant_id = ? AND student_id = ? "
                "AND academic_year_id = ? ORDER BY revision DESC LIMIT 1",
                (str(tenant_id), str(student_id), str(year_id)),
            ).fetchone()
        return self._from_row(row) if row else None

    def validate_latest(self, review: AnnualReview, actor_id: UUID) -> AnnualReview:
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            result = connection.execute(
                """UPDATE annual_reviews SET status = 'VALIDATED', validated_by = ?, validated_at = ?
                WHERE id = ? AND tenant_id = ? AND status = 'PREPARED'
                  AND revision = (SELECT MAX(revision) FROM annual_reviews
                    WHERE tenant_id = ? AND student_id = ? AND academic_year_id = ?)""",
                (str(actor_id), datetime.now(timezone.utc).isoformat(), str(review.id),
                 str(review.tenant_id), str(review.tenant_id), str(review.student_id),
                 str(review.academic_year_id)),
            )
            if result.rowcount != 1:
                raise ValueError("Cette décision annuelle a déjà été validée ou remplacée.")
            row = connection.execute("SELECT * FROM annual_reviews WHERE id = ?", (str(review.id),)).fetchone()
        return self._from_row(row)

    @staticmethod
    def _from_row(row) -> AnnualReview:
        return AnnualReview(
            id=UUID(row["id"]), tenant_id=UUID(row["tenant_id"]),
            student_id=UUID(row["student_id"]), academic_year_id=UUID(row["academic_year_id"]),
            academic_calendar_id=UUID(row["academic_calendar_id"]), revision=row["revision"],
            decision=DeliberationDecision(row["decision"]), reason=row["reason"],
            source_records=tuple((UUID(period), int(version)) for period, version in json.loads(row["source_records_json"])),
            status=AnnualReviewStatus(row["status"]), created_by=UUID(row["created_by"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            validated_by=UUID(row["validated_by"]) if row["validated_by"] else None,
            validated_at=datetime.fromisoformat(row["validated_at"]) if row["validated_at"] else None,
        )
