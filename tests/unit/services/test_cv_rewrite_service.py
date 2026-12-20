from pathlib import Path

import pytest
from tests.support.service_fakes import (
    FailingSessionStore,
    FakeArtifactStore,
    FakeSessionStore,
    build_ats_audit_result,
    build_candidate_profile,
    build_cv_rewrite_result,
    build_job_description,
    build_match_result,
    build_parsed_cv,
    build_review,
)

from ai_cv_assistant.adapters.errors import OpenAIRequestAdapterError, OpenAIResponseFormatError
from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.ats import ATSAuditResult
from ai_cv_assistant.schemas.candidate import CandidateProfile
from ai_cv_assistant.schemas.document import DocumentMetadata, ParsedDocument
from ai_cv_assistant.schemas.grounding import GroundingReviewResult
from ai_cv_assistant.schemas.matching import MatchAnalysisResult
from ai_cv_assistant.schemas.rewrite import (
    CVRewriteResult,
    RewriteExample,
    RewritePlanItem,
    RewritePlanSection,
)
from ai_cv_assistant.services.cv_rewrite_service import CVRewriteService
from ai_cv_assistant.services.errors import CVRewritePromptError, CVRewriteServiceError


class FakeRewriteGenerator:
    def __init__(self, rewrite_result: CVRewriteResult) -> None:
        self.rewrite_result = rewrite_result
        self.calls: list[dict[str, object]] = []

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[CVRewriteResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> CVRewriteResult:
        self.calls.append(
            {
                "input_text": input_text,
                "text_format": text_format,
                "instructions": instructions,
                "model": model,
            }
        )
        return self.rewrite_result


class SequencedRewriteGenerator:
    def __init__(self, rewrite_results: list[CVRewriteResult]) -> None:
        self._rewrite_results = rewrite_results
        self.calls: list[dict[str, object]] = []

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[CVRewriteResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> CVRewriteResult:
        self.calls.append(
            {
                "input_text": input_text,
                "text_format": text_format,
                "instructions": instructions,
                "model": model,
            }
        )
        return self._rewrite_results.pop(0)


class SequencedErrorThenRewriteGenerator:
    def __init__(self, events: list[CVRewriteResult | Exception]) -> None:
        self._events = events
        self.calls: list[dict[str, object]] = []

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[CVRewriteResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> CVRewriteResult:
        self.calls.append(
            {
                "input_text": input_text,
                "text_format": text_format,
                "instructions": instructions,
                "model": model,
            }
        )
        event = self._events.pop(0)
        if isinstance(event, Exception):
            raise event
        return event


class FailingRewriteGenerator:
    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[CVRewriteResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> CVRewriteResult:
        raise OpenAIRequestAdapterError("OpenAI request failed.")


class WrongShapeRewriteGenerator:
    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[CVRewriteResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> CVRewriteResult:
        raise OpenAIResponseFormatError("OpenAI response could not be parsed.")


class FakeGroundingReviewService:
    def __init__(self, reviews: list[GroundingReviewResult]) -> None:
        self._reviews = reviews
        self.calls: list[dict[str, object]] = []

    def review_cv_rewrite(
        self,
        *,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        ats_audit: ATSAuditResult,
        match_result: MatchAnalysisResult,
        cv_rewrite_result: CVRewriteResult,
        job_description: ParsedDocument | None = None,
    ) -> GroundingReviewResult:
        self.calls.append(
            {
                "candidate_profile": candidate_profile,
                "parsed_document": parsed_document,
                "ats_audit": ats_audit,
                "match_result": match_result,
                "cv_rewrite_result": cv_rewrite_result,
                "job_description": job_description,
            }
        )
        return self._reviews.pop(0)


def build_temporal_parsed_cv() -> ParsedDocument:
    return ParsedDocument(
        raw_text=(
            "Jordan Alvarez\n"
            "AI software engineer at Acme Robotics ( 7 months )\n"
            "Worked with Python, Gazebo, ROS, OpenCV, and FastAPI."
        ),
        markdown_text="# CV",
        document_metadata=DocumentMetadata(source_name="resume.pdf", file_extension=".pdf"),
        parsing_notes=[],
    )


def build_settings(
    *,
    retries: int = 1,
) -> AppSettings:
    payload: dict[str, str | int] = {
        "OPENAI_API_KEY": "test-key",
        "RETRIES": retries,
    }
    return AppSettings.model_validate(payload)


def build_low_fit_match_result() -> MatchAnalysisResult:
    return build_match_result().model_copy(
        update={
            "overall_match_score": 38,
            "fit_summary": "Weak fit with only adjacent analytics overlap.",
        }
    )


def build_rewrite_result_with_examples(*examples: RewriteExample) -> CVRewriteResult:
    return CVRewriteResult(
        overview="Targeted rewrite test payload.",
        sections=[
            RewritePlanSection(
                title="Targeted rewrites",
                items=[RewritePlanItem(kind="rewrite", rewrite=example) for example in examples],
            )
        ],
    )


def build_advisory_only_rewrite_result() -> CVRewriteResult:
    return CVRewriteResult(
        overview="Focus on editorial cleanup and clearer evidence instead of forcing rewrites.",
        sections=[
            RewritePlanSection(
                title="Priority fixes",
                items=[
                    RewritePlanItem(
                        kind="advisory",
                        guidance="Clarify the strongest project evidence before attempting role-targeted summary changes.",
                    )
                ],
            )
        ],
    )


def test_cv_rewrite_prompt_asset_contains_grounding_rules() -> None:
    prompt_path = (
        Path(__file__).resolve().parents[3]
        / "src"
        / "ai_cv_assistant"
        / "prompts"
        / "cv_rewrite.md"
    )
    prompt_text = prompt_path.read_text(encoding="utf-8")

    assert "evidence class" in prompt_text
    assert "content intent" in prompt_text
    assert "assertive candidate-facing content" in prompt_text
    assert "summary context only" in prompt_text
    assert "authoritative candidate-evidence source" in prompt_text
    assert "Preserve the ambiguity" in prompt_text or "preserve the ambiguity" in prompt_text
    assert "Do not infer role dates or durations" in prompt_text
    assert "you may preserve that exact duration verbatim" in prompt_text
    assert "dynamic plan" in prompt_text
    assert "Use `advisory` items" in prompt_text
    assert "convert that point into an `advisory` or `conditional` item" in prompt_text
    assert "only changes punctuation, capitalization, spacing" in prompt_text
    assert "Every `rewrite` item must change wording, structure, specificity" in prompt_text
    assert (
        "Select rewrite targets only where a concrete grounded rewritten_text is clearly possible"
        in prompt_text
    )
    assert (
        "Prefer fewer valid rewrite items over speculative or borderline rewrite items"
        in prompt_text
    )
    assert "fully advisory plan is acceptable" in prompt_text
    assert "downgrade it to `advisory` or `conditional` quickly" in prompt_text
    assert "Do not force one `rewrite` item per section" in prompt_text


def test_rewrite_cv_generation_instructions_do_not_encode_weak_fit_branch(tmp_path: Path) -> None:
    prompt_path = tmp_path / "cv_rewrite.md"
    prompt_path.write_text("Rewrite instructions", encoding="utf-8")
    generator = FakeRewriteGenerator(build_cv_rewrite_result())
    service = CVRewriteService(
        rewrite_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review()]),
        settings=build_settings(),
        prompt_path=prompt_path,
    )

    service.rewrite_cv(
        build_candidate_profile(),
        build_parsed_cv(),
        build_ats_audit_result(),
        build_low_fit_match_result(),
        session_id="session-123",
    )

    instructions = generator.calls[0]["instructions"]
    assert isinstance(instructions, str)
    assert "weak_fit=true" not in instructions
    assert "advisory-heavy rewrite plan" not in instructions


def test_rewrite_cv_uses_standard_match_context_for_generation(tmp_path: Path) -> None:
    prompt_path = tmp_path / "cv_rewrite.md"
    prompt_path.write_text("Rewrite instructions", encoding="utf-8")
    generator = FakeRewriteGenerator(build_cv_rewrite_result())
    service = CVRewriteService(
        rewrite_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review()]),
        settings=build_settings(),
        prompt_path=prompt_path,
    )

    service.rewrite_cv(
        build_candidate_profile(),
        build_parsed_cv(),
        build_ats_audit_result(),
        build_low_fit_match_result(),
        session_id="session-123",
    )

    input_text = str(generator.calls[0]["input_text"])
    assert "MatchAnalysisResult JSON" in input_text
    assert '"overall_match_score":38' in input_text
    assert '"matched_requirements"' in input_text
    assert '"strongest_cv_evidence"' in input_text
    assert '"partial_matches"' in input_text


def test_rewrite_cv_accepts_advisory_only_result(tmp_path: Path) -> None:
    prompt_path = tmp_path / "cv_rewrite.md"
    prompt_path.write_text("Rewrite instructions", encoding="utf-8")
    generator = FakeRewriteGenerator(build_advisory_only_rewrite_result())
    service = CVRewriteService(
        rewrite_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review()]),
        settings=build_settings(),
        prompt_path=prompt_path,
    )

    result, _ = service.rewrite_cv(
        build_candidate_profile(),
        build_parsed_cv(),
        build_ats_audit_result(),
        build_match_result(),
        session_id="session-123",
    )

    assert all(item.kind != "rewrite" for section in result.sections for item in section.items)


