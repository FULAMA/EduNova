from uuid import UUID, uuid4

from src.academic.application.interfaces.academic_structure_repository import (
    AcademicStructureRepository,
)


RDC_2026_TEMPLATE_VERSION = "2026.1"


def _rdc_2026_nodes() -> list[dict]:
    nodes: list[dict] = []

    def add(
        code: str,
        name: str,
        node_type: str,
        parent: str | None,
        order: int,
        duration: int | None = None,
    ) -> None:
        nodes.append({
            "id": str(uuid4()),
            "code": code,
            "name": name,
            "node_type": node_type,
            "parent_code": parent,
            "sort_order": order,
            "duration_years": duration,
            "official_reference": "MINEDU-NC — structure de l'enseignement en RDC",
            "reference_status": "OFFICIAL",
            "metadata_json": "{}",
        })

    add("PRESCOLAIRE", "Éducation préscolaire", "CYCLE", None, 1, 3)
    for order, (code, name) in enumerate(
        (("MAT1", "1re année maternelle"), ("MAT2", "2e année maternelle"),
         ("MAT3", "3e année maternelle")), 1
    ):
        add(code, name, "GRADE", "PRESCOLAIRE", order)

    add("EDUCATION_BASE", "Éducation de base", "CYCLE", None, 2, 8)
    add("PRIMAIRE", "Enseignement primaire", "PATHWAY", "EDUCATION_BASE", 1, 6)
    for order in range(1, 7):
        add(f"PRI{order}", f"{order}{'re' if order == 1 else 'e'} année primaire",
            "GRADE", "PRIMAIRE", order)
    add("CTEB", "Cycle terminal de l'éducation de base", "PATHWAY",
        "EDUCATION_BASE", 2, 2)
    for order in range(7, 9):
        add(f"CTEB{order}", f"{order}e année de l'éducation de base",
            "GRADE", "CTEB", order - 6)

    add("SECONDAIRE", "Enseignement secondaire", "CYCLE", None, 3, 4)
    pathways = (
        ("HUMANITES_GENERALES", "Humanités générales", 4, "HG"),
        ("HUMANITES_TECHNIQUES", "Humanités techniques", 4, "HT"),
        ("HUMANITES_PROFESSIONNELLES", "Humanités professionnelles", 3, "HP"),
    )
    for pathway_order, (code, name, years, prefix) in enumerate(pathways, 1):
        add(code, name, "PATHWAY", "SECONDAIRE", pathway_order, years)
        for order in range(1, years + 1):
            label = f"{order}{'re' if order == 1 else 'e'} année"
            add(f"{prefix}{order}", f"{label} — {name.lower()}",
                "GRADE", code, order)
    return nodes


class ManageAcademicStructure:
    def __init__(self, repository: AcademicStructureRepository):
        self._repository = repository

    def list_profiles(self, tenant_id: UUID) -> list[dict]:
        return self._repository.list_profiles(tenant_id)

    def get_profile(self, tenant_id: UUID, profile_id: UUID) -> dict:
        profile = self._repository.get_profile(tenant_id, profile_id)
        if profile is None:
            raise LookupError("Structure scolaire introuvable.")
        return profile

    def create_profile(
        self, tenant_id: UUID, name: str, template_key: str | None
    ) -> dict:
        normalized_name = name.strip()
        if not normalized_name:
            raise ValueError("Le nom de la structure est obligatoire.")
        if template_key not in (None, "RDC_2026"):
            raise ValueError("Modèle de structure non pris en charge.")
        nodes = _rdc_2026_nodes() if template_key == "RDC_2026" else []
        return self._repository.create_profile(
            tenant_id=tenant_id,
            name=normalized_name,
            template_key=template_key,
            template_version=(
                RDC_2026_TEMPLATE_VERSION if template_key == "RDC_2026" else None
            ),
            nodes=nodes,
        )

    def add_node(
        self, tenant_id: UUID, profile_id: UUID, node: dict
    ) -> dict:
        profile = self.get_profile(tenant_id, profile_id)
        if profile["status"] != "DRAFT":
            raise ValueError("Seule une structure en brouillon peut être modifiée.")
        if node["node_type"] == "CYCLE" and node.get("parent_node_id"):
            raise ValueError("Un cycle doit être un élément racine.")
        if node["node_type"] in ("PATHWAY", "GRADE") and not node.get("parent_node_id"):
            raise ValueError("Un parcours ou un niveau doit être rattaché à un parent.")
        return self._repository.add_node(tenant_id, profile_id, node)

    def update_node(
        self, tenant_id: UUID, profile_id: UUID, node_id: UUID, node: dict
    ) -> dict:
        profile = self.get_profile(tenant_id, profile_id)
        if profile["status"] != "DRAFT":
            raise ValueError("Seule une structure en brouillon peut être modifiée.")
        if node["node_type"] == "CYCLE" and node.get("parent_node_id"):
            raise ValueError("Un cycle doit être un élément racine.")
        if node["node_type"] in ("PATHWAY", "GRADE") and not node.get("parent_node_id"):
            raise ValueError("Un parcours ou un niveau doit être rattaché à un parent.")
        return self._repository.update_node(tenant_id, profile_id, node_id, node)

    def delete_node(self, tenant_id: UUID, profile_id: UUID, node_id: UUID) -> None:
        profile = self.get_profile(tenant_id, profile_id)
        if profile["status"] != "DRAFT":
            raise ValueError("Seule une structure en brouillon peut être modifiée.")
        self._repository.delete_node(tenant_id, profile_id, node_id)

    def activate(self, tenant_id: UUID, profile_id: UUID) -> dict:
        return self._repository.change_status(tenant_id, profile_id, "ACTIVE")

    def archive(self, tenant_id: UUID, profile_id: UUID) -> dict:
        return self._repository.change_status(tenant_id, profile_id, "ARCHIVED")

    def assign_class(
        self, tenant_id: UUID, profile_id: UUID, class_id: UUID, grade_node_id: UUID
    ) -> dict:
        profile = self.get_profile(tenant_id, profile_id)
        if profile["status"] != "ACTIVE":
            raise ValueError("Les classes ne peuvent être rattachées qu'à une structure active.")
        return self._repository.assign_class(
            tenant_id, profile_id, class_id, grade_node_id
        )

    def list_class_assignments(
        self, tenant_id: UUID, profile_id: UUID
    ) -> list[dict]:
        self.get_profile(tenant_id, profile_id)
        return self._repository.list_class_assignments(tenant_id, profile_id)
