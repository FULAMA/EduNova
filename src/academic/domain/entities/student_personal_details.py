from dataclasses import dataclass, fields, replace
from datetime import date
from typing import TypedDict


TEXT_LIMITS = {
    "post_name": 100,
    "birth_place": 150,
    "address": 300,
    "father_name": 160,
    "father_profession": 120,
    "mother_name": 160,
    "mother_profession": 120,
    "guardian_name": 160,
    "family_medical_history": 1000,
}


class StudentPersonalDetailsChanges(TypedDict, total=False):
    post_name: str | None
    birth_date: date | None
    birth_place: str | None
    address: str | None
    father_name: str | None
    father_profession: str | None
    mother_name: str | None
    mother_profession: str | None
    guardian_name: str | None
    family_medical_history: str | None


@dataclass(frozen=True)
class StudentPersonalDetails:
    post_name: str | None = None
    birth_date: date | None = None
    birth_place: str | None = None
    address: str | None = None
    father_name: str | None = None
    father_profession: str | None = None
    mother_name: str | None = None
    mother_profession: str | None = None
    guardian_name: str | None = None
    family_medical_history: str | None = None

    def __post_init__(self) -> None:
        for name, limit in TEXT_LIMITS.items():
            value = getattr(self, name)
            if value is not None:
                if not isinstance(value, str):
                    raise ValueError(f"Le champ {name} est invalide.")
                value = value.strip() or None
                if value and len(value) > limit:
                    raise ValueError(f"Le champ {name} dépasse {limit} caractères.")
                object.__setattr__(self, name, value)
        if self.birth_date is not None and type(self.birth_date) is not date:
            raise ValueError("La date de naissance est invalide.")

    def with_changes(self, changes: StudentPersonalDetailsChanges) -> "StudentPersonalDetails":
        return replace(self, **changes)

    def database_values(self) -> tuple[str | None, ...]:
        return tuple(
            value.isoformat() if isinstance(value, date) else value
            for value in (getattr(self, name) for name in PERSONAL_DETAIL_FIELDS)
        )

    @classmethod
    def from_record(cls, row) -> "StudentPersonalDetails":
        values = {name: row[name] for name in PERSONAL_DETAIL_FIELDS}
        if values["birth_date"]:
            values["birth_date"] = date.fromisoformat(values["birth_date"])
        return cls(**values)


PERSONAL_DETAIL_FIELDS = tuple(field.name for field in fields(StudentPersonalDetails))
