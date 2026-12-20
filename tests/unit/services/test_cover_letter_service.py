from pathlib import Path

import pytest
from tests.support.service_fakes import (
    FailingSessionStore,
    FakeArtifactStore,
    FakeSessionStore,
    build_candidate_profile,
    build_cover_letter_result,
    build_job_description,
    build_match_result,
    build_parsed_cv,
    build_review,
)

from ai_cv_assistant.adapters.errors import OpenAIRequestAdapterError, OpenAIResponseFormatError
from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.candidate import CandidateProfile
from ai_cv_assistant.schemas.cover_letter import CoverLetterResult, CoverLetterVariant
from ai_cv_assistant.schemas.document import DocumentMetadata, ParsedDocument
from ai_cv_assistant.schemas.grounding import GroundingIssue, GroundingReviewResult
from ai_cv_assistant.schemas.matching import MatchAnalysisResult
from ai_cv_assistant.services.cover_letter_service import CoverLetterService
from ai_cv_assistant.services.errors import CoverLetterPromptError, CoverLetterServiceError


class FakeCoverLetterGenerator:
    def __init__(self, result: CoverLetterResult) -> None:
        self.result = result
        self.calls: list[dict[str, object]] = []

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[CoverLetterResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> CoverLetterResult:
        self.calls.append(
            {
                "input_text": input_text,
                "text_format": text_format,
                "instructions": instructions,
                "model": model,
            }
        )
        return self.result


class SequencedCoverLetterGenerator:
    def __init__(self, results: list[CoverLetterResult]) -> None:
        self._results = results
        self.calls: list[dict[str, object]] = []

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[CoverLetterResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> CoverLetterResult:
        self.calls.append(
            {
                "input_text": input_text,
                "text_format": text_format,
                "instructions": instructions,
                "model": model,
            }
        )
        return self._results.pop(0)


class SequencedErrorThenCoverLetterGenerator:
    def __init__(self, events: list[CoverLetterResult | Exception]) -> None:
        self._events = events
        self.calls: list[dict[str, object]] = []

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[CoverLetterResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> CoverLetterResult:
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


class FailingCoverLetterGenerator:
    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[CoverLetterResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> CoverLetterResult:
        raise OpenAIRequestAdapterError("OpenAI request failed.")


class WrongShapeCoverLetterGenerator:
    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[CoverLetterResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> CoverLetterResult:
        raise OpenAIResponseFormatError("OpenAI response could not be parsed.")


class FakeGroundingReviewService:
    def __init__(self, reviews: list[GroundingReviewResult]) -> None:
        self._reviews = reviews
        self.calls: list[dict[str, object]] = []

    def review_cover_letters(
        self,
        *,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        cover_letter_result: CoverLetterResult,
        job_description: ParsedDocument | None = None,
    ) -> GroundingReviewResult:
        self.calls.append(
            {
                "candidate_profile": candidate_profile,
                "parsed_document": parsed_document,
                "match_result": match_result,
                "cover_letter_result": cover_letter_result,
                "job_description": job_description,
            }
        )
        return self._reviews.pop(0)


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
            "fit_summary": "Weak fit with a few adjacent analytics signals and major gaps.",
        }
    )


def test_cover_letter_prompt_asset_contains_grounding_rules() -> None:
    prompt_path = (
        Path(__file__).resolve().parents[3]
        / "src"
        / "ai_cv_assistant"
        / "prompts"
        / "cover_letter.md"
    )
    prompt_text = prompt_path.read_text(encoding="utf-8")

    assert "evidence class" in prompt_text
    assert "content intent" in prompt_text
    assert "future-oriented motivation" in prompt_text
    assert "summary context only" in prompt_text
    assert "authoritative candidate-evidence source" in prompt_text
    assert "Preserve the ambiguity" in prompt_text or "preserve the ambiguity" in prompt_text
    assert "role gaps, `partial_matches`, `missing_skills`" in prompt_text
    assert "Keep role labels and role status conservative" in prompt_text
    assert "Write each variant as an actual cover letter" in prompt_text
    assert "Dear Hiring Manager" in prompt_text
    assert "Do not collapse the whole letter into one dense paragraph" in prompt_text
    assert "If role fit is limited or uneven" in prompt_text
    assert "realistic motivation, or omission" in prompt_text
    assert "unsupported negative capability claims" in prompt_text
    assert "broader delivery, ownership, workflow, impact, or capability claims" in prompt_text
    assert "broad capability shorthand" in prompt_text


def test_generate_cover_letters_generation_instructions_do_not_encode_weak_fit_branch(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "cover_letter.md"
    prompt_path.write_text("Cover letter instructions", encoding="utf-8")
    generator = FakeCoverLetterGenerator(build_cover_letter_result())
    service = CoverLetterService(
        cover_letter_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review()]),
        settings=build_settings(),
        prompt_path=prompt_path,
    )

    service.generate_cover_letters(
        build_candidate_profile(),
        build_parsed_cv(),
        build_low_fit_match_result(),
        session_id="session-123",
        requested_tones=("formal", "concise"),
    )

    instructions = generator.calls[0]["instructions"]
    assert isinstance(instructions, str)
    assert "weak_fit=true" not in instructions
    assert "cautious, motivation-led letter" not in instructions


def test_generate_cover_letters_uses_standard_match_context_for_generation(tmp_path: Path) -> None:
    prompt_path = tmp_path / "cover_letter.md"
    prompt_path.write_text("Cover letter instructions", encoding="utf-8")
    generator = FakeCoverLetterGenerator(build_cover_letter_result())
    service = CoverLetterService(
        cover_letter_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review()]),
        settings=build_settings(),
        prompt_path=prompt_path,
    )

    service.generate_cover_letters(
        build_candidate_profile(),
        build_parsed_cv(),
        build_low_fit_match_result(),
        session_id="session-123",
        requested_tones=("formal", "concise"),
    )

    input_text = str(generator.calls[0]["input_text"])
    assert "MatchAnalysisResult JSON" in input_text
    assert '"overall_match_score":38' in input_text
    assert '"matched_requirements"' in input_text
    assert '"strongest_cv_evidence"' in input_text
    assert '"partial_matches"' in input_text