def test_rewrite_cv_persists_artifact_and_review_on_pass(tmp_path: Path) -> None:
    prompt_path = tmp_path / "cv_rewrite.md"
    prompt_path.write_text("Rewrite instructions", encoding="utf-8")
    review_service = FakeGroundingReviewService([build_review()])
    artifact_store = FakeArtifactStore(tmp_path / "artifacts")
    session_store = FakeSessionStore()
    service = CVRewriteService(
        rewrite_generator=FakeRewriteGenerator(build_cv_rewrite_result()),
        artifact_store=artifact_store,
        session_store=session_store,
        grounding_review_service=review_service,
        settings=build_settings(),
        prompt_path=prompt_path,
    )

    result, review = service.rewrite_cv(
        build_candidate_profile(),
        build_parsed_cv(),
        build_ats_audit_result(),
        build_match_result(),
        session_id="session-123",
        job_description=build_job_description(),
    )

    assert result.sections[0].items[0].title == "Rewrite summary"
    assert review.verdict == "pass"
    assert [call[1] for call in artifact_store.calls] == [
        "cv_rewrite_grounding_review",
        "cv_rewrite",
    ]
    assert session_store.update_calls[-1] == (
        "session-123",
        {
            "cv_rewrite_path": str(tmp_path / "artifacts" / "session-123" / "cv_rewrite.json"),
            "cv_rewrite_grounding_review_path": str(
                tmp_path / "artifacts" / "session-123" / "cv_rewrite_grounding_review.json"
            ),
        },
    )
    assert review_service.calls[0]["job_description"] == build_job_description()


