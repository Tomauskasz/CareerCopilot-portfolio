from collections.abc import Mapping
from pathlib import Path
from types import SimpleNamespace

from pydantic import BaseModel

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.orchestrators import CVAssistantOrchestrator
from ai_cv_assistant.schemas.ats import ATSAuditResult, ATSIssue, RewriteTarget
from ai_cv_assistant.schemas.candidate import CandidateProfile, ExperienceItem
from ai_cv_assistant.schemas.cover_letter import (
    ClaimValidationArtifactReview,
    ClaimValidationFinding,
    ClaimValidationResult,
    CoverLetterResult,
    CoverLetterTone,
    CoverLetterVariant,
)
from ai_cv_assistant.schemas.document import DocumentMetadata, ParsedDocument
from ai_cv_assistant.schemas.grounding import GroundingIssue, GroundingReviewResult
from ai_cv_assistant.schemas.interview import InterviewPrepResult, InterviewQuestion, StarHint
from ai_cv_assistant.schemas.matching import (
    MatchAnalysisResult,
    RequirementItem,
    RequirementMatch,
)
from ai_cv_assistant.schemas.rewrite import (
    CVRewriteResult,
    RewriteExample,
    RewritePlanItem,
    RewritePlanSection,
)
from ai_cv_assistant.storage.errors import (
    ArtifactStoreError,
    SessionNotFoundError,
    SessionStoreError,
)
from ai_cv_assistant.storage.session_store import SessionStore


class FakeArtifactStore:
    def __init__(self, artifacts_root: Path) -> None:
        self.artifacts_root = artifacts_root
        self.upload_calls: list[tuple[str, Path, str | None]] = []
        self.save_upload_calls: list[tuple[str, Path, str | None]] = []
        self.save_json_artifact_calls: list[tuple[str, str, BaseModel]] = []
        self.calls: list[tuple[str, str, BaseModel]] = []

    def save_upload(
        self,
        session_id: str,
        source_file: str | Path,
        target_name: str | None = None,
        *,
        run_id: str | None = None,
    ) -> Path:
        self.save_upload_calls.append((session_id, Path(source_file), target_name))
        self.upload_calls.append((session_id, Path(source_file), target_name))
        return self.artifacts_root / session_id / f"{target_name or 'upload'}"

    def save_json_artifact(
        self,
        session_id: str,
        name: str,
        data: BaseModel,
        *,
        run_id: str | None = None,
    ) -> Path:
        self.save_json_artifact_calls.append((session_id, name, data))
        self.calls.append((session_id, name, data))
        return self.artifacts_root / session_id / f"{name}.json"


class FailingArtifactStore(FakeArtifactStore):
    def save_json_artifact(
        self,
        session_id: str,
        name: str,
        data: BaseModel,
        *,
        run_id: str | None = None,
    ) -> Path:
        raise ArtifactStoreError("artifact save failed")


class FakeSessionStore:
    def __init__(self) -> None:
        self.update_calls: list[tuple[str, dict[str, object]]] = []
        self.state_by_session: dict[str, dict[str, object]] = {"session-123": {}}

    def get_session(
        self,
        session_id: str,
        *,
        expected_active_run_id: str | None = None,
    ) -> SimpleNamespace:
        if session_id not in self.state_by_session:
            raise SessionNotFoundError(f"Missing session {session_id}")
        state = self.state_by_session[session_id]
        return SimpleNamespace(model_dump=lambda mode="python": dict(state))

    def update_session(
        self,
        session_id: str,
        patch: Mapping[str, object],
        *,
        expected_active_run_id: str | None = None,
    ) -> None:
        payload = dict(patch)
        self.update_calls.append((session_id, payload))
        self.state_by_session.setdefault(session_id, {}).update(payload)


