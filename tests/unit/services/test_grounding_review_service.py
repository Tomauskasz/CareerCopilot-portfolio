import logging
from pathlib import Path
from typing import cast

import pytest

from ai_cv_assistant.adapters.errors import OpenAIResponseFormatError
from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.ats import ATSAuditResult, ATSIssue, RewriteTarget
from ai_cv_assistant.schemas.candidate import CandidateProfile, ExperienceItem
from ai_cv_assistant.schemas.cover_letter import CoverLetterResult, CoverLetterVariant
from ai_cv_assistant.schemas.document import DocumentMetadata, ParsedDocument
from ai_cv_assistant.schemas.grounding import GroundingIssue, GroundingReviewResult
from ai_cv_assistant.schemas.matching import MatchAnalysisResult, RequirementItem, RequirementMatch
from ai_cv_assistant.schemas.rewrite import (
    CVRewriteResult,
    RewriteExample,
    RewritePlanItem,
    RewritePlanSection,
)
from ai_cv_assistant.services.errors import GroundingReviewPromptError, GroundingReviewServiceError
from ai_cv_assistant.services.grounding_review_service import GroundingReviewService


class FakeReviewGenerator:
    def __init__(self, result: GroundingReviewResult) -> None:
        self.result = result
        self.calls: list[dict[str, object]] = []

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[GroundingReviewResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> GroundingReviewResult:
        self.calls.append(
            {
                "input_text": input_text,
                "text_format": text_format,
                "instructions": instructions,
                "model": model,
            }
        )
        return self.result


class FailingReviewGenerator:
    def generate_structured(self, **_: object) -> GroundingReviewResult:
        raise GroundingReviewServiceError("boom")


class FormatFailingReviewGenerator:
    def generate_structured(self, **_: object) -> GroundingReviewResult:
        raise OpenAIResponseFormatError("bad structured output")


class InvalidShapeReviewGenerator:
    def generate_structured(self, **_: object) -> GroundingReviewResult:
        return cast(
            GroundingReviewResult,
            {"verdict": "fail", "summary": "Unsupported scope remains.", "issues": []},
        )


def build_candidate_profile() -> CandidateProfile:
    return CandidateProfile(
        full_name="Jane Doe",
        headline="Data Analyst",
        skills=["Python", "SQL"],
        experience=[
            ExperienceItem(
                role="Data Analyst",
                company="Example Corp",
                start_date="2023-01",
                end_date="Present",
                achievements=["Built dashboards."],
            )
        ],
    )


def build_parsed_cv() -> ParsedDocument:
    return ParsedDocument(
        raw_text="Jane Doe\nBuilt dashboards.",
        markdown_text="# CV",
        document_metadata=DocumentMetadata(source_name="resume.pdf", file_extension=".pdf"),
        parsing_notes=[],
    )


def build_ats_audit_result() -> ATSAuditResult:
    return ATSAuditResult(
        section_clarity_score=80,
        keyword_coverage_score=75,
        parseability_score=88,
        experience_specificity_score=77,
        format_risk_score=10,
        overall_ats_score=80,
        strengths=["Clear structure"],
        issues=[ATSIssue(title="Gap", severity="low", explanation="Minor gap")],
        missing_keywords=["ETL"],
        rewrite_targets=[
            RewriteTarget(
                section="Summary",
                current_problem="Too generic",
                suggested_fix="Add impact",
            )
        ],
        summary="Reasonable baseline.",
    )


def build_match_result() -> MatchAnalysisResult:
    return MatchAnalysisResult(
        overall_match_score=80,
        matched_requirements=[
            RequirementMatch(
                requirement=RequirementItem(
                    requirement="Python dashboards",
                    category="analytics",
                    importance="required",
                ),
                match_score=85,
                matched=True,
                evidence=["Built dashboards."],
                explanation="Good overlap.",
            )
        ],
        partial_matches=[],
        missing_skills=[],
        strongest_cv_evidence=["Built dashboards."],
        fit_summary="Strong fit.",
    )


def build_cv_rewrite_result() -> CVRewriteResult:
    return CVRewriteResult(
        overview="Rewrite plan overview.",
        sections=[
            RewritePlanSection(
                title="Summary plan",
                items=[
                    RewritePlanItem(
                        kind="rewrite",
                        title="Rewrite summary",
                        rewrite=RewriteExample(
                            section="Summary",
                            current_text="Built dashboards.",
                            rewritten_text="Built Python dashboards.",
                        ),
                    ),
                    RewritePlanItem(kind="advisory", guidance="Add impact"),
                    RewritePlanItem(kind="advisory", guidance="Tighten wording"),
                ],
            )
        ],
    )


def build_cover_letter_result() -> CoverLetterResult:
    return CoverLetterResult(
        letters=[
            CoverLetterVariant(tone="formal", content="Formal letter."),
            CoverLetterVariant(tone="concise", content="Concise letter."),
        ],
    )


def build_review_result() -> GroundingReviewResult:
    return GroundingReviewResult(
        verdict="revise",
        summary="The draft adds unsupported Git ownership.",
        issues=[
            GroundingIssue(
                field="sections[0].items[0].rewrite.rewritten_text",
                offending_text="Git ownership",
                category="tool_depth_inflation",
                severity="high",
                reason="The parsed CV does not support ownership.",
                revision_guidance="Remove the ownership wording.",
                evidence_reference="Parsed CV raw text",
            )
        ],
    )


def test_rewrite_grounding_review_prompt_asset_separates_ats_notes_from_grounding() -> None:
    prompt_path = (
        Path(__file__).resolve().parents[3]
        / "src"
        / "ai_cv_assistant"
        / "prompts"
        / "rewrite_grounding_review.md"
    )
    prompt_text = prompt_path.read_text(encoding="utf-8")

    assert "assertive candidate-facing content" in prompt_text
    assert "advisory or conditional guidance" in prompt_text
    assert "non-competitive background or limited role fit is not a grounding defect" in prompt_text
    assert "fully advisory rewrite plans are acceptable" in prompt_text
    assert "such as `(7 months)`, is grounded and may be preserved" in prompt_text
    assert "Missing explicit start/end dates is an ATS-improvement note" in prompt_text
    assert "The job description is target context, not candidate evidence" in prompt_text


def test_cover_letter_grounding_review_prompt_asset_guides_claim_deletion() -> None:
    prompt_path = (
        Path(__file__).resolve().parents[3]
        / "src"
        / "ai_cv_assistant"
        / "prompts"
        / "cover_letter_grounding_review.md"
    )
    prompt_text = prompt_path.read_text(encoding="utf-8")

    assert "Unsupported negative capability claims" in prompt_text
    assert "generator to remove them entirely" in prompt_text
    assert "invents impact or workflow claims" in prompt_text
    assert "broad capability shorthand" in prompt_text
    assert "narrower, honest letter" in prompt_text
    assert "prefer deleting the clause over asking for a softer version" in prompt_text
    assert "what to delete, downgrade, or restate more conservatively" in prompt_text


def test_rewrite_grounding_review_uses_configured_review_model(tmp_path: Path) -> None:
    generator = FakeReviewGenerator(build_review_result())
    settings = AppSettings.model_validate(
        {
            "OPENAI_API_KEY": "test-key",
            "GROUNDING_REVIEW_MODEL": "gpt-review",
        }
    )
    rewrite_prompt = tmp_path / "rewrite_grounding_review.md"
    rewrite_prompt.write_text("Review rewrite", encoding="utf-8")
    cover_prompt = tmp_path / "cover_letter_grounding_review.md"
    cover_prompt.write_text("Review cover letter", encoding="utf-8")
    service = GroundingReviewService(
        review_generator=generator,
        settings=settings,
        rewrite_prompt_path=rewrite_prompt,
        cover_letter_prompt_path=cover_prompt,
    )

    result = service.review_cv_rewrite(
        candidate_profile=build_candidate_profile(),
        parsed_document=build_parsed_cv(),
        ats_audit=build_ats_audit_result(),
        match_result=build_match_result(),
        cv_rewrite_result=build_cv_rewrite_result(),
    )

    assert result.verdict == "revise"
    assert generator.calls[0]["model"] == "gpt-review"
    assert "Generated CVRewriteResult JSON" in str(generator.calls[0]["input_text"])


def test_cover_letter_grounding_review_builds_full_context(tmp_path: Path) -> None:
    generator = FakeReviewGenerator(build_review_result())
    rewrite_prompt = tmp_path / "rewrite_grounding_review.md"
    rewrite_prompt.write_text("Review rewrite", encoding="utf-8")
    cover_prompt = tmp_path / "cover_letter_grounding_review.md"
    cover_prompt.write_text("Review cover letter", encoding="utf-8")
    service = GroundingReviewService(
        review_generator=generator,
        settings=AppSettings.model_validate({"OPENAI_API_KEY": "test-key"}),
        rewrite_prompt_path=rewrite_prompt,
        cover_letter_prompt_path=cover_prompt,
    )

    service.review_cover_letters(
        candidate_profile=build_candidate_profile(),
        parsed_document=build_parsed_cv(),
        match_result=build_match_result(),
        cover_letter_result=build_cover_letter_result(),
    )

    assert "Generated CoverLetterResult JSON" in str(generator.calls[0]["input_text"])
    assert generator.calls[0]["instructions"] == "Review cover letter"


def test_rewrite_grounding_review_omits_large_markdown_and_parsing_metadata(tmp_path: Path) -> None:
    generator = FakeReviewGenerator(build_review_result())
    rewrite_prompt = tmp_path / "rewrite_grounding_review.md"
    rewrite_prompt.write_text("Review rewrite", encoding="utf-8")
    cover_prompt = tmp_path / "cover_letter_grounding_review.md"
    cover_prompt.write_text("Review cover letter", encoding="utf-8")
    service = GroundingReviewService(
        review_generator=generator,
        settings=AppSettings.model_validate({"OPENAI_API_KEY": "test-key"}),
        rewrite_prompt_path=rewrite_prompt,
        cover_letter_prompt_path=cover_prompt,
    )
    parsed_cv = ParsedDocument(
        raw_text="Jane Doe\nBuilt dashboards.",
        markdown_text="# CV\n" + ("details\n" * 2000),
        document_metadata=DocumentMetadata(
            source_name="resume.pdf",
            source_path="C:/sensitive/resume.pdf",
            mime_type="application/pdf",
            file_extension=".pdf",
            file_size_bytes=123,
        ),
        parsing_notes=["table recovered"],
    )

    service.review_cv_rewrite(
        candidate_profile=build_candidate_profile(),
        parsed_document=parsed_cv,
        ats_audit=build_ats_audit_result(),
        match_result=build_match_result(),
        cv_rewrite_result=build_cv_rewrite_result(),
    )

    input_text = str(generator.calls[0]["input_text"])
    assert '"raw_text":"Jane Doe\\nBuilt dashboards."' in input_text
    assert '"source_name":"resume.pdf"' in input_text
    assert '"file_extension":".pdf"' in input_text
    assert "markdown_text" not in input_text
    assert "parsing_notes" not in input_text
    assert "source_path" not in input_text
    assert "table recovered" not in input_text


def test_grounding_review_logs_prompt_telemetry_when_enabled(tmp_path: Path, caplog) -> None:
    generator = FakeReviewGenerator(build_review_result())
    rewrite_prompt = tmp_path / "rewrite_grounding_review.md"
    rewrite_prompt.write_text("Review rewrite", encoding="utf-8")
    cover_prompt = tmp_path / "cover_letter_grounding_review.md"
    cover_prompt.write_text("Review cover letter", encoding="utf-8")
    service = GroundingReviewService(
        review_generator=generator,
        settings=AppSettings.model_validate(
            {
                "OPENAI_API_KEY": "test-key",
                "PROMPT_TELEMETRY_ENABLED": True,
            }
        ),
        rewrite_prompt_path=rewrite_prompt,
        cover_letter_prompt_path=cover_prompt,
    )

    with caplog.at_level(logging.DEBUG):
        service.review_cv_rewrite(
            candidate_profile=build_candidate_profile(),
            parsed_document=build_parsed_cv(),
            ats_audit=build_ats_audit_result(),
            match_result=build_match_result(),
            cv_rewrite_result=build_cv_rewrite_result(),
        )

    assert "Prompt telemetry:" in caplog.text
    assert "grounding_review.cv_rewrite" in caplog.text


def test_grounding_review_raises_for_missing_prompt_file(tmp_path: Path) -> None:
    service = GroundingReviewService(
        review_generator=FakeReviewGenerator(build_review_result()),
        settings=AppSettings.model_validate({"OPENAI_API_KEY": "test-key"}),
        rewrite_prompt_path=tmp_path / "missing.md",
        cover_letter_prompt_path=tmp_path / "also-missing.md",
    )

    with pytest.raises(GroundingReviewPromptError, match="could not be loaded"):
        service.review_cv_rewrite(
            candidate_profile=build_candidate_profile(),
            parsed_document=build_parsed_cv(),
            ats_audit=build_ats_audit_result(),
            match_result=build_match_result(),
            cv_rewrite_result=build_cv_rewrite_result(),
        )


def test_grounding_review_fails_hard_when_structured_parse_fails(tmp_path: Path) -> None:
    rewrite_prompt = tmp_path / "rewrite_grounding_review.md"
    rewrite_prompt.write_text("Review rewrite", encoding="utf-8")
    cover_prompt = tmp_path / "cover_letter_grounding_review.md"
    cover_prompt.write_text("Review cover letter", encoding="utf-8")
    generator = FormatFailingReviewGenerator()
    service = GroundingReviewService(
        review_generator=generator,
        settings=AppSettings.model_validate({"OPENAI_API_KEY": "test-key"}),
        rewrite_prompt_path=rewrite_prompt,
        cover_letter_prompt_path=cover_prompt,
    )

    with pytest.raises(GroundingReviewServiceError, match="bad structured output"):
        service.review_cv_rewrite(
            candidate_profile=build_candidate_profile(),
            parsed_document=build_parsed_cv(),
            ats_audit=build_ats_audit_result(),
            match_result=build_match_result(),
            cv_rewrite_result=build_cv_rewrite_result(),
        )


def test_grounding_review_fails_hard_on_invalid_review_shape(tmp_path: Path) -> None:
    rewrite_prompt = tmp_path / "rewrite_grounding_review.md"
    rewrite_prompt.write_text("Review rewrite", encoding="utf-8")
    cover_prompt = tmp_path / "cover_letter_grounding_review.md"
    cover_prompt.write_text("Review cover letter", encoding="utf-8")
    generator = InvalidShapeReviewGenerator()
    service = GroundingReviewService(
        review_generator=generator,
        settings=AppSettings.model_validate({"OPENAI_API_KEY": "test-key"}),
        rewrite_prompt_path=rewrite_prompt,
        cover_letter_prompt_path=cover_prompt,
    )

    with pytest.raises(
        GroundingReviewServiceError,
        match="did not satisfy the GroundingReviewResult schema",
    ):
        service.review_cv_rewrite(
            candidate_profile=build_candidate_profile(),
            parsed_document=build_parsed_cv(),
            ats_audit=build_ats_audit_result(),
            match_result=build_match_result(),
            cv_rewrite_result=build_cv_rewrite_result(),
        )
