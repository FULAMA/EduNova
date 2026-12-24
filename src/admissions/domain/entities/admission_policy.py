from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


MAX_ADMISSION_DOCUMENT_BYTES = 5 * 1024 * 1024
ADMISSION_MIME_TYPES = frozenset({"application/pdf", "image/jpeg", "image/png"})
ADMISSION_FIELDS = frozenset({
    "email", "phone", "post_name", "birth_date", "birth_place", "address",
    "father_name", "father_profession", "mother_name", "mother_profession",
    "guardian_name", "family_medical_history", "previous_establishment", "previous_class",
})


@dataclass(frozen=True)
class AdmissionPolicy:
    tenant_id: UUID
    version: int
    required_fields: tuple[str, ...]
    document_rules: tuple[dict, ...]
    allowed_year_ids: tuple[UUID, ...]
    allowed_class_ids: tuple[UUID, ...]
    review_days: int | None
    complement_days: int | None
    expiration_days: int | None
    created_by: UUID
    created_at: datetime

    def __post_init__(self) -> None:
        if self.version < 1:
            raise ValueError("La version de politique doit être positive.")
        unknown = set(self.required_fields) - ADMISSION_FIELDS
        if unknown:
            raise ValueError("La politique contient un champ de candidature inconnu.")
        for name, value in (
            ("délai d’examen", self.review_days),
            ("délai de complément", self.complement_days),
            ("délai d’expiration", self.expiration_days),
        ):
            if value is not None and not 1 <= value <= 3650:
                raise ValueError(f"Le {name} doit être compris entre 1 et 3 650 jours.")
        seen: set[str] = set()
        for rule in self.document_rules:
            category = str(rule.get("category", "")).strip()
            mime_types = tuple(rule.get("mime_types", ()))
            max_bytes = rule.get("max_bytes", MAX_ADMISSION_DOCUMENT_BYTES)
            if not category or len(category) > 60 or category in seen:
                raise ValueError("Chaque catégorie de pièce doit être unique et comporter 1 à 60 caractères.")
            if not mime_types or not set(mime_types).issubset(ADMISSION_MIME_TYPES):
                raise ValueError("La pièce contient un format non pris en charge.")
            if not isinstance(max_bytes, int) or not 1 <= max_bytes <= MAX_ADMISSION_DOCUMENT_BYTES:
                raise ValueError("La taille d’une pièce doit rester entre 1 octet et 5 Mo.")
            seen.add(category)

    @property
    def expiration_enabled(self) -> bool:
        return self.expiration_days is not None

    def as_snapshot(self) -> dict:
        return {
            "version": self.version,
            "required_fields": list(self.required_fields),
            "document_rules": [dict(rule) for rule in self.document_rules],
            "allowed_year_ids": [str(item) for item in self.allowed_year_ids],
            "allowed_class_ids": [str(item) for item in self.allowed_class_ids],
            "review_days": self.review_days,
            "complement_days": self.complement_days,
            "expiration_days": self.expiration_days,
        }
