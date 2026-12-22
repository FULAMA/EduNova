import json
import math
import sqlite3
from datetime import datetime, timezone
from sqlite3 import Connection
from uuid import UUID, uuid4

from src.academic.application.interfaces.student_academic_record_repository import (
    StudentAcademicRecordRepository,
)
from src.academic.application.exceptions import AcademicRecordConcurrencyError
from src.academic.application.exceptions import AcademicRecordHistoryReadError
from src.academic.domain.entities.student_academic_record import (
    AcademicRecordStatus,
    StudentAcademicRecord,
)
from src.academic.domain.value_objects.subject_result import SubjectResult
from src.academic.domain.policies.academic_policy import AcademicPolicy
from src.academic.domain.events.subject_result_consolidated import SubjectResultConsolidated
from src.infrastructure.persistence.database import SQLiteDatabase
from src.infrastructure.events.sqlite_outbox_repository import SQLiteOutboxRepository
from src.shared.domain.events.domain_event import DomainEvent


class SQLiteStudentAcademicRecordRepository(
    StudentAcademicRecordRepository
):
    def __init__(self, database: SQLiteDatabase):
        self._database = database

    def save(
        self,
        record: StudentAcademicRecord,
        *,
        expected_version: int | None = None,
        operation: str = "SAVE",
        actor_id: UUID | None = None,
        reason: str | None = None,
        events: tuple[DomainEvent, ...] = (),
    ) -> None:
        with self._database.connect() as connection:
            key = (
                str(record.student_id),
                str(record.academic_period_id),
                str(record.tenant_id),
            )
            if expected_version is None:
                try:
                    connection.execute(
                        """
                        INSERT INTO student_academic_records (
                            student_id, academic_period_id, tenant_id,
                            general_average, failed_subjects, credits_obtained,
                            total_credits, version, status, grading_scale,
                            policy_profile_id, policy_version, policy_snapshot_json
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            *key,
                            record.general_average,
                            record.failed_subjects,
                            record.credits_obtained,
                            record.total_credits,
                            record.version,
                            record.status.value,
                            record.grading_scale,
                            str(record.policy_profile_id) if record.policy_profile_id else None,
                            record.policy_version,
                            record.policy_snapshot_json,
                        ),
                    )
                except sqlite3.IntegrityError as exc:
                    if "student_academic_records" in str(exc) and (
                        "UNIQUE constraint failed" in str(exc)
                        or "PRIMARY KEY" in str(exc)
                    ):
                        raise ValueError("Academic record already exists") from exc
                    raise
            else:
                updated = connection.execute(
                    """
                    UPDATE student_academic_records
                    SET general_average = ?, failed_subjects = ?,
                        credits_obtained = ?, total_credits = ?,
                        version = ?, status = ?, grading_scale = ?,
                        policy_profile_id = ?, policy_version = ?, policy_snapshot_json = ?
                    WHERE student_id = ? AND academic_period_id = ?
                      AND tenant_id = ? AND version = ?
                    """,
                    (
                        record.general_average,
                        record.failed_subjects,
                        record.credits_obtained,
                        record.total_credits,
                        record.version,
                        record.status.value,
                        record.grading_scale,
                        str(record.policy_profile_id) if record.policy_profile_id else None,
                        record.policy_version,
                        record.policy_snapshot_json,
                        *key,
                        expected_version,
                    ),
                )
                if updated.rowcount != 1:
                    raise AcademicRecordConcurrencyError(
                        "Le dossier académique a été modifié. Rechargez-le avant de réessayer."
                    )

            connection.execute(
                """
                DELETE FROM subject_results
                WHERE student_id = ?
                  AND academic_period_id = ?
                  AND tenant_id = ?
                """,
                key,
            )

            connection.executemany(
                """
                INSERT INTO subject_results (
                    student_id,
                    academic_period_id,
                    tenant_id,
                    subject_id,
                    average,
                    coefficient,
                    position
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        str(record.student_id),
                        str(record.academic_period_id),
                        str(record.tenant_id),
                        str(result.subject_id),
                        result.average,
                        result.coefficient,
                        position,
                    )
                    for position, result in enumerate(
                        record.subject_results
                    )
                ],
            )

            self._append_history(connection, record, operation, actor_id, reason)
            for event in events:
                SQLiteOutboxRepository.enqueue(connection, event)

    @staticmethod
    def _append_history(
        connection: Connection,
        record: StudentAcademicRecord,
        operation: str,
        actor_id: UUID | None,
        reason: str | None,
    ) -> None:
        snapshot = {
            "general_average": record.general_average,
            "failed_subjects": record.failed_subjects,
            "credits_obtained": record.credits_obtained,
            "total_credits": record.total_credits,
            "grading_scale": record.grading_scale,
            "policy_profile_id": str(record.policy_profile_id) if record.policy_profile_id else None,
            "policy_version": record.policy_version,
            "policy_snapshot_json": record.policy_snapshot_json,
            "subject_results": [
                {
                    "subject_id": str(result.subject_id),
                    "average": result.average,
                    "coefficient": result.coefficient,
                }
                for result in record.subject_results
            ],
        }
        if actor_id is not None:
            snapshot["actor_id"] = str(actor_id)
        if reason is not None:
            snapshot["reason"] = reason
        try:
            connection.execute(
                """
                INSERT INTO student_academic_record_history (
                    tenant_id, student_id, academic_period_id, version,
                    status, operation, snapshot_json, recorded_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(record.tenant_id),
                    str(record.student_id),
                    str(record.academic_period_id),
                    record.version,
                    record.status.value,
                    operation,
                    json.dumps(snapshot, sort_keys=True),
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
        except sqlite3.OperationalError as exc:
            if "no such table" in str(exc).lower() and operation != "CORRECTED":
                return
            raise

    def list_history(self, student_id, academic_period_id, tenant_id):
        try:
            with self._database.connect() as connection:
                rows = connection.execute(
                    """
                    SELECT version, status, operation, snapshot_json, recorded_at
                    FROM student_academic_record_history
                    WHERE tenant_id = ? AND student_id = ? AND academic_period_id = ?
                    ORDER BY id
                    """,
                    (str(tenant_id), str(student_id), str(academic_period_id)),
                ).fetchall()
        except sqlite3.DatabaseError as exc:
            raise AcademicRecordHistoryReadError(
                "L'historique academique est indisponible."
            ) from exc

        entries = []
        for row in rows:
            try:
                snapshot = json.loads(row["snapshot_json"])
            except (TypeError, json.JSONDecodeError) as exc:
                raise AcademicRecordHistoryReadError(
                    "L'historique academique est indisponible."
                ) from exc
            if not isinstance(snapshot, dict):
                raise AcademicRecordHistoryReadError(
                    "L'historique academique est indisponible."
                )
            entries.append({
                "version": row["version"],
                "status": row["status"],
                "operation": row["operation"],
                "recorded_at": row["recorded_at"],
                "actor_id": snapshot.get("actor_id"),
                "reason": snapshot.get("reason"),
                "snapshot": snapshot,
            })
        return tuple(entries)

    def list_period_ids_by_student(
        self,
        student_id: UUID,
        tenant_id: UUID,
    ) -> tuple[UUID, ...]:
        with self._database.connect() as connection:
            rows = connection.execute(
                """
                SELECT academic_period_id
                FROM student_academic_records
                WHERE student_id = ? AND tenant_id = ?
                ORDER BY academic_period_id
                """,
                (str(student_id), str(tenant_id)),
            ).fetchall()

        return tuple(UUID(row["academic_period_id"]) for row in rows)

    def find_by_student(
        self,
        student_id: UUID,
        tenant_id: UUID,
    ) -> StudentAcademicRecord | None:

        with self._database.connect() as connection:
            row = connection.execute(
                """
                SELECT *
                FROM student_academic_records
                WHERE student_id = ?
                  AND tenant_id = ?
                ORDER BY academic_period_id
                LIMIT 1
                """,
                (
                    str(student_id),
                    str(tenant_id),
                ),
            ).fetchone()

            if row is None:
                return None

            return self._to_domain(connection, row)

    def find_by_student_and_period(
        self,
        student_id: UUID,
        academic_period_id: UUID,
        tenant_id: UUID,
    ) -> StudentAcademicRecord | None:

        with self._database.connect() as connection:
            row = connection.execute(
                """
                SELECT *
                FROM student_academic_records
                WHERE student_id = ?
                  AND academic_period_id = ?
                  AND tenant_id = ?
                """,
                (
                    str(student_id),
                    str(academic_period_id),
                    str(tenant_id),
                ),
            ).fetchone()

            if row is None:
                return None

            return self._to_domain(connection, row)

    def _to_domain(
        self,
        connection: Connection,
        row,
    ) -> StudentAcademicRecord:

        subject_rows = connection.execute(
            """
            SELECT
                subject_id,
                average,
                coefficient
            FROM subject_results
            WHERE student_id = ?
              AND academic_period_id = ?
              AND tenant_id = ?
            ORDER BY position
            """,
            (
                row["student_id"],
                row["academic_period_id"],
                row["tenant_id"],
            ),
        ).fetchall()

        subject_results = tuple(
            SubjectResult(
                subject_id=UUID(subject_row["subject_id"]),
                average=subject_row["average"],
                coefficient=subject_row["coefficient"],
                grading_scale=row["grading_scale"] if "grading_scale" in row.keys() else 20.0,
            )
            for subject_row in subject_rows
        )

        return StudentAcademicRecord(
            tenant_id=UUID(row["tenant_id"]),
            student_id=UUID(row["student_id"]),
            academic_period_id=UUID(row["academic_period_id"]),
            subject_results=subject_results,
            general_average=row["general_average"],
            failed_subjects=row["failed_subjects"],
            credits_obtained=row["credits_obtained"],
            total_credits=row["total_credits"],
            status=AcademicRecordStatus(row["status"]),
            version=row["version"],
            grading_scale=row["grading_scale"] if "grading_scale" in row.keys() else 20.0,
            policy_profile_id=UUID(row["policy_profile_id"]) if "policy_profile_id" in row.keys() and row["policy_profile_id"] else None,
            policy_version=row["policy_version"] if "policy_version" in row.keys() else None,
            policy_snapshot_json=row["policy_snapshot_json"] if "policy_snapshot_json" in row.keys() else None,
        )


    def consolidate_published_assessments(
        self, *, tenant_id: UUID, academic_class_id: UUID, academic_year_id: UUID,
        subject_id: UUID, academic_period_id: UUID, actor_id: UUID,
        occurred_at: datetime,
    ) -> dict:
        """Atomically reconcile one class/subject/period from published gradebook data."""
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            assessments = connection.execute("""
                SELECT id, maximum_score, weight, status, review_status,
                       policy_snapshot_json, policy_profile_id, policy_version
                FROM assessments
                WHERE tenant_id = ? AND academic_class_id = ? AND academic_year_id = ?
                  AND subject_id = ? AND academic_period_id = ?
                  AND status IN ('PUBLISHED', 'CLOSED') AND review_status = 'APPROVED'
                ORDER BY assessment_date, created_at, id
            """, (
                str(tenant_id), str(academic_class_id), str(academic_year_id),
                str(subject_id), str(academic_period_id),
            )).fetchall()
            if not assessments:
                raise ValueError("Aucune évaluation publiée n'est disponible pour cette classe, cette matière et cette période.")

            def policy_of(row):
                raw = row["policy_snapshot_json"]
                snapshot = json.loads(raw) if raw else {
                    "id": row["policy_profile_id"], "version": row["policy_version"],
                    "source": "LEGACY_DEFAULT", "evaluation_mode": "NUMERIC",
                    "grading_scale": 20.0, "passing_average": 10.0,
                    "minimum_subject_average": 8.0, "max_failed_subjects": 2,
                    "rounding_precision": 2,
                }
                if not isinstance(snapshot, dict):
                    raise ValueError("Instantané de politique académique invalide.")
                return snapshot

            policy_snapshots = [policy_of(row) for row in assessments]
            def signature(snapshot):
                return (
                    snapshot.get("id"), snapshot.get("version"),
                    snapshot.get("evaluation_mode", "NUMERIC"),
                    float(snapshot.get("grading_scale", 20.0)),
                    float(snapshot.get("passing_average", 10.0)),
                    float(snapshot.get("minimum_subject_average", 8.0)),
                    int(snapshot.get("max_failed_subjects", 2)),
                    int(snapshot.get("rounding_precision", 2)),
                )
            signatures = {signature(snapshot) for snapshot in policy_snapshots}
            if len(signatures) != 1:
                raise ValueError("Les évaluations publiées utilisent des politiques académiques différentes. Consolidation bloquée.")
            policy_snapshot = policy_snapshots[0]
            if policy_snapshot.get("evaluation_mode") == "COMPETENCY":
                raise ValueError("La consolidation numérique est interdite pour une évaluation par compétences.")
            grading_scale = float(policy_snapshot.get("grading_scale", 20.0))
            precision = int(policy_snapshot.get("rounding_precision", 2))
            if not math.isfinite(grading_scale) or grading_scale <= 0 or not 0 <= precision <= 6:
                raise ValueError("Échelle ou précision d'arrondi de la politique invalide.")
            policy = AcademicPolicy(
                grading_scale=grading_scale,
                passing_average=float(policy_snapshot.get("passing_average", 10.0)),
                minimum_subject_average=float(policy_snapshot.get("minimum_subject_average", 8.0)),
                max_failed_subjects=int(policy_snapshot.get("max_failed_subjects", 2)),
                rounding_precision=precision,
            )
            assessment_ids = [str(row["id"]) for row in assessments]
            placeholders = ",".join("?" for _ in assessment_ids)
            grades = connection.execute(f"""
                SELECT g.student_id, g.assessment_id, g.score,
                       g.subject_coefficient_snapshot, a.maximum_score, a.weight
                FROM assessment_grades g
                JOIN assessments a
                  ON a.tenant_id = g.tenant_id AND a.id = g.assessment_id
                WHERE g.tenant_id = ? AND g.assessment_id IN ({placeholders})
                ORDER BY g.student_id, a.assessment_date, a.created_at, a.id
            """, [str(tenant_id), *assessment_ids]).fetchall()
            if not grades:
                raise ValueError("Aucune note saisie dans les évaluations publiées.")

            grades_by_student: dict[str, list] = {}
            for grade in grades:
                grades_by_student.setdefault(grade["student_id"], []).append(grade)

            consolidated = 0
            unchanged = 0
            for student_id, student_grades in grades_by_student.items():
                assignment = connection.execute("""
                    SELECT sa.academic_option_id
                    FROM student_assignments sa
                    JOIN students s ON s.tenant_id = sa.tenant_id AND s.id = sa.student_id
                    WHERE sa.tenant_id = ? AND sa.student_id = ? AND sa.academic_year_id = ?
                      AND sa.academic_class_id = ? AND sa.status IN ('ACTIVE', 'CLOSED')
                    ORDER BY CASE WHEN sa.status = 'ACTIVE' THEN 0 ELSE 1 END, sa.created_at DESC
                """, (
                    str(tenant_id), student_id, str(academic_year_id), str(academic_class_id),
                )).fetchone()
                if assignment is None:
                    raise ValueError(f"Aucune affectation historique ou active ne relie l'élève {student_id} à cette classe pour l'année concernée.")
                coefficient_values = [
                    float(item["subject_coefficient_snapshot"])
                    for item in student_grades
                    if item["subject_coefficient_snapshot"] is not None
                ]
                if coefficient_values and len(coefficient_values) != len(student_grades):
                    raise ValueError("Les notes de l'élève mélangent des coefficients historiques et non historisés.")
                if coefficient_values and any(
                    not math.isclose(value, coefficient_values[0], rel_tol=0, abs_tol=1e-9)
                    for value in coefficient_values[1:]
                ):
                    raise ValueError("Le coefficient de matière a changé entre les évaluations de cette période.")
                if coefficient_values:
                    coefficient = coefficient_values[0]
                else:
                    class_subject = connection.execute("""
                        SELECT coefficient FROM class_subjects
                        WHERE tenant_id = ? AND academic_class_id = ? AND subject_id = ? AND active = 1
                          AND (academic_option_id = ? OR academic_option_id IS NULL)
                        ORDER BY CASE WHEN academic_option_id = ? THEN 0 ELSE 1 END
                        LIMIT 1
                    """, (
                        str(tenant_id), str(academic_class_id), str(subject_id),
                        assignment["academic_option_id"], assignment["academic_option_id"],
                    )).fetchone()
                    if class_subject is None:
                        raise ValueError(f"Aucun coefficient actif n'est configuré pour la matière {subject_id} dans la classe de l'élève {student_id}.")
                    coefficient = float(class_subject["coefficient"])
                if not math.isfinite(coefficient) or coefficient <= 0:
                    raise ValueError("Le coefficient de matière doit être positif et fini.")

                record_row = connection.execute("""
                    SELECT * FROM student_academic_records
                    WHERE tenant_id = ? AND student_id = ? AND academic_period_id = ?
                """, (str(tenant_id), student_id, str(academic_period_id))).fetchone()
                if record_row is None:
                    raise ValueError(f"Le dossier académique de l'élève {student_id} doit être créé avant consolidation.")
                record = self._to_domain(connection, record_row)
                if record.status is not AcademicRecordStatus.DRAFT:
                    raise ValueError(f"Le dossier de l'élève {student_id} est déjà validé ; une procédure de correction versionnée est requise.")
                record_snapshot = json.loads(record.policy_snapshot_json) if record.policy_snapshot_json else {
                    "id": str(record.policy_profile_id) if record.policy_profile_id else None,
                    "version": record.policy_version, "evaluation_mode": "NUMERIC",
                    "grading_scale": record.grading_scale, "passing_average": 10.0,
                    "minimum_subject_average": 8.0, "max_failed_subjects": 2,
                    "rounding_precision": 2,
                }
                if signature(record_snapshot) != signature(policy_snapshot):
                    raise ValueError(f"La politique du dossier de l'élève {student_id} ne correspond pas à celle des évaluations publiées.")

                weighted_values = []
                total_weight = []
                source_ids = []
                for grade in student_grades:
                    score = float(grade["score"])
                    maximum = float(grade["maximum_score"])
                    weight = float(grade["weight"])
                    if not all(math.isfinite(value) for value in (score, maximum, weight)):
                        raise ValueError("Une note ou un poids non fini empêche la consolidation.")
                    if maximum <= 0 or weight <= 0 or score < 0 or score > maximum:
                        raise ValueError("Une note publiée ne respecte pas son barème.")
                    weighted_values.append((score / maximum) * grading_scale * weight)
                    total_weight.append(weight)
                    source_ids.append(grade["assessment_id"])
                average = round(math.fsum(weighted_values) / math.fsum(total_weight), precision)
                coverage_percent = round(len(student_grades) / len(assessments) * 100, 2)
                if not math.isfinite(average) or not 0 <= average <= grading_scale:
                    raise ValueError("La moyenne consolidée est hors échelle.")

                source_ids_json = json.dumps(sorted(set(source_ids)), separators=(",", ":"))
                sync = connection.execute("""
                    SELECT source_assessment_ids_json, average, grading_scale, coefficient,
                           graded_assessments, total_assessments, coverage_percent
                    FROM assessment_record_subject_sync
                    WHERE tenant_id = ? AND student_id = ? AND academic_period_id = ? AND subject_id = ?
                """, (str(tenant_id), student_id, str(academic_period_id), str(subject_id))).fetchone()
                existing = next((item for item in record.subject_results if str(item.subject_id) == str(subject_id)), None)
                if sync is None and existing is not None:
                    raise ValueError(f"Le résultat de matière de l'élève {student_id} existe déjà hors du cahier de notes ; aucune donnée ne sera écrasée.")
                if sync is not None and not math.isclose(
                    float(sync["coefficient"]), coefficient, rel_tol=0, abs_tol=1e-9,
                ):
                    raise ValueError("Le coefficient de matière diffère de celui de la première consolidation ; une révision académique explicite est requise.")
                if sync is not None and (
                    sync["source_assessment_ids_json"] == source_ids_json
                    and math.isclose(float(sync["average"]), average, rel_tol=0, abs_tol=1e-9)
                    and math.isclose(float(sync["grading_scale"]), grading_scale, rel_tol=0, abs_tol=1e-9)
                    and math.isclose(float(sync["coefficient"]), coefficient, rel_tol=0, abs_tol=1e-9)
                    and int(sync["graded_assessments"]) == len(student_grades)
                    and int(sync["total_assessments"]) == len(assessments)
                    and math.isclose(float(sync["coverage_percent"]), coverage_percent, rel_tol=0, abs_tol=1e-9)
                ):
                    unchanged += 1
                    continue

                new_subject_result = SubjectResult(
                    subject_id=subject_id, average=average,
                    coefficient=coefficient, grading_scale=grading_scale,
                )
                if existing is not None:
                    results = tuple(
                        new_subject_result if item.subject_id == subject_id else item
                        for item in record.subject_results
                    )
                else:
                    results = record.subject_results + (new_subject_result,)
                general_average, failed_subjects = StudentAcademicRecord.calculate_aggregates(
                    results, policy=policy,
                )
                updated_record = StudentAcademicRecord(
                    tenant_id=record.tenant_id, student_id=record.student_id,
                    academic_period_id=record.academic_period_id,
                    subject_results=results, general_average=general_average,
                    failed_subjects=failed_subjects, credits_obtained=record.credits_obtained,
                    total_credits=record.total_credits, status=record.status,
                    version=record.version + 1, grading_scale=record.grading_scale,
                    policy_profile_id=record.policy_profile_id, policy_version=record.policy_version,
                    policy_snapshot_json=record.policy_snapshot_json,
                )
                updated = connection.execute("""
                    UPDATE student_academic_records
                    SET general_average = ?, failed_subjects = ?, version = ?
                    WHERE tenant_id = ? AND student_id = ? AND academic_period_id = ? AND version = ?
                """, (
                    updated_record.general_average, updated_record.failed_subjects,
                    updated_record.version, str(tenant_id), student_id,
                    str(academic_period_id), record.version,
                ))
                if updated.rowcount != 1:
                    raise RuntimeError(f"Conflit de version sur le dossier académique de l'élève {student_id}.")
                position_row = connection.execute("""
                    SELECT position FROM subject_results
                    WHERE tenant_id = ? AND student_id = ? AND academic_period_id = ? AND subject_id = ?
                """, (str(tenant_id), student_id, str(academic_period_id), str(subject_id))).fetchone()
                position = int(position_row["position"]) if position_row else int(connection.execute("""
                    SELECT COALESCE(MAX(position), -1) + 1 AS next_position FROM subject_results
                    WHERE tenant_id = ? AND student_id = ? AND academic_period_id = ?
                """, (str(tenant_id), student_id, str(academic_period_id))).fetchone()["next_position"])
                connection.execute("""
                    DELETE FROM subject_results
                    WHERE tenant_id = ? AND student_id = ? AND academic_period_id = ? AND subject_id = ?
                """, (str(tenant_id), student_id, str(academic_period_id), str(subject_id)))
                connection.execute("""
                    INSERT INTO subject_results (
                        student_id, academic_period_id, tenant_id, subject_id, average, coefficient, position
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    student_id, str(academic_period_id), str(tenant_id),
                    str(subject_id), average, coefficient, position,
                ))
                self._append_history(
                    connection, updated_record, "ASSESSMENT_GRADEBOOK_CONSOLIDATED",
                    actor_id, "Évaluations publiées : " + source_ids_json,
                )
                connection.execute("""
                    INSERT INTO assessment_record_subject_sync (
                        tenant_id, student_id, academic_period_id, subject_id,
                        source_assessment_ids_json, average, grading_scale, coefficient,
                        graded_assessments, total_assessments, coverage_percent,
                        last_record_version, synchronized_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT (tenant_id, student_id, academic_period_id, subject_id)
                    DO UPDATE SET source_assessment_ids_json = excluded.source_assessment_ids_json,
                        average = excluded.average, grading_scale = excluded.grading_scale,
                        coefficient = excluded.coefficient,
                        graded_assessments = excluded.graded_assessments,
                        total_assessments = excluded.total_assessments,
                        coverage_percent = excluded.coverage_percent,
                        last_record_version = excluded.last_record_version,
                        synchronized_at = excluded.synchronized_at
                """, (
                    str(tenant_id), student_id, str(academic_period_id), str(subject_id),
                    source_ids_json, average, grading_scale, coefficient,
                    len(student_grades), len(assessments), coverage_percent,
                    updated_record.version, occurred_at.isoformat(),
                ))
                connection.execute("""
                    INSERT INTO assessment_record_consolidation_audit (
                        id, tenant_id, student_id, academic_period_id, subject_id,
                        action, source_assessment_ids_json, previous_average, new_average,
                        coefficient, coverage_percent, previous_record_version, new_record_version, actor_user_id, occurred_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    str(uuid4()), str(tenant_id), student_id,
                    str(academic_period_id), str(subject_id),
                    "RECONCILED" if sync else "CONSOLIDATED", source_ids_json,
                    float(sync["average"]) if sync else None, average, coefficient, coverage_percent,
                    record.version, updated_record.version, str(actor_id), occurred_at.isoformat(),
                ))
                event = SubjectResultConsolidated.create(
                    occurred_at=occurred_at, tenant_id=tenant_id,
                    student_id=UUID(student_id), academic_period_id=academic_period_id,
                    subject_id=subject_id, average=average, coefficient=coefficient,
                    source_assessment_ids=tuple(UUID(item) for item in sorted(set(source_ids))),
                    record_version=updated_record.version, actor_id=actor_id,
                )
                SQLiteOutboxRepository.enqueue(connection, event)
                consolidated += 1

            return {
                "tenant_id": str(tenant_id), "academic_class_id": str(academic_class_id),
                "academic_year_id": str(academic_year_id), "subject_id": str(subject_id),
                "academic_period_id": str(academic_period_id),
                "assessments_count": len(assessments), "students_with_grades": len(grades_by_student),
                "consolidated": consolidated, "unchanged": unchanged,
                "record_status": "DRAFT", "atomic": True,
            }
