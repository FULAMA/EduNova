from datetime import date, datetime, time
from uuid import UUID, uuid4

from src.infrastructure.persistence.database import SQLiteDatabase
from src.timetable.application.dto.timetable_class_option import TimetableClassOption
from src.timetable.application.interfaces.timetable_session_repository import (
    TimetableSessionRepository,
)
from src.timetable.domain.entities.timetable_session import (
    TimetableSession,
    TimetableSessionStatus,
)


class SQLiteTimetableSessionRepository(TimetableSessionRepository):
    def __init__(self, database: SQLiteDatabase):
        self._database = database

    def create_draft(self, session: TimetableSession) -> TimetableSession:
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            assignment = connection.execute(
                """
                SELECT 1 FROM teacher_assignments
                WHERE tenant_id = ? AND teacher_user_id = ?
                  AND academic_class_id = ? AND subject_id = ?
                  AND academic_year_id = ? AND revoked_at IS NULL
                """,
                (
                    str(session.tenant_id), str(session.teacher_user_id),
                    str(session.academic_class_id), str(session.subject_id),
                    str(session.academic_year_id),
                ),
            ).fetchone()
            if assignment is None:
                raise ValueError("Affectation enseignant active introuvable pour cette classe et cette matière.")

            if session.academic_option_id is not None:
                option = connection.execute(
                    """
                    SELECT 1 FROM class_options
                    WHERE tenant_id = ? AND academic_class_id = ?
                      AND academic_option_id = ? AND active = 1
                    LIMIT 1
                    """,
                    (str(session.tenant_id), str(session.academic_class_id), str(session.academic_option_id)),
                ).fetchone()
                if option is None:
                    raise ValueError("Le groupe/option n'appartient pas à cette classe ou est inactif.")

            class_subject = connection.execute(
                """
                SELECT 1 FROM class_subjects
                WHERE tenant_id = ? AND academic_class_id = ?
                  AND subject_id = ? AND active = 1
                  AND (
                    (academic_option_id IS NULL AND ? IS NULL)
                    OR (academic_option_id IS NULL)
                    OR academic_option_id = ?
                  )
                LIMIT 1
                """,
                (
                    str(session.tenant_id), str(session.academic_class_id),
                    str(session.subject_id),
                    str(session.academic_option_id) if session.academic_option_id else None,
                    str(session.academic_option_id) if session.academic_option_id else None,
                ),
            ).fetchone()
            if class_subject is None:
                raise ValueError("Cette matière n'est pas active dans la classe sélectionnée.")

            year = connection.execute(
                """
                SELECT start_date, end_date, status FROM academic_years
                WHERE tenant_id = ? AND id = ?
                """,
                (str(session.tenant_id), str(session.academic_year_id)),
            ).fetchone()
            if year is None:
                raise ValueError("Année scolaire introuvable dans cet établissement.")
            if year["status"] == "CLOSED":
                raise ValueError("Impossible de planifier une séance dans une année clôturée.")
            if not year["start_date"] <= session.session_date.isoformat() <= year["end_date"]:
                raise ValueError("La date de la séance doit appartenir à l'année scolaire.")

            connection.execute(
                """
                INSERT INTO timetable_sessions (
                    id, tenant_id, academic_class_id, academic_option_id,
                    subject_id, teacher_user_id, academic_year_id, session_date,
                    starts_at, ends_at, room, status, created_by, created_at, updated_at, version
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'DRAFT', ?, ?, ?, 1)
                """,
                (
                    str(session.id), str(session.tenant_id), str(session.academic_class_id),
                    str(session.academic_option_id) if session.academic_option_id else None,
                    str(session.subject_id), str(session.teacher_user_id),
                    str(session.academic_year_id), session.session_date.isoformat(),
                    session.starts_at.strftime("%H:%M"), session.ends_at.strftime("%H:%M"),
                    session.room, str(session.created_by), session.created_at.isoformat(),
                    session.updated_at.isoformat(),
                ),
            )
            self._insert_event(
                connection, session.tenant_id, session.id, "CREATED",
                session.created_by, session.created_at,
            )
        return session

    def find_by_id(self, tenant_id: UUID, session_id: UUID) -> TimetableSession | None:
        with self._database.connect() as connection:
            row = connection.execute(
                """
                SELECT * FROM timetable_sessions
                WHERE tenant_id = ? AND id = ?
                """,
                (str(tenant_id), str(session_id)),
            ).fetchone()
        return self._map_row(row) if row is not None else None

    def list_sessions(
        self,
        tenant_id: UUID,
        date_from: date | None = None,
        date_to: date | None = None,
        academic_class_id: UUID | None = None,
        teacher_user_id: UUID | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[TimetableSession, ...]:
        query = "SELECT * FROM timetable_sessions WHERE tenant_id = ?"
        params: list[str] = [str(tenant_id)]
        if date_from is not None:
            query += " AND session_date >= ?"
            params.append(date_from.isoformat())
        if date_to is not None:
            query += " AND session_date <= ?"
            params.append(date_to.isoformat())
        if academic_class_id is not None:
            query += " AND academic_class_id = ?"
            params.append(str(academic_class_id))
        if teacher_user_id is not None:
            query += " AND teacher_user_id = ?"
            params.append(str(teacher_user_id))
        query += " ORDER BY session_date, starts_at, id LIMIT ? OFFSET ?"
        params.extend([str(limit), str(offset)])
        with self._database.connect() as connection:
            rows = connection.execute(query, params).fetchall()
        return tuple(self._map_row(row) for row in rows)

    def list_class_options(
        self, tenant_id: UUID, academic_class_id: UUID
    ) -> tuple[TimetableClassOption, ...]:
        with self._database.connect() as connection:
            rows = connection.execute(
                """
                SELECT ao.id, ao.name
                FROM class_options co
                JOIN academic_options ao
                  ON ao.tenant_id = co.tenant_id AND ao.id = co.academic_option_id
                WHERE co.tenant_id = ? AND co.academic_class_id = ?
                  AND co.active = 1 AND ao.active = 1
                ORDER BY ao.name, ao.id
                """,
                (str(tenant_id), str(academic_class_id)),
            ).fetchall()
        return tuple(TimetableClassOption(id=UUID(row["id"]), name=row["name"]) for row in rows)

    def publish(
        self, tenant_id: UUID, session_id: UUID, actor_id: UUID, occurred_at: datetime
    ) -> tuple[TimetableSession | None, tuple[str, ...]]:
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                """
                SELECT * FROM timetable_sessions
                WHERE tenant_id = ? AND id = ?
                """,
                (str(tenant_id), str(session_id)),
            ).fetchone()
            if row is None:
                raise ValueError("Séance introuvable dans cet établissement.")
            if row["status"] != TimetableSessionStatus.DRAFT.value:
                raise ValueError("Seule une séance brouillon peut être publiée.")

            conflicts = connection.execute(
                """
                SELECT id, academic_class_id, academic_option_id, teacher_user_id, room
                FROM timetable_sessions
                WHERE tenant_id = ? AND session_date = ? AND id != ?
                  AND status IN ('PUBLISHED', 'HELD', 'CLOSED')
                  AND starts_at < ? AND ends_at > ?
                  AND (
                    (
                      academic_class_id = ?
                      AND (academic_option_id IS NULL OR ? IS NULL OR academic_option_id = ?)
                    )
                    OR teacher_user_id = ?
                    OR (
                      ? IS NOT NULL AND room IS NOT NULL
                      AND lower(trim(room)) = lower(trim(?))
                    )
                  )
                ORDER BY id
                """,
                (
                    str(tenant_id), row["session_date"], str(session_id),
                    row["ends_at"], row["starts_at"], row["academic_class_id"],
                    row["academic_option_id"], row["academic_option_id"],
                    row["teacher_user_id"], row["room"], row["room"],
                ),
            ).fetchall()
            if conflicts:
                return None, tuple(str(conflict["id"]) for conflict in conflicts)

            connection.execute(
                """
                UPDATE timetable_sessions
                SET status = 'PUBLISHED', updated_at = ?, version = version + 1
                WHERE tenant_id = ? AND id = ? AND status = 'DRAFT'
                """,
                (occurred_at.isoformat(), str(tenant_id), str(session_id)),
            )
            self._insert_event(
                connection, tenant_id, session_id, "PUBLISHED", actor_id, occurred_at,
            )
            updated = connection.execute(
                """
                SELECT * FROM timetable_sessions
                WHERE tenant_id = ? AND id = ?
                """,
                (str(tenant_id), str(session_id)),
            ).fetchone()
        return self._map_row(updated), ()

    @staticmethod
    def _insert_event(
        connection,
        tenant_id: UUID,
        session_id: UUID,
        event_type: str,
        actor_id: UUID,
        occurred_at: datetime,
    ) -> None:
        connection.execute(
            """
            INSERT INTO timetable_session_events (
                event_id, tenant_id, session_id, event_type, actor_id, reason, occurred_at
            ) VALUES (?, ?, ?, ?, ?, NULL, ?)
            """,
            (
                str(uuid4()), str(tenant_id), str(session_id), event_type,
                str(actor_id), occurred_at.isoformat(),
            ),
        )

    @staticmethod
    def _map_row(row) -> TimetableSession:
        return TimetableSession(
            id=UUID(row["id"]),
            tenant_id=UUID(row["tenant_id"]),
            academic_class_id=UUID(row["academic_class_id"]),
            academic_option_id=UUID(row["academic_option_id"]) if row["academic_option_id"] else None,
            subject_id=UUID(row["subject_id"]),
            teacher_user_id=UUID(row["teacher_user_id"]),
            academic_year_id=UUID(row["academic_year_id"]),
            session_date=date.fromisoformat(row["session_date"]),
            starts_at=time.fromisoformat(row["starts_at"]),
            ends_at=time.fromisoformat(row["ends_at"]),
            room=row["room"],
            status=TimetableSessionStatus(row["status"]),
            created_by=UUID(row["created_by"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
            version=row["version"],
        )