class FailingSessionStore(FakeSessionStore):
    def __init__(
        self,
        existing_session_id: str = "session-123",
        existing_session_state: Mapping[str, object] | None = None,
    ) -> None:
        super().__init__()
        self.existing_session_id = existing_session_id
        self.state_by_session = {existing_session_id: dict(existing_session_state or {})}

    def get_session(
        self,
        session_id: str,
        *,
        expected_active_run_id: str | None = None,
    ) -> SimpleNamespace:
        if session_id != self.existing_session_id:
            raise AssertionError("Unexpected session lookup")
        if session_id not in self.state_by_session:
            raise SessionNotFoundError(f"Missing session {session_id}")
        state = self.state_by_session[session_id]
        return SimpleNamespace(model_dump=lambda mode="python": dict(state))

    def update_session(
        self,
        session_id: str,
        patch: Mapping[str, object],
        *,
        expected_active_run_id: str | None = None,
    ) -> None:
        raise SessionStoreError("session update failed")


class BrokenReadSessionStore(FakeSessionStore):
    def get_session(
        self,
        session_id: str,
        *,
        expected_active_run_id: str | None = None,
    ) -> SimpleNamespace:
        raise SessionStoreError(f"Corrupt session {session_id}")


class MissingSessionStore(FakeSessionStore):
    def get_session(
        self,
        session_id: str,
        *,
        expected_active_run_id: str | None = None,
    ) -> SimpleNamespace:
        raise SessionNotFoundError(f"Missing session {session_id}")


def build_candidate_profile() -> CandidateProfile:
    return CandidateProfile(
        full_name="Jane Doe",
        headline="Data Analyst",
        summary="Data analyst with Python and SQL experience delivering KPI dashboards.",
        email="jane.doe@example.com",
        location="Warsaw, Poland",
        skills=["Python", "SQL", "Streamlit"],
        experience=[
            ExperienceItem(
                role="Data Analyst",
                company="Example Corp",
                start_date="2023-01",
                end_date="Present",
                achievements=[
                    "Built weekly KPI dashboards for leadership.",
                    "Automated SQL reporting for recurring business reviews.",
                ],
            )
        ],
        languages=["English", "Polish"],
    )


def build_parsed_cv() -> ParsedDocument:
    return ParsedDocument(
        raw_text=(
            "Jane Doe\n"
            "Data analyst with Python and SQL experience delivering KPI dashboards.\n"
            "Experienced analyst.\n"
            "Created reports.\n"
            "Built weekly KPI dashboards for leadership.\n"
            "Automated SQL reporting for recurring business reviews."
        ),
        markdown_text="# Jane Doe CV text",
        document_metadata=DocumentMetadata(source_name="resume.pdf", file_extension=".pdf"),
        parsing_notes=[],
    )


def build_job_description() -> ParsedDocument:
    return ParsedDocument(
        raw_text="Looking for a data analyst with SQL and dashboarding experience.",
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


def build_match_result() -> MatchAnalysisResult:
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
        partial_matches=[
            RequirementMatch(
                requirement=RequirementItem(
                    requirement="Run ETL pipelines",
                    category="data engineering",
                    importance="required",
                ),
                match_score=58,
                matched=False,
                evidence=["Automated SQL reporting for recurring business reviews."],
                explanation="Adjacent workflow evidence exists, but ETL delivery is not explicit.",
            )
        ],
        missing_skills=["Experiment design"],
        strongest_cv_evidence=["Built weekly KPI dashboards for leadership."],
        fit_summary="Strong analytics fit with experimentation and ETL gaps.",
    )


def build_interview_prep_result() -> InterviewPrepResult:
    return InterviewPrepResult(
        questions=[
            InterviewQuestion(
                question="Tell me about a dashboard you built for leadership reporting.",
                category="experience",
            ),
            InterviewQuestion(
                question="How do you validate SQL reporting accuracy before sharing results?",
                category="technical",
            ),
            InterviewQuestion(
                question="Describe a time you automated a recurring analytics workflow.",
                category="behavioral",
            ),
            InterviewQuestion(
                question="How would you close your ETL and experimentation gaps in this role?",
                category="skill_gap",
            ),
            InterviewQuestion(
                question="What trade-offs do you consider when prioritizing analytics requests?",
                category="general",
            ),
        ],
        weak_areas=["ETL delivery examples", "Experiment design vocabulary"],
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
        prep_summary=(
            "Lead with dashboard evidence, then prepare concise ETL and "
            "experimentation learning plans."
        ),
    )


