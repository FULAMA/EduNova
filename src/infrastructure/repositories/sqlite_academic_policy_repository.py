import json
import sqlite3
from uuid import UUID, uuid4

from src.infrastructure.persistence.database import SQLiteDatabase


class SQLiteAcademicPolicyRepository:
    def __init__(self, database: SQLiteDatabase):
        self._database = database

    @staticmethod
    def _map(row: sqlite3.Row) -> dict:
        return {
            "id": row["id"], "tenant_id": row["tenant_id"], "name": row["name"],
            "version": row["version"], "scope_type": row["scope_type"],
            "scope_id": row["scope_id"], "scope_key": row["scope_key"],
            "status": row["status"], "evaluation_mode": row["evaluation_mode"],
            "grading_scale": row["grading_scale"], "passing_average": row["passing_average"],
            "minimum_subject_average": row["minimum_subject_average"],
            "max_failed_subjects": row["max_failed_subjects"],
            "rounding_precision": row["rounding_precision"],
            "competency_levels": json.loads(row["competency_levels_json"]),
            "effective_from": row["effective_from"], "effective_to": row["effective_to"],
            "created_at": row["created_at"], "updated_at": row["updated_at"],
        }

    def list_profiles(self, tenant_id: UUID) -> list[dict]:
        with self._database.connect() as connection:
            rows = connection.execute(
                """SELECT * FROM academic_policy_profiles WHERE tenant_id = ?
                   ORDER BY scope_key, version DESC, created_at DESC""",
                (str(tenant_id),),
            ).fetchall()
        return [self._map(row) for row in rows]

    def get_profile(self, tenant_id: UUID, profile_id: UUID) -> dict | None:
        with self._database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM academic_policy_profiles WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(profile_id)),
            ).fetchone()
        return self._map(row) if row else None

    def create_profile(self, tenant_id: UUID, profile: dict) -> dict:
        scope_type = profile["scope_type"]
        scope_id = str(profile["scope_id"]) if profile.get("scope_id") else None
        scope_key = f"{scope_type}:{scope_id or 'ROOT'}"
        profile_id = str(uuid4())
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            version = connection.execute(
                """SELECT COALESCE(MAX(version), 0) + 1 AS next_version
                   FROM academic_policy_profiles WHERE tenant_id = ? AND scope_key = ?""",
                (str(tenant_id), scope_key),
            ).fetchone()["next_version"]
            connection.execute(
                """INSERT INTO academic_policy_profiles (
                    id, tenant_id, name, version, scope_type, scope_id, scope_key,
                    evaluation_mode, grading_scale, passing_average, minimum_subject_average,
                    max_failed_subjects, rounding_precision, competency_levels_json,
                    effective_from, effective_to
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    profile_id, str(tenant_id), profile["name"].strip(), version,
                    scope_type, scope_id, scope_key, profile["evaluation_mode"],
                    profile.get("grading_scale"), profile.get("passing_average"),
                    profile.get("minimum_subject_average"), profile.get("max_failed_subjects"),
                    profile["rounding_precision"],
                    json.dumps(profile.get("competency_levels", []), ensure_ascii=False),
                    profile.get("effective_from"), profile.get("effective_to"),
                ),
            )
            row = connection.execute(
                "SELECT * FROM academic_policy_profiles WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), profile_id),
            ).fetchone()
        return self._map(row)

    def update_draft_profile(self, tenant_id: UUID, profile_id: UUID, profile: dict) -> dict:
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                """UPDATE academic_policy_profiles SET
                    name = ?, evaluation_mode = ?, grading_scale = ?, passing_average = ?,
                    minimum_subject_average = ?, max_failed_subjects = ?, rounding_precision = ?,
                    competency_levels_json = ?, effective_from = ?, effective_to = ?,
                    updated_at = CURRENT_TIMESTAMP
                   WHERE tenant_id = ? AND id = ? AND status = 'DRAFT'""",
                (
                    profile["name"].strip(), profile["evaluation_mode"],
                    profile.get("grading_scale"), profile.get("passing_average"),
                    profile.get("minimum_subject_average"), profile.get("max_failed_subjects"),
                    profile["rounding_precision"],
                    json.dumps(profile.get("competency_levels", []), ensure_ascii=False),
                    profile.get("effective_from"), profile.get("effective_to"),
                    str(tenant_id), str(profile_id),
                ),
            )
            if cursor.rowcount != 1:
                row = connection.execute(
                    "SELECT status FROM academic_policy_profiles WHERE tenant_id = ? AND id = ?",
                    (str(tenant_id), str(profile_id)),
                ).fetchone()
                if row is None:
                    raise LookupError("Politique académique introuvable.")
                raise ValueError("Seules les politiques en brouillon peuvent être modifiées.")
            row = connection.execute(
                "SELECT * FROM academic_policy_profiles WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(profile_id)),
            ).fetchone()
        return self._map(row)

    def change_status(self, tenant_id: UUID, profile_id: UUID, status: str) -> dict:
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            current = connection.execute(
                "SELECT status FROM academic_policy_profiles WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(profile_id)),
            ).fetchone()
            if current is None:
                raise LookupError("Politique académique introuvable.")
            if current["status"] == "ARCHIVED":
                raise ValueError("Une politique archivée ne peut pas être réactivée.")
            if status == "ACTIVE" and current["status"] != "DRAFT":
                raise ValueError("Seule une politique en brouillon peut être activée.")
            if status == "ARCHIVED" and current["status"] not in {"DRAFT", "ACTIVE"}:
                raise ValueError("Transition de statut académique invalide.")
            connection.execute(
                """UPDATE academic_policy_profiles SET status = ?, updated_at = CURRENT_TIMESTAMP
                   WHERE tenant_id = ? AND id = ?""",
                (status, str(tenant_id), str(profile_id)),
            )
            row = connection.execute(
                "SELECT * FROM academic_policy_profiles WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), str(profile_id)),
            ).fetchone()
        return self._map(row)

    def resolve_effective_policy(self, tenant_id: UUID, academic_class_id: UUID, academic_year_id: UUID, effective_date: str) -> dict | None:
        """Resolve grade > academic year > school policy for a tenant and date."""
        with self._database.connect() as connection:
            row = connection.execute(
                """SELECT policy.* FROM academic_policy_profiles policy
                   WHERE policy.tenant_id = ? AND policy.status = 'ACTIVE'
                     AND (policy.effective_from IS NULL OR policy.effective_from <= ?)
                     AND (policy.effective_to IS NULL OR policy.effective_to >= ?)
                     AND (
                       (policy.scope_type = 'GRADE' AND policy.scope_id IN (
                         SELECT assignment.grade_node_id
                         FROM academic_class_structure_assignments assignment
                         JOIN academic_structure_profiles structure
                           ON structure.tenant_id = assignment.tenant_id
                          AND structure.id = assignment.profile_id
                         WHERE assignment.tenant_id = ?
                           AND assignment.academic_class_id = ?
                           AND structure.status = 'ACTIVE'
                       ))
                       OR (policy.scope_type = 'ACADEMIC_YEAR' AND policy.scope_id = ?)
                       OR policy.scope_type = 'SCHOOL'
                     )
                   ORDER BY CASE policy.scope_type
                     WHEN 'GRADE' THEN 1 WHEN 'ACADEMIC_YEAR' THEN 2 ELSE 3 END,
                     policy.version DESC
                   LIMIT 1""",
                (str(tenant_id), effective_date, effective_date, str(tenant_id), str(academic_class_id), str(academic_year_id)),
            ).fetchone()
        return self._map(row) if row else None
