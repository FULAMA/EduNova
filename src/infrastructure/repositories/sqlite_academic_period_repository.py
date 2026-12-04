from datetime import date
from uuid import UUID

from src.academic.application.interfaces.academic_period_repository import (
    AcademicPeriodRepository,
)
from src.academic.domain.entities.academic_period import AcademicPeriod
from src.academic.domain.entities.academic_period import AcademicPeriodStatus
from src.infrastructure.persistence.database import SQLiteDatabase
from src.infrastructure.repositories.sqlite_lifecycle_audit_repository import (
    SQLiteLifecycleAuditRepository,
)


class SQLiteAcademicPeriodRepository(AcademicPeriodRepository):
    def __init__(self, database: SQLiteDatabase):
        self._database = database

    def list_by_tenant(self, tenant_id: UUID) -> list[AcademicPeriod]:
        with self._database.connect() as connection:
            rows = connection.execute(
                "SELECT id, tenant_id, name, start_date, end_date, academic_year_id, academic_calendar_id, status FROM academic_periods "
                "WHERE tenant_id = ? ORDER BY start_date DESC, name COLLATE NOCASE",
                (str(tenant_id),),
            ).fetchall()
        return [
            AcademicPeriod(
                id=UUID(row["id"]),
                tenant_id=UUID(row["tenant_id"]),
                name=row["name"],
                start_date=date.fromisoformat(row["start_date"]),
                end_date=date.fromisoformat(row["end_date"]),
                academic_year_id=UUID(row["academic_year_id"]) if row["academic_year_id"] else None,
                status=AcademicPeriodStatus(row["status"]),
                academic_calendar_id=UUID(row["academic_calendar_id"]) if row["academic_calendar_id"] else None,
            )
            for row in rows
        ]

    def find_by_id(self, period_id: UUID, tenant_id: UUID) -> AcademicPeriod | None:
        with self._database.connect() as connection:
            row = connection.execute(
                "SELECT id, tenant_id, name, start_date, end_date, academic_year_id, academic_calendar_id, status FROM academic_periods "
                "WHERE id = ? AND tenant_id = ?", (str(period_id), str(tenant_id)),
            ).fetchone()
        if row is None:
            return None
        return AcademicPeriod(
            id=UUID(row["id"]),
            tenant_id=UUID(row["tenant_id"]),
            name=row["name"],
            start_date=date.fromisoformat(row["start_date"]),
            end_date=date.fromisoformat(row["end_date"]),
            academic_year_id=UUID(row["academic_year_id"]) if row["academic_year_id"] else None,
            status=AcademicPeriodStatus(row["status"]),
            academic_calendar_id=UUID(row["academic_calendar_id"]) if row["academic_calendar_id"] else None,
        )

    def save(self, period: AcademicPeriod) -> None:
        with self._database.connect() as connection:
            if period.academic_calendar_id is not None:
                overlapping = connection.execute(
                    """
                    SELECT 1 FROM academic_periods
                    WHERE tenant_id = ? AND academic_calendar_id = ?
                      AND id != ?
                      AND start_date <= ? AND end_date >= ?
                    LIMIT 1
                    """,
                    (
                        str(period.tenant_id),
                        str(period.academic_calendar_id),
                        str(period.id),
                        period.end_date.isoformat(),
                        period.start_date.isoformat(),
                    ),
                ).fetchone()
            else:
                overlapping = connection.execute(
                    """
                    SELECT 1 FROM academic_periods
                    WHERE tenant_id = ? AND academic_calendar_id IS NULL
                      AND academic_year_id IS ?
                      AND id != ?
                      AND start_date <= ? AND end_date >= ?
                    LIMIT 1
                    """,
                    (
                        str(period.tenant_id),
                        str(period.academic_year_id)
                        if period.academic_year_id
                        else None,
                        str(period.id),
                        period.end_date.isoformat(),
                        period.start_date.isoformat(),
                    ),
                ).fetchone()
            if overlapping is not None:
                raise ValueError(
                    "Les périodes d'un même calendrier ne peuvent pas se chevaucher."
                )
            existing = connection.execute(
                "SELECT 1 FROM academic_periods WHERE tenant_id = ? AND id = ?",
                (str(period.tenant_id), str(period.id)),
            ).fetchone()
            if existing is None:
                connection.execute(
                    """
                    INSERT INTO academic_periods
                        (id, tenant_id, name, start_date, end_date,
                         academic_year_id, academic_calendar_id, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(period.id),
                        str(period.tenant_id),
                        period.name,
                        period.start_date.isoformat(),
                        period.end_date.isoformat(),
                        str(period.academic_year_id) if period.academic_year_id else None,
                        str(period.academic_calendar_id) if period.academic_calendar_id else None,
                        period.status.value,
                    ),
                )
            else:
                connection.execute(
                    """
                    UPDATE academic_periods SET
                        name = ?,
                        start_date = ?,
                        end_date = ?,
                        academic_year_id = ?,
                        academic_calendar_id = ?,
                        status = ?
                    WHERE tenant_id = ? AND id = ?
                    """,
                    (
                        period.name,
                        period.start_date.isoformat(),
                        period.end_date.isoformat(),
                        str(period.academic_year_id) if period.academic_year_id else None,
                        str(period.academic_calendar_id) if period.academic_calendar_id else None,
                        period.status.value,
                        str(period.tenant_id),
                        str(period.id),
                    ),
                )
            if period.lifecycle_event is not None:
                SQLiteLifecycleAuditRepository.save_event(
                    period.lifecycle_event,
                    connection,
                )