def build_cv_rewrite_result() -> CVRewriteResult:
    return CVRewriteResult(
        overview="Focus first on high-impact rewrites, then tighten evidence-led guidance.",
        sections=[
            RewritePlanSection(
                title="Summary Positioning",
                purpose="Sharpen role alignment without inflating scope.",
                items=[
                    RewritePlanItem(
                        kind="rewrite",
                        title="Rewrite summary",
                        priority="high",
                        rewrite=RewriteExample(
                            section="Summary",
                            current_text="Experienced analyst.",
                            rewritten_text=(
                                "Data analyst with Python, SQL, and dashboard experience "
                                "delivering KPI reporting."
                            ),
                            rationale="Adds tools and business impact.",
                        ),
                    ),
                    RewritePlanItem(
                        kind="conditional",
                        guidance="Mention ETL only if the CV supports it.",
                    ),
                ],
            ),
            RewritePlanSection(
                title="Experience Evidence",
                items=[
                    RewritePlanItem(
                        kind="rewrite",
                        title="Strengthen experience bullet",
                        priority="high",
                        rewrite=RewriteExample(
                            section="Experience",
                            current_text="Created reports.",
                            rewritten_text=(
                                "Built weekly KPI dashboards and automated recurring SQL "
                                "reporting for leadership."
                            ),
                            rationale="Improves specificity and keyword alignment.",
                        ),
                    ),
                    RewritePlanItem(
                        kind="advisory",
                        guidance="Refresh role-specific keywords where the CV has explicit evidence.",
                    ),
                ],
            ),
        ],
    )


def build_cover_letter_result() -> CoverLetterResult:
    return CoverLetterResult(
        letters=[
            CoverLetterVariant(
                tone="formal",
                content="Dear Hiring Manager, I am excited to apply for this data analyst role.",
            ),
            CoverLetterVariant(
                tone="concise",
                content="I bring Python, SQL, and dashboard delivery experience for this role.",
            ),
        ],
    )


def build_risky_cover_letter_result() -> CoverLetterResult:
    return CoverLetterResult(
        letters=[
            CoverLetterVariant(
                tone="formal",
                content="I am eager to support cross-team experimentation and collaboration.",
            ),
            CoverLetterVariant(
                tone="concise",
                content="Motivated to contribute to cross-team AI experiments quickly.",
            ),
        ],
    )


def build_review(
    verdict: str = "pass",
    *,
    summary: str = "Grounded and safe to persist.",
    field: str = "sections[0].items[0].rewrite.rewritten_text",
    offending_text: str = "AI prototyping",
    category: str = "jd_only_workflow",
) -> GroundingReviewResult:
    if verdict == "pass":
        return GroundingReviewResult(verdict="pass", summary=summary, issues=[])
    return GroundingReviewResult(
        verdict=verdict,  # type: ignore[arg-type]
        summary=summary,
        issues=[
            GroundingIssue(
                field=field,
                offending_text=offending_text,
                category=category,  # type: ignore[arg-type]
                severity="high",
                reason="The claim is not grounded in the parsed CV.",
                revision_guidance="Remove the unsupported wording or restate it conservatively.",
                evidence_reference="Parsed CV raw text",
            )
        ],
    )


def build_claim_validation_artifact_review(
    *,
    summary: str = "The artifact remains grounded.",
    location: str = "sections[0].items[0].rewrite",
    observed_text: str = "Python, SQL, and dashboard",
) -> ClaimValidationArtifactReview:
    return ClaimValidationArtifactReview(
        summary=summary,
        supported_findings=[
            ClaimValidationFinding(
                location=location,
                observed_text=observed_text,
                reason="This finding matches explicit parsed-CV evidence.",
            )
        ],
    )


def build_claim_validation_result() -> ClaimValidationResult:
    return ClaimValidationResult(
        validation_summary="Mostly grounded with observed-text checks.",
        cover_letter_review=build_claim_validation_artifact_review(
            summary="The cover letter remains grounded.",
            location="letters[0].content",
        ),
        cv_rewrite_review=build_claim_validation_artifact_review(
            summary="The rewrite summary remains grounded.",
            location="sections[0].items[0].rewrite",
        ),
    )


