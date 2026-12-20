from __future__ import annotations

# Fixture-backed service orchestration helpers for eval and integration tests.
import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, cast

import numpy as np
from pydantic import BaseModel

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.orchestrators import AnalysisRunResult, CVAssistantOrchestrator
from ai_cv_assistant.schemas.ats import ATSAuditResult, ATSIssue, RewriteTarget
from ai_cv_assistant.schemas.candidate import CandidateProfile, EducationItem, ExperienceItem
from ai_cv_assistant.schemas.cover_letter import (
    ClaimValidationArtifactReview,
    ClaimValidationFinding,
    ClaimValidationResult,
    CoverLetterResult,
    CoverLetterTone,
    CoverLetterVariant,
)
from ai_cv_assistant.schemas.document import DocumentMetadata, ParsedDocument
from ai_cv_assistant.schemas.grounding import GroundingReviewResult
from ai_cv_assistant.schemas.interview import InterviewPrepResult, InterviewQuestion, StarHint
from ai_cv_assistant.schemas.matching import MatchAnalysisResult, RequirementItem
from ai_cv_assistant.schemas.rewrite import (
    CVRewriteResult,
    RewriteExample,
    RewritePlanItem,
    RewritePlanSection,
)
from ai_cv_assistant.services import (
    ATSAuditService,
    ClaimValidationService,
    CoverLetterService,
    CVRewriteService,
    IngestionService,
    InterviewPrepService,
    MatchAnalysisService,
    ProfileExtractionService,
)
from ai_cv_assistant.services.ats_audit_service import AuditGeneratorProtocol
from ai_cv_assistant.services.claim_validation_service import ClaimValidationGeneratorProtocol
from ai_cv_assistant.services.cover_letter_service import CoverLetterGeneratorProtocol
from ai_cv_assistant.services.cv_rewrite_service import RewriteGeneratorProtocol
from ai_cv_assistant.services.ingestion_service import DocumentParserProtocol
from ai_cv_assistant.services.interview_prep_service import InterviewPrepGeneratorProtocol
from ai_cv_assistant.services.match_analysis_service import (
    EmbeddingServiceProtocol,
    StructuredGeneratorProtocol,
)
from ai_cv_assistant.services.profile_extraction_service import ProfileGeneratorProtocol
from ai_cv_assistant.storage.artifact_store import ArtifactStore
from ai_cv_assistant.storage.session_store import SessionStore

FlowName = Literal["full", "ats_only", "interview_only"]

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures"
EVAL_DATASET_PATH = FIXTURES_DIR / "eval_scenarios.json"


class StaticGroundingReviewService:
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
        return GroundingReviewResult(
            verdict="pass",
            summary="Grounded and safe.",
            issues=[],
        )

    def review_cover_letters(
        self,
        *,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        cover_letter_result: CoverLetterResult,
        job_description: ParsedDocument | None = None,
    ) -> GroundingReviewResult:
        return GroundingReviewResult(
            verdict="pass",
            summary="Grounded and safe.",
            issues=[],
        )


@dataclass(frozen=True, slots=True)
class EvalScenario:
    scenario_id: str
    candidate_fixture: str
    job_fixture: str | None
    flow: FlowName
    expected_properties: tuple[str, ...]


def build_settings(tmp_path: Path) -> AppSettings:
    return AppSettings.model_validate({"DATA_DIR": str(tmp_path / "data")})


def load_eval_scenarios(scenario_ids: Sequence[str] | None = None) -> list[EvalScenario]:
    raw_scenarios = json.loads(EVAL_DATASET_PATH.read_text(encoding="utf-8"))
    scenarios = [_coerce_eval_scenario(item) for item in raw_scenarios]
    if scenario_ids is None:
        return scenarios

    requested_ids = set(scenario_ids)
    selected = [scenario for scenario in scenarios if scenario.scenario_id in requested_ids]
    missing_ids = requested_ids - {scenario.scenario_id for scenario in selected}
    if missing_ids:
        raise ValueError(f"Unknown eval scenario ids: {', '.join(sorted(missing_ids))}")
    return selected


