import sqlite3
import time
from datetime import datetime, timezone
from uuid import UUID, uuid4

from src.academic.application.interfaces.deliberation_repository import DeliberationRepository
from src.academic.application.exceptions import DeliberationConcurrencyError
from src.academic.domain.entities.deliberation import (
    Deliberation,
    DeliberationDecision,
    DeliberationStatus,
)
from src.infrastructure.persistence.database import SQLiteDatabase
from src.infrastructure.repositories.sqlite_lifecycle_audit_repository import (
    SQLiteLifecycleAuditRepository,
)


_SAVE_MAX_ATTEMPTS = 3
_SAVE_RETRY_DELAY_SECONDS = 0.05


class SQLiteDeliberationRepository(DeliberationRepository):
    def __init__(self, database: SQLiteDatabase):
        self._database = database

    def save(self, deliberation: Deliberation) -> Deliberation:
        last_error: sqlite3.Error | None = None
        for attempt in range(1, _SAVE_MAX_ATTEMPTS + 1):
            try:
                return self._insert(deliberation)
            except sqlite3.IntegrityError as exc:
                if not self._is_expected_unique_conflict(exc):
                    raise
                existing = self._find_conflicting_existing(deliberation)
                if existing is not None:
                    return existing
                last_error = exc
            except sqlite3.OperationalError as exc:
                if not self._is_transient_lock(exc):
                    raise
                last_error = exc
            if attempt < _SAVE_MAX_ATTEMPTS:
                time.sleep(_SAVE_RETRY_DELAY_SECONDS * attempt)
        if last_error is None:
            raise RuntimeError("Deliberation persistence retries ended without an error.")
        raise last_error

    def _insert(self, deliberation: Deliberation) -> Deliberation:
        now = deliberation.created_at or datetime.now().astimezone()
        saved = Deliberation(
            student_id=deliberation.student_id, average=deliberation.average,
            failed_subjects=deliberation.failed_subjects, decision=deliberation.decision,
            tenant_id=deliberation.tenant_id, academic_period_id=deliberation.academic_period_id,
            scope=deliberation.scope,
            record_version=deliberation.record_version, id=deliberation.id or uuid4(),
            status=deliberation.status, version=deliberation.version,
            created_by=deliberation.created_by, created_at=now,
            validated_by=deliberation.validated_by, validated_at=deliberation.validated_at,
            rejected_by=deliberation.rejected_by, rejected_at=deliberation.rejected_at,
            rejection_reason=deliberation.rejection_reason,
            report_card_id=deliberation.report_card_id,
            previous_version_id=deliberation.previous_version_id,
            grading_scale=deliberation.grading_scale,
            policy_profile_id=deliberation.policy_profile_id,
            policy_version=deliberation.policy_version,
            policy_snapshot_json=deliberation.policy_snapshot_json,
        )
        with self._database.connect() as connection:
            connection.execute("""INSERT INTO academic_deliberations
                (id, tenant_id, student_id, academic_period_id, record_version, average,
                 failed_subjects, decision, status, version, created_by, created_at,
                 validated_by, validated_at, lifecycle_status, rejected_by,
                 rejected_at, rejection_reason, report_card_id, grading_scale,
                 policy_profile_id, policy_version, policy_snapshot_json, scope)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", (
                    str(saved.id), str(saved.tenant_id), str(saved.student_id),
                    str(saved.academic_period_id), saved.record_version, saved.average,
                    saved.failed_subjects, saved.decision.value, saved.status.value, saved.version,
                    str(saved.created_by), now.isoformat(),
                    str(saved.validated_by) if saved.validated_by else None,
                    saved.validated_at.isoformat() if saved.validated_at else None,
                    saved.status.value,
                    str(saved.rejected_by) if saved.rejected_by else None,
                    saved.rejected_at.isoformat() if saved.rejected_at else None,
                    saved.rejection_reason,
                    str(saved.report_card_id) if saved.report_card_id else None,
                    saved.grading_scale,
                    str(saved.policy_profile_id) if saved.policy_profile_id else None,
                    saved.policy_version,
                    saved.policy_snapshot_json,
                    saved.scope.value,
                ))
            if saved.lifecycle_event is not None:
                SQLiteLifecycleAuditRepository.save_event(
                    saved.lifecycle_event,
                    connection,
                )
        return saved

    @staticmethod
    def _is_expected_unique_conflict(exc: sqlite3.IntegrityError) -> bool:
        code = getattr(exc, "sqlite_errorcode", None)
        if code is not None and (code & 0xFF) != sqlite3.SQLITE_CONSTRAINT:
            return False
        message = str(exc)
        return (
            "UNIQUE constraint failed" in message
            and "academic_deliberations." in message
        )

    @staticmethod
    def _is_transient_lock(exc: sqlite3.OperationalError) -> bool:
        code = getattr(exc, "sqlite_errorcode", None)
        if code is not None and (code & 0xFF) in (
            sqlite3.SQLITE_BUSY,
            sqlite3.SQLITE_LOCKED,
        ):
            return True
        message = str(exc).lower()
        return "database is locked" in message or "database table is locked" in message

    def _find_conflicting_existing(self, deliberation: Deliberation) -> Deliberation | None:
        if deliberation.record_version is None:
            return None
        existing = self.find_for_record(
            deliberation.tenant_id,
            deliberation.student_id,
            deliberation.academic_period_id,
            deliberation.record_version,
        )
        if existing is None:
            return None
        if (
            existing.tenant_id != deliberation.tenant_id
            or existing.student_id != deliberation.student_id
            or existing.academic_period_id != deliberation.academic_period_id
            or existing.record_version != deliberation.record_version
        ):
            return None
        if existing.scope is not deliberation.scope:
            raise ValueError("Une délibération de portée différente existe déjà pour cette version du dossier.")
        if (
            existing.policy_profile_id != deliberation.policy_profile_id
            or existing.policy_version != deliberation.policy_version
            or existing.policy_snapshot_json != deliberation.policy_snapshot_json
        ):
            raise ValueError("La politique de la délibération existante ne correspond pas à la nouvelle demande.")
        return existing

    def find_by_id(self, deliberation_id, tenant_id):
        with self._database.connect() as connection:
            row = connection.execute("SELECT * FROM academic_deliberations WHERE id = ? AND tenant_id = ?", (str(deliberation_id), str(tenant_id))).fetchone()
        if row is None:
            return None
        return self._from_row(row)

    def find_for_record(
        self,
        tenant_id,
        student_id,
        academic_period_id,
        record_version: int,
    ):
        with self._database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM academic_deliberations "
                "WHERE tenant_id = ? AND student_id = ? AND academic_period_id = ? "
                "AND record_version = ? ORDER BY version DESC LIMIT 1",
                (
                    str(tenant_id),
                    str(student_id),
                    str(academic_period_id),
                    int(record_version),
                ),
            ).fetchone()
        if row is None:
            return None
        return self._from_row(row)

    @staticmethod
    def _from_row(row):
        return Deliberation(
            student_id=UUID(row["student_id"]), average=row["average"],
            failed_subjects=row["failed_subjects"],
            decision=DeliberationDecision(row["decision"]),
            tenant_id=UUID(row["tenant_id"]),
            academic_period_id=UUID(row["academic_period_id"]),
            scope=row["scope"] if "scope" in row.keys() else "PERIOD",
            record_version=row["record_version"], id=UUID(row["id"]),
            status=DeliberationStatus(
                row["lifecycle_status"]
                if "lifecycle_status" in row.keys()
                else (
                    "ISSUED" if row["status"] == "SUPERSEDED" else row["status"]
                )
            ),
            version=row["version"],
            created_by=UUID(row["created_by"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            validated_by=UUID(row["validated_by"]) if row["validated_by"] else None,
            validated_at=datetime.fromisoformat(row["validated_at"]) if row["validated_at"] else None,
            rejected_by=UUID(row["rejected_by"]) if row["rejected_by"] else None,
            rejected_at=datetime.fromisoformat(row["rejected_at"]) if row["rejected_at"] else None,
            rejection_reason=row["rejection_reason"] if "rejection_reason" in row.keys() else None,
            report_card_id=UUID(row["report_card_id"]) if row["report_card_id"] else None,
            grading_scale=row["grading_scale"] if "grading_scale" in row.keys() else 20.0,
            policy_profile_id=UUID(row["policy_profile_id"]) if "policy_profile_id" in row.keys() and row["policy_profile_id"] else None,
            policy_version=row["policy_version"] if "policy_version" in row.keys() else None,
            policy_snapshot_json=row["policy_snapshot_json"] if "policy_snapshot_json" in row.keys() else None,
        )

    def validate(
        self,
        deliberation_id,
        tenant_id,
        expected_version,
        actor_id,
        actor_role: str = "ADMIN",
    ):
        validated_at = datetime.now(timezone.utc)
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            current = connection.execute(
                "SELECT * FROM academic_deliberations "
                "WHERE id = ? AND tenant_id = ?",
                (str(deliberation_id), str(tenant_id)),
            ).fetchone()
            if current is None:
                raise DeliberationConcurrencyError(
                    "La délibération est introuvable."
                )
            transitioned = self._from_row(current).validate(
                actor_id,
                actor_role,
                validated_at,
            )
            updated = connection.execute(
                """
                UPDATE academic_deliberations
                SET status = 'VALIDATED', version = version + 1,
                    lifecycle_status = 'VALIDATED',
                    validated_by = ?, validated_at = ?
                WHERE id = ? AND tenant_id = ?
                  AND status = 'PREPARED' AND version = ?
                """,
                (
                    str(actor_id), validated_at.isoformat(),
                    str(deliberation_id), str(tenant_id), expected_version,
                ),
            )
            if updated.rowcount != 1:
                raise DeliberationConcurrencyError(
                    "La délibération a déjà été validée ou modifiée."
                )
            if transitioned.lifecycle_event is not None:
                SQLiteLifecycleAuditRepository.save_event(
                    transitioned.lifecycle_event,
                    connection,
                )
            row = connection.execute(
                "SELECT * FROM academic_deliberations WHERE id = ? AND tenant_id = ?",
                (str(deliberation_id), str(tenant_id)),
            ).fetchone()
        return self._from_row(row)

    def reject(
        self,
        deliberation_id,
        tenant_id,
        expected_version,
        actor_id,
        reason: str,
        actor_role: str = "ADMIN",
    ):
        rejected_at = datetime.now(timezone.utc)
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            current = connection.execute(
                "SELECT * FROM academic_deliberations "
                "WHERE id = ? AND tenant_id = ?",
                (str(deliberation_id), str(tenant_id)),
            ).fetchone()
            if current is None:
                raise DeliberationConcurrencyError(
                    "La délibération est introuvable."
                )
            transitioned = self._from_row(current).reject(
                actor_id,
                actor_role,
                reason,
                rejected_at,
            )
            updated = connection.execute(
                """
                UPDATE academic_deliberations
                SET version = version + 1,
                    lifecycle_status = 'REJECTED',
                    rejected_by = ?, rejected_at = ?, rejection_reason = ?
                WHERE id = ? AND tenant_id = ?
                  AND lifecycle_status = 'PREPARED' AND version = ?
                """,
                (
                    str(actor_id),
                    rejected_at.isoformat(),
                    transitioned.rejection_reason,
                    str(deliberation_id),
                    str(tenant_id),
                    expected_version,
                ),
            )
            if updated.rowcount != 1:
                raise DeliberationConcurrencyError(
                    "La délibération a déjà été traitée ou modifiée."
                )
            if transitioned.lifecycle_event is not None:
                SQLiteLifecycleAuditRepository.save_event(
                    transitioned.lifecycle_event,
                    connection,
                )
            row = connection.execute(
                "SELECT * FROM academic_deliberations WHERE id = ? AND tenant_id = ?",
                (str(deliberation_id), str(tenant_id)),
            ).fetchone()
        return self._from_row(row)
