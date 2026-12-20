from pathlib import Path

import pytest
from pydantic import BaseModel
from tests.support.service_fakes import (
    BrokenReadSessionStore,
    FailingArtifactStore,
    FakeArtifactStore,
    FakeSessionStore,
    MissingSessionStore,
    build_candidate_profile,
    build_job_description,
    build_parsed_cv,
)

from ai_cv_assistant.adapters.errors import OpenAIRequestAdapterError, OpenAIResponseFormatError
from ai_cv_assistant.schemas.ats import ATSAuditResult, ATSIssue, RewriteTarget
from ai_cv_assistant.schemas.document import DocumentMetadata, ParsedDocument
from ai_cv_assistant.services.ats_audit_service import ATSAuditService
from ai_cv_assistant.services.errors import ATSAuditPromptError, ATSAuditServiceError


class FakeAuditGenerator:
    def __init__(self, audit_result: ATSAuditResult) -> None:
        self.audit_result = audit_result
        self.calls: list[dict[str, object]] = []

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[ATSAuditResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> ATSAuditResult:
        self.calls.append(
            {
                "input_text": input_text,
                "text_format": text_format,
                "instructions": instructions,
            }
        )
        return self.audit_result


class FailingAuditGenerator:
    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[ATSAuditResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> ATSAuditResult:
        raise OpenAIRequestAdapterError("OpenAI request failed.")


class FailingFormatAuditGenerator:
    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[ATSAuditResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> ATSAuditResult:
        raise OpenAIResponseFormatError("OpenAI response could not be parsed.")


class WrongAuditModel(BaseModel):
    unsupported: str


class WrongShapeAuditGenerator:
    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[ATSAuditResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> ATSAuditResult:
        return WrongAuditModel(unsupported="value")  # type: ignore[return-value]


class DictAuditGenerator:
    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[ATSAuditResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> ATSAuditResult:
        return build_ats_audit_result().model_dump(mode="python")  # type: ignore[return-value]


def build_lithuanian_job_description() -> ParsedDocument:
    return ParsedDocument(
        raw_text="Ieškome duomenų analitiko, kuris kurtų KPI ataskaitas ir dirbtų su SQL.",
        markdown_text="# JD",
        document_metadata=DocumentMetadata(
            source_name="job-description.pdf", file_extension=".pdf"
        ),
        parsing_notes=[],
    )


def build_ats_audit_result() -> ATSAuditResult:
    return ATSAuditResult(
        section_clarity_score=82,
        keyword_coverage_score=71,
        parseability_score=88,
        experience_specificity_score=76,
        format_risk_score=22,
        overall_ats_score=78,
        strengths=["Clear work experience order"],
        issues=[
            ATSIssue(
                title="Missing role-specific keywords",
                severity="medium",
                explanation="The CV mentions Python but not ETL or dashboarding.",
            )
        ],
        missing_keywords=["ETL", "A/B testing"],
        rewrite_targets=[
            RewriteTarget(
                section="Summary",
                current_problem="Description is too generic",
                suggested_fix="Highlight analytics stack and business impact",
            )
        ],
        summary="The CV is reasonably clear, but needs more role-specific terminology.",
    )


def test_ats_audit_prompt_asset_contains_rubric_rules() -> None:
    prompt_path = (
        Path(__file__).resolve().parents[3] / "src" / "ai_cv_assistant" / "prompts" / "ats_audit.md"
    )
    prompt_text = prompt_path.read_text(encoding="utf-8")

    assert "ATS-friendliness estimate" in prompt_text
    assert "Do not simulate" in prompt_text
    assert "summary context only" in prompt_text
    assert "authoritative candidate-evidence source" in prompt_text
    assert "Every issue must include" in prompt_text
    assert "All six score fields must be integers between 0 and 100" in prompt_text
    assert "skeptical senior hiring manager" in prompt_text
    assert "Do not describe an average CV as strong" in prompt_text
    assert "95-100" in prompt_text


def test_run_ats_audit_loads_prompt_calls_generator_and_updates_session(tmp_path: Path) -> None:
    prompt_path = tmp_path / "ats_audit.md"
    prompt_path.write_text("ATS audit instructions", encoding="utf-8")
    generator = FakeAuditGenerator(build_ats_audit_result())
    artifact_store = FakeArtifactStore(tmp_path / "artifacts")
    session_store = FakeSessionStore()
    service = ATSAuditService(
        audit_generator=generator,
        artifact_store=artifact_store,
        session_store=session_store,
        prompt_path=prompt_path,
    )

    result = service.run_ats_audit(
        build_candidate_profile(),
        build_parsed_cv(),
        session_id="session-123",
        job_description=build_job_description(),
    )

    assert result.overall_ats_score == 78
    assert generator.calls[0]["text_format"] is ATSAuditResult
    instructions = str(generator.calls[0]["instructions"])
    assert instructions.startswith("ATS audit instructions")
    assert "detected CV language: `en`" in instructions
    assert "required output language: `en`" in instructions
    assert "preserve the language of the parsed CV text" not in instructions
    input_text = str(generator.calls[0]["input_text"])
    assert "CandidateProfile JSON (summary context only; parsed CV is authoritative):" in input_text
    assert "Optional parsed job description JSON" in str(generator.calls[0]["input_text"])
    assert "achievements" not in input_text
    assert artifact_store.calls == [("session-123", "ats_audit", result)]
    assert session_store.update_calls == [
        (
            "session-123",
            {
                "ats_audit_path": str(tmp_path / "artifacts" / "session-123" / "ats_audit.json"),
            },
        )
    ]


def test_run_ats_audit_allows_missing_job_description(tmp_path: Path) -> None:
    prompt_path = tmp_path / "ats_audit.md"
    prompt_path.write_text("ATS audit instructions", encoding="utf-8")
    generator = FakeAuditGenerator(build_ats_audit_result())
    service = ATSAuditService(
        audit_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    result = service.run_ats_audit(
        build_candidate_profile(),
        build_parsed_cv(),
        session_id="session-123",
    )

    assert result.summary
    assert "null" in str(generator.calls[0]["input_text"])


def test_run_ats_audit_input_text_omits_markdown_text_and_parsing_notes(tmp_path: Path) -> None:
    prompt_path = tmp_path / "ats_audit.md"
    prompt_path.write_text("ATS audit instructions", encoding="utf-8")
    generator = FakeAuditGenerator(build_ats_audit_result())
    service = ATSAuditService(
        audit_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )
    parsed_cv = ParsedDocument(
        raw_text="Jane Doe CV text",
        markdown_text="# Jane Doe CV text\n" + ("details\n" * 1000),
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
        raw_text="Looking for a data analyst with SQL and dashboarding experience.",
        markdown_text="# JD\n" + ("role\n" * 500),
        document_metadata=DocumentMetadata(
            source_name="job-description.pdf",
            source_path="C:/secret/job-description.pdf",
            mime_type="application/pdf",
            file_extension=".pdf",
            page_count=1,
        ),
        parsing_notes=["table recovered"],
    )

    service.run_ats_audit(
        build_candidate_profile(),
        parsed_cv,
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


def test_run_ats_audit_rejects_missing_prompt_asset(tmp_path: Path) -> None:
    service = ATSAuditService(
        audit_generator=FakeAuditGenerator(build_ats_audit_result()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=tmp_path / "missing.md",
    )

    with pytest.raises(ATSAuditPromptError):
        service.run_ats_audit(
            build_candidate_profile(), build_parsed_cv(), session_id="session-123"
        )


def test_run_ats_audit_rejects_empty_prompt_asset(tmp_path: Path) -> None:
    prompt_path = tmp_path / "ats_audit.md"
    prompt_path.write_text("   ", encoding="utf-8")
    service = ATSAuditService(
        audit_generator=FakeAuditGenerator(build_ats_audit_result()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    with pytest.raises(ATSAuditPromptError):
        service.run_ats_audit(
            build_candidate_profile(), build_parsed_cv(), session_id="session-123"
        )


def test_run_ats_audit_wraps_generator_failures(tmp_path: Path) -> None:
    prompt_path = tmp_path / "ats_audit.md"
    prompt_path.write_text("ATS audit instructions", encoding="utf-8")
    artifact_store = FakeArtifactStore(tmp_path / "artifacts")
    session_store = FakeSessionStore()
    service = ATSAuditService(
        audit_generator=FailingAuditGenerator(),
        artifact_store=artifact_store,
        session_store=session_store,
        prompt_path=prompt_path,
    )

    with pytest.raises(ATSAuditServiceError):
        service.run_ats_audit(
            build_candidate_profile(), build_parsed_cv(), session_id="session-123"
        )

    assert artifact_store.calls == []
    assert session_store.update_calls == []


def test_run_ats_audit_wraps_openai_format_failures(tmp_path: Path) -> None:
    prompt_path = tmp_path / "ats_audit.md"
    prompt_path.write_text("ATS audit instructions", encoding="utf-8")
    service = ATSAuditService(
        audit_generator=FailingFormatAuditGenerator(),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    with pytest.raises(ATSAuditServiceError):
        service.run_ats_audit(
            build_candidate_profile(), build_parsed_cv(), session_id="session-123"
        )


def test_run_ats_audit_revalidates_wrong_generator_output(tmp_path: Path) -> None:
    prompt_path = tmp_path / "ats_audit.md"
    prompt_path.write_text("ATS audit instructions", encoding="utf-8")
    artifact_store = FakeArtifactStore(tmp_path / "artifacts")
    session_store = FakeSessionStore()
    service = ATSAuditService(
        audit_generator=WrongShapeAuditGenerator(),
        artifact_store=artifact_store,
        session_store=session_store,
        prompt_path=prompt_path,
    )

    with pytest.raises(ATSAuditServiceError):
        service.run_ats_audit(
            build_candidate_profile(), build_parsed_cv(), session_id="session-123"
        )

    assert artifact_store.calls == []
    assert session_store.update_calls == []


def test_run_ats_audit_accepts_valid_dict_output_after_revalidation(tmp_path: Path) -> None:
    prompt_path = tmp_path / "ats_audit.md"
    prompt_path.write_text("ATS audit instructions", encoding="utf-8")
    service = ATSAuditService(
        audit_generator=DictAuditGenerator(),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    result = service.run_ats_audit(
        build_candidate_profile(),
        build_parsed_cv(),
        session_id="session-123",
    )

    assert result.overall_ats_score == 78


def test_apply_overall_score_cap_blocks_top_band_when_keyword_coverage_is_thin() -> None:
    capped = ATSAuditService._apply_overall_score_cap(
        build_ats_audit_result().model_copy(update={"overall_ats_score": 93})
    )

    assert capped.overall_ats_score == 79


def test_apply_overall_score_cap_blocks_90_plus_when_medium_issue_exists() -> None:
    capped = ATSAuditService._apply_overall_score_cap(
        build_ats_audit_result().model_copy(
            update={
                "overall_ats_score": 91,
                "keyword_coverage_score": 88,
                "experience_specificity_score": 85,
            }
        )
    )

    assert capped.overall_ats_score == 89


def test_apply_overall_score_cap_blocks_95_plus_when_any_issue_remains() -> None:
    capped = ATSAuditService._apply_overall_score_cap(
        build_ats_audit_result().model_copy(
            update={
                "overall_ats_score": 96,
                "section_clarity_score": 96,
                "keyword_coverage_score": 94,
                "parseability_score": 96,
                "experience_specificity_score": 92,
                "format_risk_score": 10,
                "issues": [
                    ATSIssue(title="Minor spacing", severity="low", explanation="A small issue")
                ],
                "missing_keywords": [],
            }
        )
    )

    assert capped.overall_ats_score == 94


def test_apply_overall_score_cap_heavily_penalizes_high_issue_pressure() -> None:
    capped = ATSAuditService._apply_overall_score_cap(
        build_ats_audit_result().model_copy(
            update={
                "overall_ats_score": 88,
                "issues": [
                    ATSIssue(title="Table layout", severity="high", explanation="Bad parsing risk"),
                    ATSIssue(title="Header text", severity="high", explanation="Hidden contact"),
                ],
            }
        )
    )

    assert capped.overall_ats_score == 59


def test_apply_overall_score_cap_penalizes_low_parseability() -> None:
    capped = ATSAuditService._apply_overall_score_cap(
        build_ats_audit_result().model_copy(
            update={"overall_ats_score": 84, "parseability_score": 62}
        )
    )

    assert capped.overall_ats_score == 69


def test_apply_overall_score_cap_penalizes_vague_experience() -> None:
    capped = ATSAuditService._apply_overall_score_cap(
        build_ats_audit_result().model_copy(
            update={"overall_ats_score": 86, "experience_specificity_score": 54}
        )
    )

    assert capped.overall_ats_score == 59


def test_run_ats_audit_rejects_missing_session_before_generation(tmp_path: Path) -> None:
    prompt_path = tmp_path / "ats_audit.md"
    prompt_path.write_text("ATS audit instructions", encoding="utf-8")
    generator = FakeAuditGenerator(build_ats_audit_result())
    session_store = MissingSessionStore()
    service = ATSAuditService(
        audit_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=session_store,
        prompt_path=prompt_path,
    )

    with pytest.raises(ATSAuditServiceError, match="does not exist"):
        service.run_ats_audit(
            build_candidate_profile(), build_parsed_cv(), session_id="missing-session"
        )

    assert generator.calls == []


def test_run_ats_audit_wraps_session_read_failures_before_generation(tmp_path: Path) -> None:
    prompt_path = tmp_path / "ats_audit.md"
    prompt_path.write_text("ATS audit instructions", encoding="utf-8")
    generator = FakeAuditGenerator(build_ats_audit_result())
    service = ATSAuditService(
        audit_generator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=BrokenReadSessionStore(),
        prompt_path=prompt_path,
    )

    with pytest.raises(ATSAuditServiceError, match="could not be read"):
        service.run_ats_audit(
            build_candidate_profile(), build_parsed_cv(), session_id="session-123"
        )

    assert generator.calls == []


def test_run_ats_audit_wraps_artifact_save_failures(tmp_path: Path) -> None:
    prompt_path = tmp_path / "ats_audit.md"
    prompt_path.write_text("ATS audit instructions", encoding="utf-8")
    session_store = FakeSessionStore()
    service = ATSAuditService(
        audit_generator=FakeAuditGenerator(build_ats_audit_result()),
        artifact_store=FailingArtifactStore(tmp_path / "artifacts"),
        session_store=session_store,
        prompt_path=prompt_path,
    )

    with pytest.raises(ATSAuditServiceError):
        service.run_ats_audit(
            build_candidate_profile(),
            build_parsed_cv(),
            session_id="session-123",
        )

    assert session_store.update_calls == []
