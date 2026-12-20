import pytest
from pydantic import ValidationError

from ai_cv_assistant.schemas.rewrite import (
    CVRewriteResult,
    RewriteExample,
    RewritePlanItem,
    RewritePlanSection,
)


def build_valid_rewrite_result() -> CVRewriteResult:
    return CVRewriteResult(
        overview="Focus first on high-impact fixes, then refine lower-risk wording.",
        sections=[
            RewritePlanSection(
                title="Summary Positioning",
                items=[
                    RewritePlanItem(
                        kind="rewrite",
                        title="Rewrite summary",
                        rewrite=RewriteExample(
                            section="Summary",
                            current_text="Experienced analyst.",
                            rewritten_text=(
                                "Data analyst with Python, SQL, and dashboard delivery experience."
                            ),
                        ),
                    ),
                    RewritePlanItem(
                        kind="advisory",
                        guidance="Keep tool-depth wording conservative unless the source is explicit.",
                    ),
                ],
            )
        ],
    )


def test_cv_rewrite_result_accepts_dynamic_sections() -> None:
    result = build_valid_rewrite_result()

    assert result.overview.startswith("Focus first")
    assert result.sections[0].title == "Summary Positioning"
    assert result.sections[0].items[0].kind == "rewrite"


def test_rewrite_example_forbids_extra_fields() -> None:
    with pytest.raises(ValidationError):
        RewriteExample.model_validate(
            {
                "section": "Summary",
                "current_text": "Old",
                "rewritten_text": "New",
                "extra": "value",
            }
        )


def test_cv_rewrite_json_schema_contains_dynamic_sections() -> None:
    schema = CVRewriteResult.model_json_schema()

    assert "sections" in schema["properties"]
    assert "overview" in schema["required"]
    assert "$defs" in schema


def test_cv_rewrite_result_rejects_missing_sections() -> None:
    with pytest.raises(ValidationError):
        CVRewriteResult.model_validate(
            {
                "overview": "Rewrite plan overview.",
                "sections": [],
            }
        )


def test_cv_rewrite_result_allows_advisory_only_plan() -> None:
    result = CVRewriteResult.model_validate(
        {
            "overview": "Rewrite plan overview.",
            "sections": [
                {
                    "title": "Guidance only",
                    "items": [
                        {
                            "kind": "advisory",
                            "guidance": "Tighten keyword density.",
                        }
                    ],
                }
            ],
        }
    )

    assert result.sections[0].items[0].kind == "advisory"


def test_rewrite_items_require_rewrite_payload() -> None:
    with pytest.raises(ValidationError):
        RewritePlanItem.model_validate(
            {
                "kind": "rewrite",
                "guidance": "This should not be here.",
            }
        )


def test_advisory_items_require_guidance_text() -> None:
    with pytest.raises(ValidationError):
        RewritePlanItem.model_validate(
            {
                "kind": "advisory",
                "rewrite": {
                    "section": "Summary",
                    "current_text": "Old",
                    "rewritten_text": "New value",
                },
            }
        )


def test_rewrite_items_drop_guidance_text_when_present() -> None:
    item = RewritePlanItem.model_validate(
        {
            "kind": "rewrite",
            "guidance": "Model included this by mistake.",
            "rewrite": {
                "section": "Summary",
                "current_text": "Experienced analyst.",
                "rewritten_text": "Data analyst with Python and SQL experience.",
            },
        }
    )

    assert item.kind == "rewrite"
    assert item.rewrite is not None
    assert item.guidance is None


def test_rewrite_example_rejects_noop_rewrites() -> None:
    with pytest.raises(ValidationError):
        RewriteExample.model_validate(
            {
                "section": "Summary",
                "current_text": "Experienced analyst.",
                "rewritten_text": "Experienced analyst.",
            }
        )


def test_rewrite_example_rejects_trivial_punctuation_only_changes() -> None:
    with pytest.raises(ValidationError):
        RewriteExample.model_validate(
            {
                "section": "Summary",
                "current_text": "Experienced analyst.",
                "rewritten_text": "Experienced analyst!",
            }
        )


def test_cv_rewrite_result_allows_dynamic_section_names() -> None:
    result = CVRewriteResult.model_validate(
        {
            "overview": "Dynamic structure is allowed.",
            "sections": [
                {
                    "title": "Evidence Gaps",
                    "items": [
                        {
                            "kind": "rewrite",
                            "rewrite": {
                                "section": "About",
                                "current_text": "Created reports.",
                                "rewritten_text": "Built recurring KPI reports for leadership.",
                            },
                        }
                    ],
                }
            ],
        }
    )

    assert result.sections[0].items[0].rewrite is not None
    assert result.sections[0].items[0].rewrite.section == "About"
