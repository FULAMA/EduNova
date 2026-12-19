from importlib import import_module
from uuid import uuid4

import pytest

from src.infrastructure.persistence.database import SQLiteDatabase
from src.intelligence_platform.application.custom_modules import CustomModules, ModuleDefinition, propose


@pytest.fixture
def modules():
    db = SQLiteDatabase(":memory:")
    with db.connect() as conn:
        conn.execute("CREATE TABLE tenants (id TEXT PRIMARY KEY)")
        conn.execute("INSERT INTO tenants VALUES ('school')")
        conn.execute("CREATE TABLE students (id TEXT, tenant_id TEXT, first_name TEXT, last_name TEXT)")
        conn.execute("CREATE TABLE academic_classes (id TEXT, tenant_id TEXT, name TEXT)")
        conn.execute("CREATE TABLE staff_profiles (id TEXT, tenant_id TEXT, first_name TEXT, last_name TEXT)")
        conn.execute("INSERT INTO students VALUES ('student', 'school', 'Ada', 'Luma')")
        import_module("src.infrastructure.persistence.migrations.versions.migration_085_custom_modules").upgrade(conn)
    return CustomModules(db, "school")


def test_transport_proposal_and_linked_record(modules):
    proposal = propose("Créer un module de transport scolaire avec les élèves", [])
    assert proposal["name"] == "Transport scolaire"
    assert "finance" in proposal["related_modules"]
    assert any(f["target"] == "students" for f in proposal["fields"])
    module = modules.create(ModuleDefinition.model_validate(proposal))
    record = modules.save_record(module["id"], {"trajet": "Ligne A", "eleve": "student"})
    assert record["links"][0]["label"] == "Ada Luma"
    assert modules.linked_records("students", "student")[0]["record_id"] == record["id"]
    updated = modules.save_record(module["id"], {"trajet": "Ligne B", "eleve": "student"}, record["id"])
    assert updated["values"]["trajet"] == "Ligne B"
    assert len(modules.records(module["id"])) == 1


def test_custom_module_reference_and_required_fields(modules):
    library = modules.create(ModuleDefinition.model_validate(propose("Créer un module de bibliothèque", [])))
    book = modules.save_record(library["id"], {"ouvrage": "Livre A"})
    request = "Créer un module de réservations avec bibliothèque"
    proposal = propose(request, modules.list())
    assert any(f["target"] == "custom:" + library["id"] for f in proposal["fields"])
    reservations = modules.create(ModuleDefinition.model_validate(proposal))
    field = next(f["key"] for f in reservations["fields"] if f["type"] == "relation")
    with pytest.raises(ValueError, match="obligatoire"):
        modules.save_record(reservations["id"], {})
    with pytest.raises(ValueError, match="introuvable"):
        modules.save_record(reservations["id"], {"nom": "Réservation", field: str(uuid4())})
    record = modules.save_record(reservations["id"], {"nom": "Réservation", field: book["id"]})
    assert record["links"][0]["label"] == "Livre A"
    assert modules.linked_records("custom:" + library["id"], book["id"])[0]["record_id"] == record["id"]


def test_duplicate_names_and_explicit_fields(modules):
    proposal = propose("Créer un module de matériel avec les champs : date, quantité et prix", [])
    assert {f["type"] for f in proposal["fields"]} >= {"text", "date", "number"}
    modules.create(ModuleDefinition.model_validate(proposal))
    with pytest.raises(ValueError, match="déjà"):
        modules.create(ModuleDefinition.model_validate(proposal))

def test_model_proposal_is_validated_against_catalogue():
    from src.intelligence_platform.application.custom_modules import propose_with_model

    class Provider:
        selected = "test"

        def __init__(self, target):
            self.target = target

        def generate_json(self, prompt, provider):
            return {"name": "Réservations", "description": "", "fields": [
                {"label": "Nom", "type": "text", "required": True},
                {"label": "Élève", "type": "relation", "target": self.target}],
                "related_modules": ["students"]}

    catalogue = [{"id": "students", "name": "Élèves", "record_source": True}]
    assert propose_with_model("Réservations", catalogue, Provider("students"))["name"] == "Réservations"
    assert propose_with_model("Réservations", catalogue, Provider("unknown")) is None
