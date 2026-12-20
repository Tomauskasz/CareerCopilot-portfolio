import pytest
from pydantic import ValidationError

from ai_cv_assistant.schemas.grounding import GroundingReviewResult
from ai_cv_assistant.schemas.tailored_cv import (
    TailoredCVBlock,
    TailoredCVDraftPackage,
    TailoredCVDraftResult,
)


def test_tailored_cv_draft_requires_sections() -> None:
    with pytest.raises(ValidationError):
        TailoredCVDraftResult.model_validate(
            {
                "overview": "Draft",
                "headline": "Data Analyst",
                "sections": [],
            }
        )


def test_paragraph_block_requires_content() -> None:
    with pytest.raises(ValidationError):
        TailoredCVBlock.model_validate({"kind": "paragraph"})


def test_bullets_block_rejects_paragraph_content() -> None:
    with pytest.raises(ValidationError):
        TailoredCVBlock.model_validate(
            {
                "kind": "bullets",
                "content": "Paragraph text",
                "bullets": ["One bullet"],
            }
        )


def test_tailored_cv_package_requires_all_review_artifacts() -> None:
    with pytest.raises(ValidationError):
        TailoredCVDraftPackage.model_validate(
            {
                "draft": {
                    "overview": "Draft",
                    "headline": "Data Analyst",
                    "sections": [
                        {
                            "kind": "summary",
                            "title": "Summary",
                            "blocks": [{"kind": "paragraph", "content": "Grounded summary."}],
                        }
                    ],
                },
                "grounding_review": GroundingReviewResult(
                    verdict="pass",
                    summary="Grounded.",
                ).model_dump(mode="python"),
            }
        )
