"""Configurable school modules and their links to existing school records."""
import json
import re
import unicodedata
from datetime import date, datetime, timezone
from http.client import HTTPException
from uuid import uuid4

from pydantic import BaseModel, Field, model_validator

from src.infrastructure.persistence.database import SQLiteDatabase


# Existing record sources exposed by the configurable module catalogue.
SOURCES = {
    "students": ("Élèves", "/app/students", ("élève", "élèves", "etudiant", "etudiants")),
    "classes": ("Classes", "/app/classes", ("classe", "classes")),
    "staff": ("Personnel", "/app/staff", ("personnel", "enseignant", "enseignants", "professeur", "chauffeur")),
    "subjects": ("Matières", "/app/academic-catalogues", ("matière", "matières", "discipline")),
    "years": ("Années scolaires", "/app/setup", ("année scolaire", "années scolaires")),
}
NAVIGATION = {
    **{key: (value[0], value[1]) for key, value in SOURCES.items()},
    "finance": ("Finances", "/app/finance"),
    "attendance": ("Présences", "/app/attendance"),
    "timetable": ("Emploi du temps", "/app/timetable"),
    "enrollments": ("Inscriptions", "/app/enrollments"),
    "catalogues": ("Configuration scolaire", "/app/academic-catalogues"),
    "documents": ("Secrétariat", "/app/secretariat"),
    "hr": ("Gestion RH", "/app/hr"),
    "support": ("Suivi pédagogique", "/app/pedagogy-support"),
    "copilot": ("Copilote de direction", "/app/copilot"),
}


def normalized(value: str) -> str:
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", value.casefold())
                            if not unicodedata.combining(c)).split())


def field_key(value: str) -> str:
    key = re.sub(r"[^a-z0-9]+", "_", normalized(value)).strip("_")[:48]
    return key if key and key[0].isalpha() else "champ_" + (key or "valeur")


class ModuleField(BaseModel):
    key: str = Field(min_length=1, max_length=60, pattern=r"^[a-z][a-z0-9_]*$")
    label: str = Field(min_length=1, max_length=100)
    type: str = Field(pattern=r"^(text|number|date|boolean|relation)$")
    required: bool = False
    target: str | None = None