def build_settings(tmp_path: Path, *, retries: int = 1) -> AppSettings:
    return AppSettings.model_validate(
        {
            "DATA_DIR": str(tmp_path / "data"),
            "RETRIES": retries,
        }
    )


class FakeDocumentParser:
    def __init__(self, parsed_document: ParsedDocument | None = None) -> None:
        self.parsed_document = parsed_document
        self.calls: list[Path] = []

    def parse_document(self, file_path: str | Path) -> ParsedDocument:
        path = Path(file_path)
        self.calls.append(path)
        if self.parsed_document:
            return self.parsed_document
        return ParsedDocument(
            raw_text=f"Parsed {path.name}",
            markdown_text=f"# Parsed {path.name}",
            document_metadata=DocumentMetadata(
                source_name=path.name,
                source_path=str(path),
                file_extension=path.suffix.lower(),
            ),
            parsing_notes=[],
        )


class StorageAwareIngestionService:
    def __init__(self, session_store: SessionStore) -> None:
        self._session_store = session_store

    def ingest_cv(
        self,
        file_path: str | Path,
        session_id: str,
        *,
        run_id: str | None = None,
    ) -> ParsedDocument:
        self._session_store.update_session(
            session_id,
            {
                "uploaded_cv_path": "cv-resume.pdf",
                "parsed_document_path": "parsed_document.json",
            },
            expected_active_run_id=run_id,
        )
        return build_parsed_cv()

    def ingest_job_description(
        self,
        file_path: str | Path,
        session_id: str,
        *,
        run_id: str | None = None,
    ) -> ParsedDocument:
        self._session_store.update_session(
            session_id,
            {
                "job_description_path": "job-description.pdf",
                "job_description_text": None,
                "parsed_job_description_path": "parsed_job_description.json",
            },
            expected_active_run_id=run_id,
        )
        return build_job_description()

    def ingest_job_description_text(
        self,
        job_description_text: str,
        session_id: str,
        *,
        run_id: str | None = None,
    ) -> ParsedDocument:
        self._session_store.update_session(
            session_id,
            {
                "job_description_text": job_description_text,
                "job_description_path": None,
                "parsed_job_description_path": "parsed_job_description.json",
            },
            expected_active_run_id=run_id,
        )
        return build_job_description()


class FailingIngestionServiceAfterSessionUpdate:
    def __init__(self, session_store: SessionStore) -> None:
        self._session_store = session_store

    def ingest_cv(
        self,
        file_path: str | Path,
        session_id: str,
        *,
        run_id: str | None = None,
    ) -> ParsedDocument:
        self._session_store.update_session(
            session_id,
            {"uploaded_cv_path": "new-cv.pdf"},
            expected_active_run_id=run_id,
        )
        raise RuntimeError("CV parsing failed after upload state update.")

    def ingest_job_description(
        self,
        file_path: str | Path,
        session_id: str,
        *,
        run_id: str | None = None,
    ) -> ParsedDocument:
        raise AssertionError("Job description ingestion should not run after CV ingestion fails.")

    def ingest_job_description_text(
        self,
        job_description_text: str,
        session_id: str,
        *,
        run_id: str | None = None,
    ) -> ParsedDocument:
        raise AssertionError("Job description ingestion should not run after CV ingestion fails.")


class FailingJobDescriptionIngestionServiceAfterSessionUpdate:
    def __init__(self, session_store: SessionStore) -> None:
        self._session_store = session_store

    def ingest_cv(
        self,
        file_path: str | Path,
        session_id: str,
        *,
        run_id: str | None = None,
    ) -> ParsedDocument:
        self._session_store.update_session(
            session_id,
            {
                "uploaded_cv_path": "cv-resume.pdf",
                "parsed_document_path": "parsed_document.json",
            },
            expected_active_run_id=run_id,
        )
        return build_parsed_cv()

    def ingest_job_description(
        self,
        file_path: str | Path,
        session_id: str,
        *,
        run_id: str | None = None,
    ) -> ParsedDocument:
        self._session_store.update_session(
            session_id,
            {
                "job_description_path": "new-job-description.pdf",
                "job_description_text": None,
            },
            expected_active_run_id=run_id,
        )
        raise RuntimeError("Job description parsing failed after upload state update.")

    def ingest_job_description_text(
        self,
        job_description_text: str,
        session_id: str,
        *,
        run_id: str | None = None,
    ) -> ParsedDocument:
        raise AssertionError("This test exercises file-based job description ingestion.")


