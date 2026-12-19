from dataclasses import dataclass
import math


@dataclass(frozen=True)
class AssessmentAggregate:
    average_out_of_20: float | None
    average_on_policy_scale: float | None
    graded_assessments: int
    total_assessments: int
    coverage_percent: float
    provisional: bool


def aggregate_assessment_scores(
    assessments: list[dict],
    grades_by_assessment: dict[str, dict[str, float]],
    student_id: str,
    grading_scale: float = 20.0,
    rounding_precision: int = 2,
) -> AssessmentAggregate:
    """Weighted average on the active school scale, plus a compatibility /20 view.

    Missing grades are excluded from the numerator and denominator; they are
    represented by coverage, never silently converted to zero.
    """
    if not math.isfinite(grading_scale) or grading_scale <= 0:
        raise ValueError("Échelle de notation invalide.")
    if not 0 <= rounding_precision <= 6:
        raise ValueError("Précision d'arrondi invalide.")
    weighted_total = 0.0
    total_weight = 0.0
    graded = 0
    for assessment in assessments:
        maximum = float(assessment["maximum_score"])
        weight = float(assessment["weight"])
        if not math.isfinite(maximum) or maximum <= 0:
            raise ValueError("Maximum d'évaluation invalide.")
        if not math.isfinite(weight) or weight <= 0:
            raise ValueError("Poids d'évaluation invalide.")
        score = grades_by_assessment.get(str(assessment["id"]), {}).get(student_id)
        if score is None:
            continue
        if not math.isfinite(float(score)) or float(score) < 0 or float(score) > maximum:
            raise ValueError("Note enregistrée hors barème.")
        weighted_total += (float(score) / maximum * grading_scale) * weight
        total_weight += weight
        graded += 1

    total = len(assessments)
    raw_average = weighted_total / total_weight if total_weight else None
    average_on_scale = round(raw_average, rounding_precision) if raw_average is not None else None
    average_out_of_20 = (
        round(raw_average / grading_scale * 20.0, 2) if raw_average is not None else None
    )
    coverage = round(graded / total * 100, 2) if total else 0.0
    provisional = any(item["status"] not in {"PUBLISHED", "CLOSED"} for item in assessments)
    return AssessmentAggregate(
        average_out_of_20, average_on_scale, graded, total, coverage, provisional,
    )