def test_generate_cover_letters_persists_artifact_and_review_on_pass(tmp_path: Path) -> None:
    prompt_path = tmp_path / "cover_letter.md"
    prompt_path.write_text("Cover letter instructions", encoding="utf-8")
    review_service = FakeGroundingReviewService([build_review()])
    artifact_store = FakeArtifactStore(tmp_path / "artifacts")
    session_store = FakeSessionStore()
    service = CoverLetterService(
        cover_letter_generator=FakeCoverLetterGenerator(build_cover_letter_result()),
        artifact_store=artifact_store,
        session_store=session_store,
        grounding_review_service=review_service,
        settings=build_settings(),
        prompt_path=prompt_path,
    )

    result, review = service.generate_cover_letters(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
        session_id="session-123",
        job_description=build_job_description(),
        requested_tones=("formal", "concise"),
    )

    assert result.letters[0].tone == "formal"
    assert review.verdict == "pass"
    assert [call[1] for call in artifact_store.calls] == [
        "cover_letter_grounding_review",
        "cover_letter",
    ]
    assert session_store.update_calls[-1] == (
        "session-123",
        {
            "cover_letter_path": str(tmp_path / "artifacts" / "session-123" / "cover_letter.json"),
            "cover_letter_grounding_review_path": str(
                tmp_path / "artifacts" / "session-123" / "cover_letter_grounding_review.json"
            ),
        },
    )
    assert review_service.calls[0]["job_description"] == build_job_description()


def test_generate_cover_letters_uses_initial_revision_feedback_on_first_attempt(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "cover_letter.md"
    prompt_path.write_text("Cover letter instructions", encoding="utf-8")
    generator = FakeCoverLetterGenerator(build_cover_letter_result())
    service = CoverLetterService(
        cover_letter_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review()]),
        settings=build_settings(),
        prompt_path=prompt_path,
    )

    service.generate_cover_letters(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
        session_id="session-123",
        requested_tones=("formal", "concise"),
        revision_feedback="Claim validation rejected unsupported collaboration wording.",
    )

    assert generator.calls[0]["instructions"] is not None
    assert "Claim validation rejected unsupported collaboration wording." in str(
        generator.calls[0]["instructions"]
    )


