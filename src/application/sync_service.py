from datetime import datetime, timezone
from uuid import UUID

from src.infrastructure.persistence.database import SQLiteDatabase


class SyncService:
    def __init__(self, database: SQLiteDatabase):
        self._db = database

    def get_manifest(self, tenant_id: UUID) -> dict:
        """Retourne les timestamps de dernière modification par ressource."""
        resources = {}

        # Students
        with self._db.connect() as connection:
            row = connection.execute(
                "SELECT MAX(created_at) as last_modified FROM students WHERE tenant_id = ?",
                (str(tenant_id),),
            ).fetchone()
        resources["students"] = {
            "last_modified": row["last_modified"] if row and row["last_modified"] else None,
        }

        # Attendance
        with self._db.connect() as connection:
            row = connection.execute(
                """
                SELECT MAX(recorded_at) as last_modified
                FROM attendance_records WHERE tenant_id = ?
                """,
                (str(tenant_id),),
            ).fetchone()
        resources["attendance"] = {
            "last_modified": row["last_modified"] if row and row["last_modified"] else None,
        }

        return {
            "tenant_id": str(tenant_id),
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "resources": resources,
        }

    def batch_sync_attendance(
        self,
        tenant_id: UUID,
        records: list[dict],
        recorded_by: UUID | None = None,
    ) -> dict:
        """Synchronise un lot de présences enregistrées hors-ligne."""
        synced = 0
        errors = []

        for record in records:
            try:
                author_id = str(recorded_by) if recorded_by is not None else record.get("recorded_by")
                with self._db.connect() as connection:
                    existing = connection.execute(
                        "SELECT 1 FROM attendance_records WHERE tenant_id = ? AND id = ?",
                        (str(tenant_id), str(record.get("id"))),
                    ).fetchone()
                    if existing is not None:
                        synced += 1
                        continue
                    connection.execute(
                        """
                        INSERT INTO attendance_records (
                            id, tenant_id, student_id, academic_class_id,
                            academic_year_id, academic_period_id, attendance_date,
                            status, justified, recorded_by, version,
                            justification_status, make_up_status
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?, 1,
                                  'NOT_APPLICABLE', 'NOT_REQUIRED')
                        """,
                        (
                            str(record.get("id")),
                            str(tenant_id),
                            str(record.get("student_id")),
                            str(record.get("academic_class_id") or record.get("class_id")),
                            str(record.get("academic_year_id")),
                            str(record.get("academic_period_id") or record.get("period_id")),
                            str(record.get("attendance_date") or record.get("date")),
                            str(record.get("status")),
                            str(author_id) if author_id is not None else None,
                        ),
                    )
                    synced += 1
            except Exception as e:
                errors.append({"record_id": str(record.get("id")), "error": str(e)})

        return {
            "synced": synced,
            "errors": errors,
            "total": len(records),
        }