def test_rewrite_cv_uses_initial_revision_feedback_on_first_attempt(tmp_path: Path) -> None:
    prompt_path = tmp_path / "cv_rewrite.md"
    prompt_path.write_text("Rewrite instructions", encoding="utf-8")
    generator = FakeRewriteGenerator(build_cv_rewrite_result())
    service = CVRewriteService(
        rewrite_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review()]),
        settings=build_settings(),
        prompt_path=prompt_path,
    )

    service.rewrite_cv(
        build_candidate_profile(),
        build_parsed_cv(),
        build_ats_audit_result(),
        build_match_result(),
        session_id="session-123",
        revision_feedback="Claim validation rejected unsupported ETL wording.",
    )

    assert generator.calls[0]["instructions"] is not None
    assert "Claim validation rejected unsupported ETL wording." in str(
        generator.calls[0]["instructions"]
    )


def test_rewrite_cv_retries_after_revise_then_pass(tmp_path: Path) -> None:
    prompt_path = tmp_path / "cv_rewrite.md"
    prompt_path.write_text("Rewrite instructions", encoding="utf-8")
    generator = SequencedRewriteGenerator([build_cv_rewrite_result(), build_cv_rewrite_result()])
    review_service = FakeGroundingReviewService(
        [
            build_review(verdict="revise", summary="Remove unsupported AI workflow wording."),
            build_review(),
        ]
    )
    service = CVRewriteService(
        rewrite_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=review_service,
        settings=build_settings(retries=1),
        prompt_path=prompt_path,
    )

    service.rewrite_cv(
        build_candidate_profile(),
        build_parsed_cv(),
        build_ats_audit_result(),
        build_match_result(),
        session_id="session-123",
    )

    assert len(generator.calls) == 2
    retry_instructions = generator.calls[1]["instructions"]
    assert isinstance(retry_instructions, str)
    assert "Revision pass" in retry_instructions
    assert "Corrective retry brief JSON" in retry_instructions
    assert "Remove unsupported AI workflow wording." in retry_instructions


def test_rewrite_cv_retries_after_response_format_error_then_pass(tmp_path: Path) -> None:
    prompt_path = tmp_path / "cv_rewrite.md"
    prompt_path.write_text("Rewrite instructions", encoding="utf-8")
    generator = SequencedErrorThenRewriteGenerator(
        [
            OpenAIResponseFormatError("OpenAI response could not be parsed."),
            build_cv_rewrite_result(),
        ]
    )
    service = CVRewriteService(
        rewrite_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review()]),
        settings=build_settings(retries=1),
        prompt_path=prompt_path,
    )

    service.rewrite_cv(
        build_candidate_profile(),
        build_parsed_cv(),
        build_ats_audit_result(),
        build_match_result(),
        session_id="session-123",
    )

    assert len(generator.calls) == 2
    retry_instructions = generator.calls[1]["instructions"]
    assert isinstance(retry_instructions, str)
    assert "schema_or_parsing" in retry_instructions