class StorageAwareProfileExtractionService:
    def __init__(self, session_store: SessionStore, *, fail: bool = False) -> None:
        self._session_store = session_store
        self._fail = fail

    def extract_profile(
        self,
        parsed_document: ParsedDocument,
        session_id: str,
        *,
        run_id: str | None = None,
    ) -> CandidateProfile:
        from ai_cv_assistant.services.errors import ProfileExtractionServiceError

        if self._fail:
            raise ProfileExtractionServiceError("Profile extraction broke.")
        self._session_store.update_session(
            session_id,
            {"candidate_profile_path": "candidate_profile.json"},
            expected_active_run_id=run_id,
        )
        return build_candidate_profile()


class StorageAwareATSAuditService:
    def __init__(self, session_store: SessionStore) -> None:
        self._session_store = session_store

    def run_ats_audit(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        session_id: str,
        job_description: ParsedDocument | None = None,
        run_id: str | None = None,
    ) -> ATSAuditResult:
        self._session_store.update_session(
            session_id,
            {"ats_audit_path": "ats_audit.json"},
            expected_active_run_id=run_id,
        )
        return build_ats_audit_result()


class StorageAwareMatchAnalysisService:
    def __init__(self, session_store: SessionStore) -> None:
        self._session_store = session_store

    def run_match_analysis(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        job_description: ParsedDocument,
        session_id: str,
        run_id: str | None = None,
    ) -> MatchAnalysisResult:
        self._session_store.update_session(
            session_id,
            {"match_analysis_path": "match_analysis.json"},
            expected_active_run_id=run_id,
        )
        return build_match_result()


class StorageAwareCVRewriteService:
    def __init__(self, session_store: SessionStore, result: CVRewriteResult | None = None) -> None:
        self._session_store = session_store
        self._result = result or build_cv_rewrite_result()
        self.revision_feedbacks: list[str | None] = []

    def rewrite_cv(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        ats_audit: ATSAuditResult,
        match_result: MatchAnalysisResult,
        session_id: str,
        job_description: ParsedDocument | None = None,
        revision_feedback: str | None = None,
        run_id: str | None = None,
    ) -> tuple[CVRewriteResult, GroundingReviewResult]:
        self.revision_feedbacks.append(revision_feedback)
        self._session_store.update_session(
            session_id,
            {"cv_rewrite_path": "cv_rewrite.json"},
            expected_active_run_id=run_id,
        )
        return self._result, GroundingReviewResult(verdict="pass", summary="ok", issues=[])


class StorageAwareCoverLetterService:
    def __init__(
        self, session_store: SessionStore, result: CoverLetterResult | None = None
    ) -> None:
        self._session_store = session_store
        self._result = result or build_cover_letter_result()
        self.revision_feedbacks: list[str | None] = []

    def generate_cover_letters(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        session_id: str,
        job_description: ParsedDocument | None = None,
        requested_tones: tuple[CoverLetterTone, ...] | list[CoverLetterTone] | None = None,
        revision_feedback: str | None = None,
        run_id: str | None = None,
    ) -> tuple[CoverLetterResult, GroundingReviewResult]:
        self.revision_feedbacks.append(revision_feedback)
        self._session_store.update_session(
            session_id,
            {"cover_letter_path": "cover_letter.json"},
            expected_active_run_id=run_id,
        )
        return self._result, GroundingReviewResult(verdict="pass", summary="ok", issues=[])


