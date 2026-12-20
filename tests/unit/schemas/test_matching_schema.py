import pytest
from pydantic import ValidationError

from ai_cv_assistant.schemas.matching import MatchAnalysisResult, RequirementItem, RequirementMatch


def test_match_analysis_result_validates_nested_requirements() -> None:
    result = MatchAnalysisResult(
        overall_match_score=74,
        matched_requirements=[
            RequirementMatch(
                requirement=RequirementItem(
                    requirement="Build dashboards in Python and SQL",
                    category="analytics",
                    importance="required",
                ),
                match_score=86,
                matched=True,
                evidence=["Built weekly KPI dashboards", "Advanced SQL reporting"],
                explanation="Strong overlap with reporting and analytics experience.",
            )
        ],
        partial_matches=[],
        missing_skills=["A/B testing"],
        strongest_cv_evidence=["Weekly KPI dashboards for leadership"],
        fit_summary="Strong analytics fit with a few missing experimentation keywords.",
    )

    assert result.matched_requirements[0].requirement.importance == "required"
    assert result.overall_match_score == 74


def test_requirement_item_rejects_invalid_importance() -> None:
    with pytest.raises(ValidationError):
        RequirementItem.model_validate(
            {
                "requirement": "Own roadmap delivery",
                "importance": "critical",
            }
        )


def test_match_analysis_json_schema_contains_expected_fields() -> None:
    schema = MatchAnalysisResult.model_json_schema()

    assert "overall_match_score" in schema["properties"]
    assert "fit_summary" in schema["required"]
