import unicodedata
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
    build_parsed_cv,
)

from ai_cv_assistant.adapters.errors import OpenAIRequestAdapterError, OpenAIResponseFormatError
from ai_cv_assistant.schemas.ats import ATSAuditResult
from ai_cv_assistant.schemas.cover_letter import (
    ClaimValidationArtifactReview,
    ClaimValidationFinding,
    ClaimValidationResult,
    CoverLetterResult,
    CoverLetterVariant,
)
from ai_cv_assistant.schemas.document import DocumentMetadata, ParsedDocument
from ai_cv_assistant.schemas.interview import InterviewPrepResult, InterviewQuestion, StarHint
from ai_cv_assistant.schemas.matching import MatchAnalysisResult, RequirementItem, RequirementMatch
from ai_cv_assistant.schemas.rewrite import (
    CVRewriteResult,
    RewriteExample,
    RewritePlanItem,
    RewritePlanSection,
)
from ai_cv_assistant.services.claim_validation_service import ClaimValidationService
from ai_cv_assistant.services.errors import ClaimValidationPromptError, ClaimValidationServiceError


class FakeClaimValidator:
    def __init__(self, result: ClaimValidationResult) -> None:
        self.result = result
        self.calls: list[dict[str, object]] = []

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[ClaimValidationResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> ClaimValidationResult:
        self.calls.append(
            {
                "input_text": input_text,
                "text_format": text_format,
                "instructions": instructions,
            }
        )
        return self.result


class DictClaimValidator:
    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[ClaimValidationResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> ClaimValidationResult:
        return build_claim_validation_result().model_dump(mode="python")  # type: ignore[return-value]


class WrongClaimModel(BaseModel):
    unsupported: str


class WrongShapeClaimValidator:
    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[ClaimValidationResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> ClaimValidationResult:
        return WrongClaimModel(unsupported="value")  # type: ignore[return-value]


class FailingClaimValidator:
    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[ClaimValidationResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> ClaimValidationResult:
        raise OpenAIRequestAdapterError("OpenAI request failed.")


class FailingFormatClaimValidator:
    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[ClaimValidationResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> ClaimValidationResult:
        raise OpenAIResponseFormatError("OpenAI response could not be parsed.")


def build_cover_letter_result() -> CoverLetterResult:
    return CoverLetterResult(
        letters=[
            CoverLetterVariant(
                tone="formal",
                content="Dear Hiring Manager, I am excited to apply for this data analyst role.",
            ),
            CoverLetterVariant(
                tone="tech_focused",
                content="My background includes KPI dashboards and SQL reporting automation.",
            ),
        ],
    )


def build_lithuanian_job_description() -> ParsedDocument:
    return ParsedDocument(
        raw_text="Ieškome duomenų analitiko, kuris kurtų KPI ataskaitas ir dirbtų su SQL.",
        markdown_text="# JD",
        document_metadata=DocumentMetadata(
            source_name="job-description.pdf", file_extension=".pdf"
        ),
        parsing_notes=[],
    )


def build_cv_rewrite_result() -> CVRewriteResult:
    return CVRewriteResult(
        overview="Tighten assertive rewrite wording, then clean up guidance.",
        sections=[
            RewritePlanSection(
                title="Summary Plan",
                items=[
                    RewritePlanItem(
                        kind="rewrite",
                        title="Rewrite the summary",
                        rewrite=RewriteExample(
                            section="Summary",
                            current_text="Experienced analyst.",
                            rewritten_text="Data analyst with Python and SQL dashboard experience.",
                        ),
                    ),
                    RewritePlanItem(
                        kind="advisory",
                        guidance="Strengthen one experience bullet",
                    ),
                    RewritePlanItem(
                        kind="advisory",
                        guidance="Refresh keywords",
                    ),
                ],
            )
        ],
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
        issues=[],
        missing_keywords=["ETL"],
        rewrite_targets=[],
        summary="Solid ATS baseline with some role-specific gaps.",
    )


def build_match_analysis_result() -> MatchAnalysisResult:
    return MatchAnalysisResult(
        overall_match_score=74,
        matched_requirements=[
            RequirementMatch(
                requirement=RequirementItem(
                    requirement="Build dashboards in Python and SQL",
                    category="analytics",
                    importance="required",
                ),
                match_score=86,
                matched=True,
                evidence=["Built weekly KPI dashboards for leadership."],
                explanation="Strong overlap with reporting and analytics experience.",
            )
        ],
        partial_matches=[],
        missing_skills=["ETL"],
        strongest_cv_evidence=["Built weekly KPI dashboards for leadership."],
        fit_summary="Strong analytics fit with some ETL gaps.",
    )


def build_interview_prep_result() -> InterviewPrepResult:
    return InterviewPrepResult(
        questions=[
            InterviewQuestion(
                question="Tell me about a dashboard you built for leadership reporting.",
                category="experience",
            ),
            InterviewQuestion(
                question="How do you validate SQL reporting accuracy?",
                category="technical",
                rationale="Tests rigor around SQL reporting quality.",
            ),
            InterviewQuestion(
                question="Describe a time you automated an analytics workflow.",
                category="behavioral",
            ),
            InterviewQuestion(
                question="How would you close your ETL gap for this role?",
                category="skill_gap",
            ),
            InterviewQuestion(
                question="How do you prioritize analytics requests?",
                category="general",
            ),
        ],
        weak_areas=["ETL delivery examples"],
        star_hints=[
            StarHint(
                topic="Dashboard delivery",
                situation="Leadership needed recurring KPI visibility.",
                task="Reduce manual reporting overhead.",
                action="Built weekly KPI dashboards and automated refresh support.",
                result="Created a repeatable reporting workflow for leadership.",
            ),
            StarHint(topic="SQL reporting automation"),
            StarHint(topic="Leadership reporting communication"),
        ],
        prep_summary="Lead with dashboard evidence and explain how you check SQL reporting quality.",
    )


def build_claim_validation_result() -> ClaimValidationResult:
    return ClaimValidationResult(
        validation_summary="Mostly grounded with clear observed-text checks.",
        cover_letter_review=ClaimValidationArtifactReview(
            summary="The cover letter stays close to grounded dashboard experience.",
            supported_findings=[
                ClaimValidationFinding(
                    location="letters[0].content",
                    observed_text="Dear Hiring Manager, I am excited to apply for this data analyst role.",
                    reason="This key fit point matches explicit parsed-CV evidence.",
                )
            ],
        ),
        cv_rewrite_review=ClaimValidationArtifactReview(
            summary="The rewrite summary is grounded in the generated CV rewrite text.",
            supported_findings=[
                ClaimValidationFinding(
                    location="sections[0].items[0].rewrite",
                    observed_text="Data analyst with Python and SQL dashboard experience.",
                    reason="This rewritten summary is a conservative restatement of the CV.",
                )
            ],
        ),
    )


def build_unsupported_claim_validation_result() -> ClaimValidationResult:
    return ClaimValidationResult(
        validation_summary="Mostly grounded, but one rewrite claim is overstated.",
        cover_letter_review=ClaimValidationArtifactReview(
            summary="The cover letter remains grounded.",
            supported_findings=[
                ClaimValidationFinding(
                    location="letters[0].content",
                    observed_text="Dear Hiring Manager, I am excited to apply for this data analyst role.",
                    reason="This key fit point matches explicit parsed-CV evidence.",
                )
            ],
        ),
        cv_rewrite_review=ClaimValidationArtifactReview(
            summary="The rewrite contains one overstated ownership phrase.",
            unsupported_findings=[
                ClaimValidationFinding(
                    location="sections[0].items[0].rewrite",
                    observed_text="SQL dashboard experience.",
                    reason=(
                        "This sentence fragment is being treated as an overstated ownership "
                        "claim for retry tests."
                    ),
                    safer_rewrite=(
                        "Keep the rewrite focused on dashboard support rather than ownership."
                    ),
                )
            ],
        ),
    )


def test_claim_validation_prompt_asset_contains_grounding_rules() -> None:
    prompt_path = (
        Path(__file__).resolve().parents[3]
        / "src"
        / "ai_cv_assistant"
        / "prompts"
        / "claim_validation.md"
    )
    prompt_text = prompt_path.read_text(encoding="utf-8")

    assert "content intent" in prompt_text
    assert "evidence class" in prompt_text
    assert "unsupported_findings" in prompt_text
    assert "supported_findings" in prompt_text
    assert "observed_text" in prompt_text
    assert "assertive candidate claim" in prompt_text
    assert "advisory/editorial guidance" in prompt_text
    assert "parsed CV" in prompt_text
    assert "interest-only source statements" in prompt_text
    assert "Preserve ambiguity when the source is ambiguous" in prompt_text
    assert "quote or closely excerpt the actual generated text" in prompt_text
    assert "Employment dates or durations must stay tied to the same role evidence" in prompt_text
    assert "Future-oriented motivation is allowed only" in prompt_text
    assert "Do not put hypothetical warnings" in prompt_text
    assert "cover_letter_review" in prompt_text
    assert "cv_rewrite_review" in prompt_text
    assert "interview_prep_review" in prompt_text
    assert "STAR hints require strict grounding" in prompt_text


def test_validate_claims_loads_prompt_calls_generator_and_updates_session(tmp_path: Path) -> None:
    prompt_path = tmp_path / "claim_validation.md"
    prompt_path.write_text("Claim validation instructions", encoding="utf-8")
    generator = FakeClaimValidator(build_claim_validation_result())
    artifact_store = FakeArtifactStore(tmp_path / "artifacts")
    session_store = FakeSessionStore()
    service = ClaimValidationService(
        claim_validator=generator,
        artifact_store=artifact_store,
        session_store=session_store,
        prompt_path=prompt_path,
    )

    result = service.validate_claims(
        build_candidate_profile(),
        build_parsed_cv(),
        session_id="session-123",
        job_description=build_lithuanian_job_description(),
        ats_audit_result=build_ats_audit_result(),
        match_analysis_result=build_match_analysis_result(),
        cover_letter_result=build_cover_letter_result(),
    )

    assert result.validation_summary.startswith("Mostly grounded")
    assert generator.calls[0]["text_format"] is ClaimValidationResult
    instructions = str(generator.calls[0]["instructions"])
    assert instructions.startswith("Claim validation instructions")
    assert "required output language: `en`" in instructions
    assert "Candidate evidence JSON" in str(generator.calls[0]["input_text"])
    assert "Target-role context JSON" in str(generator.calls[0]["input_text"])
    assert "Cover letter validation payload JSON" in str(generator.calls[0]["input_text"])
    assert "CV rewrite validation payload JSON" in str(generator.calls[0]["input_text"])
    assert "assertive_candidate_facing_content" in str(generator.calls[0]["input_text"])
    assert "ats_audit_result" in str(generator.calls[0]["input_text"])
    assert "match_analysis_result" in str(generator.calls[0]["input_text"])
    assert "markdown_text" not in str(generator.calls[0]["input_text"])
    assert "parsing_notes" not in str(generator.calls[0]["input_text"])
    assert "source_path" not in str(generator.calls[0]["input_text"])
    assert artifact_store.calls == [("session-123", "claim_validation", result)]
    assert session_store.update_calls == [
        (
            "session-123",
            {
                "claim_validation_path": str(
                    tmp_path / "artifacts" / "session-123" / "claim_validation.json"
                ),
            },
        )
    ]


def test_validate_claims_accepts_valid_dict_output_after_revalidation(tmp_path: Path) -> None:
    prompt_path = tmp_path / "claim_validation.md"
    prompt_path.write_text("Claim validation instructions", encoding="utf-8")
    service = ClaimValidationService(
        claim_validator=DictClaimValidator(),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    result = service.validate_claims(
        build_candidate_profile(),
        build_parsed_cv(),
        session_id="session-123",
        cover_letter_result=build_cover_letter_result(),
    )

    assert result.unsupported_claims == []
    assert result.cover_letter_review is not None
    assert result.cv_rewrite_review is None


def test_validate_claims_accepts_rewrite_only_validation_context(tmp_path: Path) -> None:
    prompt_path = tmp_path / "claim_validation.md"
    prompt_path.write_text("Claim validation instructions", encoding="utf-8")
    generator = FakeClaimValidator(build_unsupported_claim_validation_result())
    service = ClaimValidationService(
        claim_validator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    result = service.validate_claims(
        build_candidate_profile(),
        build_parsed_cv(),
        session_id="session-123",
        cv_rewrite_result=build_cv_rewrite_result(),
    )

    assert result.validation_summary.startswith("Mostly grounded")
    assert result.cover_letter_review is None
    assert result.cv_rewrite_review is not None
    assert result.unsupported_claims == [
        "CV rewrite (sections[0].items[0].rewrite): SQL dashboard experience."
    ]
    assert "null" in str(generator.calls[0]["input_text"])
    assert "current_text" not in str(generator.calls[0]["input_text"])


def test_validate_claims_accepts_cover_letter_and_rewrite_context_together(tmp_path: Path) -> None:
    prompt_path = tmp_path / "claim_validation.md"
    prompt_path.write_text("Claim validation instructions", encoding="utf-8")
    generator = FakeClaimValidator(build_claim_validation_result())
    service = ClaimValidationService(
        claim_validator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    result = service.validate_claims(
        build_candidate_profile(),
        build_parsed_cv(),
        session_id="session-123",
        cover_letter_result=build_cover_letter_result(),
        cv_rewrite_result=build_cv_rewrite_result(),
    )

    assert result.unsupported_claims == []
    assert "Cover letter validation payload JSON:\n{" in str(generator.calls[0]["input_text"])
    assert "CV rewrite validation payload JSON:\n{" in str(generator.calls[0]["input_text"])
    assert "current_text" not in str(generator.calls[0]["input_text"])


def test_validate_claims_omits_large_markdown_and_parsing_metadata_from_context(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "claim_validation.md"
    prompt_path.write_text("Claim validation instructions", encoding="utf-8")
    generator = FakeClaimValidator(build_claim_validation_result())
    service = ClaimValidationService(
        claim_validator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )
    parsed_cv = ParsedDocument(
        raw_text="Jane Doe\nBuilt weekly KPI dashboards for leadership.",
        markdown_text="# CV\n" + ("details\n" * 2000),
        document_metadata=DocumentMetadata(
            source_name="resume.pdf",
            source_path="C:/secret/resume.pdf",
            mime_type="application/pdf",
            file_extension=".pdf",
            file_size_bytes=999,
            page_count=2,
        ),
        parsing_notes=["recovered table"],
    )
    job_description = ParsedDocument(
        raw_text="Looking for a data analyst with SQL and KPI dashboard experience.",
        markdown_text="# JD\n" + ("role\n" * 1000),
        document_metadata=DocumentMetadata(
            source_name="job.pdf",
            source_path="C:/secret/job.pdf",
            mime_type="application/pdf",
            file_extension=".pdf",
        ),
        parsing_notes=["ocr note"],
    )

    service.validate_claims(
        build_candidate_profile(),
        parsed_cv,
        session_id="session-123",
        job_description=job_description,
        ats_audit_result=build_ats_audit_result(),
        match_analysis_result=build_match_analysis_result(),
        cover_letter_result=build_cover_letter_result(),
    )

    input_text = str(generator.calls[0]["input_text"])
    assert '"raw_text":"Jane Doe\\nBuilt weekly KPI dashboards for leadership."' in input_text
    assert '"source_name":"resume.pdf"' in input_text
    assert '"source_name":"job.pdf"' in input_text
    assert '"file_extension":".pdf"' in input_text
    assert "markdown_text" not in input_text
    assert "parsing_notes" not in input_text
    assert "source_path" not in input_text
    assert "mime_type" not in input_text
    assert "file_size_bytes" not in input_text
    assert "page_count" not in input_text


def test_validate_claims_groups_rewrite_guidance_by_intent(tmp_path: Path) -> None:
    prompt_path = tmp_path / "claim_validation.md"
    prompt_path.write_text("Claim validation instructions", encoding="utf-8")
    generator = FakeClaimValidator(build_claim_validation_result())
    service = ClaimValidationService(
        claim_validator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )
    rewrite_result = CVRewriteResult(
        overview="Use advisory and conditional items for non-assertive guidance.",
        sections=[
            RewritePlanSection(
                title="Summary Plan",
                items=[
                    RewritePlanItem(
                        kind="rewrite",
                        rewrite=RewriteExample(
                            section="Summary",
                            current_text="Experienced analyst.",
                            rewritten_text="Data analyst with Python and SQL dashboard experience.",
                            rationale="Keeps the summary candidate-facing and grounded.",
                        ),
                    ),
                    RewritePlanItem(
                        kind="conditional",
                        guidance="Mention ETL only if the CV supports it.",
                    ),
                    RewritePlanItem(
                        kind="advisory",
                        guidance="Standardize the skills list for ATS readability.",
                    ),
                    RewritePlanItem(
                        kind="conditional",
                        guidance="Add an expected graduation date if applicable and supported by the CV.",
                    ),
                    RewritePlanItem(
                        kind="advisory",
                        guidance="Remove the low-value attributes section.",
                    ),
                    RewritePlanItem(
                        kind="advisory",
                        guidance="Standardize section headings for ATS readability.",
                    ),
                ],
            )
        ],
    )

    service.validate_claims(
        build_candidate_profile(),
        build_parsed_cv(),
        session_id="session-123",
        cv_rewrite_result=rewrite_result,
    )

    input_text = str(generator.calls[0]["input_text"])
    assert '"conditional_guidance"' in input_text
    assert '"advisory_editorial_guidance"' in input_text
    assert '"advisory_explanatory_content"' in input_text
    assert "Mention ETL only if the CV supports it." in input_text
    assert "Standardize the skills list for ATS readability." in input_text
    assert '"conditional_guidance": {' in input_text


def test_validate_claims_rejects_missing_review_for_provided_artifact(tmp_path: Path) -> None:
    prompt_path = tmp_path / "claim_validation.md"
    prompt_path.write_text("Claim validation instructions", encoding="utf-8")
    generator = FakeClaimValidator(
        ClaimValidationResult(
            validation_summary="A review was omitted.",
            cover_letter_review=ClaimValidationArtifactReview(
                summary="Cover letter review complete.",
                supported_findings=[
                    ClaimValidationFinding(
                        location="letters[0].content",
                        observed_text="Dear Hiring Manager, I am excited to apply for this data analyst role.",
                        reason="Grounded.",
                    )
                ],
            ),
        )
    )
    service = ClaimValidationService(
        claim_validator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    with pytest.raises(ClaimValidationServiceError, match="omitted review sections"):
        service.validate_claims(
            build_candidate_profile(),
            build_parsed_cv(),
            session_id="session-123",
            cover_letter_result=build_cover_letter_result(),
            cv_rewrite_result=build_cv_rewrite_result(),
        )


def test_validate_claims_preserves_findings_for_rewrite_guidance_fields(tmp_path: Path) -> None:
    prompt_path = tmp_path / "claim_validation.md"
    prompt_path.write_text("Claim validation instructions", encoding="utf-8")
    rewrite_result = CVRewriteResult(
        overview="Guidance and rationale should remain anchorable.",
        sections=[
            RewritePlanSection(
                title="Summary Plan",
                items=[
                    RewritePlanItem(
                        kind="rewrite",
                        rewrite=RewriteExample(
                            section="Summary",
                            current_text="Experienced analyst.",
                            rewritten_text="Data analyst with Python and SQL dashboard experience.",
                            rationale="Keeps the summary candidate-facing and grounded.",
                        ),
                    ),
                    RewritePlanItem(
                        kind="conditional",
                        guidance="Mention ETL only if the CV supports it.",
                    ),
                    RewritePlanItem(
                        kind="advisory",
                        guidance="Standardize section headings for ATS readability.",
                    ),
                ],
            )
        ],
    )
    generator = FakeClaimValidator(
        ClaimValidationResult(
            validation_summary="Rewrite guidance review complete.",
            cv_rewrite_review=ClaimValidationArtifactReview(
                summary="Rewrite guidance remained anchored.",
                supported_findings=[
                    ClaimValidationFinding(
                        location="summary_rationale",
                        observed_text="Keeps the summary candidate-facing and grounded.",
                        reason="This rationale is present in the generated rewrite artifact.",
                    ),
                    ClaimValidationFinding(
                        location="sections[0].items[1].guidance",
                        observed_text="Mention ETL only if the CV supports it.",
                        reason="This conditional suggestion is present verbatim.",
                    ),
                    ClaimValidationFinding(
                        location="sections[0].items[2].guidance",
                        observed_text="Standardize section headings for ATS readability.",
                        reason="This editorial guidance is present verbatim.",
                    ),
                ],
            ),
        )
    )
    service = ClaimValidationService(
        claim_validator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    result = service.validate_claims(
        build_candidate_profile(),
        build_parsed_cv(),
        session_id="session-123",
        cv_rewrite_result=rewrite_result,
    )

    assert result.cv_rewrite_review is not None
    assert len(result.cv_rewrite_review.supported_findings) == 3


def test_validate_claims_preserves_findings_for_interview_question_rationales(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "claim_validation.md"
    prompt_path.write_text("Claim validation instructions", encoding="utf-8")
    generator = FakeClaimValidator(
        ClaimValidationResult(
            validation_summary="Interview rationale review complete.",
            interview_prep_review=ClaimValidationArtifactReview(
                summary="Interview rationale remained anchored.",
                supported_findings=[
                    ClaimValidationFinding(
                        location="questions[1].rationale",
                        observed_text="Tests rigor around SQL reporting quality.",
                        reason="This rationale is present verbatim in the interview prep artifact.",
                    )
                ],
            ),
        )
    )
    service = ClaimValidationService(
        claim_validator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    result = service.validate_claims(
        build_candidate_profile(),
        build_parsed_cv(),
        session_id="session-123",
        interview_prep_result=build_interview_prep_result(),
    )

    assert result.interview_prep_review is not None
    assert result.interview_prep_review.supported_findings[0].observed_text == (
        "Tests rigor around SQL reporting quality."
    )


def test_validate_claims_accepts_interview_prep_context_and_treats_star_hints_as_assertive(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "claim_validation.md"
    prompt_path.write_text("Claim validation instructions", encoding="utf-8")
    generator = FakeClaimValidator(
        ClaimValidationResult(
            validation_summary="Interview prep stays grounded.",
            interview_prep_review=ClaimValidationArtifactReview(
                summary="Interview prep review complete.",
                supported_findings=[
                    ClaimValidationFinding(
                        location="star_hints[0].action",
                        observed_text="Built weekly KPI dashboards and automated refresh support.",
                        reason="This STAR action is grounded in parsed CV dashboard evidence.",
                    )
                ],
            ),
        )
    )
    service = ClaimValidationService(
        claim_validator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    result = service.validate_claims(
        build_candidate_profile(),
        build_parsed_cv(),
        session_id="session-123",
        interview_prep_result=build_interview_prep_result(),
    )

    input_text = str(generator.calls[0]["input_text"])
    assert result.interview_prep_review is not None
    assert "Interview prep validation payload JSON:\n{" in input_text
    assert '"star_hints"' in input_text
    assert '"assertive_candidate_facing_content"' in input_text
    assert '"advisory_guidance"' in input_text
    assert "Built weekly KPI dashboards and automated refresh support." in input_text
    assert "Tests rigor around SQL reporting quality." in input_text


def test_validate_claims_rejects_unanchored_unsupported_findings(tmp_path: Path) -> None:
    prompt_path = tmp_path / "claim_validation.md"
    prompt_path.write_text("Claim validation instructions", encoding="utf-8")
    generator = FakeClaimValidator(
        ClaimValidationResult(
            validation_summary="The validator returned one hypothetical unsupported claim.",
            cover_letter_review=ClaimValidationArtifactReview(
                summary="A hypothetical risk was returned.",
                unsupported_findings=[
                    ClaimValidationFinding(
                        location="formal letter",
                        observed_text=(
                            "Claims implying candidate currently leads AI system projects"
                        ),
                        reason="This is hypothetical and not actually observed in the letter.",
                    )
                ],
            ),
        )
    )
    service = ClaimValidationService(
        claim_validator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    with pytest.raises(
        ClaimValidationServiceError,
        match="could not be anchored to the provided cover letter artifact text",
    ):
        service.validate_claims(
            build_candidate_profile(),
            build_parsed_cv(),
            session_id="session-123",
            cover_letter_result=build_cover_letter_result(),
        )


def test_validate_claims_rejects_missing_prompt_asset(tmp_path: Path) -> None:
    service = ClaimValidationService(
        claim_validator=FakeClaimValidator(build_claim_validation_result()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=tmp_path / "missing.md",
    )

    with pytest.raises(ClaimValidationPromptError):
        service.validate_claims(
            build_candidate_profile(),
            build_parsed_cv(),
            session_id="session-123",
            cover_letter_result=build_cover_letter_result(),
        )


def test_validate_claims_rejects_empty_prompt_asset(tmp_path: Path) -> None:
    prompt_path = tmp_path / "claim_validation.md"
    prompt_path.write_text("   ", encoding="utf-8")
    service = ClaimValidationService(
        claim_validator=FakeClaimValidator(build_claim_validation_result()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    with pytest.raises(ClaimValidationPromptError):
        service.validate_claims(
            build_candidate_profile(),
            build_parsed_cv(),
            session_id="session-123",
            cover_letter_result=build_cover_letter_result(),
        )


def test_validate_claims_wraps_generator_failures(tmp_path: Path) -> None:
    prompt_path = tmp_path / "claim_validation.md"
    prompt_path.write_text("Claim validation instructions", encoding="utf-8")
    artifact_store = FakeArtifactStore(tmp_path / "artifacts")
    session_store = FakeSessionStore()
    service = ClaimValidationService(
        claim_validator=FailingClaimValidator(),
        artifact_store=artifact_store,
        session_store=session_store,
        prompt_path=prompt_path,
    )

    with pytest.raises(ClaimValidationServiceError):
        service.validate_claims(
            build_candidate_profile(),
            build_parsed_cv(),
            session_id="session-123",
            cover_letter_result=build_cover_letter_result(),
        )

    assert artifact_store.calls == []
    assert session_store.update_calls == []


def test_validate_claims_wraps_openai_format_failures(tmp_path: Path) -> None:
    prompt_path = tmp_path / "claim_validation.md"
    prompt_path.write_text("Claim validation instructions", encoding="utf-8")
    service = ClaimValidationService(
        claim_validator=FailingFormatClaimValidator(),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    with pytest.raises(ClaimValidationServiceError):
        service.validate_claims(
            build_candidate_profile(),
            build_parsed_cv(),
            session_id="session-123",
            cover_letter_result=build_cover_letter_result(),
        )


def test_validate_claims_revalidates_wrong_generator_output(tmp_path: Path) -> None:
    prompt_path = tmp_path / "claim_validation.md"
    prompt_path.write_text("Claim validation instructions", encoding="utf-8")
    artifact_store = FakeArtifactStore(tmp_path / "artifacts")
    session_store = FakeSessionStore()
    service = ClaimValidationService(
        claim_validator=WrongShapeClaimValidator(),
        artifact_store=artifact_store,
        session_store=session_store,
        prompt_path=prompt_path,
    )

    with pytest.raises(ClaimValidationServiceError):
        service.validate_claims(
            build_candidate_profile(),
            build_parsed_cv(),
            session_id="session-123",
            cover_letter_result=build_cover_letter_result(),
        )

    assert artifact_store.calls == []
    assert session_store.update_calls == []


def test_validate_claims_rejects_missing_validation_artifacts(tmp_path: Path) -> None:
    prompt_path = tmp_path / "claim_validation.md"
    prompt_path.write_text("Claim validation instructions", encoding="utf-8")
    service = ClaimValidationService(
        claim_validator=FakeClaimValidator(build_claim_validation_result()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )

    with pytest.raises(ClaimValidationServiceError, match="at least one generated artifact"):
        service.validate_claims(
            build_candidate_profile(), build_parsed_cv(), session_id="session-123"
        )


def test_validate_claims_rejects_missing_session_before_generation(tmp_path: Path) -> None:
    prompt_path = tmp_path / "claim_validation.md"
    prompt_path.write_text("Claim validation instructions", encoding="utf-8")
    session_store = FakeSessionStore()
    service = ClaimValidationService(
        claim_validator=FakeClaimValidator(build_claim_validation_result()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=session_store,
        prompt_path=prompt_path,
    )

    with pytest.raises(ClaimValidationServiceError, match="does not exist"):
        service.validate_claims(
            build_candidate_profile(),
            build_parsed_cv(),
            session_id="missing-session",
            cover_letter_result=build_cover_letter_result(),
        )


def test_validate_claims_wraps_session_read_failures_before_generation(tmp_path: Path) -> None:
    prompt_path = tmp_path / "claim_validation.md"
    prompt_path.write_text("Claim validation instructions", encoding="utf-8")
    service = ClaimValidationService(
        claim_validator=FakeClaimValidator(build_claim_validation_result()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=BrokenReadSessionStore(),
        prompt_path=prompt_path,
    )

    with pytest.raises(ClaimValidationServiceError, match="could not be read"):
        service.validate_claims(
            build_candidate_profile(),
            build_parsed_cv(),
            session_id="session-123",
            cover_letter_result=build_cover_letter_result(),
        )


def test_validate_claims_wraps_artifact_save_failures(tmp_path: Path) -> None:
    prompt_path = tmp_path / "claim_validation.md"
    prompt_path.write_text("Claim validation instructions", encoding="utf-8")
    session_store = FakeSessionStore()
    service = ClaimValidationService(
        claim_validator=FakeClaimValidator(build_claim_validation_result()),
        artifact_store=FailingArtifactStore(tmp_path / "artifacts"),
        session_store=session_store,
        prompt_path=prompt_path,
    )

    with pytest.raises(ClaimValidationServiceError):
        service.validate_claims(
            build_candidate_profile(),
            build_parsed_cv(),
            session_id="session-123",
            cover_letter_result=build_cover_letter_result(),
        )

    assert session_store.update_calls == []


def test_validate_claims_wraps_session_update_failures(tmp_path: Path) -> None:
    prompt_path = tmp_path / "claim_validation.md"
    prompt_path.write_text("Claim validation instructions", encoding="utf-8")
    service = ClaimValidationService(
        claim_validator=FakeClaimValidator(build_claim_validation_result()),
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FailingSessionStore(),
        prompt_path=prompt_path,
    )

    with pytest.raises(ClaimValidationServiceError):
        service.validate_claims(
            build_candidate_profile(),
            build_parsed_cv(),
            session_id="session-123",
            cover_letter_result=build_cover_letter_result(),
        )


def test_validate_claims_keeps_unicode_normalized_multilingual_observed_text(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "claim_validation.md"
    prompt_path.write_text("Claim validation instructions", encoding="utf-8")
    observed_text = unicodedata.normalize("NFD", "Kūriau duomenų analizės ataskaitas vadovybei.")
    generator = FakeClaimValidator(
        ClaimValidationResult(
            validation_summary="Multilingual rewrite check complete.",
            cv_rewrite_review=ClaimValidationArtifactReview(
                summary="The rewrite remains anchored to observed text.",
                supported_findings=[
                    ClaimValidationFinding(
                        location="sections[0].items[0].rewrite",
                        observed_text=observed_text,
                        reason="This Lithuanian observed text matches the generated rewrite.",
                    )
                ],
            ),
        )
    )
    service = ClaimValidationService(
        claim_validator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )
    rewrite_result = CVRewriteResult(
        overview="Lietuviškas perrašymo planas su išlaikytais faktais.",
        sections=[
            RewritePlanSection(
                title="Santraukos pataisos",
                items=[
                    RewritePlanItem(
                        kind="rewrite",
                        rewrite=RewriteExample(
                            section="Santrauka",
                            current_text="Kūriau duomenų analizės ataskaitas vadovybei.",
                            rewritten_text=(
                                "Kūriau duomenų analizės ataskaitas vadovybei. Taip pat palaikiau komandą."
                            ),
                        ),
                    ),
                    RewritePlanItem(kind="advisory", guidance="Palikite faktus neperverstus."),
                    RewritePlanItem(kind="advisory", guidance="Tikslinkite santrauką."),
                    RewritePlanItem(kind="advisory", guidance="Išlaikykite kalbą."),
                ],
            )
        ],
    )

    result = service.validate_claims(
        build_candidate_profile(),
        build_parsed_cv(),
        session_id="session-123",
        cv_rewrite_result=rewrite_result,
    )

    assert result.cv_rewrite_review is not None
    assert result.cv_rewrite_review.supported_findings[0].observed_text == observed_text


def test_validate_claims_rejects_translated_observed_text_for_multilingual_artifacts(
    tmp_path: Path,
) -> None:
    prompt_path = tmp_path / "claim_validation.md"
    prompt_path.write_text("Claim validation instructions", encoding="utf-8")
    generator = FakeClaimValidator(
        ClaimValidationResult(
            validation_summary="Translated quote should not anchor.",
            cv_rewrite_review=ClaimValidationArtifactReview(
                summary="The translated quote is not verbatim.",
                unsupported_findings=[
                    ClaimValidationFinding(
                        location="sections[0].items[0].rewrite",
                        observed_text="I created analytics reports for leadership.",
                        reason="This is a translation, not a verbatim quote from the artifact.",
                    )
                ],
            ),
        )
    )
    service = ClaimValidationService(
        claim_validator=generator,
        artifact_store=FakeArtifactStore(tmp_path / "artifacts"),
        session_store=FakeSessionStore(),
        prompt_path=prompt_path,
    )
    rewrite_result = CVRewriteResult(
        overview="Lietuviškas perrašymo planas su išlaikytais faktais.",
        sections=[
            RewritePlanSection(
                title="Santraukos pataisos",
                items=[
                    RewritePlanItem(
                        kind="rewrite",
                        rewrite=RewriteExample(
                            section="Santrauka",
                            current_text="Kūriau duomenų analizės ataskaitas vadovybei.",
                            rewritten_text=(
                                "Kūriau duomenų analizės ataskaitas vadovybei. Taip pat palaikiau komandą."
                            ),
                        ),
                    ),
                    RewritePlanItem(kind="advisory", guidance="Palikite faktus neperverstus."),
                    RewritePlanItem(kind="advisory", guidance="Tikslinkite santrauką."),
                    RewritePlanItem(kind="advisory", guidance="Išlaikykite kalbą."),
                ],
            )
        ],
    )

    with pytest.raises(
        ClaimValidationServiceError,
        match="could not be anchored to the provided cv rewrite artifact text",
    ):
        service.validate_claims(
            build_candidate_profile(),
            build_parsed_cv(),
            session_id="session-123",
            cv_rewrite_result=rewrite_result,
        )