def test_generate_cover_letters_input_text_omits_markdown_text_and_parsing_notes(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "cover_letter.md"
    prompt_path.write_text("Cover letter instructions", encoding="utf-8")
    generator = FakeCoverLetterGenerator(build_cover_letter_result())
    service = CoverLetterService(
        cover_letter_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review()]),
        settings=build_settings(),
        prompt_path=prompt_path,
    )
    parsed_cv = ParsedDocument(
        raw_text=(
            "Jane Doe\n"
            "Data analyst with Python and SQL experience delivering KPI dashboards.\n"
            "Built weekly KPI dashboards for leadership."
        ),
        markdown_text="# CV\n" + ("details\n" * 1500),
        document_metadata=DocumentMetadata(
            source_name="resume.pdf",
            source_path="C:/secret/resume.pdf",
            mime_type="application/pdf",
            file_extension=".pdf",
            file_size_bytes=123,
            page_count=2,
        ),
        parsing_notes=["ocr note"],
    )
    job_description = ParsedDocument(
        raw_text="Need a data analyst with dashboard, SQL, and ETL experience.",
        markdown_text="# JD\n" + ("role\n" * 800),
        document_metadata=DocumentMetadata(
            source_name="job-description.pdf",
            source_path="C:/secret/job-description.pdf",
            mime_type="application/pdf",
            file_extension=".pdf",
            page_count=1,
        ),
        parsing_notes=["table recovered"],
    )

    service.generate_cover_letters(
        build_candidate_profile(),
        parsed_cv,
        build_match_result(),
        session_id="session-123",
        job_description=job_description,
        requested_tones=("formal", "concise"),
    )

    input_text = str(generator.calls[0]["input_text"])
    assert (
        '"raw_text":"Jane Doe\\nData analyst with Python and SQL experience delivering KPI dashboards.\\nBuilt weekly KPI dashboards for leadership."'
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


def test_generate_cover_letters_retries_after_revise_then_pass(tmp_path: Path) -> None:
    prompt_path = tmp_path / "cover_letter.md"
    prompt_path.write_text("Cover letter instructions", encoding="utf-8")
    generator = SequencedCoverLetterGenerator(
        [build_cover_letter_result(), build_cover_letter_result()]
    )
    review_service = FakeGroundingReviewService(
        [
            build_review(verdict="revise", summary="Remove unsupported AI workflow wording."),
            build_review(),
        ]
    )
    service = CoverLetterService(
        cover_letter_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=review_service,
        settings=build_settings(retries=1),
        prompt_path=prompt_path,
    )

    service.generate_cover_letters(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
        session_id="session-123",
        requested_tones=("formal", "concise"),
    )

    assert len(generator.calls) == 2
    retry_instructions = generator.calls[1]["instructions"]
    assert isinstance(retry_instructions, str)
    assert "Revision pass" in retry_instructions
    assert "Corrective retry brief JSON" in retry_instructions
    assert "Remove unsupported AI workflow wording." in retry_instructions


def test_generate_cover_letters_retries_after_schema_failure_then_pass(tmp_path: Path) -> None:
    prompt_path = tmp_path / "cover_letter.md"
    prompt_path.write_text("Cover letter instructions", encoding="utf-8")
    generator = SequencedErrorThenCoverLetterGenerator(
        [
            OpenAIResponseFormatError(
                "OpenAI response could not be parsed into CoverLetterResult: Validation failed. "
                "letters.0.content: String should have at least 1 character"
            ),
            build_cover_letter_result(),
        ]
    )
    service = CoverLetterService(
        cover_letter_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review()]),
        settings=build_settings(retries=1),
        prompt_path=prompt_path,
    )

    service.generate_cover_letters(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
        session_id="session-123",
        requested_tones=("formal", "concise"),
    )

    assert len(generator.calls) == 2
    retry_instructions = generator.calls[1]["instructions"]
    assert isinstance(retry_instructions, str)
    assert "schema_or_parsing" in retry_instructions
    assert "empty or whitespace-only cover letter body" in retry_instructions