def test_rewrite_cv_schema_retry_feedback_handles_noop_rewrite_failures(tmp_path: Path) -> None:
    prompt_path = tmp_path / "cv_rewrite.md"
    prompt_path.write_text("Rewrite instructions", encoding="utf-8")
    generator = SequencedErrorThenRewriteGenerator(
        [
            OpenAIResponseFormatError(
                "OpenAI response could not be parsed into CVRewriteResult: Validation failed. "
                "sections.1.items.0.rewrite: Value error, Rewrite examples must meaningfully "
                "change the original text."
            ),
            build_cv_rewrite_result(),
        ]
    )
    service = CVRewriteService(
        rewrite_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review()]),
        settings=build_settings(retries=1),
        prompt_path=prompt_path,
    )

    service.rewrite_cv(
        build_candidate_profile(),
        build_parsed_cv(),
        build_ats_audit_result(),
        build_low_fit_match_result(),
        session_id="session-123",
    )

    assert len(generator.calls) == 2
    retry_instructions = generator.calls[1]["instructions"]
    assert isinstance(retry_instructions, str)
    assert "no-op rewrite" in retry_instructions
    assert "Do not repeat the same before/after text" in retry_instructions
    assert "convert that item into advisory or conditional guidance" in retry_instructions
    assert "minimum number of rewrite items needed by the schema" not in retry_instructions


def test_rewrite_cv_schema_retry_feedback_handles_empty_rewritten_text(tmp_path: Path) -> None:
    prompt_path = tmp_path / "cv_rewrite.md"
    prompt_path.write_text("Rewrite instructions", encoding="utf-8")
    generator = SequencedErrorThenRewriteGenerator(
        [
            OpenAIResponseFormatError(
                "OpenAI response could not be parsed into CVRewriteResult: Validation failed. "
                "sections.2.items.1.rewrite.rewritten_text: String should have at least 1 character"
            ),
            build_cv_rewrite_result(),
        ]
    )
    service = CVRewriteService(
        rewrite_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review()]),
        settings=build_settings(retries=1),
        prompt_path=prompt_path,
    )

    service.rewrite_cv(
        build_candidate_profile(),
        build_parsed_cv(),
        build_ats_audit_result(),
        build_match_result(),
        session_id="session-123",
    )

    retry_instructions = generator.calls[1]["instructions"]
    assert isinstance(retry_instructions, str)
    assert "left rewritten_text empty" in retry_instructions
    assert "Never emit blank, null, or whitespace-only rewritten_text values" in retry_instructions


def test_rewrite_cv_schema_retry_feedback_handles_invalid_item_shape(tmp_path: Path) -> None:
    prompt_path = tmp_path / "cv_rewrite.md"
    prompt_path.write_text("Rewrite instructions", encoding="utf-8")
    generator = SequencedErrorThenRewriteGenerator(
        [
            OpenAIResponseFormatError(
                "OpenAI response could not be parsed into CVRewriteResult: Validation failed. "
                "sections.0.items.0: Value error, advisory and conditional items must not include rewrite examples."
            ),
            build_cv_rewrite_result(),
        ]
    )
    service = CVRewriteService(
        rewrite_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review()]),
        settings=build_settings(retries=1),
        prompt_path=prompt_path,
    )

    service.rewrite_cv(
        build_candidate_profile(),
        build_parsed_cv(),
        build_ats_audit_result(),
        build_match_result(),
        session_id="session-123",
    )

    retry_instructions = generator.calls[1]["instructions"]
    assert isinstance(retry_instructions, str)
    assert "Advisory and conditional items must keep rewrite null" in retry_instructions
    assert "Do not attach rewrite objects to advisory or conditional items" in retry_instructions


def test_rewrite_cv_adds_unchanged_retry_note_after_repeated_same_draft(tmp_path: Path) -> None:
    prompt_path = tmp_path / "cv_rewrite.md"
    prompt_path.write_text("Rewrite instructions", encoding="utf-8")
    repeated_result = build_cv_rewrite_result()
    generator = SequencedRewriteGenerator(
        [repeated_result, repeated_result, build_cv_rewrite_result()]
    )
    review_service = FakeGroundingReviewService(
        [
            build_review(verdict="revise", summary="Remove unsupported workflow wording."),
            build_review(
                verdict="revise", summary="The same unsupported workflow wording remains."
            ),
            build_review(),
        ]
    )
    service = CVRewriteService(
        rewrite_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=review_service,
        settings=build_settings(retries=2),
        prompt_path=prompt_path,
    )

    service.rewrite_cv(
        build_candidate_profile(),
        build_parsed_cv(),
        build_ats_audit_result(),
        build_match_result(),
        session_id="session-123",
    )

    third_attempt_instructions = generator.calls[2]["instructions"]
    assert isinstance(third_attempt_instructions, str)
    assert "materially unchanged rewrite content" in third_attempt_instructions


