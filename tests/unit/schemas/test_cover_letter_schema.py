import pytest
from pydantic import ValidationError

from ai_cv_assistant.schemas.cover_letter import (
    ClaimValidationResult,
    CoverLetterResult,
    CoverLetterVariant,
)


def test_cover_letter_result_accepts_multiple_variants() -> None:
    result = CoverLetterResult(
        letters=[
            CoverLetterVariant(
                tone="formal",
                content="Dear Hiring Manager, I am excited to apply...",
            ),
            CoverLetterVariant(
                tone="tech_focused",
                content="I have used Python and SQL to deliver analytics tooling...",
            ),
        ],
    )

    assert len(result.letters) == 2
    assert result.letters[1].tone == "tech_focused"


def test_claim_validation_result_requires_summary() -> None:
    with pytest.raises(ValidationError):
        ClaimValidationResult.model_validate({"supported_claims": ["Built dashboards"]})


def test_cover_letter_variant_rejects_invalid_tone() -> None:
    with pytest.raises(ValidationError):
        CoverLetterVariant.model_validate(
            {
                "tone": "friendly",
                "content": "Hello there",
            }
        )


def test_cover_letter_result_rejects_duplicate_tones() -> None:
    with pytest.raises(ValidationError):
        CoverLetterResult.model_validate(
            {
                "letters": [
                    {"tone": "formal", "content": "Variant one"},
                    {"tone": "formal", "content": "Variant two"},
                ],
            }
        )


def test_cover_letter_result_accepts_single_variant() -> None:
    result = CoverLetterResult.model_validate(
        {
            "letters": [{"tone": "formal", "content": "Only one variant"}],
        }
    )

    assert len(result.letters) == 1


def test_cover_letter_result_json_schema_contains_variant_constraints() -> None:
    schema = CoverLetterResult.model_json_schema()

    assert schema["properties"]["letters"]["minItems"] == 1
    assert schema["properties"]["letters"]["maxItems"] == 3


def test_claim_validation_result_rejects_blank_claim_entries() -> None:
    with pytest.raises(ValidationError):
        ClaimValidationResult.model_validate(
            {
                "supported_claims": ["  "],
                "validation_summary": "Summary",
            }
        )


def test_claim_validation_result_rejects_blank_safer_rewrite() -> None:
    with pytest.raises(ValidationError):
        ClaimValidationResult.model_validate(
            {
                "supported_claims": ["Built dashboards"],
                "validation_summary": "Summary",
                "safer_rewrite": "",
            }
        )


def test_claim_validation_result_requires_at_least_one_classified_claim() -> None:
    with pytest.raises(ValidationError):
        ClaimValidationResult.model_validate(
            {
                "supported_claims": [],
                "unsupported_claims": [],
                "validation_summary": "No issues found.",
            }
        )


def test_claim_validation_result_json_schema_contains_summary() -> None:
    schema = ClaimValidationResult.model_json_schema()

    assert "validation_summary" in schema["required"]


def test_claim_validation_result_rejects_duplicate_or_overlapping_claims() -> None:
    with pytest.raises(ValidationError):
        ClaimValidationResult.model_validate(
            {
                "supported_claims": ["Built dashboards", "Built dashboards"],
                "validation_summary": "Summary",
            }
        )

    with pytest.raises(ValidationError):
        ClaimValidationResult.model_validate(
            {
                "unsupported_claims": ["Unsupported claim", "Unsupported claim"],
                "validation_summary": "Summary",
            }
        )

    with pytest.raises(ValidationError):
        ClaimValidationResult.model_validate(
            {
                "supported_claims": ["Built dashboards"],
                "unsupported_claims": ["Built dashboards"],
                "validation_summary": "Summary",
            }
        )


def test_claim_validation_result_rejects_safer_rewrite_without_unsupported_claims() -> None:
    with pytest.raises(ValidationError):
        ClaimValidationResult.model_validate(
            {
                "supported_claims": ["Built dashboards"],
                "validation_summary": "Summary",
                "safer_rewrite": "Safer version.",
            }
        )