class StorageAwareClaimValidationService:
    def __init__(
        self,
        session_store: SessionStore,
        *,
        fail: bool = False,
        results: list[ClaimValidationResult] | None = None,
    ) -> None:
        self._session_store = session_store
        self._fail = fail
        self._results = results
        self.calls = 0

    def validate_claims(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        session_id: str,
        job_description: ParsedDocument | None = None,
        ats_audit_result: ATSAuditResult | None = None,
        match_analysis_result: MatchAnalysisResult | None = None,
        cover_letter_result: CoverLetterResult | None = None,
        cv_rewrite_result: CVRewriteResult | None = None,
        interview_prep_result: InterviewPrepResult | None = None,
        run_id: str | None = None,
    ) -> ClaimValidationResult:
        from ai_cv_assistant.services.errors import ClaimValidationServiceError

        self.calls += 1
        if self._fail:
            raise ClaimValidationServiceError("Claim validation unavailable.")
        self._session_store.update_session(
            session_id,
            {"claim_validation_path": "claim_validation.json"},
            expected_active_run_id=run_id,
        )
        if self._results is not None:
            return self._results.pop(0)
        return build_claim_validation_result()


class StorageAwareMalformedCoverLetterClaimValidationService:
    def __init__(self, session_store: SessionStore) -> None:
        self._session_store = session_store
        self.calls = 0

    def validate_claims(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        session_id: str,
        job_description: ParsedDocument | None = None,
        ats_audit_result: ATSAuditResult | None = None,
        match_analysis_result: MatchAnalysisResult | None = None,
        cover_letter_result: CoverLetterResult | None = None,
        cv_rewrite_result: CVRewriteResult | None = None,
        interview_prep_result: InterviewPrepResult | None = None,
        run_id: str | None = None,
    ) -> ClaimValidationResult:
        from ai_cv_assistant.services.errors import ClaimValidationArtifactReviewError

        self.calls += 1
        if cover_letter_result is not None:
            raise ClaimValidationArtifactReviewError(
                "Claim validation returned findings that could not be anchored to the provided cover letter artifact text.",
                artifact_keys=("cover_letter",),
            )
        self._session_store.update_session(
            session_id,
            {"claim_validation_path": "claim_validation.json"},
            expected_active_run_id=run_id,
        )
        return build_claim_validation_result()


class BuggyClaimValidationService:
    def validate_claims(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        session_id: str,
        job_description: ParsedDocument | None = None,
        ats_audit_result: ATSAuditResult | None = None,
        match_analysis_result: MatchAnalysisResult | None = None,
        cover_letter_result: CoverLetterResult | None = None,
        cv_rewrite_result: CVRewriteResult | None = None,
        interview_prep_result: InterviewPrepResult | None = None,
        run_id: str | None = None,
    ) -> ClaimValidationResult:
        raise RuntimeError("Unexpected claim validation bug.")


class StorageAwareInterviewPrepService:
    def __init__(self, session_store: SessionStore) -> None:
        self._session_store = session_store

    def generate_interview_prep(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        session_id: str,
        job_description: ParsedDocument | None = None,
        revision_feedback: str | None = None,
        run_id: str | None = None,
    ) -> InterviewPrepResult:
        self._session_store.update_session(
            session_id,
            {"interview_prep_path": "interview_prep.json"},
            expected_active_run_id=run_id,
        )
        return build_interview_prep_result()


def build_orchestrator(
    session_store: SessionStore,
    *,
    profile_fails: bool = False,
    claim_fails: bool = False,
    settings: AppSettings | None = None,
) -> CVAssistantOrchestrator:
    return CVAssistantOrchestrator(
        ingestion_service=StorageAwareIngestionService(session_store),
        profile_extraction_service=StorageAwareProfileExtractionService(
            session_store,
            fail=profile_fails,
        ),
        ats_audit_service=StorageAwareATSAuditService(session_store),
        match_analysis_service=StorageAwareMatchAnalysisService(session_store),
        cv_rewrite_service=StorageAwareCVRewriteService(session_store),
        cover_letter_service=StorageAwareCoverLetterService(session_store),
        claim_validation_service=StorageAwareClaimValidationService(
            session_store,
            fail=claim_fails,
        ),
        interview_prep_service=StorageAwareInterviewPrepService(session_store),
        session_store=session_store,
        settings=settings,
    )
