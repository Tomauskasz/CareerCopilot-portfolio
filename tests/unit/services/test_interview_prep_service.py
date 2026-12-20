from pathlib import Path

import pytest
from pydantic import BaseModel
from tests.support.service_fakes import (
    BrokenReadSessionStore,
    FailingArtifactStore,
    FailingSessionStore,
    FakeArtifactStore,
    FakeSessionStore,
    build_candidate_profile,
    build_interview_prep_result,
    build_job_description,
    build_match_result,
    build_parsed_cv,
)

from ai_cv_assistant.adapters.errors import OpenAIRequestAdapterError, OpenAIResponseFormatError
from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.document import DocumentMetadata, ParsedDocument
from ai_cv_assistant.schemas.interview import InterviewPrepResult, InterviewQuestion, StarHint
from ai_cv_assistant.schemas.matching import MatchAnalysisResult, RequirementItem, RequirementMatch
from ai_cv_assistant.services.errors import InterviewPrepPromptError, InterviewPrepServiceError
from ai_cv_assistant.services.interview_prep_service import InterviewPrepService


class FakeInterviewPrepGenerator:
    def __init__(self, result: InterviewPrepResult) -> None:
        self.result = result
        self.calls: list[dict[str, object]] = []

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[InterviewPrepResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> InterviewPrepResult:
        self.calls.append(
            {
                "input_text": input_text,
                "text_format": text_format,
                "instructions": instructions,
            }
        )
        return self.result


class SequencedInterviewPrepGenerator:
    def __init__(self, results: list[InterviewPrepResult]) -> None:
        self._results = results
        self.calls: list[dict[str, object]] = []

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[InterviewPrepResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> InterviewPrepResult:
        self.calls.append(
            {
                "input_text": input_text,
                "text_format": text_format,
                "instructions": instructions,
            }
        )
        return self._results.pop(0)


class DictInterviewPrepGenerator:
    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[InterviewPrepResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> InterviewPrepResult:
        return build_interview_prep_result().model_dump(mode="python")  # type: ignore[return-value]


class WrongInterviewPrepModel(BaseModel):
    unsupported: str


class WrongShapeInterviewPrepGenerator:
    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[InterviewPrepResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> InterviewPrepResult:
        return WrongInterviewPrepModel(unsupported="value")  # type: ignore[return-value]


class FailingInterviewPrepGenerator:
    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[InterviewPrepResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> InterviewPrepResult:
        raise OpenAIRequestAdapterError("OpenAI request failed.")


class FailingFormatInterviewPrepGenerator:
    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[InterviewPrepResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> InterviewPrepResult:
        raise OpenAIResponseFormatError("OpenAI response could not be parsed.")


def build_settings(*, retries: int = 1) -> AppSettings:
    return AppSettings.model_validate(
        {
            "OPENAI_API_KEY": "test-key",
            "RETRIES": retries,
        }
    )


def test_interview_prep_prompt_asset_contains_grounding_rules() -> None:
    prompt_path = (
        Path(__file__).resolve().parents[3]
        / "src"
        / "ai_cv_assistant"
        / "prompts"
        / "interview_prep.md"
    )
    prompt_text = prompt_path.read_text(encoding="utf-8")

    assert "Generate as many likely interview questions as needed" in prompt_text
    assert "skill_gap" in prompt_text
    assert "STAR hints" in prompt_text
    assert "source-evidence-only" in prompt_text
    assert "summary context only" in prompt_text
    assert "authoritative candidate-evidence source" in prompt_text
    assert "Do not invent" in prompt_text


def test_generate_interview_prep_loads_prompt_calls_generator_and_updates_session(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "interview_prep.md"
    prompt_path.write_text("Interview prep instructions", encoding="utf-8")
    generator = FakeInterviewPrepGenerator(build_interview_prep_result())
    artifact_store = FakeArtifactStore(tmp_path / "artifacts")
    session_store = FakeSessionStore()
    service = InterviewPrepService(
        interview_prep_generator=generator,
        artifact_store=artifact_store,
        session_store=session_store,
        prompt_path=prompt_path,
    )

    result = service.generate_interview_prep(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
        session_id="session-123",
        job_description=build_job_description(),
    )

    assert len(result.questions) == 5
    assert generator.calls[0]["text_format"] is InterviewPrepResult
    instructions = str(generator.calls[0]["instructions"])
    assert instructions.startswith("Interview prep instructions")
    assert "required output language: `en`" in instructions
    assert "CandidateProfile JSON" in str(generator.calls[0]["input_text"])
    assert "Parsed CV JSON" in str(generator.calls[0]["input_text"])
    assert "MatchAnalysisResult JSON" in str(generator.calls[0]["input_text"])
    assert artifact_store.calls == [("session-123", "interview_prep", result)]
    assert session_store.update_calls == [
        (
            "session-123",
            {
                "interview_prep_path": str(
                    tmp_path / "artifacts" / "session-123" / "interview_prep.json"
                ),
            },
        )
    ]


def test_generate_interview_prep_input_text_omits_markdown_text_and_parsing_notes(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "interview_prep.md"
    prompt_path.write_text("Interview prep instructions", encoding="utf-8")
    generator = FakeInterviewPrepGenerator(build_interview_prep_result())
    service = InterviewPrepService(
        interview_prep_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        settings=build_settings(),
        prompt_path=prompt_path,
    )
    parsed_cv = ParsedDocument(
        raw_text=(
            "Jane Doe\n"
            "Data analyst with Python and SQL experience delivering KPI dashboards.\n"
            "Built weekly KPI dashboards for leadership.\n"
            "Automated SQL reporting for recurring business reviews."
        ),
        markdown_text="# CV\n" + ("details\n" * 1200),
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
        raw_text="Need a data analyst with dashboard, SQL, ETL, and experimentation experience.",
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

    service.generate_interview_prep(
        build_candidate_profile(),
        parsed_cv,
        build_match_result(),
        session_id="session-123",
        job_description=job_description,
    )

    input_text = str(generator.calls[0]["input_text"])
    assert '"source_name":"resume.pdf"' in input_text
    assert '"source_name":"job-description.pdf"' in input_text
    assert '"file_extension":".pdf"' in input_text
    assert "markdown_text" not in input_text
    assert "parsing_notes" not in input_text
    assert "source_path" not in input_text
    assert "mime_type" not in input_text
    assert "file_size_bytes" not in input_text
    assert "page_count" not in input_text
    assert "candidate_profile_note" not in input_text


def test_generate_interview_prep_accepts_valid_dict_output_after_revalidation(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "interview_prep.md"
    prompt_path.write_text("Interview prep instructions", encoding="utf-8")
    service = InterviewPrepService(
        interview_prep_generator=DictInterviewPrepGenerator(),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    result = service.generate_interview_prep(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
        session_id="session-123",
    )

    assert result.questions[3].category == "skill_gap"


def test_generate_interview_prep_accepts_missing_job_description_context(tmp_path: Path) -> None:
    prompt_path = tmp_path / "interview_prep.md"
    prompt_path.write_text("Interview prep instructions", encoding="utf-8")
    generator = FakeInterviewPrepGenerator(build_interview_prep_result())
    service = InterviewPrepService(
        interview_prep_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    result = service.generate_interview_prep(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
        session_id="session-123",
    )

    assert result.questions[0].category == "experience"
    assert "null" in str(generator.calls[0]["input_text"])


def test_generate_interview_prep_retries_after_mechanical_failure_then_pass(tmp_path: Path) -> None:
    prompt_path = tmp_path / "interview_prep.md"
    prompt_path.write_text("Interview prep instructions", encoding="utf-8")
    invalid_result = build_interview_prep_result().model_copy(update={"weak_areas": []})
    generator = SequencedInterviewPrepGenerator([invalid_result, build_interview_prep_result()])
    service = InterviewPrepService(
        interview_prep_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        settings=build_settings(retries=1),
        prompt_path=prompt_path,
    )

    result = service.generate_interview_prep(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
        session_id="session-123",
    )

    assert len(result.questions) == 5
    assert len(generator.calls) == 2
    assert "Corrective retry brief JSON" in str(generator.calls[1]["instructions"])
    assert "explicit weak area" in str(generator.calls[1]["instructions"])


def test_generate_interview_prep_adds_unchanged_retry_note_after_repeated_same_invalid_draft(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "interview_prep.md"
    prompt_path.write_text("Interview prep instructions", encoding="utf-8")
    invalid_result = build_interview_prep_result().model_copy(update={"weak_areas": []})
    generator = SequencedInterviewPrepGenerator(
        [invalid_result, invalid_result, build_interview_prep_result()]
    )
    service = InterviewPrepService(
        interview_prep_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        settings=build_settings(retries=2),
        prompt_path=prompt_path,
    )

    service.generate_interview_prep(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
        session_id="session-123",
    )

    assert len(generator.calls) == 3
    assert "materially unchanged interview prep content" in str(generator.calls[2]["instructions"])


def test_generate_interview_prep_uses_one_attempt_when_retries_is_zero(tmp_path: Path) -> None:
    prompt_path = tmp_path / "interview_prep.md"
    prompt_path.write_text("Interview prep instructions", encoding="utf-8")
    invalid_result = build_interview_prep_result().model_copy(update={"weak_areas": []})
    generator = SequencedInterviewPrepGenerator([invalid_result])
    service = InterviewPrepService(
        interview_prep_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        settings=build_settings(retries=0),
        prompt_path=prompt_path,
    )

    with pytest.raises(InterviewPrepServiceError, match="explicit weak area"):
        service.generate_interview_prep(
            build_candidate_profile(),
            build_parsed_cv(),
            build_match_result(),
            session_id="session-123",
        )

    assert len(generator.calls) == 1


def test_generate_interview_prep_allows_more_than_eight_questions(tmp_path: Path) -> None:
    prompt_path = tmp_path / "interview_prep.md"
    prompt_path.write_text("Interview prep instructions", encoding="utf-8")
    expanded_result = build_interview_prep_result().model_copy(
        update={
            "questions": build_interview_prep_result().questions
            + [InterviewQuestion(question=f"Extra question {index}") for index in range(4)]
        }
    )
    service = InterviewPrepService(
        interview_prep_generator=FakeInterviewPrepGenerator(expanded_result),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    result = service.generate_interview_prep(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
        session_id="session-123",
    )

    assert len(result.questions) == 9


def test_generate_interview_prep_requires_exactly_three_star_hints(tmp_path: Path) -> None:
    prompt_path = tmp_path / "interview_prep.md"
    prompt_path.write_text("Interview prep instructions", encoding="utf-8")
    invalid_result = build_interview_prep_result().model_copy(
        update={
            "star_hints": [
                *build_interview_prep_result().star_hints,
                StarHint(topic="Additional unsupported STAR slot"),
            ]
        }
    )
    service = InterviewPrepService(
        interview_prep_generator=FakeInterviewPrepGenerator(invalid_result),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    with pytest.raises(InterviewPrepServiceError, match="exactly 3 STAR hints"):
        service.generate_interview_prep(
            build_candidate_profile(),
            build_parsed_cv(),
            build_match_result(),
            session_id="session-123",
        )


def test_generate_interview_prep_rejects_missing_weak_areas(tmp_path: Path) -> None:
    prompt_path = tmp_path / "interview_prep.md"
    prompt_path.write_text("Interview prep instructions", encoding="utf-8")
    invalid_result = build_interview_prep_result().model_copy(update={"weak_areas": []})
    service = InterviewPrepService(
        interview_prep_generator=FakeInterviewPrepGenerator(invalid_result),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    with pytest.raises(InterviewPrepServiceError, match="explicit weak area"):
        service.generate_interview_prep(
            build_candidate_profile(),
            build_parsed_cv(),
            build_match_result(),
            session_id="session-123",
        )


def test_generate_interview_prep_requires_skill_gap_question_when_gaps_exist(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "interview_prep.md"
    prompt_path.write_text("Interview prep instructions", encoding="utf-8")
    invalid_questions = [
        question.model_copy(update={"category": "general"})
        if question.category == "skill_gap"
        else question
        for question in build_interview_prep_result().questions
    ]
    invalid_result = build_interview_prep_result().model_copy(
        update={"questions": invalid_questions}
    )
    service = InterviewPrepService(
        interview_prep_generator=FakeInterviewPrepGenerator(invalid_result),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    with pytest.raises(InterviewPrepServiceError, match="skill-gap question"):
        service.generate_interview_prep(
            build_candidate_profile(),
            build_parsed_cv(),
            build_match_result(),
            session_id="session-123",
        )


def test_generate_interview_prep_allows_no_skill_gap_question_when_no_gaps_exist(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "interview_prep.md"
    prompt_path.write_text("Interview prep instructions", encoding="utf-8")
    no_gap_questions = [
        question.model_copy(
            update={
                "category": "general",
                "question": "How would you improve SQL reporting workflows in a new role?",
            }
        )
        if question.category == "skill_gap"
        else question
        for question in build_interview_prep_result().questions
    ]
    valid_result = build_interview_prep_result().model_copy(update={"questions": no_gap_questions})
    valid_result = valid_result.model_copy(
        update={
            "weak_areas": ["Leadership reporting examples", "SQL accuracy examples"],
            "prep_summary": "Lead with dashboard and SQL reporting evidence.",
        }
    )
    service = InterviewPrepService(
        interview_prep_generator=FakeInterviewPrepGenerator(valid_result),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    result = service.generate_interview_prep(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result().model_copy(update={"missing_skills": [], "partial_matches": []}),
        session_id="session-123",
    )

    assert all(question.category != "skill_gap" for question in result.questions)


def test_generate_interview_prep_rejects_missing_prompt_asset(tmp_path: Path) -> None:
    service = InterviewPrepService(
        interview_prep_generator=FakeInterviewPrepGenerator(build_interview_prep_result()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=tmp_path / "missing.md",
    )

    with pytest.raises(InterviewPrepPromptError):
        service.generate_interview_prep(
            build_candidate_profile(),
            build_parsed_cv(),
            build_match_result(),
            session_id="session-123",
        )


def test_generate_interview_prep_rejects_empty_prompt_asset(tmp_path: Path) -> None:
    prompt_path = tmp_path / "interview_prep.md"
    prompt_path.write_text("   ", encoding="utf-8")
    service = InterviewPrepService(
        interview_prep_generator=FakeInterviewPrepGenerator(build_interview_prep_result()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    with pytest.raises(InterviewPrepPromptError):
        service.generate_interview_prep(
            build_candidate_profile(),
            build_parsed_cv(),
            build_match_result(),
            session_id="session-123",
        )


def test_generate_interview_prep_wraps_generator_failures(tmp_path: Path) -> None:
    prompt_path = tmp_path / "interview_prep.md"
    prompt_path.write_text("Interview prep instructions", encoding="utf-8")
    artifact_store = FakeArtifactStore(tmp_path / "artifacts")
    session_store = FakeSessionStore()
    service = InterviewPrepService(
        interview_prep_generator=FailingInterviewPrepGenerator(),
        artifact_store=artifact_store,
        session_store=session_store,
        prompt_path=prompt_path,
    )

    with pytest.raises(InterviewPrepServiceError):
        service.generate_interview_prep(
            build_candidate_profile(),
            build_parsed_cv(),
            build_match_result(),
            session_id="session-123",
        )

    assert artifact_store.calls == []
    assert session_store.update_calls == []


def test_generate_interview_prep_wraps_openai_format_failures(tmp_path: Path) -> None:
    prompt_path = tmp_path / "interview_prep.md"
    prompt_path.write_text("Interview prep instructions", encoding="utf-8")
    service = InterviewPrepService(
        interview_prep_generator=FailingFormatInterviewPrepGenerator(),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    with pytest.raises(InterviewPrepServiceError):
        service.generate_interview_prep(
            build_candidate_profile(),
            build_parsed_cv(),
            build_match_result(),
            session_id="session-123",
        )


def test_generate_interview_prep_revalidates_wrong_generator_output(tmp_path: Path) -> None:
    prompt_path = tmp_path / "interview_prep.md"
    prompt_path.write_text("Interview prep instructions", encoding="utf-8")
    artifact_store = FakeArtifactStore(tmp_path / "artifacts")
    session_store = FakeSessionStore()
    service = InterviewPrepService(
        interview_prep_generator=WrongShapeInterviewPrepGenerator(),
        artifact_store=artifact_store,
        session_store=session_store,
        prompt_path=prompt_path,
    )

    with pytest.raises(InterviewPrepServiceError):
        service.generate_interview_prep(
            build_candidate_profile(),
            build_parsed_cv(),
            build_match_result(),
            session_id="session-123",
        )

    assert artifact_store.calls == []
    assert session_store.update_calls == []


def test_generate_interview_prep_rejects_missing_session_before_generation(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "interview_prep.md"
    prompt_path.write_text("Interview prep instructions", encoding="utf-8")
    service = InterviewPrepService(
        interview_prep_generator=FakeInterviewPrepGenerator(build_interview_prep_result()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    with pytest.raises(InterviewPrepServiceError, match="does not exist"):
        service.generate_interview_prep(
            build_candidate_profile(),
            build_parsed_cv(),
            build_match_result(),
            session_id="missing-session",
        )


def test_generate_interview_prep_wraps_session_read_failures_before_generation(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "interview_prep.md"
    prompt_path.write_text("Interview prep instructions", encoding="utf-8")
    service = InterviewPrepService(
        interview_prep_generator=FakeInterviewPrepGenerator(build_interview_prep_result()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=BrokenReadSessionStore(),
        prompt_path=prompt_path,
    )

    with pytest.raises(InterviewPrepServiceError, match="could not be read"):
        service.generate_interview_prep(
            build_candidate_profile(),
            build_parsed_cv(),
            build_match_result(),
            session_id="session-123",
        )


def test_generate_interview_prep_wraps_artifact_save_failures(tmp_path: Path) -> None:
    prompt_path = tmp_path / "interview_prep.md"
    prompt_path.write_text("Interview prep instructions", encoding="utf-8")
    session_store = FakeSessionStore()
    service = InterviewPrepService(
        interview_prep_generator=FakeInterviewPrepGenerator(build_interview_prep_result()),
        artifact_store=FailingArtifactStore(tmp_path / "artifacts"),
        session_store=session_store,
        prompt_path=prompt_path,
    )

    with pytest.raises(InterviewPrepServiceError):
        service.generate_interview_prep(
            build_candidate_profile(),
            build_parsed_cv(),
            build_match_result(),
            session_id="session-123",
        )

    assert session_store.update_calls == []


def test_generate_interview_prep_wraps_session_update_failures(tmp_path: Path) -> None:
    prompt_path = tmp_path / "interview_prep.md"
    prompt_path.write_text("Interview prep instructions", encoding="utf-8")
    service = InterviewPrepService(
        interview_prep_generator=FakeInterviewPrepGenerator(build_interview_prep_result()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FailingSessionStore(),
        prompt_path=prompt_path,
    )

    with pytest.raises(InterviewPrepServiceError):
        service.generate_interview_prep(
            build_candidate_profile(),
            build_parsed_cv(),
            build_match_result(),
            session_id="session-123",
        )


def test_generate_interview_prep_does_not_include_language_policy_json_in_prompt_context(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "interview_prep.md"
    prompt_path.write_text("Interview prep instructions", encoding="utf-8")
    generator = FakeInterviewPrepGenerator(build_interview_prep_result())
    service = InterviewPrepService(
        interview_prep_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )
    lithuanian_parsed_cv = ParsedDocument(
        raw_text=(
            "Toma Bitvinskaitė\nDuomenų analitikė su SQL ir KPI ataskaitų rengimo patirtimi."
        ),
        markdown_text="# CV",
        document_metadata=DocumentMetadata(source_name="resume.pdf", file_extension=".pdf"),
        parsing_notes=[],
    )

    service.generate_interview_prep(
        build_candidate_profile(),
        lithuanian_parsed_cv,
        build_match_result(),
        session_id="session-123",
        job_description=build_job_description(),
    )

    input_text = str(generator.calls[0]["input_text"])
    assert "Language policy JSON" not in input_text


def test_generate_interview_prep_accepts_english_output_for_multilingual_gaps(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "interview_prep.md"
    prompt_path.write_text("Interview prep instructions", encoding="utf-8")
    result = InterviewPrepResult(
        questions=[
            InterviewQuestion(
                question="Tell me about a KPI dashboard you built.", category="experience"
            ),
            InterviewQuestion(
                question="How do you validate SQL reporting accuracy?", category="technical"
            ),
            InterviewQuestion(
                question="Describe an analytics workflow you automated.", category="behavioral"
            ),
            InterviewQuestion(
                question="How would you close the experimentation gap for this role?",
                category="skill_gap",
            ),
            InterviewQuestion(
                question="How do you prioritize analytics requests?", category="general"
            ),
        ],
        weak_areas=["Prepare to explain the experimentation gap clearly."],
        star_hints=[
            StarHint(topic="KPI dashboard delivery"),
            StarHint(topic="SQL reporting automation"),
            StarHint(topic="Leadership reporting"),
        ],
        prep_summary="Lead with KPI and SQL evidence, then address the gap directly.",
    )
    match_result = MatchAnalysisResult(
        overall_match_score=70,
        matched_requirements=build_match_result().matched_requirements,
        partial_matches=[
            RequirementMatch(
                requirement=RequirementItem(
                    requirement="Eksperimentų kūrimas ir validavimas",
                    category="duomenų mokslas",
                    importance="required",
                ),
                match_score=55,
                matched=False,
                evidence=["Automatizavau SQL ataskaitas."],
                explanation="Yra gretimos analizės patirties, bet nėra tiesioginės eksperimentų patirties.",
            )
        ],
        missing_skills=["Eksperimentų kūrimas"],
        strongest_cv_evidence=["Built weekly KPI dashboards for leadership."],
        fit_summary="Tinka analitikai, bet trūksta eksperimentų kūrimo patirties.",
    )
    service = InterviewPrepService(
        interview_prep_generator=FakeInterviewPrepGenerator(result),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    generated = service.generate_interview_prep(
        build_candidate_profile(),
        build_parsed_cv(),
        match_result,
        session_id="session-123",
    )

    assert generated.weak_areas[0] == "Prepare to explain the experimentation gap clearly."
    assert generated.questions[2].question == "Describe an analytics workflow you automated?"
    assert generated.star_hints[0].situation is not None
    assert generated.star_hints[0].action is not None
