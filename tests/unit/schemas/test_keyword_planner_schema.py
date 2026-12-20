import pytest
from pydantic import ValidationError

from ai_cv_assistant.schemas.keyword_planner import (
    KeywordPlacementItem,
    KeywordPlacementPlanResult,
)


def test_keyword_placement_plan_requires_items() -> None:
    with pytest.raises(ValidationError):
        KeywordPlacementPlanResult.model_validate({"overview": "Plan", "items": []})


def test_unsupported_keyword_requires_caution_note() -> None:
    with pytest.raises(ValidationError):
        KeywordPlacementItem.model_validate(
            {
                "keyword": "Kubernetes",
                "coverage_status": "unsupported_to_add",
                "why_it_matters": "Appears in the role description.",
                "recommended_sections": [{"section": "Summary"}],
                "suggested_direction": "Do not add unless you have direct evidence.",
            }
        )


def test_keyword_placement_rejects_duplicate_recommended_sections() -> None:
    with pytest.raises(ValidationError):
        KeywordPlacementItem.model_validate(
            {
                "keyword": "ETL",
                "coverage_status": "weak",
                "why_it_matters": "Core workflow keyword.",
                "recommended_sections": [
                    {"section": "Experience"},
                    {"section": "experience"},
                ],
                "suggested_direction": "Tie adjacent automation evidence to data workflow language.",
            }
        )