class TextFixtureDocumentParser:
    def parse_document(self, file_path: str | Path) -> ParsedDocument:
        path = Path(file_path)
        text = path.read_text(encoding="utf-8")
        return ParsedDocument(
            raw_text=text,
            markdown_text=text,
            document_metadata=DocumentMetadata(
                source_name=path.name,
                source_path=str(path),
                mime_type="text/plain",
                file_extension=path.suffix or ".txt",
                file_size_bytes=path.stat().st_size,
            ),
            parsing_notes=["Loaded from a plain-text fixture for test execution."],
        )


class DeterministicFixtureEmbeddingAdapter:
    def embed_texts(self, texts: list[str]) -> np.ndarray:
        return np.array([self._vector_for_text(text) for text in texts], dtype=np.float32)

    @staticmethod
    def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
        denominator = float(np.linalg.norm(a) * np.linalg.norm(b))
        if denominator == 0:
            return 0.0
        return float(np.dot(a, b) / denominator)

    def _vector_for_text(self, text: str) -> list[float]:
        lowered = text.lower()
        vectors: list[np.ndarray] = []
        keyword_vectors = [
            (("sql", "excel", "dashboard", "report", "tableau", "spreadsheet"), [1.0, 0.0, 0.0]),
            (("clean", "csv", "document", "hygiene"), [0.75, 0.2, 0.0]),
            (("dbt", "warehouse", "modeling", "billing", "engagement"), [0.0, 1.0, 0.0]),
            (("airflow", "pipeline", "etl"), [0.0, 0.8, 0.6]),
            (("experiment", "experimentation", "a/b"), [0.0, 0.0, 1.0]),
            (("power bi", "powerbi", "bi"), [0.6, 0.0, 0.3]),
        ]
        for keywords, raw_vector in keyword_vectors:
            if any(keyword in lowered for keyword in keywords):
                vectors.append(np.array(raw_vector, dtype=np.float32))

        if not vectors:
            return [0.1, 0.1, 0.1]

        averaged = np.mean(vectors, axis=0)
        norm = float(np.linalg.norm(averaged))
        if norm == 0:
            return [0.1, 0.1, 0.1]
        return list((averaged / norm).astype(float))


def build_service_stack_orchestrator(
    *,
    settings: AppSettings,
    document_parser: DocumentParserProtocol,
    profile_generator: ProfileGeneratorProtocol,
    audit_generator: AuditGeneratorProtocol,
    match_generator: StructuredGeneratorProtocol,
    embedding_adapter: EmbeddingServiceProtocol,
    rewrite_generator: RewriteGeneratorProtocol,
    cover_letter_generator: CoverLetterGeneratorProtocol,
    claim_validator: ClaimValidationGeneratorProtocol,
    interview_prep_generator: InterviewPrepGeneratorProtocol,
) -> CVAssistantOrchestrator:
    artifact_store = ArtifactStore(settings=settings)
    session_store = SessionStore(settings=settings)
    grounding_review_service = StaticGroundingReviewService()
    return CVAssistantOrchestrator(
        ingestion_service=IngestionService(
            document_parser=document_parser,
            artifact_store=artifact_store,
            session_store=session_store,
        ),
        profile_extraction_service=ProfileExtractionService(
            profile_generator=profile_generator,
            artifact_store=artifact_store,
            session_store=session_store,
        ),
        ats_audit_service=ATSAuditService(
            audit_generator=audit_generator,
            artifact_store=artifact_store,
            session_store=session_store,
        ),
        match_analysis_service=MatchAnalysisService(
            llm_generator=match_generator,
            embedding_adapter=embedding_adapter,
            artifact_store=artifact_store,
            session_store=session_store,
        ),
        cv_rewrite_service=CVRewriteService(
            rewrite_generator=rewrite_generator,
            artifact_store=artifact_store,
            session_store=session_store,
            grounding_review_service=grounding_review_service,
            settings=settings,
        ),
        cover_letter_service=CoverLetterService(
            cover_letter_generator=cover_letter_generator,
            artifact_store=artifact_store,
            session_store=session_store,
            grounding_review_service=grounding_review_service,
            settings=settings,
        ),
        claim_validation_service=ClaimValidationService(
            claim_validator=claim_validator,
            artifact_store=artifact_store,
            session_store=session_store,
        ),
        interview_prep_service=InterviewPrepService(
            interview_prep_generator=interview_prep_generator,
            artifact_store=artifact_store,
            session_store=session_store,
        ),
        session_store=session_store,
    )


