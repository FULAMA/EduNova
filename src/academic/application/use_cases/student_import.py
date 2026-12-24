import re
from datetime import date
from uuid import UUID

from src.academic.application.dto.student_summary import StudentSummary
from src.academic.domain.entities.student_personal_details import (
    PERSONAL_DETAIL_FIELDS, StudentPersonalDetails, StudentPersonalDetailsChanges,
)
from src.academic.application.interfaces.student_repository import StudentRepository
from src.academic.application.use_cases.create_student import CreateStudent
from src.academic.application.interfaces.student_import_preview_repository import (
    StudentImportPreviewRepository,
)

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

REQUIRED_COLUMNS = ("first_name", "last_name")
OPTIONAL_COLUMNS = ("email", "phone", "registration_number", *PERSONAL_DETAIL_FIELDS)


def _personal_details(values: dict[str, str | None]) -> StudentPersonalDetails:
    details: StudentPersonalDetailsChanges = {
        "post_name": values.get("post_name"),
        "birth_place": values.get("birth_place"),
        "address": values.get("address"),
        "father_name": values.get("father_name"),
        "father_profession": values.get("father_profession"),
        "mother_name": values.get("mother_name"),
        "mother_profession": values.get("mother_profession"),
        "guardian_name": values.get("guardian_name"),
        "family_medical_history": values.get("family_medical_history"),
    }
    birth_date = values.get("birth_date")
    if birth_date:
        try:
            details["birth_date"] = date.fromisoformat(birth_date.strip())
        except ValueError as exc:
            raise ValueError("La date de naissance doit utiliser le format AAAA-MM-JJ.") from exc
    return StudentPersonalDetails(**details)


class StudentImportRow:
    def __init__(self, line_number: int, values: dict[str, str | None]):
        self.line_number = line_number
        self.values = values

    def to_payload(self) -> dict[str, str | None]:
        return {column: self.values.get(column) for column in
                REQUIRED_COLUMNS + OPTIONAL_COLUMNS}


class PreviewStudentImport:
    """Étape de prévisualisation obligatoire avant tout import (RB-INT-006).

    Valide chaque ligne : colonnes requises, format e-mail, matricule déjà
    attribué, doublons intra-fichier et candidats doublons en base.
    Aucune écriture n'est effectuée.
    """

    def __init__(
        self,
        student_repository: StudentRepository,
        preview_repository: StudentImportPreviewRepository,
    ):
        self._students = student_repository
        self._previews = preview_repository

    def execute(
        self,
        tenant_id: UUID,
        actor_id: UUID,
        rows: tuple[StudentImportRow, ...],
    ) -> dict:
        if not rows:
            raise ValueError("Le fichier d'import est vide.")
        if len(rows) > 2000:
            raise ValueError("L'import est limité à 2000 élèves par fichier.")

        seen_registration_numbers: dict[str, int] = {}
        seen_names: dict[tuple[str, str], int] = {}
        valid: list[dict] = []
        errors: list[dict] = []

        for row in rows:
            row_errors: list[str] = []
            first_name = (row.values.get("first_name") or "").strip()
            last_name = (row.values.get("last_name") or "").strip()
            email = (row.values.get("email") or "").strip() or None
            phone = (row.values.get("phone") or "").strip() or None
            registration_number = (row.values.get("registration_number") or "").strip() or None

            if not first_name:
                row_errors.append("Le prenom est obligatoire.")
            if not last_name:
                row_errors.append("Le nom est obligatoire.")
            if email and not _EMAIL_PATTERN.match(email):
                row_errors.append("L'adresse e-mail est invalide.")
            if registration_number:
                existing = self._students.find_by_registration_number(
                    tenant_id, registration_number
                )
                if existing is not None:
                    row_errors.append("Le matricule scolaire est deja attribue dans cet etablissement.")
                if registration_number in seen_registration_numbers:
                    row_errors.append(
                        f"Matricule duplique dans le fichier (ligne {seen_registration_numbers[registration_number]})."
                    )
                seen_registration_numbers.setdefault(registration_number, row.line_number)
            try:
                details = _personal_details(row.values)
            except ValueError as exc:
                row_errors.append(str(exc))
                details = StudentPersonalDetails()
            name_key = (first_name.lower(), last_name.lower())
            if first_name and last_name:
                if name_key in seen_names:
                    row_errors.append(
                        f"Doublon de nom dans le fichier (ligne {seen_names[name_key]})."
                    )
                seen_names.setdefault(name_key, row.line_number)

            if row_errors:
                errors.append({
                    "line": row.line_number,
                    "first_name": first_name,
                    "last_name": last_name,
                    "errors": row_errors,
                })
                continue

            duplicates = self._students.find_potential_duplicates(
                tenant_id, first_name, last_name
            )
            valid.append({
                "line": row.line_number,
                "values": {
                    "first_name": first_name, "last_name": last_name,
                    "email": email, "phone": phone,
                    "registration_number": registration_number,
                    **{name: value for name, value in zip(
                        PERSONAL_DETAIL_FIELDS, details.database_values()
                    ) if name in row.values},
                },
                "potential_duplicates": [
                    {"id": str(candidate.id),
                     "first_name": candidate.first_name,
                     "last_name": candidate.last_name,
                     "registration_number": candidate.registration_number}
                    for candidate in duplicates
                ],
            })

        preview_rows = [
            {"line": row["line"], **row["values"]}
            for row in valid
        ]
        preview_id = self._previews.create(tenant_id, actor_id, preview_rows)
        return {
            "preview_id": preview_id,
            "total_lines": len(rows),
            "valid_count": len(valid),
            "error_count": len(errors),
            "valid_rows": valid,
            "errors": errors,
        }


class CommitStudentImport:
    """Écriture définitive après prévisualisation validée (RB-INT-006).

    Chaque ligne est recréée via CreateStudent : les règles métier
    (unicité du matricule, champs obligatoires) restent autoritaires.
    Les lignes en échec sont signalées sans annuler les lignes valides.
    """

    def __init__(
        self,
        create_student: CreateStudent,
        preview_repository: StudentImportPreviewRepository,
    ):
        self._create_student = create_student
        self._previews = preview_repository

    def execute(
        self,
        tenant_id: UUID,
        actor_id: UUID,
        preview_id: UUID,
    ) -> dict:
        rows = self._previews.consume(preview_id, tenant_id, actor_id)
        if not rows:
            raise ValueError("La prévisualisation ne contient aucune ligne valide.")
        created: list[dict] = []
        failed: list[dict] = []
        for row in rows:
            try:
                summary: StudentSummary = self._create_student.execute(
                    tenant_id,
                    row.get("first_name") or "",
                    row.get("last_name") or "",
                    email=row.get("email"),
                    phone=row.get("phone"),
                    registration_number=row.get("registration_number"),
                    personal_details=_personal_details(row),
                )
            except ValueError as exc:
                failed.append({"line": row["line"], "error": str(exc)})
                continue
            created.append({
                "line": row["line"],
                "student_id": str(summary.id),
                "first_name": summary.first_name,
                "last_name": summary.last_name,
                "registration_number": summary.registration_number,
            })
        return {
            "created_count": len(created),
            "failed_count": len(failed),
            "created": created,
            "failed": failed,
        }