def test_rewrite_cv_persists_warning_review_by_default(tmp_path: Path) -> None:
    prompt_path = tmp_path / "cv_rewrite.md"
    prompt_path.write_text("Rewrite instructions", encoding="utf-8")
    review_service = FakeGroundingReviewService(
        [build_review(verdict="warn", summary="The draft still contains ambiguous scope.")]
    )
    artifact_store = FakeArtifactStore(tmp_path / "artifacts")
    session_store = FakeSessionStore()
    service = CVRewriteService(
        rewrite_generator=FakeRewriteGenerator(build_cv_rewrite_result()),
        artifact_store=artifact_store,
        session_store=session_store,
        grounding_review_service=review_service,
        settings=build_settings(retries=0),
        prompt_path=prompt_path,
    )

    result, review = service.rewrite_cv(
        build_candidate_profile(),
        build_parsed_cv(),
        build_ats_audit_result(),
        build_match_result(),
        session_id="session-123",
    )

    assert review.verdict == "warn"
    assert any(item.kind == "rewrite" for section in result.sections for item in section.items)
    assert [call[1] for call in artifact_store.calls] == [
        "cv_rewrite_grounding_review",
        "cv_rewrite",
    ]
    assert session_store.update_calls[-1] == (
        "session-123",
        {
            "cv_rewrite_path": str(tmp_path / "artifacts" / "session-123" / "cv_rewrite.json"),
            "cv_rewrite_grounding_review_path": str(
                tmp_path / "artifacts" / "session-123" / "cv_rewrite_grounding_review.json"
            ),
        },
    )


def test_rewrite_cv_allows_warning_review_with_explicit_opt_in(tmp_path: Path) -> None:
    prompt_path = tmp_path / "cv_rewrite.md"
    prompt_path.write_text("Rewrite instructions", encoding="utf-8")
    review_service = FakeGroundingReviewService(
        [build_review(verdict="warn", summary="The draft still contains ambiguous scope.")]
    )
    artifact_store = FakeArtifactStore(tmp_path / "artifacts")
    session_store = FakeSessionStore()
    service = CVRewriteService(
        rewrite_generator=FakeRewriteGenerator(build_cv_rewrite_result()),
        artifact_store=artifact_store,
        session_store=session_store,
        grounding_review_service=review_service,
        settings=build_settings(retries=0),
        prompt_path=prompt_path,
    )

    result, review = service.rewrite_cv(
        build_candidate_profile(),
        build_parsed_cv(),
        build_ats_audit_result(),
        build_match_result(),
        session_id="session-123",
    )

    assert any(item.kind == "rewrite" for section in result.sections for item in section.items)
    assert review.verdict == "warn"
    assert [call[1] for call in artifact_store.calls] == [
        "cv_rewrite_grounding_review",
        "cv_rewrite",
    ]