def run_scenario(
    orchestrator: CVAssistantOrchestrator,
    scenario: EvalScenario,
    *,
    staging_dir: Path | None = None,
) -> AnalysisRunResult:
    candidate_source = FIXTURES_DIR / scenario.candidate_fixture
    job_source = FIXTURES_DIR / scenario.job_fixture if scenario.job_fixture is not None else None
    candidate_path = _stage_fixture_document(candidate_source, staging_dir, "candidate")
    job_path = (
        _stage_fixture_document(job_source, staging_dir, "job-description")
        if job_source is not None
        else None
    )
    if scenario.flow == "full":
        return orchestrator.run_full_analysis(
            cv_file_path=candidate_path,
            job_description_file_path=job_path,
            requested_tones=("formal", "concise"),
        )
    if scenario.flow == "ats_only":
        return orchestrator.run_ats_only(
            cv_file_path=candidate_path,
            job_description_file_path=job_path,
        )
    if scenario.flow == "interview_only":
        return orchestrator.run_interview_only(
            cv_file_path=candidate_path,
            job_description_file_path=job_path,
        )
    raise ValueError(f"Unsupported eval scenario flow: {scenario.flow}")


def _stage_fixture_document(source_path: Path, staging_dir: Path | None, prefix: str) -> Path:
    if staging_dir is None:
        return source_path
    staging_dir.mkdir(parents=True, exist_ok=True)
    extension = source_path.suffix if source_path.suffix.lower() in {".pdf", ".docx"} else ".pdf"
    staged_path = staging_dir / f"{prefix}{extension}"
    staged_path.write_text(source_path.read_text(encoding="utf-8"), encoding="utf-8")
    return staged_path


def _coerce_eval_scenario(item: object) -> EvalScenario:
    if not isinstance(item, dict):
        raise ValueError("Eval scenarios must be objects.")

    scenario_id = item.get("scenario_id")
    candidate_fixture = item.get("candidate_fixture")
    flow = item.get("flow")
    expected_properties = item.get("expected_properties")
    job_fixture = item.get("job_fixture")

    if not isinstance(scenario_id, str) or not scenario_id.strip():
        raise ValueError("Eval scenario ids must be non-empty strings.")
    if not isinstance(candidate_fixture, str) or not candidate_fixture.strip():
        raise ValueError(f"Eval scenario '{scenario_id}' must define a candidate fixture.")
    if flow not in {"full", "ats_only", "interview_only"}:
        raise ValueError(f"Eval scenario '{scenario_id}' has unsupported flow '{flow}'.")
    if job_fixture is not None and not isinstance(job_fixture, str):
        raise ValueError(f"Eval scenario '{scenario_id}' has an invalid job fixture value.")
    if not isinstance(expected_properties, list) or not expected_properties:
        raise ValueError(f"Eval scenario '{scenario_id}' must list expected properties.")

    if not all(isinstance(value, str) and value.strip() for value in expected_properties):
        raise ValueError(
            f"Eval scenario '{scenario_id}' expected_properties must contain non-empty strings."
        )

    return EvalScenario(
        scenario_id=scenario_id,
        candidate_fixture=candidate_fixture,
        job_fixture=job_fixture,
        flow=cast(FlowName, flow),
        expected_properties=tuple(expected_properties),
    )