class ModuleDefinition(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    description: str = Field(default="", max_length=500)
    fields: list[ModuleField] = Field(min_length=1, max_length=24)
    related_modules: list[str] = Field(default_factory=list, max_length=30)

    @model_validator(mode="after")
    def check_fields(self):
        if not self.name.strip() or any(not f.label.strip() for f in self.fields):
            raise ValueError("Le nom et les libellés sont obligatoires.")
        if len({f.key for f in self.fields}) != len(self.fields):
            raise ValueError("Les champs doivent avoir des identifiants distincts.")
        if any((f.type == "relation") != bool(f.target) for f in self.fields):
            raise ValueError("Chaque relation doit avoir une source.")
        return self


class ProposalRequest(BaseModel):
    request: str = Field(min_length=3, max_length=1500)


class RecordRequest(BaseModel):
    values: dict[str, str | float | int | bool | None]


def make_field(label: str, kind: str = "text", target: str | None = None, required: bool = False):
    return {"key": field_key(label), "label": label, "type": kind, "required": required, "target": target}


def propose(request: str, modules: list[dict]) -> dict:
    """Local, editable proposals. No school records are sent to an external model."""
    cleaned = request.strip().rstrip(".!?")
    match = re.search(r"(?:module|espace)\s+(?:de\s+|du\s+|des\s+|d['’])?(.+)", cleaned, re.I)
    name = re.split(r"\s+(?:avec|lié(?:e)?s?\s+|connecté(?:e)?s?\s+|pour\s+|et\s+les\s+)", match.group(1) if match else cleaned, maxsplit=1, flags=re.I)[0]
    name = re.sub(r"^(?:de\s+|du\s+|des\s+|d['’])", "", name, flags=re.I).strip()[:100]
    name = name[:1].upper() + name[1:] if name else "Nouveau module"
    text = normalized(cleaned)
    title = normalized(name)
    fields = [make_field("Nom", required=True), make_field("Description")]
    related = []

    if any(word in title for word in ("transport", "bus", "trajet")):
        fields = [make_field("Trajet", required=True), make_field("Véhicule"),
                  make_field("Arrêt"), make_field("Élève", "relation", "students"),
                  make_field("Classe", "relation", "classes"), make_field("Chauffeur", "relation", "staff")]
        related = ["students", "classes", "staff", "finance", "attendance"]
    elif any(word in title for word in ("bibliotheque", "livre", "emprunt")):
        fields = [make_field("Ouvrage", required=True), make_field("Auteur"), make_field("État"),
                  make_field("Élève", "relation", "students"), make_field("Date de retour", "date")]
        related = ["students", "classes"]
    elif any(word in title for word in ("club", "activite", "sport")):
        fields = [make_field("Activité", required=True), make_field("Date", "date"),
                  make_field("Élève", "relation", "students"), make_field("Responsable", "relation", "staff")]
        related = ["students", "staff", "timetable"]
    elif any(word in title for word in ("infirmerie", "sante")):
        fields = [make_field("Intitulé", required=True), make_field("Date", "date"),
                  make_field("Élève", "relation", "students")]
        related = ["students"]
    labels = {"students": "Élève", "classes": "Classe", "staff": "Personnel",
              "subjects": "Matière", "years": "Année scolaire"}
    for key, (_, _, keywords) in SOURCES.items():
        if any(normalized(word) in text for word in keywords):
            if not any(f["target"] == key for f in fields):
                fields.append(make_field(labels[key], "relation", key))
            related.append(key)

    # Explicit field lists supplement the template without duplicating existing fields.
    explicit = re.search(r"\bchamps?\s+(?:suivants?\s*)?[:=]?\s*(.+)", cleaned, re.I)
    if explicit:
        for raw in re.split(r"[,;]|\s+et\s+", explicit.group(1)):
            label = re.sub(r"^(?:un|une|le|la|les|des|du)\s+", "", raw.strip(), flags=re.I)[:100]
            if not label or field_key(label) in {f["key"] for f in fields}:
                continue
            n = normalized(label)
            kind = "date" if "date" in n else "number" if any(w in n for w in ("nombre", "montant", "quantite", "prix")) else "boolean" if n.startswith("est ") else "text"
            target = next((key for key, (_, _, words) in SOURCES.items()
                           if n in {normalized(w) for w in words}), None)
            fields.append(make_field(label, "relation" if target else kind, target))
            if len(fields) >= 24:
                break

    for module in modules:
        if normalized(module["name"]) in text:
            target = "custom:" + module["id"]
            fields.append(make_field(module["name"], "relation", target))
            related.append(target)
            if len(fields) >= 24:
                break
    for key, words in {"finance": ("finance", "frais", "paiement", "facturation"),
                       "attendance": ("presence", "absence"), "timetable": ("emploi du temps",),
                       "enrollments": ("inscription",)}.items():
        if any(word in text for word in words):
            related.append(key)
    return {"name": name, "description": "", "fields": fields[:24],
            "related_modules": list(dict.fromkeys(related))}


class CustomModules:
    def __init__(self, database: SQLiteDatabase, tenant_id):
        self.database = database
        self.tenant = str(tenant_id)

    @staticmethod
    def _definition(row):
        return {"id": row["id"], "name": row["name"], "description": row["description"],
                "fields": json.loads(row["fields_json"]),
                "related_modules": json.loads(row["related_modules_json"]),
                "created_at": row["created_at"]}

    def list(self):
        with self.database.connect() as conn:
            rows = conn.execute("SELECT * FROM custom_modules WHERE tenant_id=? ORDER BY name",
                                (self.tenant,)).fetchall()
        return [self._definition(row) for row in rows]

    def get(self, module_id: str):
        with self.database.connect() as conn:
            row = conn.execute("SELECT * FROM custom_modules WHERE tenant_id=? AND id=?",
                               (self.tenant, module_id)).fetchone()
        if row is None:
            raise LookupError("Module introuvable.")
        return self._definition(row)

    def catalogue(self):
        return [{"id": key, "name": val[0], "path": val[1], "record_source": key in SOURCES}
                for key, val in NAVIGATION.items()] + [
            {"id": "custom:" + m["id"], "name": m["name"],
             "path": "/app/custom-modules/" + m["id"], "record_source": True} for m in self.list()]

    def create(self, data: ModuleDefinition):
        valid = {item["id"]: item["record_source"] for item in self.catalogue()}
        for f in data.fields:
            if f.type == "relation" and not valid.get(f.target, False):
                raise ValueError("Source de relation inconnue : " + str(f.target))
        if any(key not in valid for key in data.related_modules):
            raise ValueError("Un module associé est introuvable.")
        module_id = str(uuid4())
        now = datetime.now(timezone.utc).isoformat()
        import sqlite3
        try:
            with self.database.connect() as conn:
                conn.execute("""INSERT INTO custom_modules
                    (id,tenant_id,name,name_key,description,fields_json,related_modules_json,created_at)
                    VALUES (?,?,?,?,?,?,?,?)""",
                    (module_id, self.tenant, data.name.strip(), normalized(data.name), data.description.strip(),
                     json.dumps([f.model_dump() for f in data.fields], ensure_ascii=False),
                     json.dumps(list(dict.fromkeys([*data.related_modules,
                         *(f.target for f in data.fields if f.type == "relation")]))), now))
        except sqlite3.IntegrityError as exc:
            raise ValueError("Un module porte déjà ce nom dans cet établissement.") from exc
        return self.get(module_id)

    def references(self, target: str, query: str = "", limit: int = 100):
        # Source queries are fixed by the catalogue. All results belong to this school.
        queries = {
            "students": "SELECT id, first_name || ' ' || last_name AS label FROM students WHERE tenant_id=?",
            "classes": "SELECT id, name AS label FROM academic_classes WHERE tenant_id=?",
            "staff": "SELECT id, first_name || ' ' || last_name AS label FROM staff_profiles WHERE tenant_id=?",
            "subjects": "SELECT id, name AS label FROM subjects WHERE tenant_id=?",
            "years": "SELECT id, label FROM academic_years WHERE tenant_id=?",
        }
        with self.database.connect() as conn:
            if target in queries:
                rows = conn.execute("SELECT * FROM (" + queries[target] +
                    ") WHERE lower(label) LIKE ? ORDER BY label LIMIT ?",
                    (self.tenant, "%" + query.lower() + "%", limit)).fetchall()
                return [{"id": r["id"], "label": r["label"]} for r in rows]
            if target.startswith("custom:"):
                module = self.get(target[7:])
                rows = conn.execute("""SELECT id, values_json FROM custom_module_records
                    WHERE tenant_id=? AND module_id=? ORDER BY updated_at DESC""",
                    (self.tenant, module["id"])).fetchall()
                result = []
                for row in rows:
                    values = json.loads(row["values_json"])
                    label = self.record_label(module, values)
                    if normalized(query) in normalized(label):
                        result.append({"id": row["id"], "label": label})
                        if len(result) >= limit:
                            break
                return result
        raise ValueError("Source de relation inconnue.")

    @staticmethod
    def record_label(module, values):
        field = next((f for f in module["fields"] if f["type"] == "text"), module["fields"][0])
        return str(values.get(field["key"]) or "Fiche")

    def resolve(self, target: str, record_id: str):
        if target.startswith("custom:"):
            module = self.get(target[7:])
            with self.database.connect() as conn:
                row = conn.execute("""SELECT values_json FROM custom_module_records
                    WHERE tenant_id=? AND module_id=? AND id=?""",
                    (self.tenant, module["id"], record_id)).fetchone()
            return self.record_label(module, json.loads(row["values_json"])) if row else None
        queries = {
            "students": "SELECT first_name || ' ' || last_name AS label FROM students WHERE tenant_id=? AND id=?",
            "classes": "SELECT name AS label FROM academic_classes WHERE tenant_id=? AND id=?",
            "staff": "SELECT first_name || ' ' || last_name AS label FROM staff_profiles WHERE tenant_id=? AND id=?",
            "subjects": "SELECT name AS label FROM subjects WHERE tenant_id=? AND id=?",
            "years": "SELECT label FROM academic_years WHERE tenant_id=? AND id=?",
        }
        if target not in queries:
            return None
        with self.database.connect() as conn:
            row = conn.execute(queries[target], (self.tenant, record_id)).fetchone()
        return row["label"] if row else None

    def _validate_values(self, module, values):
        fields = {f["key"]: f for f in module["fields"]}
        if set(values) - set(fields):
            raise ValueError("La fiche contient un champ inconnu.")
        clean = {}
        for key, f in fields.items():
            value = values.get(key)
            if value is None or value == "":
                if f["required"]:
                    raise ValueError(f["label"] + " est obligatoire.")
                continue
            kind = f["type"]
            if kind in ("text", "date", "relation"):
                if not isinstance(value, str) or len(value) > 4000:
                    raise ValueError("Valeur invalide : " + f["label"])
                value = value.strip()
                if not value and f["required"]:
                    raise ValueError(f["label"] + " est obligatoire.")
                if kind == "date":
                    try:
                        date.fromisoformat(value)
                    except ValueError as exc:
                        raise ValueError("Date invalide : " + f["label"]) from exc
                if kind == "relation" and not self.resolve(f["target"], value):
                    raise ValueError("Élément lié introuvable : " + f["label"])
            elif kind == "number":
                import math
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                    raise ValueError("Nombre invalide : " + f["label"])
            elif kind == "boolean" and not isinstance(value, bool):
                raise ValueError("Valeur invalide : " + f["label"])
            clean[key] = value
        return clean

    def _record(self, module, row):
        values = json.loads(row["values_json"])
        links = []
        for f in module["fields"]:
            if f["type"] == "relation" and values.get(f["key"]):
                target = f["target"]
                links.append({"field": f["key"], "target": target, "id": values[f["key"]],
                              "label": self.resolve(target, values[f["key"]]) or "Élément indisponible"})
        return {"id": row["id"], "values": values, "links": links,
                "updated_at": row["updated_at"]}

    def records(self, module_id):
        module = self.get(module_id)
        with self.database.connect() as conn:
            rows = conn.execute("""SELECT * FROM custom_module_records
                WHERE tenant_id=? AND module_id=? ORDER BY updated_at DESC""",
                (self.tenant, module_id)).fetchall()
        return [self._record(module, row) for row in rows]

    def save_record(self, module_id, values, record_id=None):
        module = self.get(module_id)
        clean = self._validate_values(module, values)
        now = datetime.now(timezone.utc).isoformat()
        with self.database.connect() as conn:
            if record_id:
                cursor = conn.execute("""UPDATE custom_module_records SET values_json=?, updated_at=?
                    WHERE tenant_id=? AND module_id=? AND id=?""",
                    (json.dumps(clean, ensure_ascii=False), now, self.tenant, module_id, record_id))
                if not cursor.rowcount:
                    raise LookupError("Fiche introuvable.")
            else:
                record_id = str(uuid4())
                conn.execute("""INSERT INTO custom_module_records
                    (id,tenant_id,module_id,values_json,created_at,updated_at) VALUES (?,?,?,?,?,?)""",
                    (record_id, self.tenant, module_id, json.dumps(clean, ensure_ascii=False), now, now))
            row = conn.execute("""SELECT * FROM custom_module_records
                WHERE tenant_id=? AND module_id=? AND id=?""", (self.tenant, module_id, record_id)).fetchone()
        return self._record(module, row)

    def linked_records(self, target: str, record_id: str):
        if not self.resolve(target, record_id):
            raise LookupError("Élément lié introuvable.")
        found = []
        for module in self.list():
            keys = [f["key"] for f in module["fields"] if f["type"] == "relation" and f["target"] == target]
            if not keys:
                continue
            with self.database.connect() as conn:
                rows = conn.execute("""SELECT id, values_json FROM custom_module_records
                    WHERE tenant_id=? AND module_id=? ORDER BY updated_at DESC""",
                    (self.tenant, module["id"])).fetchall()
            for row in rows:
                values = json.loads(row["values_json"])
                if any(values.get(key) == record_id for key in keys):
                    found.append({"module_id": module["id"], "module_name": module["name"],
                                  "record_id": row["id"], "label": self.record_label(module, values)})
                    if len(found) >= 100:
                        return found
        return found

def propose_with_model(request: str, catalogue: list[dict], provider) -> dict | None:
    """Turn an optional model response into an editable module definition."""
    prompt = (
        "Propose en français un module scolaire configurable. Retourne un objet JSON avec "
        "name, description, fields et related_modules. Chaque champ a label, type "
        "(text, number, date, boolean ou relation), required (booléen) et target "
        "(identifiant d'une source du catalogue pour relation, sinon null). "
        "related_modules contient uniquement des identifiants du catalogue. "
        "Utilise au plus 24 champs. Ne crée aucun enregistrement. "
        "Catalogue des modules et sources : "
        + json.dumps(catalogue, ensure_ascii=False)
        + "\nDemande de l'utilisateur : " + json.dumps(request, ensure_ascii=False)
    )
    try:
        response = provider.generate_json(prompt, provider=provider.selected)
        if not isinstance(response, dict) or not isinstance(response.get("fields"), list):
            return None
        fields = []
        for item in response["fields"]:
            if not isinstance(item, dict) or not isinstance(item.get("label"), str):
                return None
            fields.append(make_field(item["label"], item.get("type", "text"),
                                     item.get("target"), item.get("required", False)))
        definition = ModuleDefinition.model_validate({
            "name": response.get("name"), "description": response.get("description", ""),
            "fields": fields, "related_modules": response.get("related_modules", []),
        })
        valid = {item["id"]: item["record_source"] for item in catalogue}
        if any(f.type == "relation" and not valid.get(f.target, False) for f in definition.fields):
            return None
        if any(key not in valid for key in definition.related_modules):
            return None
        return definition.model_dump()
    except (ValueError, TypeError, KeyError, RuntimeError, OSError, HTTPException):
        return None
