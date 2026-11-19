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
        row = self._db.fetch_one(
            "SELECT MAX(created_at) as last_modified FROM students WHERE tenant_id = ?",
            (str(tenant_id),),
        )
        resources["students"] = {
            "last_modified": row["last_modified"] if row and row["last_modified"] else None,
        }

        # Attendance
        row = self._db.fetch_one(
            "SELECT MAX(recorded_at) as last_modified FROM attendance WHERE tenant_id = ?",
            (str(tenant_id),),
        )
        resources["attendance"] = {
            "last_modified": row["last_modified"] if row and row["last_modified"] else None,
        }

        return {
            "tenant_id": str(tenant_id),
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "resources": resources,
        }

    def batch_sync_attendance(self, tenant_id: UUID, records: list[dict]) -> dict:
        """Synchronise un lot de présences enregistrées hors-ligne."""
        synced = 0
        errors = []

        for record in records:
            try:
                self._db.execute(
                    """INSERT OR IGNORE INTO attendance
                    (id, tenant_id, student_id, class_id, academic_year_id,
                     period_id, date, status, recorded_at, recorded_by)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        record.get("id"), str(tenant_id),
                        record.get("student_id"), record.get("class_id"),
                        record.get("academic_year_id"), record.get("period_id"),
                        record.get("date"), record.get("status"),
                        record.get("recorded_at"), record.get("recorded_by"),
                    ),
                )
                synced += 1
            except Exception as e:
                errors.append({"record_id": record.get("id"), "error": str(e)})

        return {
            "synced": synced,
            "errors": errors,
            "total": len(records),
        }