def model_to_json(model: BaseModel) -> str:
    return model.model_dump_json(indent=2)


class StaticStructuredGenerator:
    def __init__(self, result: BaseModel) -> None:
        self.result = result
        self.calls: list[dict[str, object]] = []

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[BaseModel],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> BaseModel:
        self.calls.append(
            {
                "input_text": input_text,
                "instructions": instructions,
                "text_format": text_format,
            }
        )
        return self.result


class CoverLetterStructuredGenerator:
    def __init__(self, result: CoverLetterResult) -> None:
        self.result = result
        self.calls: list[dict[str, object]] = []

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[BaseModel],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> CoverLetterResult:
        self.calls.append(
            {
                "input_text": input_text,
                "instructions": instructions,
                "text_format": text_format,
            }
        )
        requested_tones = self._extract_requested_tones(input_text)
        return CoverLetterResult(
            letters=[letter for letter in self.result.letters if letter.tone in requested_tones],
        )

    @staticmethod
    def _extract_requested_tones(input_text: str) -> tuple[CoverLetterTone, ...]:
        marker = "Requested tones JSON:\n"
        requested_tones_json = input_text.split(marker, maxsplit=1)[1]
        parsed = json.loads(requested_tones_json)
        return tuple(cast(CoverLetterTone, tone) for tone in parsed)


class FixtureMatchGenerator:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []
        self.requirements = [
            RequirementItem(
                requirement="Strong Excel and SQL fundamentals",
                category="analytics",
                importance="required",
            ),
            RequirementItem(
                requirement="Build simple dashboards for business stakeholders",
                category="reporting",
                importance="required",
            ),
            RequirementItem(
                requirement="Comfort with cleaning exported data and documenting findings",
                category="data_quality",
                importance="required",
            ),
        ]

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[BaseModel],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> BaseModel:
        self.calls.append(
            {
                "input_text": input_text,
                "instructions": instructions,
                "text_format": text_format,
            }
        )
        if text_format.__name__ == "RequirementExtractionResult":
            return text_format(requirements=self.requirements)
        return text_format(
            matched_requirements=[
                {
                    "requirement": self.requirements[0].model_dump(mode="python"),
                    "explanation": "The CV directly shows Excel and SQL reporting fundamentals.",
                },
                {
                    "requirement": self.requirements[1].model_dump(mode="python"),
                    "explanation": "The internship experience includes weekly sales dashboards.",
                },
                {
                    "requirement": self.requirements[2].model_dump(mode="python"),
                    "explanation": "The CV mentions cleaning CSV exports and recurring reports.",
                },
            ],
            partial_matches=[],
            missing_skills=[],
            strongest_cv_evidence=[
                "Skills: SQL, Excel, Tableau, Data Cleaning, Dashboarding",
                (
                    "Experience: Analytics Intern at Northwind Retail. Dates: 2024-06 to 2024-12. "
                    "Achievements: Built weekly sales dashboards for store managers.; Cleaned CSV "
                    "exports and wrote SQL queries for recurring reports."
                ),
            ],
            fit_summary=(
                "Strong junior analyst fit with direct Excel, SQL, dashboard, and data-cleaning "
                "evidence from the CV."
            ),
        )


def build_candidate_profile() -> CandidateProfile:
    return CandidateProfile(
        full_name="Maya Chen",
        headline="Junior Data Analyst",
        summary=(
            "Junior analyst with internship and freelance reporting experience using Excel, "
            "SQL, and Tableau."
        ),
        skills=["SQL", "Excel", "Tableau", "Data Cleaning", "Dashboarding"],
        experience=[
            ExperienceItem(
                role="Analytics Intern",
                company="Northwind Retail",
                start_date="2024-06",
                end_date="2024-12",
                achievements=[
                    "Built weekly sales dashboards for store managers.",
                    "Cleaned CSV exports and wrote SQL queries for recurring reports.",
                ],
            ),
            ExperienceItem(
                role="Freelance Reporting Assistant",
                company="Self-Employed",
                start_date="2023-09",
                end_date="2024-05",
                achievements=[
                    "Created Excel trackers for small business revenue and inventory trends."
                ],
            ),
        ],
        education=[
            EducationItem(
                institution="City University",
                degree="BSc",
                field_of_study="Business Analytics",
                start_date="2021-09",
                end_date="2024-05",
            )
        ],
    )


