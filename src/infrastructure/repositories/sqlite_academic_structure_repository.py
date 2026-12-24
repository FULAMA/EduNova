import json
import sqlite3
from uuid import UUID, uuid4

from src.infrastructure.persistence.database import SQLiteDatabase


class SQLiteAcademicStructureRepository:
    def __init__(self, database: SQLiteDatabase):
        self._database = database

    @staticmethod
    def _profile(row: sqlite3.Row) -> dict:
        return {
            "id": row["id"],
            "tenant_id": row["tenant_id"],
            "name": row["name"],
            "version": row["version"],
            "status": row["status"],
            "template_key": row["template_key"],
            "template_version": row["template_version"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    @staticmethod
    def _node(row: sqlite3.Row) -> dict:
        return {
            "id": row["id"],
            "tenant_id": row["tenant_id"],
            "profile_id": row["profile_id"],
            "parent_node_id": row["parent_node_id"],
            "node_type": row["node_type"],
            "code": row["code"],
            "name": row["name"],
            "sort_order": row["sort_order"],
            "duration_years": row["duration_years"],
            "official_reference": row["official_reference"],
            "reference_status": row["reference_status"],
            "metadata": json.loads(row["metadata_json"]),
        }

    def list_profiles(self, tenant_id: UUID) -> list[dict]:
        with self._database.connect() as connection:
            rows = connection.execute(
                """SELECT * FROM academic_structure_profiles
                   WHERE tenant_id = ? ORDER BY created_at DESC, name""",
                (str(tenant_id),),
            ).fetchall()
        return [
            self._profile(row) | {"nodes": self._list_nodes(tenant_id, UUID(row["id"]))}
            for row in rows
        ]

    def create_profile(
        self, tenant_id: UUID, name: str, template_key: str | None,
        template_version: str | None, nodes: list[dict],
    ) -> dict:
        profile_id = str(uuid4())
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            version_row = connection.execute(
                """SELECT COALESCE(MAX(version), 0) + 1 AS next_version
                   FROM academic_structure_profiles
                   WHERE tenant_id = ? AND name = ?""",
                (str(tenant_id), name),
            ).fetchone()
            version = int(version_row["next_version"])
            connection.execute(
                """INSERT INTO academic_structure_profiles
                   (id, tenant_id, name, version, template_key, template_version)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (profile_id, str(tenant_id), name, version, template_key, template_version),
            )
            node_ids = {node["code"]: node["id"] for node in nodes}
            for node in nodes:
                parent_code = node.get("parent_code")
                connection.execute(
                    """INSERT INTO academic_structure_nodes
                       (id, tenant_id, profile_id, parent_node_id, node_type, code,
                        name, sort_order, duration_years, official_reference,
                        reference_status, metadata_json)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        node["id"], str(tenant_id), profile_id,
                        node_ids.get(parent_code), node["node_type"], node["code"],
                        node["name"], node["sort_order"], node["duration_years"],
                        node["official_reference"], node["reference_status"],
                        node["metadata_json"],
                    ),
                )
            row = connection.execute(
                """SELECT * FROM academic_structure_profiles
                   WHERE tenant_id = ? AND id = ?""",
                (str(tenant_id), profile_id),
            ).fetchone()
        return self._profile(row) | {"nodes": self._list_nodes(tenant_id, UUID(profile_id))}

    def _list_nodes(self, tenant_id: UUID, profile_id: UUID) -> list[dict]:
        with self._database.connect() as connection:
            rows = connection.execute(
                """SELECT * FROM academic_structure_nodes
                   WHERE tenant_id = ? AND profile_id = ?
                   ORDER BY sort_order, code""",
                (str(tenant_id), str(profile_id)),
            ).fetchall()
        return [self._node(row) for row in rows]

    def get_profile(self, tenant_id: UUID, profile_id: UUID) -> dict | None:
        with self._database.connect() as connection:
            row = connection.execute(
                """SELECT * FROM academic_structure_profiles
                   WHERE tenant_id = ? AND id = ?""",
                (str(tenant_id), str(profile_id)),
            ).fetchone()
        if row is None:
            return None
        return self._profile(row) | {"nodes": self._list_nodes(tenant_id, profile_id)}

    def add_node(self, tenant_id: UUID, profile_id: UUID, node: dict) -> dict:
        node_id = str(uuid4())
        parent_id = str(node["parent_node_id"]) if node.get("parent_node_id") else None
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            parent = None
            if parent_id:
                parent = connection.execute(
                    """SELECT node_type FROM academic_structure_nodes
                       WHERE tenant_id = ? AND profile_id = ? AND id = ?""",
                    (str(tenant_id), str(profile_id), str(parent_id)),
                ).fetchone()
                if parent is None:
                    raise LookupError("Le niveau parent est introuvable dans cette structure.")
            expected_parent = {"PATHWAY": "CYCLE", "GRADE": ("CYCLE", "PATHWAY")}
            allowed = expected_parent.get(node["node_type"])
            if allowed is not None and parent is not None:
                allowed_types = allowed if isinstance(allowed, tuple) else (allowed,)
                if parent["node_type"] not in allowed_types:
                    raise ValueError("Hiérarchie invalide : vérifiez le type du parent.")
            if node["node_type"] != "CYCLE" and parent is None:
                raise ValueError("Un parcours ou un niveau doit avoir un parent.")
            connection.execute(
                """INSERT INTO academic_structure_nodes
                   (id, tenant_id, profile_id, parent_node_id, node_type, code,
                    name, sort_order, duration_years, official_reference,
                    reference_status, metadata_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    node_id, str(tenant_id), str(profile_id), parent_id,
                    node["node_type"], node["code"].strip().upper(),
                    node["name"].strip(), node["sort_order"], node["duration_years"],
                    node.get("official_reference"), node["reference_status"],
                    json.dumps(node.get("metadata", {}), ensure_ascii=False),
                ),
            )
            row = connection.execute(
                "SELECT * FROM academic_structure_nodes WHERE tenant_id = ? AND id = ?",
                (str(tenant_id), node_id),
            ).fetchone()
        return self._node(row)

    def update_node(
        self, tenant_id: UUID, profile_id: UUID, node_id: UUID, node: dict
    ) -> dict:
        parent_id = str(node["parent_node_id"]) if node.get("parent_node_id") else None
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            profile = connection.execute(
                """SELECT status FROM academic_structure_profiles
                   WHERE tenant_id = ? AND id = ?""",
                (str(tenant_id), str(profile_id)),
            ).fetchone()
            if profile is None:
                raise LookupError("Structure scolaire introuvable.")
            if profile["status"] != "DRAFT":
                raise ValueError("Seule une structure en brouillon peut être modifiée.")
            current = connection.execute(
                """SELECT id FROM academic_structure_nodes
                   WHERE tenant_id = ? AND profile_id = ? AND id = ?""",
                (str(tenant_id), str(profile_id), str(node_id)),
            ).fetchone()
            if current is None:
                raise LookupError("Élément de structure introuvable.")
            parent = None
            if parent_id:
                parent = connection.execute(
                    """SELECT node_type FROM academic_structure_nodes
                       WHERE tenant_id = ? AND profile_id = ? AND id = ?""",
                    (str(tenant_id), str(profile_id), parent_id),
                ).fetchone()
                if parent is None:
                    raise LookupError("Le niveau parent est introuvable dans cette structure.")
            children = connection.execute(
                """SELECT node_type FROM academic_structure_nodes
                   WHERE tenant_id = ? AND profile_id = ? AND parent_node_id = ?""",
                (str(tenant_id), str(profile_id), str(node_id)),
            ).fetchall()
            allowed_children = {
                "CYCLE": ("PATHWAY", "GRADE"),
                "PATHWAY": ("GRADE",),
                "GRADE": (),
            }
            if any(child["node_type"] not in allowed_children[node["node_type"]] for child in children):
                raise ValueError("Le type choisi est incompatible avec les éléments enfants existants.")
            expected_parent = {"PATHWAY": ("CYCLE",), "GRADE": ("CYCLE", "PATHWAY")}
            allowed = expected_parent.get(node["node_type"])
            if node["node_type"] == "CYCLE" and parent is not None:
                raise ValueError("Un cycle doit être un élément racine.")
            if node["node_type"] != "CYCLE" and parent is None:
                raise ValueError("Un parcours ou un niveau doit avoir un parent.")
            if allowed is not None and parent is not None and parent["node_type"] not in allowed:
                raise ValueError("Hiérarchie invalide : vérifiez le type du parent.")
            connection.execute(
                """UPDATE academic_structure_nodes
                   SET parent_node_id = ?, node_type = ?, code = ?, name = ?,
                       sort_order = ?, duration_years = ?, official_reference = ?,
                       reference_status = ?, metadata_json = ?
                   WHERE tenant_id = ? AND profile_id = ? AND id = ?""",
                (
                    parent_id, node["node_type"], node["code"].strip().upper(),
                    node["name"].strip(), node["sort_order"], node["duration_years"],
                    node.get("official_reference"), node["reference_status"],
                    json.dumps(node.get("metadata", {}), ensure_ascii=False),
                    str(tenant_id), str(profile_id), str(node_id),
                ),
            )
            row = connection.execute(
                """SELECT * FROM academic_structure_nodes
                   WHERE tenant_id = ? AND profile_id = ? AND id = ?""",
                (str(tenant_id), str(profile_id), str(node_id)),
            ).fetchone()
        return self._node(row)

    def delete_node(self, tenant_id: UUID, profile_id: UUID, node_id: UUID) -> None:
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            profile = connection.execute(
                """SELECT status FROM academic_structure_profiles
                   WHERE tenant_id = ? AND id = ?""",
                (str(tenant_id), str(profile_id)),
            ).fetchone()
            if profile is None:
                raise LookupError("Structure scolaire introuvable.")
            if profile["status"] != "DRAFT":
                raise ValueError("Seule une structure en brouillon peut être modifiée.")
            cursor = connection.execute(
                """DELETE FROM academic_structure_nodes
                   WHERE tenant_id = ? AND profile_id = ? AND id = ?""",
                (str(tenant_id), str(profile_id), str(node_id)),
            )
            if cursor.rowcount == 0:
                raise LookupError("Élément de structure introuvable.")

    def change_status(self, tenant_id: UUID, profile_id: UUID, status: str) -> dict:
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                """SELECT * FROM academic_structure_profiles
                   WHERE tenant_id = ? AND id = ?""",
                (str(tenant_id), str(profile_id)),
            ).fetchone()
            if row is None:
                raise LookupError("Structure scolaire introuvable.")
            current = row["status"]
            if current == "ARCHIVED":
                raise ValueError("Une structure archivée ne peut pas être réactivée.")
            if status == "ACTIVE":
                if current != "DRAFT":
                    raise ValueError("Cette structure n'est pas en brouillon.")
                count = connection.execute(
                    """SELECT COUNT(*) FROM academic_structure_nodes
                       WHERE tenant_id = ? AND profile_id = ? AND node_type = 'GRADE'""",
                    (str(tenant_id), str(profile_id)),
                ).fetchone()[0]
                if count == 0:
                    raise ValueError("Ajoutez au moins un niveau avant l'activation.")
            elif status == "ARCHIVED":
                if current != "ACTIVE":
                    raise ValueError("Seule une structure active peut être archivée.")
            connection.execute(
                """UPDATE academic_structure_profiles
                   SET status = ?, updated_at = CURRENT_TIMESTAMP
                   WHERE tenant_id = ? AND id = ?""",
                (status, str(tenant_id), str(profile_id)),
            )
            updated = connection.execute(
                """SELECT * FROM academic_structure_profiles
                   WHERE tenant_id = ? AND id = ?""",
                (str(tenant_id), str(profile_id)),
            ).fetchone()
        return self._profile(updated) | {"nodes": self._list_nodes(tenant_id, profile_id)}

    def assign_class(
        self, tenant_id: UUID, profile_id: UUID, class_id: UUID, grade_node_id: UUID
    ) -> dict:
        with self._database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            profile = connection.execute(
                """SELECT status FROM academic_structure_profiles
                   WHERE tenant_id = ? AND id = ?""",
                (str(tenant_id), str(profile_id)),
            ).fetchone()
            if profile is None:
                raise LookupError("Structure scolaire introuvable.")
            if profile["status"] != "ACTIVE":
                raise ValueError("La structure doit être active.")
            class_row = connection.execute(
                """SELECT id, name FROM academic_classes
                   WHERE tenant_id = ? AND id = ?""",
                (str(tenant_id), str(class_id)),
            ).fetchone()
            if class_row is None:
                raise LookupError("Classe introuvable dans cet établissement.")
            node = connection.execute(
                """SELECT id, name FROM academic_structure_nodes
                   WHERE tenant_id = ? AND profile_id = ? AND id = ?
                     AND node_type = 'GRADE'""",
                (str(tenant_id), str(profile_id), str(grade_node_id)),
            ).fetchone()
            if node is None:
                raise LookupError("Niveau introuvable dans cette structure.")
            connection.execute(
                """INSERT INTO academic_class_structure_assignments
                   (tenant_id, academic_class_id, profile_id, grade_node_id)
                   VALUES (?, ?, ?, ?)""",
                (str(tenant_id), str(class_id), str(profile_id), str(grade_node_id)),
            )
        return {
            "tenant_id": str(tenant_id), "academic_class_id": str(class_id),
            "class_name": class_row["name"], "profile_id": str(profile_id),
            "grade_node_id": str(grade_node_id), "grade_name": node["name"],
        }

    def list_class_assignments(self, tenant_id: UUID, profile_id: UUID) -> list[dict]:
        with self._database.connect() as connection:
            rows = connection.execute(
                """SELECT a.academic_class_id, c.name AS class_name,
                          a.grade_node_id, n.name AS grade_name, a.assigned_at
                   FROM academic_class_structure_assignments a
                   JOIN academic_classes c
                     ON c.tenant_id = a.tenant_id AND c.id = a.academic_class_id
                   JOIN academic_structure_nodes n
                     ON n.tenant_id = a.tenant_id AND n.id = a.grade_node_id
                   WHERE a.tenant_id = ? AND a.profile_id = ?
                   ORDER BY c.name""",
                (str(tenant_id), str(profile_id)),
            ).fetchall()
        return [dict(row) for row in rows]
