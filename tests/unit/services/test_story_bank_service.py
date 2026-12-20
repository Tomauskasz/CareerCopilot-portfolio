from pathlib import Path

import pytest
from pydantic import BaseModel
from tests.support.service_fakes import (
    build_candidate_profile,
    build_interview_prep_result,
    build_job_description,
    build_match_result,
    build_parsed_cv,
)

from ai_cv_assistant.adapters.errors import OpenAIRequestAdapterError
from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.story_bank import StoryBankResult
from ai_cv_assistant.services.errors import StoryBankPromptError, StoryBankServiceError
from ai_cv_assistant.services.story_bank_service import StoryBankService


class FakeStoryBankGenerator:
    def __init__(self, result: StoryBankResult) -> None:
        self.result = result
        self.calls: list[dict[str, object]] = []

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[StoryBankResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> StoryBankResult:
        self.calls.append(
            {
                "input_text": input_text,
                "text_format": text_format,
                "instructions": instructions,
            }
        )
        return self.result


class WrongStoryBankModel(BaseModel):
    unsupported: str


class WrongShapeStoryBankGenerator:
    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[StoryBankResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> StoryBankResult:
        return WrongStoryBankModel(unsupported="value")  # type: ignore[return-value]


class FailingStoryBankGenerator:
    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[StoryBankResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> StoryBankResult:
        raise OpenAIRequestAdapterError("OpenAI request failed.")


class SequencedStoryBankGenerator:
    def __init__(self, results: list[StoryBankResult]) -> None:
        self.results = results
        self.calls: list[dict[str, object]] = []

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[StoryBankResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> StoryBankResult:
        self.calls.append({"input_text": input_text, "instructions": instructions})
        return self.results.pop(0)


def build_story_bank_result(*, excerpt: str) -> StoryBankResult:
    return StoryBankResult.model_validate(
        {
            "overview": "Strongest stories center on dashboard delivery and reporting automation.",
            "cards": [
                {
                    "title": "Dashboard delivery for leadership",
                    "theme": "Analytics execution",
                    "summary": "Built recurring KPI reporting for leadership visibility.",
                    "star": {
                        "situation": "Leadership needed recurring KPI visibility.",
                        "task": "Reduce manual reporting overhead.",
                        "action": "Built weekly KPI dashboards for leadership.",
                    },
                    "skills_supported": ["sql", "SQL"],
                    "requirements_supported": ["Build dashboards in Python and SQL"],
                    "best_use_cases": ["behavioral_interview", "cv_summary"],
                    "source_evidence": [
                        {
                            "excerpt": excerpt,
                            "source_type": "experience",
                            "source_label": "Data Analyst at Example Corp",
                        }
                    ],
                }
            ],
        }
    )


def test_story_bank_prompt_asset_contains_grounding_rules() -> None:
    prompt_path = (
        Path(__file__).resolve().parents[3]
        / "src"
        / "ai_cv_assistant"
        / "prompts"
        / "story_bank.md"
    )
    prompt_text = prompt_path.read_text(encoding="utf-8")

    assert "authoritative candidate-evidence source" in prompt_text
    assert "summary context only" in prompt_text
    assert "Every card must include at least one evidence anchor" in prompt_text
    assert "If evidence is weak, narrow the framing" in prompt_text
    assert "Do not invent" in prompt_text


def test_generate_story_bank_builds_grounded_input_and_normalizes_evidence(tmp_path: Path) -> None:
    prompt_path = tmp_path / "story_bank.md"
    prompt_path.write_text("Story bank instructions", encoding="utf-8")
    generator = FakeStoryBankGenerator(
        build_story_bank_result(excerpt="Built weekly KPI dashboards for leadership")
    )
    service = StoryBankService(story_bank_generator=generator, prompt_path=prompt_path)

    package = service.generate_story_bank(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
        interview_prep_result=build_interview_prep_result(),
        job_description=build_job_description(),
    )

    assert generator.calls[0]["text_format"] is StoryBankResult
    assert "Story bank instructions" in str(generator.calls[0]["instructions"])
    assert "Evidence clusters JSON" in str(generator.calls[0]["input_text"])
    assert "Optional InterviewPrepResult JSON" in str(generator.calls[0]["input_text"])
    assert package.story_bank.cards[0].source_evidence[0].excerpt == (
        "Built weekly KPI dashboards for leadership."
    )
    assert package.story_bank.cards[0].skills_supported == ["SQL"]
    assert package.story_bank.cards[0].confidence_note is not None
    assert package.warnings == []


def test_generate_story_bank_warns_on_unanchored_evidence(tmp_path: Path) -> None:
    prompt_path = tmp_path / "story_bank.md"
    prompt_path.write_text("Story bank instructions", encoding="utf-8")
    service = StoryBankService(
        story_bank_generator=FakeStoryBankGenerator(
            build_story_bank_result(excerpt="Led enterprise-wide BI transformation.")
        ),
        prompt_path=prompt_path,
    )

    package = service.generate_story_bank(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
    )

    assert package.story_bank.cards[0].source_evidence[0].excerpt == (
        "Led enterprise-wide BI transformation."
    )
    assert any("not grounded" in warning for warning in package.warnings)


def test_generate_story_bank_warns_on_truncated_substring_evidence(tmp_path: Path) -> None:
    prompt_path = tmp_path / "story_bank.md"
    prompt_path.write_text("Story bank instructions", encoding="utf-8")
    service = StoryBankService(
        story_bank_generator=FakeStoryBankGenerator(
            build_story_bank_result(excerpt="KPI dashboards")
        ),
        prompt_path=prompt_path,
    )

    package = service.generate_story_bank(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
    )

    assert package.story_bank.cards[0].source_evidence[0].excerpt == "KPI dashboards"
    assert any("not grounded" in warning for warning in package.warnings)


def test_generate_story_bank_retries_after_grounding_warning(tmp_path: Path) -> None:
    prompt_path = tmp_path / "story_bank.md"
    prompt_path.write_text("Story bank instructions", encoding="utf-8")
    generator = SequencedStoryBankGenerator(
        [
            build_story_bank_result(excerpt="Led enterprise-wide BI transformation."),
            build_story_bank_result(excerpt="Built weekly KPI dashboards for leadership."),
        ]
    )
    service = StoryBankService(
        story_bank_generator=generator,
        prompt_path=prompt_path,
        settings=AppSettings.model_validate({"OPENAI_API_KEY": "test-key", "RETRIES": 1}),
    )

    package = service.generate_story_bank(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
    )

    assert len(generator.calls) == 2
    assert package.story_bank.cards[0].source_evidence[0].excerpt == (
        "Built weekly KPI dashboards for leadership."
    )
    assert package.warnings == []


def test_generate_story_bank_rejects_malformed_output(tmp_path: Path) -> None:
    prompt_path = tmp_path / "story_bank.md"
    prompt_path.write_text("Story bank instructions", encoding="utf-8")
    service = StoryBankService(
        story_bank_generator=WrongShapeStoryBankGenerator(),
        prompt_path=prompt_path,
    )

    with pytest.raises(StoryBankServiceError, match="valid story bank"):
        service.generate_story_bank(
            build_candidate_profile(),
            build_parsed_cv(),
            build_match_result(),
        )


def test_generate_story_bank_wraps_adapter_failures(tmp_path: Path) -> None:
    prompt_path = tmp_path / "story_bank.md"
    prompt_path.write_text("Story bank instructions", encoding="utf-8")
    service = StoryBankService(
        story_bank_generator=FailingStoryBankGenerator(),
        prompt_path=prompt_path,
    )

    with pytest.raises(StoryBankServiceError, match="Failed to generate story bank"):
        service.generate_story_bank(
            build_candidate_profile(),
            build_parsed_cv(),
            build_match_result(),
        )


def test_generate_story_bank_raises_for_empty_prompt(tmp_path: Path) -> None:
    prompt_path = tmp_path / "story_bank.md"
    prompt_path.write_text("", encoding="utf-8")
    service = StoryBankService(
        story_bank_generator=FakeStoryBankGenerator(
            build_story_bank_result(excerpt="Built weekly KPI dashboards for leadership.")
        ),
        prompt_path=prompt_path,
    )

    with pytest.raises(StoryBankPromptError):
        service.generate_story_bank(
            build_candidate_profile(),
            build_parsed_cv(),
            build_match_result(),
        )