def test_rewrite_cv_persists_fail_review_after_retries(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "cv_rewrite.md"
    prompt_path.write_text("Rewrite instructions", encoding="utf-8")
    review_service = FakeGroundingReviewService(
        [build_review(verdict="fail", summary="The draft still overstates unsupported scope.")]
    )
    artifact_store = FakeArtifactStore(tmp_path / "artifacts")
    session_store = FakeSessionStore()
    service = CVRewriteService(
        rewrite_generator=FakeRewriteGenerator(build_cv_rewrite_result()),
        artifact_store=artifact_store,
        session_store=session_store,
        grounding_review_service=review_service,
        settings=build_settings(retries=0),
        prompt_path=prompt_path,
    )

    result, review = service.rewrite_cv(
        build_candidate_profile(),
        build_parsed_cv(),
        build_ats_audit_result(),
        build_match_result(),
        session_id="session-123",
    )

    assert review.verdict == "fail"
    assert any(item.kind == "rewrite" for section in result.sections for item in section.items)
    assert [call[1] for call in artifact_store.calls] == [
        "cv_rewrite_grounding_review",
        "cv_rewrite",
    ]


def test_rewrite_cv_aligns_near_match_current_text_back_to_source(tmp_path: Path) -> None:
    prompt_path = tmp_path / "cv_rewrite.md"
    prompt_path.write_text("Rewrite instructions", encoding="utf-8")
    result_with_near_match = build_rewrite_result_with_examples(
        RewriteExample(
            section="Experience",
            current_text="Built KPI dashboards for leadership every week.",
            rewritten_text="Built weekly KPI dashboards and SQL reporting for leadership.",
        )
    )
    artifact_store = FakeArtifactStore(tmp_path / "artifacts")
    service = CVRewriteService(
        rewrite_generator=FakeRewriteGenerator(result_with_near_match),
        artifact_store=artifact_store,
        session_store=FakeSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review()]),
        settings=build_settings(),
        prompt_path=prompt_path,
    )

    result, _ = service.rewrite_cv(
        build_candidate_profile(),
        build_parsed_cv(),
        build_ats_audit_result(),
        build_match_result(),
        session_id="session-123",
    )

    rewrite = result.sections[0].items[0].rewrite
    assert rewrite is not None
    assert rewrite.current_text == "Built weekly KPI dashboards for leadership."
    saved_result = artifact_store.calls[1][2]
    assert isinstance(saved_result, CVRewriteResult)
    saved_rewrite = saved_result.sections[0].items[0].rewrite
    assert saved_rewrite is not None
    assert saved_rewrite.current_text == "Built weekly KPI dashboards for leadership."


def test_rewrite_cv_retries_then_fails_on_unsupported_numeric_claims(tmp_path: Path) -> None:
    prompt_path = tmp_path / "cv_rewrite.md"
    prompt_path.write_text("Rewrite instructions", encoding="utf-8")
    invalid_result = build_rewrite_result_with_examples(
        RewriteExample(
            section="Summary",
            current_text="Experienced analyst.",
            rewritten_text="Experienced analyst who improved reporting by 40%.",
        )
    )
    generator = SequencedRewriteGenerator([invalid_result, invalid_result])
    service = CVRewriteService(
        rewrite_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review(), build_review()]),
        settings=build_settings(retries=1),
        prompt_path=prompt_path,
    )

    with pytest.raises(CVRewriteServiceError, match="unsupported numeric claims"):
        service.rewrite_cv(
            build_candidate_profile(),
            build_parsed_cv(),
            build_ats_audit_result(),
            build_match_result(),
            session_id="session-123",
        )

    assert len(generator.calls) == 2


def test_rewrite_cv_aligns_same_role_line_for_supported_duration(tmp_path: Path) -> None:
    prompt_path = tmp_path / "cv_rewrite.md"
    prompt_path.write_text("Rewrite instructions", encoding="utf-8")
    temporal_result = build_rewrite_result_with_examples(
        RewriteExample(
            section="Experience",
            current_text="AI software engineer at Acme Robotics",
            rewritten_text=(
                "AI software engineer at Acme Robotics ( 7 months ) working with Python, "
                "Gazebo, ROS, OpenCV, and FastAPI."
            ),
        )
    )
    artifact_store = FakeArtifactStore(tmp_path / "artifacts")
    service = CVRewriteService(
        rewrite_generator=FakeRewriteGenerator(temporal_result),
        artifact_store=artifact_store,
        session_store=FakeSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review()]),
        settings=build_settings(),
        prompt_path=prompt_path,
    )

    result, _ = service.rewrite_cv(
        build_candidate_profile(),
        build_temporal_parsed_cv(),
        build_ats_audit_result(),
        build_match_result(),
        session_id="session-123",
    )

    rewrite = result.sections[0].items[0].rewrite
    assert rewrite is not None
    assert rewrite.current_text == "AI software engineer at Acme Robotics ( 7 months )"
    saved_result = artifact_store.calls[1][2]
    assert isinstance(saved_result, CVRewriteResult)
    saved_rewrite = saved_result.sections[0].items[0].rewrite
    assert saved_rewrite is not None
    assert saved_rewrite.current_text == "AI software engineer at Acme Robotics ( 7 months )"


def test_rewrite_cv_still_fails_on_unsupported_temporal_claims(tmp_path: Path) -> None:
    prompt_path = tmp_path / "cv_rewrite.md"
    prompt_path.write_text("Rewrite instructions", encoding="utf-8")
    invalid_temporal_result = build_rewrite_result_with_examples(
        RewriteExample(
            section="Experience",
            current_text="AI software engineer at Acme Robotics",
            rewritten_text="AI software engineer at Acme Robotics for 7 years using Python.",
        )
    )
    generator = SequencedRewriteGenerator([invalid_temporal_result, invalid_temporal_result])
    service = CVRewriteService(
        rewrite_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review(), build_review()]),
        settings=build_settings(retries=1),
        prompt_path=prompt_path,
    )

    with pytest.raises(
        CVRewriteServiceError,
        match="unsupported role-specific dates or durations",
    ):
        service.rewrite_cv(
            build_candidate_profile(),
            build_temporal_parsed_cv(),
            build_ats_audit_result(),
            build_match_result(),
            session_id="session-123",
        )

    assert len(generator.calls) == 2


