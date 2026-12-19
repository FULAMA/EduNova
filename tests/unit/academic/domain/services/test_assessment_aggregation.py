import pytest

from src.academic.domain.services.assessment_aggregation import aggregate_assessment_scores


def test_weighted_average_normalizes_each_assessment_to_twenty():
    assessments = [
        {"id": "quiz", "maximum_score": 10, "weight": 1, "status": "PUBLISHED"},
        {"id": "exam", "maximum_score": 40, "weight": 3, "status": "PUBLISHED"},
    ]
    grades = {"quiz": {"student-1": 8}, "exam": {"student-1": 24}}
    result = aggregate_assessment_scores(assessments, grades, "student-1")
    assert result.average_out_of_20 == 13.0
    assert result.graded_assessments == 2
    assert result.total_assessments == 2
    assert result.coverage_percent == 100
    assert result.provisional is False


def test_missing_assessment_grade_is_not_silently_treated_as_zero():
    assessments = [
        {"id": "quiz", "maximum_score": 20, "weight": 1, "status": "PUBLISHED"},
        {"id": "exam", "maximum_score": 20, "weight": 1, "status": "PUBLISHED"},
    ]
    result = aggregate_assessment_scores(
        assessments, {"quiz": {"student-1": 15}}, "student-1",
    )
    assert result.average_out_of_20 == 15
    assert result.graded_assessments == 1
    assert result.coverage_percent == 50


def test_draft_assessment_marks_aggregate_as_provisional():
    result = aggregate_assessment_scores(
        [{"id": "quiz", "maximum_score": 10, "weight": 1, "status": "DRAFT"}],
        {"quiz": {"student-1": 7}},
        "student-1",
    )
    assert result.provisional is True


def test_aggregate_rejects_grade_outside_assessment_scale():
    with pytest.raises(ValueError, match="hors barème"):
        aggregate_assessment_scores(
            [{"id": "quiz", "maximum_score": 10, "weight": 1, "status": "PUBLISHED"}],
            {"quiz": {"student-1": 11}},
            "student-1",
        )


def test_aggregation_uses_effective_policy_scale_and_precision():
    assessments = [{"id": "a1", "maximum_score": 40, "weight": 1, "status": "PUBLISHED"}]
    grades = {"a1": {"student-1": 30}}
    result = aggregate_assessment_scores(
        assessments, grades, "student-1", grading_scale=100, rounding_precision=1,
    )
    assert result.average_on_policy_scale == 75.0
    assert result.average_out_of_20 == 15.0


def test_aggregation_rejects_invalid_policy_scale():
    with pytest.raises(ValueError, match="Échelle"):
        aggregate_assessment_scores([], {}, "student-1", grading_scale=0)


def test_closed_assessment_is_not_marked_provisional():
    result = aggregate_assessment_scores(
        [{"id": "quiz", "maximum_score": 10, "weight": 1, "status": "CLOSED"}],
        {"quiz": {"student-1": 8}},
        "student-1",
    )
    assert result.provisional is False