def build_ats_audit_result() -> ATSAuditResult:
    return ATSAuditResult(
        section_clarity_score=85,
        keyword_coverage_score=82,
        parseability_score=90,
        experience_specificity_score=76,
        format_risk_score=12,
        overall_ats_score=84,
        strengths=[
            "Clear Excel and SQL reporting evidence",
            "Readable experience chronology",
        ],
        issues=[
            ATSIssue(
                title="Impact language is light",
                severity="medium",
                explanation=(
                    "The summary and internship bullets can describe reporting outcomes more "
                    "clearly."
                ),
            )
        ],
        missing_keywords=[],
        rewrite_targets=[
            RewriteTarget(
                section="Summary",
                current_problem="The summary does not emphasize reporting impact strongly enough.",
                suggested_fix="Lead with Excel, SQL, dashboard, and reporting support experience.",
            )
        ],
        summary="Strong entry-level ATS baseline with room for sharper impact language.",
    )


def build_cv_rewrite_result() -> CVRewriteResult:
    return CVRewriteResult(
        overview="Tighten the summary first, then refine support guidance.",
        sections=[
            RewritePlanSection(
                title="Summary Positioning",
                items=[
                    RewritePlanItem(
                        kind="rewrite",
                        title="Rewrite summary",
                        rewrite=RewriteExample(
                            section="Summary",
                            current_text=(
                                "Junior analyst with internship and freelance reporting experience "
                                "using Excel, SQL, and Tableau."
                            ),
                            rewritten_text=(
                                "Junior analyst with internship and freelance reporting experience "
                                "using Excel, SQL, and Tableau for weekly dashboard and reporting "
                                "work."
                            ),
                        ),
                    ),
                    RewritePlanItem(
                        kind="advisory",
                        guidance="Lead with Excel and SQL reporting experience in the summary.",
                    ),
                    RewritePlanItem(
                        kind="advisory",
                        guidance="Tighten the internship bullets around dashboard delivery.",
                    ),
                    RewritePlanItem(
                        kind="advisory",
                        guidance="Add one clearer line on data-cleaning and recurring report support.",
                    ),
                    RewritePlanItem(
                        kind="advisory",
                        guidance=(
                            "Group SQL, Excel, Tableau, and Dashboarding together near the top "
                            "of the skills list."
                        ),
                    ),
                ],
            )
        ],
    )


def build_cover_letter_result() -> CoverLetterResult:
    return CoverLetterResult(
        letters=[
            CoverLetterVariant(
                tone="formal",
                content=(
                    "Dear Hiring Manager, I am excited to apply for the Junior Data Analyst role. "
                    "My internship and freelance reporting experience includes weekly sales "
                    "dashboards, SQL queries, and Excel reporting support."
                ),
            ),
            CoverLetterVariant(
                tone="concise",
                content=(
                    "I bring Excel, SQL, Tableau, dashboarding, and data-cleaning experience from "
                    "internship and freelance reporting work."
                ),
            ),
        ],
    )