def test_generate_cover_letters_retry_feedback_targets_unsupported_claim_patterns(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "cover_letter.md"
    prompt_path.write_text("Cover letter instructions", encoding="utf-8")
    generator = SequencedCoverLetterGenerator(
        [build_cover_letter_result(), build_cover_letter_result()]
    )
    review_service = FakeGroundingReviewService(
        [
            GroundingReviewResult(
                verdict="revise",
                summary="The draft includes unsupported claim patterns.",
                issues=[
                    GroundingIssue(
                        field="letters[0].content",
                        offending_text="I do not have experience specifically with C++.",
                        category="unsupported_claim",
                        severity="high",
                        reason="This limitation is not stated in the parsed CV.",
                    ),
                    GroundingIssue(
                        field="letters[1].content",
                        offending_text="improved internal workflows",
                        category="unsupported_claim",
                        severity="high",
                        reason="The parsed CV does not state this workflow impact.",
                    ),
                    GroundingIssue(
                        field="letters[2].content",
                        offending_text="developed full-stack software solutions using Node, React, Django, and Python",
                        category="tool_depth_inflation",
                        severity="high",
                        reason="This aggregates scattered tool mentions into a broader delivery claim.",
                    ),
                ],
            ),
            build_review(),
        ]
    )
    service = CoverLetterService(
        cover_letter_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=review_service,
        settings=build_settings(retries=1),
        prompt_path=prompt_path,
    )

    service.generate_cover_letters(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
        session_id="session-123",
        requested_tones=("formal", "concise"),
    )

    retry_instructions = generator.calls[1]["instructions"]
    assert isinstance(retry_instructions, str)
    assert "Delete unsupported negative capability claims" in retry_instructions
    assert "Delete invented workflow or process-improvement claims" in retry_instructions
    assert "Reduce this to the exact grounded tools and context" in retry_instructions


def test_generate_cover_letters_adds_unchanged_retry_note_after_repeated_same_draft(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "cover_letter.md"
    prompt_path.write_text("Cover letter instructions", encoding="utf-8")
    repeated_result = build_cover_letter_result()
    generator = SequencedCoverLetterGenerator(
        [repeated_result, repeated_result, build_cover_letter_result()]
    )
    review_service = FakeGroundingReviewService(
        [
            build_review(verdict="revise", summary="Remove unsupported workflow wording."),
            build_review(verdict="revise", summary="The same unsupported wording remains."),
            build_review(),
        ]
    )
    service = CoverLetterService(
        cover_letter_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=review_service,
        settings=build_settings(retries=2),
        prompt_path=prompt_path,
    )

    service.generate_cover_letters(
        build_candidate_profile(),
        build_parsed_cv(),
        build_low_fit_match_result(),
        session_id="session-123",
        requested_tones=("formal", "concise"),
    )

    third_attempt_instructions = generator.calls[2]["instructions"]
    assert isinstance(third_attempt_instructions, str)
    assert "materially unchanged cover letter content" in third_attempt_instructions
    assert (
        "delete every flagged claim or clause instead of softening it" in third_attempt_instructions
    )


def test_generate_cover_letters_persists_warning_review_by_default(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "cover_letter.md"
    prompt_path.write_text("Cover letter instructions", encoding="utf-8")
    review_service = FakeGroundingReviewService(
        [build_review(verdict="warn", summary="The draft still contains ambiguous scope.")]
    )
    artifact_store = FakeArtifactStore(tmp_path / "artifacts")
    session_store = FakeSessionStore()
    service = CoverLetterService(
        cover_letter_generator=FakeCoverLetterGenerator(build_cover_letter_result()),
        artifact_store=artifact_store,
        session_store=session_store,
        grounding_review_service=review_service,
        settings=build_settings(retries=0),
        prompt_path=prompt_path,
    )

    result, review = service.generate_cover_letters(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
        session_id="session-123",
        requested_tones=("formal", "concise"),
    )

    assert result.letters[0].tone == "formal"
    assert review.verdict == "warn"
    assert [call[1] for call in artifact_store.calls] == [
        "cover_letter_grounding_review",
        "cover_letter",
    ]


def test_generate_cover_letters_allows_warning_review_with_explicit_opt_in(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "cover_letter.md"
    prompt_path.write_text("Cover letter instructions", encoding="utf-8")
    review_service = FakeGroundingReviewService(
        [build_review(verdict="warn", summary="The draft still contains ambiguous scope.")]
    )
    artifact_store = FakeArtifactStore(tmp_path / "artifacts")
    session_store = FakeSessionStore()
    service = CoverLetterService(
        cover_letter_generator=FakeCoverLetterGenerator(build_cover_letter_result()),
        artifact_store=artifact_store,
        session_store=session_store,
        grounding_review_service=review_service,
        settings=build_settings(retries=0),
        prompt_path=prompt_path,
    )

    result, review = service.generate_cover_letters(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
        session_id="session-123",
        requested_tones=("formal", "concise"),
    )

    assert result.letters[0].tone == "formal"
    assert review.verdict == "warn"
    assert [call[1] for call in artifact_store.calls] == [
        "cover_letter_grounding_review",
        "cover_letter",
    ]


def test_generate_cover_letters_persists_fail_review_after_retries(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "cover_letter.md"
    prompt_path.write_text("Cover letter instructions", encoding="utf-8")
    review_service = FakeGroundingReviewService(
        [build_review(verdict="fail", summary="The draft still overstates unsupported scope.")]
    )
    artifact_store = FakeArtifactStore(tmp_path / "artifacts")
    session_store = FakeSessionStore()
    service = CoverLetterService(
        cover_letter_generator=FakeCoverLetterGenerator(build_cover_letter_result()),
        artifact_store=artifact_store,
        session_store=session_store,
        grounding_review_service=review_service,
        settings=build_settings(retries=0),
        prompt_path=prompt_path,
    )

    result, review = service.generate_cover_letters(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
        session_id="session-123",
        requested_tones=("formal", "concise"),
    )

    assert result.letters[0].tone == "formal"
    assert review.verdict == "fail"
    assert [call[1] for call in artifact_store.calls] == [
        "cover_letter_grounding_review",
        "cover_letter",
    ]


def test_generate_cover_letters_retries_then_fails_on_unsupported_numeric_claims(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "cover_letter.md"
    prompt_path.write_text("Cover letter instructions", encoding="utf-8")
    invalid_result = CoverLetterResult(
        letters=[
            CoverLetterVariant(
                tone="formal",
                content="I improved reporting speed by 40% in my last role.",
            ),
            CoverLetterVariant(tone="concise", content="Concise letter."),
        ],
    )
    generator = SequencedCoverLetterGenerator([invalid_result, invalid_result])
    service = CoverLetterService(
        cover_letter_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review(), build_review()]),
        settings=build_settings(retries=1),
        prompt_path=prompt_path,
    )

    with pytest.raises(CoverLetterServiceError, match="unsupported numeric claims"):
        service.generate_cover_letters(
            build_candidate_profile(),
            build_parsed_cv(),
            build_match_result(),
            session_id="session-123",
            requested_tones=("formal", "concise"),
        )

    assert len(generator.calls) == 2


def test_generate_cover_letters_accepts_single_requested_tone(tmp_path: Path) -> None:
    prompt_path = tmp_path / "cover_letter.md"
    prompt_path.write_text("Cover letter instructions", encoding="utf-8")
    single_tone_result = CoverLetterResult(
        letters=[
            CoverLetterVariant(
                tone="formal",
                content="Dear Hiring Manager, I am excited to apply for this data analyst role.",
            )
        ],
    )
    service = CoverLetterService(
        cover_letter_generator=FakeCoverLetterGenerator(single_tone_result),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review()]),
        settings=build_settings(),
        prompt_path=prompt_path,
    )

    result, _ = service.generate_cover_letters(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
        session_id="session-123",
        requested_tones=("formal",),
    )

    assert [letter.tone for letter in result.letters] == ["formal"]


def test_generate_cover_letters_rejects_empty_requested_tones(tmp_path: Path) -> None:
    prompt_path = tmp_path / "cover_letter.md"
    prompt_path.write_text("Cover letter instructions", encoding="utf-8")
    service = CoverLetterService(
        cover_letter_generator=FakeCoverLetterGenerator(build_cover_letter_result()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review()]),
        settings=build_settings(),
        prompt_path=prompt_path,
    )

    with pytest.raises(CoverLetterServiceError, match="1-3 requested tones"):
        service.generate_cover_letters(
            build_candidate_profile(),
            build_parsed_cv(),
            build_match_result(),
            session_id="session-123",
            requested_tones=(),
        )


def test_generate_cover_letters_cleans_up_new_artifacts_on_session_update_failure(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "cover_letter.md"
    prompt_path.write_text("Cover letter instructions", encoding="utf-8")
    artifact_store = FakeArtifactStore(tmp_path / "artifacts")
    service = CoverLetterService(
        cover_letter_generator=FakeCoverLetterGenerator(build_cover_letter_result()),
        artifact_store=artifact_store,
        session_store=FailingSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review()]),
        settings=build_settings(),
        prompt_path=prompt_path,
    )

    with pytest.raises(CoverLetterServiceError, match="session update failed"):
        service.generate_cover_letters(
            build_candidate_profile(),
            build_parsed_cv(),
            build_match_result(),
            session_id="session-123",
            requested_tones=("formal", "concise"),
        )


