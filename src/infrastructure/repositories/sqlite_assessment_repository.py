from datetime import datetime
import math
from uuid import UUID, uuid4

from src.academic.domain.entities.assessment_definition import AssessmentDefinition, AssessmentStatus
from src.academic.domain.entities.assessment_grade import AssessmentGrade
from src.infrastructure.persistence.database import SQLiteDatabase


class SQLiteAssessmentRepository:
    def __init__(self, database: SQLiteDatabase):
        self._database = database

    def save_assessment(self, assessment: AssessmentDefinition, actor_id: UUID, created_at: datetime) -> None:
        with self._database.connect() as connection:
            connection.execute("""
                INSERT INTO assessments (
                    id, tenant_id, academic_year_id, academic_period_id,
                    academic_class_id, subject_id, teacher_user_id, title,
                    assessment_type, assessment_date, maximum_score, weight,
                    status, created_by, created_at, policy_profile_id,
                    policy_version, policy_snapshot_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'DRAFT', ?, ?, ?, ?, ?)
            """, (
                str(assessment.id), str(assessment.tenant_id), str(assessment.academic_year_id),
                str(assessment.academic_period_id), str(assessment.academic_class_id),
                str(assessment.subject_id), str(assessment.teacher_user_id), assessment.title.strip(),
                assessment.assessment_type.value, assessment.assessment_date.isoformat(),
                assessment.maximum_score, assessment.weight, str(actor_id), created_at.isoformat(),
                str(assessment.policy_profile_id) if assessment.policy_profile_id else None,
                assessment.policy_version, assessment.policy_snapshot_json,
            ))

    def find_assessment(self, tenant_id: UUID, assessment_id: UUID) -> dict | None:
        with self._database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM assessments WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(assessment_id)),
            ).fetchone()
        return dict(row) if row else None

    def list_assessments(
        self, tenant_id: UUID, academic_class_id: UUID, subject_id: UUID,
        academic_period_id: UUID, teacher_user_id: UUID | None = None,
    ) -> list[dict]:
        query = """
            SELECT a.*,
                   (SELECT COUNT(*) FROM assessment_grades g
                    WHERE g.tenant_id = a.tenant_id AND g.assessment_id = a.id) AS grades_count
            FROM assessments a
            WHERE a.tenant_id = ? AND a.academic_class_id = ?
              AND a.subject_id = ? AND a.academic_period_id = ?
        """
        params = [str(tenant_id), str(academic_class_id), str(subject_id), str(academic_period_id)]
        if teacher_user_id is not None:
            query += " AND a.teacher_user_id = ?"
            params.append(str(teacher_user_id))
        query += " ORDER BY a.assessment_date, a.created_at"
        with self._database.connect() as connection:
            rows = connection.execute(query, params).fetchall()
        return [dict(row) for row in rows]

    def save_grade(self, grade: AssessmentGrade, maximum_score: float) -> None:
        if grade.score > maximum_score:
            raise ValueError("La note dépasse le maximum de cette évaluation.")
        with self._database.connect() as connection:
            assessment = connection.execute("""
                SELECT status, maximum_score, review_status, academic_class_id,
                       academic_year_id, subject_id FROM assessments
                WHERE tenant_id = ? AND id = ?
            """, (str(grade.tenant_id), str(grade.assessment_id))).fetchone()
            if assessment is None:
                raise LookupError("Évaluation introuvable.")
            if assessment["status"] != AssessmentStatus.DRAFT.value or assessment["review_status"] != "DRAFT":
                raise ValueError("Cette évaluation n'accepte plus de nouvelles notes.")
            if grade.score > float(assessment["maximum_score"]):
                raise ValueError("La note dépasse le maximum de cette évaluation.")
            assignment = connection.execute("""
                SELECT academic_option_id FROM student_assignments
                WHERE tenant_id = ? AND student_id = ? AND academic_year_id = ?
                  AND academic_class_id = ? AND status = 'ACTIVE'
            """, (
                str(grade.tenant_id), str(grade.student_id),
                assessment["academic_year_id"], assessment["academic_class_id"],
            )).fetchone()
            if assignment is None:
                raise ValueError("L'élève ne possède plus d'affectation active dans la classe de cette évaluation.")
            class_subject = connection.execute("""
                SELECT coefficient FROM class_subjects
                WHERE tenant_id = ? AND academic_class_id = ? AND subject_id = ? AND active = 1
                  AND (academic_option_id = ? OR academic_option_id IS NULL)
                ORDER BY CASE WHEN academic_option_id = ? THEN 0 ELSE 1 END
                LIMIT 1
            """, (
                str(grade.tenant_id), assessment["academic_class_id"], assessment["subject_id"],
                assignment["academic_option_id"], assignment["academic_option_id"],
            )).fetchone()
            if class_subject is None:
                raise ValueError("Aucun coefficient de matière actif n'est configuré pour cet élève.")
            coefficient_snapshot = float(class_subject["coefficient"])
            if not math.isfinite(coefficient_snapshot) or coefficient_snapshot <= 0:
                raise ValueError("Le coefficient de matière doit être positif et fini.")
            connection.execute("""
                INSERT INTO assessment_grades (
                    id, tenant_id, assessment_id, student_id, score,
                    feedback, recorded_by, recorded_at, subject_coefficient_snapshot
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                str(grade.id), str(grade.tenant_id), str(grade.assessment_id),
                str(grade.student_id), grade.score, grade.feedback,
                str(grade.recorded_by), grade.recorded_at.isoformat(), coefficient_snapshot,
            ))

    def submit_for_review(self, tenant_id: UUID, assessment_id: UUID, actor_id: UUID, now: datetime) -> bool:
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            current = connection.execute(
                "SELECT review_status, version FROM assessments WHERE tenant_id = ? AND id = ? AND status = 'DRAFT'",
                (str(tenant_id), str(assessment_id)),
            ).fetchone()
            if current is None or current["review_status"] not in ("DRAFT", "CHANGES_REQUESTED"):
                return False
            has_grades = connection.execute(
                "SELECT 1 FROM assessment_grades WHERE tenant_id = ? AND assessment_id = ? LIMIT 1",
                (str(tenant_id), str(assessment_id)),
            ).fetchone()
            if has_grades is None:
                return False
            previous_version = int(current["version"])
            new_version = previous_version + 1
            connection.execute("""
                UPDATE assessments SET review_status = 'SUBMITTED', submitted_by = ?, submitted_at = ?,
                    reviewed_by = NULL, reviewed_at = NULL, review_note = NULL, version = ?
                WHERE tenant_id = ? AND id = ? AND version = ?
            """, (str(actor_id), now.isoformat(), new_version, str(tenant_id), str(assessment_id), previous_version))
            self._append_workflow_audit(
                connection, tenant_id, assessment_id, "SUBMITTED", current["review_status"],
                "SUBMITTED", actor_id, None, now, previous_version, new_version,
            )
            return True

    def publish(self, tenant_id: UUID, assessment_id: UUID, actor_id: UUID, now: datetime, expected_version: int) -> bool:
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            current = connection.execute(
                "SELECT review_status, version FROM assessments WHERE tenant_id = ? AND id = ? AND status = 'DRAFT'",
                (str(tenant_id), str(assessment_id)),
            ).fetchone()
            if current is None or current["review_status"] != "SUBMITTED" or int(current["version"]) != expected_version:
                return False
            new_version = expected_version + 1
            connection.execute("""
                UPDATE assessments SET status = 'PUBLISHED', review_status = 'APPROVED',
                    reviewed_by = ?, reviewed_at = ?, version = ?
                WHERE tenant_id = ? AND id = ? AND version = ?
            """, (str(actor_id), now.isoformat(), new_version, str(tenant_id), str(assessment_id), expected_version))
            self._append_workflow_audit(
                connection, tenant_id, assessment_id, "PUBLISHED", "SUBMITTED", "PUBLISHED",
                actor_id, None, now, expected_version, new_version,
            )
            return True

    def request_changes(self, tenant_id: UUID, assessment_id: UUID, actor_id: UUID, now: datetime, note: str, expected_version: int) -> bool:
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            current = connection.execute(
                "SELECT review_status, version FROM assessments WHERE tenant_id = ? AND id = ? AND status = 'DRAFT'",
                (str(tenant_id), str(assessment_id)),
            ).fetchone()
            if current is None or current["review_status"] != "SUBMITTED" or int(current["version"]) != expected_version:
                return False
            new_version = expected_version + 1
            connection.execute("""
                UPDATE assessments SET review_status = 'CHANGES_REQUESTED', reviewed_by = ?,
                    reviewed_at = ?, review_note = ?, version = ?
                WHERE tenant_id = ? AND id = ? AND version = ?
            """, (str(actor_id), now.isoformat(), note, new_version, str(tenant_id), str(assessment_id), expected_version))
            self._append_workflow_audit(
                connection, tenant_id, assessment_id, "CHANGES_REQUESTED", "SUBMITTED",
                "CHANGES_REQUESTED", actor_id, note, now, expected_version, new_version,
            )
            return True

    def close_assessment(self, tenant_id: UUID, assessment_id: UUID, actor_id: UUID, now: datetime, expected_version: int) -> bool:
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            current = connection.execute(
                "SELECT status, version FROM assessments WHERE tenant_id = ? AND id = ? AND status = 'PUBLISHED'",
                (str(tenant_id), str(assessment_id)),
            ).fetchone()
            if current is None or int(current["version"]) != expected_version:
                return False
            new_version = expected_version + 1
            connection.execute("""
                UPDATE assessments SET status = 'CLOSED', version = ?
                WHERE tenant_id = ? AND id = ? AND version = ?
            """, (new_version, str(tenant_id), str(assessment_id), expected_version))
            self._append_workflow_audit(
                connection, tenant_id, assessment_id, "CLOSED", "PUBLISHED", "CLOSED",
                actor_id, None, now, expected_version, new_version,
            )
            return True

    def correct_grade(
        self, tenant_id: UUID, assessment_id: UUID, student_id: UUID, score: float,
        feedback: str | None, reason: str, actor_id: UUID, now: datetime,
        expected_version: int, maximum_score: float, *, allow_published: bool = False,
    ) -> dict:
        if not math.isfinite(score) or not math.isfinite(maximum_score) or score < 0 or score > maximum_score:
            raise ValueError("La note doit être finie, comprise entre zéro et le maximum de l'évaluation.")
        if not reason.strip() or len(reason.strip()) > 1000:
            raise ValueError("Un motif de correction de 1 à 1000 caractères est obligatoire.")
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            assessment = connection.execute("""
                SELECT status, review_status FROM assessments WHERE tenant_id = ? AND id = ?
            """, (str(tenant_id), str(assessment_id))).fetchone()
            if assessment is None:
                raise LookupError("Évaluation introuvable.")
            editable_before_publication = (
                assessment["status"] == "DRAFT"
                and assessment["review_status"] in ("DRAFT", "CHANGES_REQUESTED")
            )
            editable_after_publication = (
                allow_published
                and assessment["status"] == "PUBLISHED"
                and assessment["review_status"] == "APPROVED"
            )
            if not editable_before_publication and not editable_after_publication:
                raise ValueError("La correction exige un brouillon ou une autorisation administrative après publication.")
            grade = connection.execute("""
                SELECT * FROM assessment_grades
                WHERE tenant_id = ? AND assessment_id = ? AND student_id = ?
            """, (str(tenant_id), str(assessment_id), str(student_id))).fetchone()
            if grade is None:
                raise LookupError("Note introuvable pour cet élève.")
            if int(grade["version"]) != expected_version:
                raise RuntimeError("La version de la note a changé depuis son chargement.")
            new_version = expected_version + 1
            connection.execute("""
                INSERT INTO assessment_grade_audit (
                    id, tenant_id, assessment_id, student_id, grade_id, action,
                    before_score, after_score, before_feedback, after_feedback,
                    reason, actor_user_id, occurred_at, previous_version, new_version
                ) VALUES (?, ?, ?, ?, ?, 'CORRECTED', ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                str(uuid4()), str(tenant_id), str(assessment_id),
                str(student_id), grade["id"], float(grade["score"]), score,
                grade["feedback"], feedback, reason.strip(), str(actor_id), now.isoformat(),
                expected_version, new_version,
            ))
            updated = connection.execute("""
                UPDATE assessment_grades SET score = ?, feedback = ?, recorded_by = ?,
                    recorded_at = ?, version = ?
                WHERE tenant_id = ? AND id = ? AND version = ?
            """, (score, feedback, str(actor_id), now.isoformat(), new_version,
                  str(tenant_id), grade["id"], expected_version))
            if updated.rowcount != 1:
                raise RuntimeError("La version de la note a changé pendant la correction.")
            return {"student_id": str(student_id), "score": score, "version": new_version}

    def list_grades(self, tenant_id: UUID, assessment_id: UUID) -> list[dict]:
        with self._database.connect() as connection:
            rows = connection.execute("""
                SELECT g.*, s.first_name, s.last_name, s.registration_number
                FROM assessment_grades g
                JOIN students s ON s.id = g.student_id AND s.tenant_id = g.tenant_id
                WHERE g.tenant_id = ? AND g.assessment_id = ?
                ORDER BY s.last_name, s.first_name
            """, (str(tenant_id), str(assessment_id))).fetchall()
        return [dict(row) for row in rows]

    def list_grade_audit(self, tenant_id: UUID, assessment_id: UUID, student_id: UUID) -> list[dict]:
        with self._database.connect() as connection:
            rows = connection.execute("""
                SELECT * FROM assessment_grade_audit
                WHERE tenant_id = ? AND assessment_id = ? AND student_id = ?
                ORDER BY new_version
            """, (str(tenant_id), str(assessment_id), str(student_id))).fetchall()
        return [dict(row) for row in rows]


    @staticmethod
    def _append_workflow_audit(
        connection, tenant_id: UUID, assessment_id: UUID, action: str,
        before_status: str, after_status: str, actor_id: UUID, reason: str | None,
        now: datetime, previous_version: int, new_version: int,
    ) -> None:
        connection.execute("""
            INSERT INTO assessment_workflow_audit (
                id, tenant_id, assessment_id, action, before_status, after_status,
                actor_user_id, reason, occurred_at, previous_version, new_version
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            str(uuid4()), str(tenant_id), str(assessment_id), action,
            before_status, after_status, str(actor_id), reason,
            now.isoformat(), previous_version, new_version,
        ))

    def list_workflow_audit(self, tenant_id: UUID, assessment_id: UUID) -> list[dict]:
        with self._database.connect() as connection:
            rows = connection.execute("""
                SELECT * FROM assessment_workflow_audit
                WHERE tenant_id = ? AND assessment_id = ?
                ORDER BY new_version
            """, (str(tenant_id), str(assessment_id))).fetchall()
        return [dict(row) for row in rows]
