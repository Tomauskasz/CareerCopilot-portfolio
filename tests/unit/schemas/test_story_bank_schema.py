import pytest
from pydantic import ValidationError

from ai_cv_assistant.schemas.story_bank import StoryBankResult, StoryCard


def test_story_bank_requires_cards() -> None:
    with pytest.raises(ValidationError):
        StoryBankResult.model_validate({"overview": "Stories", "cards": []})


def test_story_card_requires_source_evidence() -> None:
    with pytest.raises(ValidationError):
        StoryCard.model_validate(
            {
                "title": "Dashboard delivery",
                "theme": "Analytics execution",
                "summary": "Built dashboards for leadership.",
                "star": {},
                "best_use_cases": ["behavioral_interview"],
                "source_evidence": [],
            }
        )