def test_generate_cover_letters_raises_for_missing_prompt_file(tmp_path: Path) -> None:
    service = CoverLetterService(
        cover_letter_generator=FakeCoverLetterGenerator(build_cover_letter_result()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review()]),
        settings=build_settings(),
        prompt_path=tmp_path / "missing.md",
    )

    with pytest.raises(CoverLetterPromptError, match="could not be loaded"):
        service.generate_cover_letters(
            build_candidate_profile(),
            build_parsed_cv(),
            build_match_result(),
            session_id="session-123",
            requested_tones=("formal", "concise"),
        )


def test_generate_cover_letters_wraps_generator_errors(tmp_path: Path) -> None:
    prompt_path = tmp_path / "cover_letter.md"
    prompt_path.write_text("Cover letter instructions", encoding="utf-8")
    service = CoverLetterService(
        cover_letter_generator=FailingCoverLetterGenerator(),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review()]),
        settings=build_settings(),
        prompt_path=prompt_path,
    )

    with pytest.raises(CoverLetterServiceError, match="OpenAI request failed"):
        service.generate_cover_letters(
            build_candidate_profile(),
            build_parsed_cv(),
            build_match_result(),
            session_id="session-123",
            requested_tones=("formal", "concise"),
        )


def test_generate_cover_letters_wraps_response_format_errors(tmp_path: Path) -> None:
    prompt_path = tmp_path / "cover_letter.md"
    prompt_path.write_text("Cover letter instructions", encoding="utf-8")
    service = CoverLetterService(
        cover_letter_generator=WrongShapeCoverLetterGenerator(),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review()]),
        settings=build_settings(),
        prompt_path=prompt_path,
    )

    with pytest.raises(CoverLetterServiceError, match="OpenAI response could not be parsed"):
        service.generate_cover_letters(
            build_candidate_profile(),
            build_parsed_cv(),
            build_match_result(),
            session_id="session-123",
            requested_tones=("formal", "concise"),
        )