def test_rewrite_cv_does_not_treat_open_ended_english_words_as_temporal_tokens() -> None:
    current_tokens = CVRewriteService._extract_temporal_tokens(
        "AI software engineer at Acme Robotics"
    )
    rewritten_tokens = CVRewriteService._extract_temporal_tokens(
        "AI software engineer at Acme Robotics through Present using Python."
    )

    assert current_tokens == set()
    assert rewritten_tokens == set()


def test_rewrite_cv_does_not_treat_embedded_alphanumeric_digits_as_temporal_tokens() -> None:
    current_tokens = CVRewriteService._extract_temporal_tokens(
        "AI software engineer at Acme Robotics ( 6 months )"
    )
    rewritten_tokens = CVRewriteService._extract_temporal_tokens(
        "AI software engineer at Acme Robotics (6 months) using n8n automation."
    )

    assert current_tokens == {"6 months"}
    assert rewritten_tokens == {"6 months"}


def test_rewrite_cv_cleans_up_new_artifacts_on_session_update_failure(tmp_path: Path) -> None:
    prompt_path = tmp_path / "cv_rewrite.md"
    prompt_path.write_text("Rewrite instructions", encoding="utf-8")
    artifact_store = FakeArtifactStore(tmp_path / "artifacts")
    service = CVRewriteService(
        rewrite_generator=FakeRewriteGenerator(build_cv_rewrite_result()),
        artifact_store=artifact_store,
        session_store=FailingSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review()]),
        settings=build_settings(),
        prompt_path=prompt_path,
    )

    with pytest.raises(CVRewriteServiceError, match="session update failed"):
        service.rewrite_cv(
            build_candidate_profile(),
            build_parsed_cv(),
            build_ats_audit_result(),
            build_match_result(),
            session_id="session-123",
        )


def test_rewrite_cv_raises_for_missing_prompt_file(tmp_path: Path) -> None:
    service = CVRewriteService(
        rewrite_generator=FakeRewriteGenerator(build_cv_rewrite_result()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review()]),
        settings=build_settings(),
        prompt_path=tmp_path / "missing.md",
    )

    with pytest.raises(CVRewritePromptError, match="could not be loaded"):
        service.rewrite_cv(
            build_candidate_profile(),
            build_parsed_cv(),
            build_ats_audit_result(),
            build_match_result(),
            session_id="session-123",
        )


def test_rewrite_cv_wraps_generator_errors(tmp_path: Path) -> None:
    prompt_path = tmp_path / "cv_rewrite.md"
    prompt_path.write_text("Rewrite instructions", encoding="utf-8")
    service = CVRewriteService(
        rewrite_generator=FailingRewriteGenerator(),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review()]),
        settings=build_settings(),
        prompt_path=prompt_path,
    )

    with pytest.raises(CVRewriteServiceError, match="OpenAI request failed"):
        service.rewrite_cv(
            build_candidate_profile(),
            build_parsed_cv(),
            build_ats_audit_result(),
            build_match_result(),
            session_id="session-123",
        )


def test_rewrite_cv_wraps_response_format_errors(tmp_path: Path) -> None:
    prompt_path = tmp_path / "cv_rewrite.md"
    prompt_path.write_text("Rewrite instructions", encoding="utf-8")
    service = CVRewriteService(
        rewrite_generator=WrongShapeRewriteGenerator(),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review()]),
        settings=build_settings(),
        prompt_path=prompt_path,
    )

    with pytest.raises(CVRewriteServiceError, match="OpenAI response could not be parsed"):
        service.rewrite_cv(
            build_candidate_profile(),
            build_parsed_cv(),
            build_ats_audit_result(),
            build_match_result(),
            session_id="session-123",
        )


