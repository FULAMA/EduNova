from dataclasses import dataclass
from datetime import date
import math


@dataclass(frozen=True)
class AcademicPolicyProfile:
    name: str
    scope_type: str
    scope_id: str | None
    evaluation_mode: str
    grading_scale: float | None
    passing_average: float | None
    minimum_subject_average: float | None
    max_failed_subjects: int | None
    rounding_precision: int
    competency_levels: tuple[str, ...]
    effective_from: date | None = None
    effective_to: date | None = None

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Le nom de la politique est obligatoire.")
        if self.scope_type not in {"SCHOOL", "GRADE", "ACADEMIC_YEAR"}:
            raise ValueError("Périmètre de politique académique invalide.")
        if (self.scope_type == "SCHOOL") != (self.scope_id is None):
            raise ValueError("Le périmètre école ne doit pas avoir d'identifiant ; les autres en exigent un.")
        if self.evaluation_mode not in {"NUMERIC", "COMPETENCY", "HYBRID"}:
            raise ValueError("Mode d'évaluation invalide.")
        if not 0 <= self.rounding_precision <= 6:
            raise ValueError("La précision d'arrondi doit être comprise entre 0 et 6.")
        if self.effective_from and self.effective_to and self.effective_to < self.effective_from:
            raise ValueError("La date de fin doit être postérieure ou égale à la date de début.")
        if self.evaluation_mode == "COMPETENCY":
            if any(value is not None for value in (
                self.grading_scale, self.passing_average, self.minimum_subject_average,
                self.max_failed_subjects,
            )):
                raise ValueError("Une politique par compétences ne définit pas de seuils numériques.")
            if len(self.competency_levels) < 2:
                raise ValueError("Définissez au moins deux niveaux de maîtrise.")
        else:
            if self.evaluation_mode == "HYBRID" and len(self.competency_levels) < 2:
                raise ValueError("Une politique hybride doit définir au moins deux niveaux de maîtrise.")
            numeric = (self.grading_scale, self.passing_average, self.minimum_subject_average)
            if any(value is None or not math.isfinite(value) for value in numeric):
                raise ValueError("Les paramètres numériques sont obligatoires et doivent être finis.")
            if self.grading_scale is None or self.grading_scale <= 0:
                raise ValueError("L'échelle de notation doit être positive.")
            if self.passing_average is None or not 0 <= self.passing_average <= self.grading_scale:
                raise ValueError("La moyenne de passage est invalide.")
            if self.minimum_subject_average is None or not 0 <= self.minimum_subject_average <= self.grading_scale:
                raise ValueError("Le seuil matière est invalide.")
            if self.max_failed_subjects is None or self.max_failed_subjects < 0:
                raise ValueError("Le nombre maximal de matières échouées est invalide.")