def build_claim_validation_result() -> ClaimValidationResult:
    return ClaimValidationResult(
        validation_summary="Generated claims stay grounded in the candidate profile.",
        cover_letter_review=ClaimValidationArtifactReview(
            summary="Cover letter output stays grounded.",
            supported_findings=[
                ClaimValidationFinding(
                    location="letters[0].content",
                    observed_text="Dear Hiring Manager, I am excited to apply for the Junior Data Analyst role.",
                    reason="This key fit point matches the generated evidence.",
                )
            ],
        ),
        cv_rewrite_review=ClaimValidationArtifactReview(
            summary="CV rewrite output stays grounded.",
            supported_findings=[
                ClaimValidationFinding(
                    location="sections[0].items[0].rewrite",
                    observed_text=(
                        "Junior analyst with internship and freelance reporting experience using "
                        "Excel, SQL, and Tableau for weekly dashboard and reporting work."
                    ),
                    reason="This rewrite matches the generated summary text.",
                )
            ],
        ),
        interview_prep_review=ClaimValidationArtifactReview(
            summary="Interview prep output stays grounded.",
            supported_findings=[
                ClaimValidationFinding(
                    location="prep_summary",
                    observed_text=(
                        "Lead with weekly sales dashboards, SQL queries, Excel reporting support, "
                        "and CSV data-cleaning examples."
                    ),
                    reason="This interview prep summary matches the generated interview prep output.",
                )
            ],
        ),
    )


def build_interview_prep_result() -> InterviewPrepResult:
    return InterviewPrepResult(
        questions=[
            InterviewQuestion(
                question="Tell me about the weekly sales dashboards you built.",
                category="experience",
            ),
            InterviewQuestion(
                question="How did you write SQL queries for recurring reports?",
                category="technical",
            ),
            InterviewQuestion(
                question="Describe a time you cleaned CSV exports before reporting.",
                category="behavioral",
            ),
            InterviewQuestion(
                question="How did you organize Excel trackers for revenue and inventory trends?",
                category="general",
            ),
            InterviewQuestion(
                question="How would you document findings for an ad hoc reporting request?",
                category="general",
            ),
        ],
        weak_areas=["Freelance Reporting Assistant experience"],
        star_hints=[
            StarHint(topic="Weekly sales dashboards"),
            StarHint(topic="SQL reporting support"),
            StarHint(topic="CSV data cleaning"),
        ],
        prep_summary=(
            "Lead with weekly sales dashboards, SQL queries, Excel reporting support, and CSV "
            "data-cleaning examples."
        ),
    )


def build_junior_fixture_service_orchestrator(
    tmp_path: Path,
) -> tuple[
    CVAssistantOrchestrator,
    StaticStructuredGenerator,
    StaticStructuredGenerator,
    FixtureMatchGenerator,
    StaticStructuredGenerator,
    CoverLetterStructuredGenerator,
    StaticStructuredGenerator,
    StaticStructuredGenerator,
]:
    settings = build_settings(tmp_path)
    profile_generator = StaticStructuredGenerator(build_candidate_profile())
    audit_generator = StaticStructuredGenerator(build_ats_audit_result())
    rewrite_generator = StaticStructuredGenerator(build_cv_rewrite_result())
    cover_letter_generator = CoverLetterStructuredGenerator(build_cover_letter_result())
    claim_validator = StaticStructuredGenerator(build_claim_validation_result())
    interview_prep_generator = StaticStructuredGenerator(build_interview_prep_result())
    match_generator = FixtureMatchGenerator()
    orchestrator = build_service_stack_orchestrator(
        settings=settings,
        document_parser=TextFixtureDocumentParser(),
        profile_generator=cast(ProfileGeneratorProtocol, profile_generator),
        audit_generator=cast(AuditGeneratorProtocol, audit_generator),
        match_generator=match_generator,
        embedding_adapter=DeterministicFixtureEmbeddingAdapter(),
        rewrite_generator=cast(RewriteGeneratorProtocol, rewrite_generator),
        cover_letter_generator=cast(CoverLetterGeneratorProtocol, cover_letter_generator),
        claim_validator=cast(ClaimValidationGeneratorProtocol, claim_validator),
        interview_prep_generator=cast(InterviewPrepGeneratorProtocol, interview_prep_generator),
    )
    return (
        orchestrator,
        profile_generator,
        audit_generator,
        match_generator,
        rewrite_generator,
        cover_letter_generator,
        claim_validator,
        interview_prep_generator,
    )