def test_rewrite_cv_does_not_include_language_policy_json_in_prompt_context(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "cv_rewrite.md"
    prompt_path.write_text("Rewrite instructions", encoding="utf-8")
    generator = FakeRewriteGenerator(build_cv_rewrite_result())
    service = CVRewriteService(
        rewrite_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review()]),
        settings=build_settings(),
        prompt_path=prompt_path,
    )
    lithuanian_job_description = ParsedDocument(
        raw_text=(
            "Ieškome duomenų analitiko, kuris kurtų KPI ataskaitas ir automatizuotų "
            "ataskaitų teikimą."
        ),
        markdown_text="# JD",
        document_metadata=DocumentMetadata(source_name="job.txt", file_extension=".txt"),
        parsing_notes=[],
    )

    service.rewrite_cv(
        build_candidate_profile(),
        build_parsed_cv(),
        build_ats_audit_result(),
        build_match_result(),
        session_id="session-123",
        job_description=lithuanian_job_description,
    )

    input_text = str(generator.calls[0]["input_text"])
    assert "Language policy JSON" not in input_text


def test_rewrite_cv_input_text_omits_markdown_text_and_parsing_notes(tmp_path: Path) -> None:
    prompt_path = tmp_path / "cv_rewrite.md"
    prompt_path.write_text("Rewrite instructions", encoding="utf-8")
    generator = FakeRewriteGenerator(build_cv_rewrite_result())
    service = CVRewriteService(
        rewrite_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review()]),
        settings=build_settings(),
        prompt_path=prompt_path,
    )
    parsed_cv = ParsedDocument(
        raw_text=(
            "Jane Doe\n"
            "Experienced analyst.\n"
            "Created reports.\n"
            "Built weekly KPI dashboards for leadership."
        ),
        markdown_text="# CV\n" + ("details\n" * 2000),
        document_metadata=DocumentMetadata(
            source_name="resume.pdf",
            source_path="C:/secret/resume.pdf",
            mime_type="application/pdf",
            file_extension=".pdf",
            file_size_bytes=321,
            page_count=2,
        ),
        parsing_notes=["ocr note"],
    )
    job_description = ParsedDocument(
        raw_text="Need a data analyst with dashboard, SQL, and ETL experience.",
        markdown_text="# JD\n" + ("role\n" * 1000),
        document_metadata=DocumentMetadata(
            source_name="job-description.pdf",
            source_path="C:/secret/job-description.pdf",
            mime_type="application/pdf",
            file_extension=".pdf",
            page_count=1,
        ),
        parsing_notes=["table recovered"],
    )

    service.rewrite_cv(
        build_candidate_profile(),
        parsed_cv,
        build_ats_audit_result(),
        build_match_result(),
        session_id="session-123",
        job_description=job_description,
    )

    input_text = str(generator.calls[0]["input_text"])
    assert (
        '"raw_text":"Jane Doe\\nExperienced analyst.\\nCreated reports.\\nBuilt weekly KPI dashboards for leadership."'
        in input_text
    )
    assert '"source_name":"resume.pdf"' in input_text
    assert '"source_name":"job-description.pdf"' in input_text
    assert '"file_extension":".pdf"' in input_text
    assert "markdown_text" not in input_text
    assert "parsing_notes" not in input_text
    assert "source_path" not in input_text
    assert "mime_type" not in input_text
    assert "file_size_bytes" not in input_text
    assert "page_count" not in input_text


def test_rewrite_cv_snaps_lithuanian_current_text_back_to_exact_source(tmp_path: Path) -> None:
    prompt_path = tmp_path / "cv_rewrite.md"
    prompt_path.write_text("Rewrite instructions", encoding="utf-8")
    rewrite_result = build_rewrite_result_with_examples(
        RewriteExample(
            section="Summary",
            current_text="Kuriau duomenu analizes ataskaitas vadovybei.",
            rewritten_text="Kūriau duomenų analizės ataskaitas vadovybei ir partneriams.",
            rationale="Išlaiko tą pačią mintį ir pagerina aiškumą.",
        )
    )
    parsed_cv = ParsedDocument(
        raw_text=(
            "Toma Bitvinskaitė\n"
            "Kūriau duomenų analizės ataskaitas vadovybei.\n"
            "Automatizavau pasikartojančias SQL ataskaitas."
        ),
        markdown_text="# CV",
        document_metadata=DocumentMetadata(source_name="resume.pdf", file_extension=".pdf"),
        parsing_notes=[],
    )
    service = CVRewriteService(
        rewrite_generator=FakeRewriteGenerator(rewrite_result),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review()]),
        settings=build_settings(),
        prompt_path=prompt_path,
    )

    result, _ = service.rewrite_cv(
        build_candidate_profile(),
        parsed_cv,
        build_ats_audit_result(),
        build_match_result(),
        session_id="session-123",
    )

    rewrite = result.sections[0].items[0].rewrite
    assert rewrite is not None
    assert rewrite.current_text == "Kūriau duomenų analizės ataskaitas vadovybei."
