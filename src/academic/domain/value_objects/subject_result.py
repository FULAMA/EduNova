from dataclasses import dataclass
import math
from uuid import UUID


@dataclass(frozen=True)
class SubjectResult:
    subject_id: UUID
    average: float
    coefficient: float
    grading_scale: float = 20.0

    def __post_init__(self):
        if not math.isfinite(self.average) or not math.isfinite(self.coefficient):
            raise ValueError("La moyenne et le coefficient doivent être finis.")
        if not math.isfinite(self.grading_scale) or self.grading_scale <= 0:
            raise ValueError("L'échelle de notation doit être positive et finie.")
        if not 0 <= self.average <= self.grading_scale:
            raise ValueError("La moyenne doit respecter l'échelle de notation applicable.")

        if self.coefficient <= 0:
            raise ValueError(
                "Le coefficient doit être supérieur à zéro."
            )