def test_generate_cover_letters_does_not_include_language_policy_json_in_prompt_context(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "cover_letter.md"
    prompt_path.write_text("Cover letter instructions", encoding="utf-8")
    generator = FakeCoverLetterGenerator(build_cover_letter_result())
    service = CoverLetterService(
        cover_letter_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=FakeGroundingReviewService([build_review()]),
        settings=build_settings(),
        prompt_path=prompt_path,
    )
    lithuanian_job_description = ParsedDocument(
        raw_text="Ieškome duomenų analitiko, kuris kurtų KPI ataskaitas ir automatizuotų SQL ataskaitas.",
        markdown_text="# JD",
        document_metadata=DocumentMetadata(source_name="job.txt", file_extension=".txt"),
        parsing_notes=[],
    )

    service.generate_cover_letters(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
        session_id="session-123",
        job_description=lithuanian_job_description,
        requested_tones=("formal", "concise"),
    )

    input_text = str(generator.calls[0]["input_text"])
    assert "Language policy JSON" not in input_text


def test_generate_cover_letters_retry_instructions_preserve_cv_language_output(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "cover_letter.md"
    prompt_path.write_text("Cover letter instructions", encoding="utf-8")
    generator = SequencedCoverLetterGenerator(
        [build_cover_letter_result(), build_cover_letter_result()]
    )
    review_service = FakeGroundingReviewService(
        [build_review(verdict="revise", summary="Retry this."), build_review()]
    )
    service = CoverLetterService(
        cover_letter_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        grounding_review_service=review_service,
        settings=build_settings(retries=1),
        prompt_path=prompt_path,
    )
    lithuanian_job_description = ParsedDocument(
        raw_text="Ieškome duomenų analitiko, kuris kurtų KPI ataskaitas ir automatizuotų SQL ataskaitas.",
        markdown_text="# JD",
        document_metadata=DocumentMetadata(source_name="job.txt", file_extension=".txt"),
        parsing_notes=[],
    )

    service.generate_cover_letters(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
        session_id="session-123",
        job_description=lithuanian_job_description,
        requested_tones=("formal", "concise"),
    )

    assert len(generator.calls) == 2
    assert (
        "keep the generated output in the parsed cv language"
        in str(generator.calls[1]["instructions"]).lower()
    )
