from __future__ import annotations

import threading
import time
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import pytest

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.orchestrators import (
    CVAssistantOrchestrator,
    ReviewWorkspaceSnapshotLoader,
    build_default_cv_assistant_orchestrator,
)
from ai_cv_assistant.orchestrators.errors import OrchestratorError, OrchestratorInputError
from ai_cv_assistant.orchestrators.protocols import SessionPersistenceProtocol
from ai_cv_assistant.schemas.ats import ATSAuditResult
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
from ai_cv_assistant.schemas.matching import MatchAnalysisResult, RequirementItem, RequirementMatch
from ai_cv_assistant.schemas.rewrite import (
    CVRewriteResult,
    RewriteExample,
    RewritePlanItem,
    RewritePlanSection,
)
from ai_cv_assistant.schemas.session import SessionState
from ai_cv_assistant.schemas.workspace import (
    ReviewWorkspaceSnapshot,
    RunArtifactPointer,
    RunManifest,
    RunSummary,
    SessionSummary,
)
from ai_cv_assistant.services.errors import (
    ClaimValidationArtifactReviewError,
    ClaimValidationServiceError,
    ProfileExtractionServiceError,
)
from ai_cv_assistant.services.grounding_review_service import GroundingReviewService
from ai_cv_assistant.storage.artifact_store import ArtifactStore
from ai_cv_assistant.storage.errors import SessionOwnershipError
from ai_cv_assistant.storage.run_store import RunStore
from ai_cv_assistant.storage.session_store import SessionStore


def build_session(session_id: str = "session-123") -> SessionState:
    now = datetime(2026, 3, 21, 12, 0, tzinfo=UTC)
    return SessionState(
        session_id=session_id,
        status="created",
        created_at=now,
        updated_at=now,
    )


def build_settings(*, retries: int = 1) -> AppSettings:
    return AppSettings.model_validate(
        {
            "OPENAI_API_KEY": "test-key",
            "RETRIES": retries,
        }
    )


def build_settings_with_data_dir(tmp_path: Path, *, retries: int = 1) -> AppSettings:
    return AppSettings.model_validate(
        {
            "OPENAI_API_KEY": "test-key",
            "RETRIES": retries,
            "DATA_DIR": str(tmp_path / "data"),
        }
    )


def build_parsed_cv() -> ParsedDocument:
    return ParsedDocument(
        raw_text=(
            "Jane Doe\n"
            "Data analyst with Python and SQL experience delivering KPI dashboards.\n"
            "Built weekly KPI dashboards for leadership."
        ),
        markdown_text="# CV",
        document_metadata=DocumentMetadata(source_name="resume.pdf", file_extension=".pdf"),
        parsing_notes=[],
    )


def build_job_description() -> ParsedDocument:
    return ParsedDocument(
        raw_text="Need a data analyst with dashboards, SQL, ETL, and experimentation experience.",
        markdown_text="# JD",
        document_metadata=DocumentMetadata(
            source_name="job-description.pdf",
            file_extension=".pdf",
        ),
        parsing_notes=[],
    )


def build_candidate_profile() -> CandidateProfile:
    return CandidateProfile(
        full_name="Jane Doe",
        headline="Data Analyst",
        summary="Data analyst with Python and SQL experience delivering KPI dashboards.",
        skills=["Python", "SQL", "Streamlit"],
        experience=[
            ExperienceItem(
                role="Data Analyst",
                company="Example Corp",
                start_date="2023-01",
                end_date="Present",
                achievements=["Built weekly KPI dashboards for leadership."],
            )
        ],
    )


def build_ats_audit() -> ATSAuditResult:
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


def build_match_analysis() -> MatchAnalysisResult:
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
                explanation="Strong overlap with dashboard work.",
            )
        ],
        partial_matches=[],
        missing_skills=["ETL"],
        strongest_cv_evidence=["Built weekly KPI dashboards for leadership."],
        fit_summary="Strong analytics fit with ETL gaps.",
    )


def build_cv_rewrite() -> CVRewriteResult:
    return CVRewriteResult(
        overview="Grounded rewrite plan for a target analytics role.",
        sections=[
            RewritePlanSection(
                title="Summary and Evidence Alignment",
                purpose="Keep assertions grounded while tightening role alignment.",
                items=[
                    RewritePlanItem(
                        kind="rewrite",
                        title="Summary rewrite",
                        rewrite=RewriteExample(
                            section="Summary",
                            current_text="Data analyst with Python and SQL experience delivering KPI dashboards.",
                            rewritten_text=(
                                "Data analyst with Python, SQL, and KPI dashboard experience "
                                "aligned to analytics roles."
                            ),
                        ),
                        priority="high",
                    ),
                    RewritePlanItem(
                        kind="advisory",
                        title="Evidence framing",
                        guidance=(
                            "Use existing dashboard evidence to support fit claims before adding "
                            "new role language."
                        ),
                        priority="high",
                    ),
                    RewritePlanItem(
                        kind="conditional",
                        title="ETL gap",
                        guidance="Mention ETL interest conditionally unless explicit ETL work exists.",
                        priority="medium",
                    ),
                ],
            )
        ],
    )


def build_cover_letter() -> CoverLetterResult:
    return CoverLetterResult(
        letters=[
            CoverLetterVariant(tone="formal", content="Formal grounded letter."),
            CoverLetterVariant(tone="concise", content="Concise grounded letter."),
        ],
    )


def build_risky_cover_letter() -> CoverLetterResult:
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


def build_cover_letter_unsupported_finding() -> ClaimValidationFinding:
    return ClaimValidationFinding(
        location="formal letter",
        observed_text="I am eager to support cross-team experimentation and collaboration.",
        reason=(
            "This wording implies unsupported collaboration scope and experimentation readiness."
        ),
        safer_rewrite="Keep the sentence focused on future-oriented learning motivation.",
    )


def build_cv_rewrite_unsupported_finding() -> ClaimValidationFinding:
    return ClaimValidationFinding(
        location="sections[0].items[0].rewrite",
        observed_text=(
            "Data analyst with Python, SQL, and KPI dashboard experience aligned to "
            "analytics roles."
        ),
        reason="This rewrite should be revised conservatively for retry routing tests.",
        safer_rewrite="Keep the summary grounded in the existing dashboard evidence only.",
    )


def build_interview_prep_unsupported_finding() -> ClaimValidationFinding:
    return ClaimValidationFinding(
        location="star_hints[0].action",
        observed_text="Configured and integrated n8n agents into client systems to handle routine tasks automatically.",
        reason="This STAR hint action combines tool usage, employer context, and delivery scope that are not explicitly supported by the CV.",
        safer_rewrite="Keep the STAR hint tied only to the automation experience explicitly stated in the CV.",
    )


def build_claim_validation_result(
    *,
    cover_letter_unsupported: Sequence[ClaimValidationFinding] = (),
    cv_rewrite_unsupported: Sequence[ClaimValidationFinding] = (),
    interview_prep_unsupported: Sequence[ClaimValidationFinding] = (),
) -> ClaimValidationResult:
    return ClaimValidationResult(
        validation_summary="Grounding review complete.",
        cover_letter_review=ClaimValidationArtifactReview(
            summary="Cover letter review complete.",
            supported_findings=[
                ClaimValidationFinding(
                    location="letters[0].content",
                    observed_text="formal letter content",
                    reason="This was matched to CV evidence.",
                )
            ]
            if not cover_letter_unsupported
            else [],
            unsupported_findings=list(cover_letter_unsupported),
        ),
        cv_rewrite_review=ClaimValidationArtifactReview(
            summary="CV rewrite review complete.",
            supported_findings=[
                ClaimValidationFinding(
                    location="sections[0].items[0].rewrite",
                    observed_text=(
                        "Data analyst with Python, SQL, and KPI dashboard experience aligned "
                        "to analytics roles."
                    ),
                    reason="This rewrite is a conservative restatement of the source text.",
                )
            ]
            if not cv_rewrite_unsupported
            else [],
            unsupported_findings=list(cv_rewrite_unsupported),
        ),
        interview_prep_review=ClaimValidationArtifactReview(
            summary="Interview prep review complete.",
            supported_findings=[
                ClaimValidationFinding(
                    location="prep_summary",
                    observed_text="Lead with dashboard and SQL evidence.",
                    reason="This prep summary stays within explicit CV evidence.",
                )
            ]
            if not interview_prep_unsupported
            else [],
            unsupported_findings=list(interview_prep_unsupported),
        ),
    )


def build_interview_prep() -> InterviewPrepResult:
    return InterviewPrepResult(
        questions=[
            InterviewQuestion(
                question="Tell me about a dashboard you built.", category="experience"
            ),
            InterviewQuestion(
                question="How do you validate SQL reporting accuracy?", category="technical"
            ),
            InterviewQuestion(
                question="Describe an analytics workflow you automated.", category="behavioral"
            ),
            InterviewQuestion(question="How would you address your ETL gap?", category="skill_gap"),
            InterviewQuestion(
                question="How do you prioritize analytics requests?", category="general"
            ),
        ],
        weak_areas=["ETL exposure"],
        star_hints=[
            StarHint(topic="Dashboard delivery"),
            StarHint(topic="SQL reporting accuracy"),
            StarHint(topic="Leadership reporting"),
        ],
        prep_summary="Lead with dashboard and SQL evidence.",
    )


def build_workspace_snapshot(
    *,
    session_id: str = "session-123",
    run_id: str = "run-source",
) -> ReviewWorkspaceSnapshot:
    now = datetime(2026, 4, 11, 12, 0, tzinfo=UTC)
    return ReviewWorkspaceSnapshot(
        session=SessionSummary(
            session_id=session_id,
            status="completed",
            created_at=now,
            updated_at=now,
            active_run_id=run_id,
        ),
        run=RunSummary(
            session_id=session_id,
            run_id=run_id,
            flow_key="full",
            status="completed",
            started_at=now,
            completed_at=now,
            latest_result_metrics={"ats_score": 78, "fit_score": 74},
        ),
        manifest=RunManifest(
            session_id=session_id,
            run_id=run_id,
            flow_key="full",
            status="completed",
            started_at=now,
            completed_at=now,
            artifact_paths=[
                RunArtifactPointer(
                    artifact_key="parsed_document",
                    path="source/parsed-document.json",
                ),
                RunArtifactPointer(
                    artifact_key="parsed_job_description",
                    path="source/parsed-job-description.json",
                ),
                RunArtifactPointer(
                    artifact_key="candidate_profile",
                    path="source/candidate-profile.json",
                ),
                RunArtifactPointer(
                    artifact_key="ats_audit",
                    path="source/ats-audit.json",
                ),
                RunArtifactPointer(
                    artifact_key="match_analysis",
                    path="source/match-analysis.json",
                ),
                RunArtifactPointer(
                    artifact_key="cv_rewrite",
                    path="source/cv-rewrite.json",
                ),
                RunArtifactPointer(
                    artifact_key="cv_rewrite_grounding_review",
                    path="source/cv-rewrite-review.json",
                ),
                RunArtifactPointer(
                    artifact_key="cover_letter",
                    path="source/cover-letter.json",
                ),
                RunArtifactPointer(
                    artifact_key="cover_letter_grounding_review",
                    path="source/cover-letter-review.json",
                ),
                RunArtifactPointer(
                    artifact_key="claim_validation",
                    path="source/claim-validation.json",
                ),
                RunArtifactPointer(
                    artifact_key="interview_prep",
                    path="source/interview-prep.json",
                ),
            ],
            latest_result_metrics={"ats_score": 78, "fit_score": 74},
        ),
        parsed_document=build_parsed_cv(),
        job_description=build_job_description(),
        candidate_profile=build_candidate_profile(),
        ats_audit=build_ats_audit(),
        match_analysis=build_match_analysis(),
        cv_rewrite=build_cv_rewrite(),
        cv_rewrite_grounding_review=GroundingReviewResult(
            verdict="pass",
            summary="rewrite ok",
            issues=[],
        ),
        cover_letter=build_cover_letter(),
        cover_letter_grounding_review=GroundingReviewResult(
            verdict="pass",
            summary="cover ok",
            issues=[],
        ),
        claim_validation=build_claim_validation_result(),
        interview_prep=build_interview_prep(),
    )


class FakeSessionStore:
    def __init__(self, session: SessionState | None = None) -> None:
        self._session = session
        self.update_calls: list[tuple[str, dict[str, object]]] = []
        self.created = False
        self._lock = threading.RLock()

    def create_session(self) -> SessionState:
        with self._lock:
            self.created = True
            self._session = build_session()
            return self._session

    def get_session(
        self,
        session_id: str,
        *,
        expected_active_run_id: str | None = None,
    ) -> SessionState:
        with self._lock:
            if self._session is None or self._session.session_id != session_id:
                raise AssertionError(f"Unexpected session lookup: {session_id}")
            if (
                expected_active_run_id is not None
                and self._session.active_run_id != expected_active_run_id
            ):
                raise SessionOwnershipError(
                    f"Session '{session_id}' is owned by run '{self._session.active_run_id}', not '{expected_active_run_id}'."
                )
            return self._session

    def update_session(
        self,
        session_id: str,
        patch: dict[str, object],
        *,
        expected_active_run_id: str | None = None,
    ) -> SessionState:
        with self._lock:
            session = self.get_session(session_id, expected_active_run_id=expected_active_run_id)
            self.update_calls.append((session_id, dict(patch)))
            payload = session.model_dump(mode="python")
            payload.update(patch)
            payload["updated_at"] = datetime.now(UTC)
            self._session = SessionState.model_validate(payload)
            return self._session


class RecordingIngestionService:
    def __init__(self, parsed_cv: ParsedDocument, job_description: ParsedDocument) -> None:
        self.parsed_cv = parsed_cv
        self.job_description = job_description
        self.calls: list[tuple[str, object]] = []

    def ingest_cv(
        self,
        file_path: str | Path,
        session_id: str,
        *,
        run_id: str | None = None,
    ) -> ParsedDocument:
        self.calls.append(("ingest_cv", file_path))
        return self.parsed_cv

    def ingest_job_description(
        self,
        file_path: str | Path,
        session_id: str,
        *,
        run_id: str | None = None,
    ) -> ParsedDocument:
        self.calls.append(("ingest_job_description", file_path))
        return self.job_description

    def ingest_job_description_text(
        self,
        job_description_text: str,
        session_id: str,
        *,
        run_id: str | None = None,
    ) -> ParsedDocument:
        self.calls.append(("ingest_job_description_text", job_description_text))
        return self.job_description


class FailingIngestionServiceAfterSessionUpdate:
    def __init__(self, session_store: FakeSessionStore) -> None:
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
        return build_job_description()

    def ingest_job_description_text(
        self,
        job_description_text: str,
        session_id: str,
        *,
        run_id: str | None = None,
    ) -> ParsedDocument:
        return build_job_description()


class RecordingProfileExtractionService:
    def __init__(self, profile: CandidateProfile) -> None:
        self.profile = profile
        self.calls = 0

    def extract_profile(
        self,
        parsed_document: ParsedDocument,
        session_id: str,
        *,
        run_id: str | None = None,
    ) -> CandidateProfile:
        self.calls += 1
        return self.profile


class FailingProfileExtractionService:
    def extract_profile(
        self,
        parsed_document: ParsedDocument,
        session_id: str,
        *,
        run_id: str | None = None,
    ) -> CandidateProfile:
        raise ProfileExtractionServiceError("Profile extraction broke.")


class RecordingATSAuditService:
    def __init__(self, result: ATSAuditResult) -> None:
        self.result = result
        self.calls = 0

    def run_ats_audit(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        session_id: str,
        job_description: ParsedDocument | None = None,
        run_id: str | None = None,
    ) -> ATSAuditResult:
        self.calls += 1
        return self.result


class RecordingMatchAnalysisService:
    def __init__(self, result: MatchAnalysisResult) -> None:
        self.result = result
        self.calls = 0

    def run_match_analysis(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        job_description: ParsedDocument,
        session_id: str,
        run_id: str | None = None,
    ) -> MatchAnalysisResult:
        self.calls += 1
        return self.result


class TimedATSAuditService(RecordingATSAuditService):
    def __init__(self, result: ATSAuditResult, *, delay_seconds: float = 0.2) -> None:
        super().__init__(result)
        self.delay_seconds = delay_seconds
        self.start_time: float | None = None
        self.end_time: float | None = None

    def run_ats_audit(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        session_id: str,
        job_description: ParsedDocument | None = None,
        run_id: str | None = None,
    ) -> ATSAuditResult:
        self.start_time = time.perf_counter()
        time.sleep(self.delay_seconds)
        result = super().run_ats_audit(
            candidate_profile,
            parsed_document,
            session_id,
            job_description=job_description,
            run_id=run_id,
        )
        self.end_time = time.perf_counter()
        return result


class TimedMatchAnalysisService(RecordingMatchAnalysisService):
    def __init__(self, result: MatchAnalysisResult) -> None:
        super().__init__(result)
        self.start_time: float | None = None

    def run_match_analysis(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        job_description: ParsedDocument,
        session_id: str,
        run_id: str | None = None,
    ) -> MatchAnalysisResult:
        self.start_time = time.perf_counter()
        return super().run_match_analysis(
            candidate_profile,
            parsed_document,
            job_description,
            session_id,
            run_id=run_id,
        )


class RecordingCVRewriteService:
    def __init__(self, result: CVRewriteResult) -> None:
        self.result = result
        self.calls: list[str | None] = []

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
        self.calls.append(revision_feedback)
        return self.result, GroundingReviewResult(verdict="pass", summary="ok", issues=[])


class TimedCVRewriteService(RecordingCVRewriteService):
    def __init__(self, result: CVRewriteResult, *, delay_seconds: float = 0.2) -> None:
        super().__init__(result)
        self.delay_seconds = delay_seconds
        self.start_time: float | None = None
        self.end_time: float | None = None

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
        self.start_time = time.perf_counter()
        time.sleep(self.delay_seconds)
        result = super().rewrite_cv(
            candidate_profile,
            parsed_document,
            ats_audit,
            match_result,
            session_id,
            job_description=job_description,
            revision_feedback=revision_feedback,
            run_id=run_id,
        )
        self.end_time = time.perf_counter()
        return result


class RetryFailingCVRewriteService(RecordingCVRewriteService):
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
        self.calls.append(revision_feedback)
        if revision_feedback is not None:
            raise RuntimeError("CV rewrite retry exploded.")
        return self.result, GroundingReviewResult(verdict="pass", summary="ok", issues=[])


class GroundingBlockedCVRewriteService:
    def __init__(self, session_store: FakeSessionStore) -> None:
        self._session_store = session_store
        self.calls = 0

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
        self.calls += 1
        review = GroundingReviewResult(
            verdict="warn",
            summary="The draft still contains ambiguous scope.",
            issues=[
                GroundingIssue(
                    field="sections[0].items[0].rewrite.rewritten_text",
                    category="unsupported_claim",
                    severity="medium",
                    offending_text="unsupported scope",
                    reason="The rewritten text remains too assertive for the source evidence.",
                )
            ],
        )
        self._session_store.update_session(
            session_id,
            {
                "cv_rewrite_path": "blocked_cv_rewrite.json",
                "cv_rewrite_grounding_review_path": "blocked_cv_rewrite_review.json",
            },
            expected_active_run_id=run_id,
        )
        return build_cv_rewrite(), review


class GroundingBlockedCoverLetterService:
    def __init__(self, session_store: FakeSessionStore) -> None:
        self._session_store = session_store
        self.calls = 0

    def generate_cover_letters(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        session_id: str,
        job_description: ParsedDocument | None = None,
        requested_tones: Sequence[CoverLetterTone] | None = None,
        revision_feedback: str | None = None,
        run_id: str | None = None,
    ) -> tuple[CoverLetterResult, GroundingReviewResult]:
        self.calls += 1
        review = GroundingReviewResult(
            verdict="warn",
            summary="The draft still overstates direct experimentation work.",
            issues=[
                GroundingIssue(
                    field="letters[0].content",
                    category="unsupported_claim",
                    severity="medium",
                    offending_text="direct experimentation work",
                    reason="The draft remains more assertive than the parsed CV evidence.",
                )
            ],
        )
        self._session_store.update_session(
            session_id,
            {
                "cover_letter_path": "blocked_cover_letter.json",
                "cover_letter_grounding_review_path": "blocked_cover_letter_review.json",
            },
            expected_active_run_id=run_id,
        )
        return build_cover_letter(), review


class RecordingCoverLetterService:
    def __init__(self, result: CoverLetterResult) -> None:
        self.result = result
        self.calls: list[Sequence[CoverLetterTone] | None] = []
        self.revision_feedbacks: list[str | None] = []

    def generate_cover_letters(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        session_id: str,
        job_description: ParsedDocument | None = None,
        requested_tones: Sequence[CoverLetterTone] | None = None,
        revision_feedback: str | None = None,
        run_id: str | None = None,
    ) -> tuple[CoverLetterResult, GroundingReviewResult]:
        self.calls.append(tuple(requested_tones) if requested_tones is not None else None)
        self.revision_feedbacks.append(revision_feedback)
        return self.result, GroundingReviewResult(verdict="pass", summary="ok", issues=[])


class TimedCoverLetterService(RecordingCoverLetterService):
    def __init__(self, result: CoverLetterResult) -> None:
        super().__init__(result)
        self.start_time: float | None = None

    def generate_cover_letters(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        session_id: str,
        job_description: ParsedDocument | None = None,
        requested_tones: Sequence[CoverLetterTone] | None = None,
        revision_feedback: str | None = None,
        run_id: str | None = None,
    ) -> tuple[CoverLetterResult, GroundingReviewResult]:
        self.start_time = time.perf_counter()
        return super().generate_cover_letters(
            candidate_profile,
            parsed_document,
            match_result,
            session_id,
            job_description=job_description,
            requested_tones=requested_tones,
            revision_feedback=revision_feedback,
            run_id=run_id,
        )


class RetryFailingCoverLetterService(RecordingCoverLetterService):
    def generate_cover_letters(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        session_id: str,
        job_description: ParsedDocument | None = None,
        requested_tones: Sequence[CoverLetterTone] | None = None,
        revision_feedback: str | None = None,
        run_id: str | None = None,
    ) -> tuple[CoverLetterResult, GroundingReviewResult]:
        self.calls.append(tuple(requested_tones) if requested_tones is not None else None)
        self.revision_feedbacks.append(revision_feedback)
        if revision_feedback is not None:
            raise RuntimeError("Cover letter retry exploded.")
        return self.result, GroundingReviewResult(verdict="pass", summary="ok", issues=[])


class RecordingClaimValidationService:
    def __init__(self, result: ClaimValidationResult) -> None:
        self.result = result
        self.calls = 0
        self.interview_prep_inputs: list[InterviewPrepResult | None] = []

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
        self.calls += 1
        self.interview_prep_inputs.append(interview_prep_result)
        return self.result


class SequencedClaimValidationService:
    def __init__(self, results: Sequence[ClaimValidationResult]) -> None:
        self._results = list(results)
        self.calls = 0
        self.interview_prep_inputs: list[InterviewPrepResult | None] = []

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
        self.calls += 1
        self.interview_prep_inputs.append(interview_prep_result)
        return self._results.pop(0)


class MalformedCoverLetterClaimValidationService:
    def __init__(self) -> None:
        self.calls = 0
        self.cover_letter_inputs: list[CoverLetterResult | None] = []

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
        self.calls += 1
        self.cover_letter_inputs.append(cover_letter_result)
        if cover_letter_result is not None:
            raise ClaimValidationArtifactReviewError(
                "Claim validation returned findings that could not be anchored to the provided cover letter artifact text.",
                artifact_keys=("cover_letter",),
            )
        return build_claim_validation_result()


class FailingClaimValidationService:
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
        raise ClaimValidationServiceError("Claim validation unavailable.")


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


class RecordingInterviewPrepService:
    def __init__(self, result: InterviewPrepResult) -> None:
        self.result = result
        self.calls = 0
        self.revision_feedbacks: list[str | None] = []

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
        self.calls += 1
        self.revision_feedbacks.append(revision_feedback)
        return self.result


class StaticWorkspaceSnapshotLoader:
    def __init__(self, snapshot: ReviewWorkspaceSnapshot) -> None:
        self.snapshot = snapshot
        self.calls: list[tuple[str, str]] = []

    def load_snapshot(self, session_id: str, run_id: str) -> ReviewWorkspaceSnapshot:
        self.calls.append((session_id, run_id))
        return self.snapshot


class PersistingRerunCoverLetterService(RecordingCoverLetterService):
    def __init__(
        self, session_store: SessionPersistenceProtocol, result: CoverLetterResult
    ) -> None:
        super().__init__(result)
        self._session_store = session_store

    def generate_cover_letters(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        session_id: str,
        job_description: ParsedDocument | None = None,
        requested_tones: Sequence[CoverLetterTone] | None = None,
        revision_feedback: str | None = None,
        run_id: str | None = None,
    ) -> tuple[CoverLetterResult, GroundingReviewResult]:
        result, review = super().generate_cover_letters(
            candidate_profile,
            parsed_document,
            match_result,
            session_id,
            job_description=job_description,
            requested_tones=requested_tones,
            revision_feedback=revision_feedback,
            run_id=run_id,
        )
        self._session_store.update_session(
            session_id,
            {
                "cover_letter_path": f"rerun/{run_id}/cover-letter.json",
                "cover_letter_grounding_review_path": (
                    f"rerun/{run_id}/cover-letter-grounding-review.json"
                ),
            },
            expected_active_run_id=run_id,
        )
        return result, review


class PersistingRerunInterviewPrepService(RecordingInterviewPrepService):
    def __init__(
        self, session_store: SessionPersistenceProtocol, result: InterviewPrepResult
    ) -> None:
        super().__init__(result)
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
        result = super().generate_interview_prep(
            candidate_profile,
            parsed_document,
            match_result,
            session_id,
            job_description=job_description,
            revision_feedback=revision_feedback,
            run_id=run_id,
        )
        self._session_store.update_session(
            session_id,
            {"interview_prep_path": f"rerun/{run_id}/interview-prep.json"},
            expected_active_run_id=run_id,
        )
        return result


class PersistingRerunClaimValidationService(RecordingClaimValidationService):
    def __init__(
        self, session_store: SessionPersistenceProtocol, result: ClaimValidationResult
    ) -> None:
        super().__init__(result)
        self._session_store = session_store
        self.cover_letter_inputs: list[CoverLetterResult | None] = []
        self.cv_rewrite_inputs: list[CVRewriteResult | None] = []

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
        self.cover_letter_inputs.append(cover_letter_result)
        self.cv_rewrite_inputs.append(cv_rewrite_result)
        result = super().validate_claims(
            candidate_profile,
            parsed_document,
            session_id,
            job_description=job_description,
            ats_audit_result=ats_audit_result,
            match_analysis_result=match_analysis_result,
            cover_letter_result=cover_letter_result,
            cv_rewrite_result=cv_rewrite_result,
            interview_prep_result=interview_prep_result,
            run_id=run_id,
        )
        self._session_store.update_session(
            session_id,
            {"claim_validation_path": f"rerun/{run_id}/claim-validation.json"},
            expected_active_run_id=run_id,
        )
        return result


class FailingInterviewPrepService:
    def __init__(self, message: str = "Interview prep generation failed.") -> None:
        self.message = message
        self.calls = 0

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
        self.calls += 1
        raise RuntimeError(self.message)


def build_orchestrator(
    *,
    session_store: FakeSessionStore | None = None,
    settings: AppSettings | None = None,
    profile_service: RecordingProfileExtractionService
    | FailingProfileExtractionService
    | None = None,
    claim_validation_service: RecordingClaimValidationService
    | SequencedClaimValidationService
    | MalformedCoverLetterClaimValidationService
    | FailingClaimValidationService
    | BuggyClaimValidationService
    | None = None,
) -> tuple[
    CVAssistantOrchestrator,
    FakeSessionStore,
    RecordingCoverLetterService,
    RecordingInterviewPrepService,
]:
    fake_session_store = session_store or FakeSessionStore()
    cover_letter_service = RecordingCoverLetterService(build_cover_letter())
    interview_prep_service = RecordingInterviewPrepService(build_interview_prep())
    orchestrator = CVAssistantOrchestrator(
        ingestion_service=RecordingIngestionService(build_parsed_cv(), build_job_description()),
        profile_extraction_service=(
            profile_service or RecordingProfileExtractionService(build_candidate_profile())
        ),
        ats_audit_service=RecordingATSAuditService(build_ats_audit()),
        match_analysis_service=RecordingMatchAnalysisService(build_match_analysis()),
        cv_rewrite_service=RecordingCVRewriteService(build_cv_rewrite()),
        cover_letter_service=cover_letter_service,
        claim_validation_service=(
            claim_validation_service
            or RecordingClaimValidationService(build_claim_validation_result())
        ),
        interview_prep_service=interview_prep_service,
        session_store=fake_session_store,
        settings=settings or build_settings(),
    )
    return orchestrator, fake_session_store, cover_letter_service, interview_prep_service


def test_run_full_analysis_calls_services_and_completes_session() -> None:
    claim_validation_result = build_claim_validation_result()
    claim_validation_service = RecordingClaimValidationService(claim_validation_result)
    orchestrator, session_store, cover_letter_service, interview_prep_service = build_orchestrator(
        claim_validation_service=claim_validation_service
    )

    result = orchestrator.run_full_analysis(
        cv_file_path="resume.pdf",
        job_description_text="Target analytics role with ETL needs.",
        requested_tones=("formal", "concise"),
    )

    assert session_store.created is True
    assert result.session.status == "completed"
    assert result.candidate_profile is not None
    assert result.claim_validation == claim_validation_result
    assert result.interview_prep is not None
    assert result.warnings == ()
    assert cover_letter_service.calls == [("formal", "concise")]
    assert interview_prep_service.calls == 1


def test_run_full_analysis_persists_run_manifest_and_reopens_snapshot(tmp_path: Path) -> None:
    settings = build_settings_with_data_dir(tmp_path)
    session_store = SessionStore(settings=settings)
    artifact_store = ArtifactStore(settings=settings)
    run_store = RunStore(settings=settings)
    workspace_loader = ReviewWorkspaceSnapshotLoader(
        settings=settings,
        session_store=session_store,
        run_store=run_store,
        artifact_store=artifact_store,
    )

    class PersistingIngestionService:
        def ingest_cv(
            self,
            file_path: str | Path,
            session_id: str,
            *,
            run_id: str | None = None,
        ) -> ParsedDocument:
            document = build_parsed_cv()
            path = artifact_store.save_json_artifact(
                session_id,
                "parsed_document",
                document,
                run_id=run_id,
            )
            session_store.update_session(
                session_id,
                {
                    "uploaded_cv_path": str(
                        Path("data") / "uploads" / session_id / str(run_id) / "resume.pdf"
                    ),
                    "parsed_document_path": str(path),
                },
                expected_active_run_id=run_id,
            )
            return document

        def ingest_job_description_text(
            self,
            job_description_text: str,
            session_id: str,
            *,
            run_id: str | None = None,
        ) -> ParsedDocument:
            document = build_job_description()
            path = artifact_store.save_json_artifact(
                session_id,
                "parsed_job_description",
                document,
                run_id=run_id,
            )
            session_store.update_session(
                session_id,
                {
                    "job_description_text": job_description_text,
                    "parsed_job_description_path": str(path),
                },
                expected_active_run_id=run_id,
            )
            return document

        def ingest_job_description(
            self,
            file_path: str | Path,
            session_id: str,
            *,
            run_id: str | None = None,
        ) -> ParsedDocument:
            return self.ingest_job_description_text("Role context", session_id, run_id=run_id)

    class PersistingProfileExtractionService:
        def extract_profile(
            self,
            parsed_document: ParsedDocument,
            session_id: str,
            *,
            run_id: str | None = None,
        ) -> CandidateProfile:
            profile = build_candidate_profile()
            path = artifact_store.save_json_artifact(
                session_id,
                "candidate_profile",
                profile,
                run_id=run_id,
            )
            session_store.update_session(
                session_id,
                {"candidate_profile_path": str(path)},
                expected_active_run_id=run_id,
            )
            return profile

    class PersistingATSAuditService:
        def run_ats_audit(
            self,
            candidate_profile: CandidateProfile,
            parsed_document: ParsedDocument,
            session_id: str,
            job_description: ParsedDocument | None = None,
            run_id: str | None = None,
        ) -> ATSAuditResult:
            ats_audit = build_ats_audit()
            path = artifact_store.save_json_artifact(
                session_id,
                "ats_audit",
                ats_audit,
                run_id=run_id,
            )
            session_store.update_session(
                session_id,
                {"ats_audit_path": str(path)},
                expected_active_run_id=run_id,
            )
            return ats_audit

    class PersistingMatchAnalysisService:
        def run_match_analysis(
            self,
            candidate_profile: CandidateProfile,
            parsed_document: ParsedDocument,
            job_description: ParsedDocument,
            session_id: str,
            run_id: str | None = None,
        ) -> MatchAnalysisResult:
            match_analysis = build_match_analysis()
            path = artifact_store.save_json_artifact(
                session_id,
                "match_analysis",
                match_analysis,
                run_id=run_id,
            )
            session_store.update_session(
                session_id,
                {"match_analysis_path": str(path)},
                expected_active_run_id=run_id,
            )
            return match_analysis

    class PersistingCVRewriteService:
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
            cv_rewrite = build_cv_rewrite()
            grounding_review = GroundingReviewResult(verdict="pass", summary="ok", issues=[])
            rewrite_path = artifact_store.save_json_artifact(
                session_id,
                "cv_rewrite",
                cv_rewrite,
                run_id=run_id,
            )
            review_path = artifact_store.save_json_artifact(
                session_id,
                "cv_rewrite_grounding_review",
                grounding_review,
                run_id=run_id,
            )
            session_store.update_session(
                session_id,
                {
                    "cv_rewrite_path": str(rewrite_path),
                    "cv_rewrite_grounding_review_path": str(review_path),
                },
                expected_active_run_id=run_id,
            )
            return cv_rewrite, grounding_review

    class PersistingCoverLetterService:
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
            cover_letter = build_cover_letter()
            grounding_review = GroundingReviewResult(verdict="pass", summary="ok", issues=[])
            cover_path = artifact_store.save_json_artifact(
                session_id,
                "cover_letter",
                cover_letter,
                run_id=run_id,
            )
            review_path = artifact_store.save_json_artifact(
                session_id,
                "cover_letter_grounding_review",
                grounding_review,
                run_id=run_id,
            )
            session_store.update_session(
                session_id,
                {
                    "cover_letter_path": str(cover_path),
                    "cover_letter_grounding_review_path": str(review_path),
                },
                expected_active_run_id=run_id,
            )
            return cover_letter, grounding_review

    class PersistingClaimValidationService:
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
            claim_validation = build_claim_validation_result()
            path = artifact_store.save_json_artifact(
                session_id,
                "claim_validation",
                claim_validation,
                run_id=run_id,
            )
            session_store.update_session(
                session_id,
                {"claim_validation_path": str(path)},
                expected_active_run_id=run_id,
            )
            return claim_validation

    class PersistingInterviewPrepService:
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
            interview_prep = build_interview_prep()
            path = artifact_store.save_json_artifact(
                session_id,
                "interview_prep",
                interview_prep,
                run_id=run_id,
            )
            session_store.update_session(
                session_id,
                {"interview_prep_path": str(path)},
                expected_active_run_id=run_id,
            )
            return interview_prep

    orchestrator = CVAssistantOrchestrator(
        ingestion_service=PersistingIngestionService(),
        profile_extraction_service=PersistingProfileExtractionService(),
        ats_audit_service=PersistingATSAuditService(),
        match_analysis_service=PersistingMatchAnalysisService(),
        cv_rewrite_service=PersistingCVRewriteService(),
        cover_letter_service=PersistingCoverLetterService(),
        claim_validation_service=PersistingClaimValidationService(),
        interview_prep_service=PersistingInterviewPrepService(),
        session_store=session_store,
        artifact_store=artifact_store,
        run_store=run_store,
        workspace_snapshot_loader=workspace_loader,
        settings=settings,
    )

    result = orchestrator.run_full_analysis(
        cv_file_path="resume.pdf",
        job_description_text="Target analytics role with ETL needs.",
        requested_tones=("formal",),
    )
    runs = run_store.list_session_runs(result.session.session_id)
    manifest = artifact_store.load_run_manifest(result.session.session_id, runs[0].run_id)
    reopened = orchestrator.load_persisted_run_result(
        session_id=result.session.session_id,
        run_id=runs[0].run_id,
    )

    assert len(runs) == 1
    assert runs[0].flow_key == "full"
    assert manifest.status == "completed"
    assert {pointer.artifact_key for pointer in manifest.artifact_paths} >= {
        "parsed_document",
        "candidate_profile",
        "ats_audit",
        "match_analysis",
        "cv_rewrite",
        "cover_letter",
        "claim_validation",
        "interview_prep",
    }
    assert reopened.candidate_profile is not None
    assert reopened.candidate_profile.full_name == "Jane Doe"
    assert reopened.job_description is not None
    assert reopened.match_analysis is not None


def test_rerun_cover_letters_reuses_source_snapshot_and_refreshes_claim_validation() -> None:
    source_snapshot = build_workspace_snapshot(session_id="session-existing")
    existing_session = build_session("session-existing").model_copy(
        update={
            "status": "completed",
            "uploaded_cv_path": "uploads/resume.pdf",
            "job_description_text": "Current role text",
            "parsed_document_path": "latest/parsed-document.json",
            "parsed_job_description_path": "latest/parsed-job-description.json",
            "candidate_profile_path": "latest/candidate-profile.json",
            "ats_audit_path": "latest/ats-audit.json",
            "match_analysis_path": "latest/match-analysis.json",
            "cv_rewrite_path": "latest/cv-rewrite.json",
            "cv_rewrite_grounding_review_path": "latest/cv-rewrite-review.json",
            "cover_letter_path": "latest/cover-letter.json",
            "cover_letter_grounding_review_path": "latest/cover-letter-review.json",
            "claim_validation_path": "latest/claim-validation.json",
            "interview_prep_path": "latest/interview-prep.json",
        }
    )
    session_store = FakeSessionStore(existing_session)
    workspace_loader = StaticWorkspaceSnapshotLoader(source_snapshot)
    cover_letter_service = PersistingRerunCoverLetterService(session_store, build_cover_letter())
    claim_validation_service = PersistingRerunClaimValidationService(
        session_store,
        build_claim_validation_result(),
    )
    orchestrator = CVAssistantOrchestrator(
        cover_letter_service=cover_letter_service,
        claim_validation_service=claim_validation_service,
        session_store=session_store,
        workspace_snapshot_loader=cast(ReviewWorkspaceSnapshotLoader, workspace_loader),
        settings=build_settings(retries=1),
    )

    result = orchestrator.rerun_cover_letters(
        session_id=existing_session.session_id,
        source_run_id=source_snapshot.run.run_id,
        requested_tones=("formal",),
    )

    completed_session = session_store.get_session(existing_session.session_id)
    assert workspace_loader.calls == [(existing_session.session_id, source_snapshot.run.run_id)]
    assert result.session.status == "completed"
    assert cover_letter_service.calls == [("formal",)]
    assert claim_validation_service.cover_letter_inputs == [result.cover_letter]
    assert claim_validation_service.cv_rewrite_inputs == [source_snapshot.cv_rewrite]
    assert completed_session.cover_letter_path is not None
    assert completed_session.cover_letter_path.startswith("rerun/")
    assert completed_session.cv_rewrite_path == "source/cv-rewrite.json"
    assert completed_session.interview_prep_path == "source/interview-prep.json"
    assert completed_session.claim_validation_path is not None
    assert completed_session.claim_validation_path.startswith("rerun/")
    assert completed_session.uploaded_cv_path == "uploads/resume.pdf"


def test_rerun_cv_rewrite_failure_preserves_previous_completed_outputs() -> None:
    source_snapshot = build_workspace_snapshot(session_id="session-existing")
    existing_session = build_session("session-existing").model_copy(
        update={
            "status": "completed",
            "uploaded_cv_path": "uploads/resume.pdf",
            "job_description_text": "Current role text",
            "parsed_document_path": "latest/parsed-document.json",
            "parsed_job_description_path": "latest/parsed-job-description.json",
            "candidate_profile_path": "latest/candidate-profile.json",
            "ats_audit_path": "latest/ats-audit.json",
            "match_analysis_path": "latest/match-analysis.json",
            "cv_rewrite_path": "latest/cv-rewrite.json",
            "cv_rewrite_grounding_review_path": "latest/cv-rewrite-review.json",
            "cover_letter_path": "latest/cover-letter.json",
            "cover_letter_grounding_review_path": "latest/cover-letter-review.json",
            "claim_validation_path": "latest/claim-validation.json",
            "interview_prep_path": "latest/interview-prep.json",
        }
    )
    session_store = FakeSessionStore(existing_session)
    workspace_loader = StaticWorkspaceSnapshotLoader(source_snapshot)

    class FailingRerunCVRewriteService:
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
            raise RuntimeError("rewrite rerun exploded")

    orchestrator = CVAssistantOrchestrator(
        cv_rewrite_service=FailingRerunCVRewriteService(),
        session_store=session_store,
        workspace_snapshot_loader=cast(ReviewWorkspaceSnapshotLoader, workspace_loader),
    )

    with pytest.raises(OrchestratorError, match="CV rewrite rerun failed"):
        orchestrator.rerun_cv_rewrite(
            session_id=existing_session.session_id,
            source_run_id=source_snapshot.run.run_id,
        )

    failed_session = session_store.get_session(existing_session.session_id)
    assert failed_session.status == "failed"
    assert failed_session.cv_rewrite_path == "latest/cv-rewrite.json"
    assert failed_session.cover_letter_path == "latest/cover-letter.json"
    assert failed_session.interview_prep_path == "latest/interview-prep.json"
    assert failed_session.uploaded_cv_path == "uploads/resume.pdf"


def test_rerun_interview_prep_does_not_retry_cover_letters_from_snapshot() -> None:
    source_snapshot = build_workspace_snapshot(session_id="session-existing")
    existing_session = build_session("session-existing").model_copy(
        update={
            "status": "completed",
            "uploaded_cv_path": "uploads/resume.pdf",
            "job_description_text": "Current role text",
            "parsed_document_path": "latest/parsed-document.json",
            "parsed_job_description_path": "latest/parsed-job-description.json",
            "candidate_profile_path": "latest/candidate-profile.json",
            "ats_audit_path": "latest/ats-audit.json",
            "match_analysis_path": "latest/match-analysis.json",
            "cv_rewrite_path": "latest/cv-rewrite.json",
            "cv_rewrite_grounding_review_path": "latest/cv-rewrite-review.json",
            "cover_letter_path": "latest/cover-letter.json",
            "cover_letter_grounding_review_path": "latest/cover-letter-review.json",
            "claim_validation_path": "latest/claim-validation.json",
            "interview_prep_path": "latest/interview-prep.json",
        }
    )
    session_store = FakeSessionStore(existing_session)
    workspace_loader = StaticWorkspaceSnapshotLoader(source_snapshot)
    cover_letter_service = RecordingCoverLetterService(build_cover_letter())
    interview_prep_service = PersistingRerunInterviewPrepService(
        session_store,
        build_interview_prep(),
    )

    class PersistingSequencedClaimValidationService(SequencedClaimValidationService):
        def __init__(self) -> None:
            super().__init__(
                [
                    build_claim_validation_result(
                        cover_letter_unsupported=[build_cover_letter_unsupported_finding()]
                    )
                ]
            )
            self.cover_letter_inputs: list[CoverLetterResult | None] = []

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
            self.cover_letter_inputs.append(cover_letter_result)
            result = super().validate_claims(
                candidate_profile,
                parsed_document,
                session_id,
                job_description=job_description,
                ats_audit_result=ats_audit_result,
                match_analysis_result=match_analysis_result,
                cover_letter_result=cover_letter_result,
                cv_rewrite_result=cv_rewrite_result,
                interview_prep_result=interview_prep_result,
                run_id=run_id,
            )
            session_store.update_session(
                session_id,
                {"claim_validation_path": f"rerun/{run_id}/claim-validation.json"},
                expected_active_run_id=run_id,
            )
            return result

    claim_validation_service = PersistingSequencedClaimValidationService()
    orchestrator = CVAssistantOrchestrator(
        cover_letter_service=cover_letter_service,
        claim_validation_service=claim_validation_service,
        interview_prep_service=interview_prep_service,
        session_store=session_store,
        workspace_snapshot_loader=cast(ReviewWorkspaceSnapshotLoader, workspace_loader),
        settings=build_settings(retries=1),
    )

    result = orchestrator.rerun_interview_prep(
        session_id=existing_session.session_id,
        source_run_id=source_snapshot.run.run_id,
    )

    assert result.session.status == "completed_with_warnings"
    assert interview_prep_service.calls == 1
    assert cover_letter_service.calls == []
    assert cover_letter_service.revision_feedbacks == []
    assert claim_validation_service.cover_letter_inputs == [source_snapshot.cover_letter]
    assert any("Claim validation warnings:" in warning for warning in result.warnings)


def test_rerun_cover_letters_persists_new_run_record(tmp_path: Path) -> None:
    settings = build_settings_with_data_dir(tmp_path)
    session_store = SessionStore(settings=settings)
    artifact_store = ArtifactStore(settings=settings)
    run_store = RunStore(settings=settings)
    source_snapshot = build_workspace_snapshot(session_id="session-existing")
    session = session_store.create_session().model_copy(update={"status": "completed"})
    session_store.update_session(
        session.session_id,
        {
            "status": "completed",
            "uploaded_cv_path": "uploads/resume.pdf",
            "job_description_text": "Current role text",
            "parsed_document_path": "latest/parsed-document.json",
            "parsed_job_description_path": "latest/parsed-job-description.json",
            "candidate_profile_path": "latest/candidate-profile.json",
            "ats_audit_path": "latest/ats-audit.json",
            "match_analysis_path": "latest/match-analysis.json",
            "cv_rewrite_path": "latest/cv-rewrite.json",
            "cv_rewrite_grounding_review_path": "latest/cv-rewrite-review.json",
            "cover_letter_path": "latest/cover-letter.json",
            "cover_letter_grounding_review_path": "latest/cover-letter-review.json",
            "claim_validation_path": "latest/claim-validation.json",
            "interview_prep_path": "latest/interview-prep.json",
        },
    )
    workspace_loader = StaticWorkspaceSnapshotLoader(
        source_snapshot.model_copy(
            update={
                "session": source_snapshot.session.model_copy(
                    update={"session_id": session.session_id}
                ),
                "run": source_snapshot.run.model_copy(update={"session_id": session.session_id}),
                "manifest": source_snapshot.manifest.model_copy(
                    update={"session_id": session.session_id}
                ),
            }
        )
    )
    orchestrator = CVAssistantOrchestrator(
        cover_letter_service=PersistingRerunCoverLetterService(session_store, build_cover_letter()),
        claim_validation_service=PersistingRerunClaimValidationService(
            session_store,
            build_claim_validation_result(),
        ),
        session_store=session_store,
        artifact_store=artifact_store,
        run_store=run_store,
        workspace_snapshot_loader=cast(ReviewWorkspaceSnapshotLoader, workspace_loader),
        settings=settings,
    )

    result = orchestrator.rerun_cover_letters(
        session_id=session.session_id,
        source_run_id=source_snapshot.run.run_id,
        requested_tones=("formal",),
    )
    runs = run_store.list_session_runs(session.session_id)
    manifest = artifact_store.load_run_manifest(session.session_id, runs[0].run_id)

    assert result.session.status == "completed"
    assert len(runs) == 1
    assert runs[0].flow_key == "cover_letter_rerun"
    assert manifest.flow_key == "cover_letter_rerun"
    assert manifest.status == "completed"
    assert {pointer.artifact_key for pointer in manifest.artifact_paths} >= {
        "parsed_document",
        "parsed_job_description",
        "candidate_profile",
        "match_analysis",
        "cover_letter",
        "cover_letter_grounding_review",
        "claim_validation",
    }


def test_rerun_cover_letters_failure_persists_failed_run_record(tmp_path: Path) -> None:
    settings = build_settings_with_data_dir(tmp_path)
    session_store = SessionStore(settings=settings)
    artifact_store = ArtifactStore(settings=settings)
    run_store = RunStore(settings=settings)
    source_snapshot = build_workspace_snapshot(session_id="session-existing")
    session = session_store.create_session()
    session_store.update_session(
        session.session_id,
        {
            "status": "completed",
            "cover_letter_path": "latest/cover-letter.json",
            "claim_validation_path": "latest/claim-validation.json",
        },
    )
    workspace_loader = StaticWorkspaceSnapshotLoader(
        source_snapshot.model_copy(
            update={
                "session": source_snapshot.session.model_copy(
                    update={"session_id": session.session_id}
                ),
                "run": source_snapshot.run.model_copy(update={"session_id": session.session_id}),
                "manifest": source_snapshot.manifest.model_copy(
                    update={"session_id": session.session_id}
                ),
            }
        )
    )

    class FailingCoverLetterRerunService:
        def generate_cover_letters(
            self,
            candidate_profile: CandidateProfile,
            parsed_document: ParsedDocument,
            match_result: MatchAnalysisResult,
            session_id: str,
            job_description: ParsedDocument | None = None,
            requested_tones: Sequence[CoverLetterTone] | None = None,
            revision_feedback: str | None = None,
            run_id: str | None = None,
        ) -> tuple[CoverLetterResult, GroundingReviewResult]:
            raise RuntimeError("cover-letter rerun exploded")

    orchestrator = CVAssistantOrchestrator(
        cover_letter_service=FailingCoverLetterRerunService(),
        session_store=session_store,
        artifact_store=artifact_store,
        run_store=run_store,
        workspace_snapshot_loader=cast(ReviewWorkspaceSnapshotLoader, workspace_loader),
        settings=settings,
    )

    with pytest.raises(OrchestratorError, match="Cover-letter rerun failed"):
        orchestrator.rerun_cover_letters(
            session_id=session.session_id,
            source_run_id=source_snapshot.run.run_id,
            requested_tones=("formal",),
        )
    runs = run_store.list_session_runs(session.session_id)
    manifest = artifact_store.load_run_manifest(session.session_id, runs[0].run_id)
    failed_session = session_store.get_session(session.session_id)

    assert failed_session.status == "failed"
    assert failed_session.cover_letter_path == "latest/cover-letter.json"
    assert len(runs) == 1
    assert runs[0].flow_key == "cover_letter_rerun"
    assert runs[0].status == "failed"
    assert manifest.flow_key == "cover_letter_rerun"
    assert manifest.status == "failed"
    assert manifest.error_message == "cover-letter rerun exploded"


def test_run_full_analysis_runs_ats_and_match_in_parallel() -> None:
    timed_ats_service = TimedATSAuditService(build_ats_audit(), delay_seconds=0.2)
    timed_match_service = TimedMatchAnalysisService(build_match_analysis())
    orchestrator = CVAssistantOrchestrator(
        ingestion_service=RecordingIngestionService(build_parsed_cv(), build_job_description()),
        profile_extraction_service=RecordingProfileExtractionService(build_candidate_profile()),
        ats_audit_service=timed_ats_service,
        match_analysis_service=timed_match_service,
        cv_rewrite_service=RecordingCVRewriteService(build_cv_rewrite()),
        cover_letter_service=RecordingCoverLetterService(build_cover_letter()),
        claim_validation_service=RecordingClaimValidationService(build_claim_validation_result()),
        interview_prep_service=RecordingInterviewPrepService(build_interview_prep()),
        session_store=FakeSessionStore(),
    )

    result = orchestrator.run_full_analysis(
        cv_file_path="resume.pdf",
        job_description_text="Target analytics role with ETL needs.",
    )

    assert result.session.status == "completed"
    assert timed_match_service.start_time is not None
    assert timed_ats_service.end_time is not None
    assert timed_match_service.start_time < timed_ats_service.end_time


def test_run_full_analysis_runs_cv_rewrite_and_cover_letters_in_parallel() -> None:
    timed_rewrite_service = TimedCVRewriteService(build_cv_rewrite(), delay_seconds=0.2)
    timed_cover_letter_service = TimedCoverLetterService(build_cover_letter())
    orchestrator = CVAssistantOrchestrator(
        ingestion_service=RecordingIngestionService(build_parsed_cv(), build_job_description()),
        profile_extraction_service=RecordingProfileExtractionService(build_candidate_profile()),
        ats_audit_service=RecordingATSAuditService(build_ats_audit()),
        match_analysis_service=RecordingMatchAnalysisService(build_match_analysis()),
        cv_rewrite_service=timed_rewrite_service,
        cover_letter_service=timed_cover_letter_service,
        claim_validation_service=RecordingClaimValidationService(build_claim_validation_result()),
        interview_prep_service=RecordingInterviewPrepService(build_interview_prep()),
        session_store=FakeSessionStore(),
    )

    result = orchestrator.run_full_analysis(
        cv_file_path="resume.pdf",
        job_description_text="Target analytics role with ETL needs.",
        requested_tones=("formal",),
    )

    assert result.session.status == "completed"
    assert timed_cover_letter_service.start_time is not None
    assert timed_rewrite_service.end_time is not None
    assert timed_cover_letter_service.start_time < timed_rewrite_service.end_time


def test_run_full_analysis_supports_single_cover_letter_tone() -> None:
    claim_validation_result = build_claim_validation_result()
    orchestrator, _, cover_letter_service, _ = build_orchestrator(
        claim_validation_service=RecordingClaimValidationService(claim_validation_result)
    )

    result = orchestrator.run_full_analysis(
        cv_file_path="resume.pdf",
        job_description_text="Target analytics role with ETL needs.",
        requested_tones=("formal",),
    )

    assert result.session.status == "completed"
    assert cover_letter_service.calls == [("formal",)]
    assert result.cover_letter is not None


def test_run_full_analysis_marks_session_failed_when_profile_extraction_fails() -> None:
    existing_session = build_session("session-existing")
    session_store = FakeSessionStore(existing_session)
    orchestrator, _, _, interview_prep_service = build_orchestrator(
        session_store=session_store,
        profile_service=FailingProfileExtractionService(),
    )

    with pytest.raises(OrchestratorError, match="Full analysis failed"):
        orchestrator.run_full_analysis(
            cv_file_path="resume.pdf",
            job_description_text="Target analytics role with ETL needs.",
            session_id=existing_session.session_id,
        )

    assert session_store.get_session(existing_session.session_id).status == "failed"
    assert "Profile extraction broke." in str(
        session_store.get_session(existing_session.session_id).last_error
    )
    assert interview_prep_service.calls == 0


def test_run_full_analysis_marks_session_failed_when_claim_validation_service_fails() -> None:
    existing_session = build_session("session-existing")
    session_store = FakeSessionStore(existing_session)
    orchestrator, _, _, interview_prep_service = build_orchestrator(
        session_store=session_store, claim_validation_service=FailingClaimValidationService()
    )

    with pytest.raises(OrchestratorError, match="Claim validation unavailable"):
        orchestrator.run_full_analysis(
            cv_file_path="resume.pdf",
            job_description_text="Target analytics role with ETL needs.",
            session_id=existing_session.session_id,
        )

    assert session_store.get_session(existing_session.session_id).status == "failed"
    assert "Claim validation unavailable." in str(
        session_store.get_session(existing_session.session_id).last_error
    )
    assert interview_prep_service.calls == 1


def test_full_analysis_completes_with_warnings_on_unsupported_claims() -> None:
    existing_session = build_session("session-existing")
    session_store = FakeSessionStore(existing_session)
    orchestrator, _, _, interview_prep_service = build_orchestrator(
        session_store=session_store,
        claim_validation_service=RecordingClaimValidationService(
            build_claim_validation_result(
                cv_rewrite_unsupported=[build_cv_rewrite_unsupported_finding()]
            )
        ),
    )

    result = orchestrator.run_full_analysis(
        cv_file_path="resume.pdf",
        job_description_text="Target analytics role with ETL needs.",
        session_id=existing_session.session_id,
    )

    completed_session = session_store.get_session(existing_session.session_id)
    assert result.session.status == "completed_with_warnings"
    assert completed_session.status == "completed_with_warnings"
    assert any("Claim validation warnings:" in warning for warning in result.warnings)
    assert interview_prep_service.calls == 1


def test_collect_grounding_warnings_includes_all_offending_text() -> None:
    review = GroundingReviewResult(
        verdict="warn",
        summary="Grounding issues remain.",
        issues=[
            GroundingIssue(
                field="sections[0].items[0].rewrite",
                category="unsupported_claim",
                severity="medium",
                offending_text="first",
                reason="Needs revision.",
            ),
            GroundingIssue(
                field="sections[0].items[0].rewrite",
                category="unsupported_claim",
                severity="medium",
                offending_text="second",
                reason="Needs revision.",
            ),
            GroundingIssue(
                field="sections[0].items[0].rewrite",
                category="unsupported_claim",
                severity="medium",
                offending_text="third",
                reason="Needs revision.",
            ),
            GroundingIssue(
                field="sections[0].items[0].rewrite",
                category="unsupported_claim",
                severity="medium",
                offending_text="fourth",
                reason="Needs revision.",
            ),
        ],
    )

    warnings = CVAssistantOrchestrator._collect_grounding_warnings("CV rewrite", review)

    assert warnings == [
        (
            "CV rewrite grounding review: Grounding issues remain.. Offending text: "
            "first, second, third, fourth."
        )
    ]


def test_full_analysis_retries_only_cv_rewrite_when_claim_validation_points_to_rewrite() -> None:
    existing_session = build_session("session-existing")
    session_store = FakeSessionStore(existing_session)
    rewrite_service = RecordingCVRewriteService(build_cv_rewrite())
    cover_letter_service = RecordingCoverLetterService(build_cover_letter())
    claim_validation_service = SequencedClaimValidationService(
        [
            build_claim_validation_result(
                cv_rewrite_unsupported=[build_cv_rewrite_unsupported_finding()]
            ),
            build_claim_validation_result(),
        ]
    )
    interview_prep_service = RecordingInterviewPrepService(build_interview_prep())
    orchestrator = CVAssistantOrchestrator(
        ingestion_service=RecordingIngestionService(build_parsed_cv(), build_job_description()),
        profile_extraction_service=RecordingProfileExtractionService(build_candidate_profile()),
        ats_audit_service=RecordingATSAuditService(build_ats_audit()),
        match_analysis_service=RecordingMatchAnalysisService(build_match_analysis()),
        cv_rewrite_service=rewrite_service,
        cover_letter_service=cover_letter_service,
        claim_validation_service=claim_validation_service,
        interview_prep_service=interview_prep_service,
        session_store=session_store,
        settings=build_settings(retries=1),
    )

    result = orchestrator.run_full_analysis(
        cv_file_path="resume.pdf",
        job_description_text="Target analytics role with ETL needs.",
        session_id=existing_session.session_id,
        requested_tones=("formal", "concise"),
    )

    assert result.session.status == "completed"
    assert rewrite_service.calls[0] is None
    assert len(rewrite_service.calls) == 2
    assert rewrite_service.calls[1] is not None
    assert "Corrective retry brief JSON" in str(rewrite_service.calls[1])
    assert "unsupported_claims_to_fix" in str(rewrite_service.calls[1])
    assert cover_letter_service.calls == [("formal", "concise")]
    assert cover_letter_service.revision_feedbacks == [None]
    assert claim_validation_service.calls == 2
    assert interview_prep_service.calls == 1


def test_full_analysis_retries_interview_prep_when_claim_validation_points_to_star_hint() -> None:
    existing_session = build_session("session-existing")
    session_store = FakeSessionStore(existing_session)
    rewrite_service = RecordingCVRewriteService(build_cv_rewrite())
    cover_letter_service = RecordingCoverLetterService(build_cover_letter())
    claim_validation_service = SequencedClaimValidationService(
        [
            build_claim_validation_result(
                interview_prep_unsupported=[build_interview_prep_unsupported_finding()]
            ),
            build_claim_validation_result(),
        ]
    )
    interview_prep_service = RecordingInterviewPrepService(build_interview_prep())
    orchestrator = CVAssistantOrchestrator(
        ingestion_service=RecordingIngestionService(build_parsed_cv(), build_job_description()),
        profile_extraction_service=RecordingProfileExtractionService(build_candidate_profile()),
        ats_audit_service=RecordingATSAuditService(build_ats_audit()),
        match_analysis_service=RecordingMatchAnalysisService(build_match_analysis()),
        cv_rewrite_service=rewrite_service,
        cover_letter_service=cover_letter_service,
        claim_validation_service=claim_validation_service,
        interview_prep_service=interview_prep_service,
        session_store=session_store,
        settings=build_settings(retries=1),
    )

    result = orchestrator.run_full_analysis(
        cv_file_path="resume.pdf",
        job_description_text="Target analytics role with ETL needs.",
        session_id=existing_session.session_id,
        requested_tones=("formal", "concise"),
    )

    assert result.session.status == "completed"
    assert rewrite_service.calls == [None]
    assert cover_letter_service.revision_feedbacks == [None]
    assert len(interview_prep_service.revision_feedbacks) == 2
    assert interview_prep_service.revision_feedbacks[0] is None
    assert interview_prep_service.revision_feedbacks[1] is not None
    assert "Corrective retry brief JSON" in str(interview_prep_service.revision_feedbacks[1])
    assert claim_validation_service.calls == 2


def test_full_analysis_warn_mode_returns_warnings_after_final_claim_validation_attempt() -> None:
    existing_session = build_session("session-existing")
    session_store = FakeSessionStore(existing_session)
    rewrite_service = RecordingCVRewriteService(build_cv_rewrite())
    cover_letter_service = RecordingCoverLetterService(build_risky_cover_letter())
    claim_validation_service = SequencedClaimValidationService(
        [
            build_claim_validation_result(
                cover_letter_unsupported=[build_cover_letter_unsupported_finding()]
            ),
            build_claim_validation_result(
                cover_letter_unsupported=[build_cover_letter_unsupported_finding()]
            ),
        ]
    )
    interview_prep_service = RecordingInterviewPrepService(build_interview_prep())
    orchestrator = CVAssistantOrchestrator(
        ingestion_service=RecordingIngestionService(build_parsed_cv(), build_job_description()),
        profile_extraction_service=RecordingProfileExtractionService(build_candidate_profile()),
        ats_audit_service=RecordingATSAuditService(build_ats_audit()),
        match_analysis_service=RecordingMatchAnalysisService(build_match_analysis()),
        cv_rewrite_service=rewrite_service,
        cover_letter_service=cover_letter_service,
        claim_validation_service=claim_validation_service,
        interview_prep_service=interview_prep_service,
        session_store=session_store,
        settings=build_settings(retries=1),
    )

    result = orchestrator.run_full_analysis(
        cv_file_path="resume.pdf",
        job_description_text="Target analytics role with ETL needs.",
        session_id=existing_session.session_id,
        requested_tones=("formal", "concise"),
    )

    failed_session = session_store.get_session(existing_session.session_id)
    assert result.session.status == "completed_with_warnings"
    assert failed_session.status == "completed_with_warnings"
    assert rewrite_service.calls == [None]
    assert cover_letter_service.revision_feedbacks[0] is None
    assert len(cover_letter_service.revision_feedbacks) == 2
    assert cover_letter_service.revision_feedbacks[1] is not None
    assert claim_validation_service.calls == 2
    assert interview_prep_service.calls == 1
    assert any("Claim validation warnings:" in warning for warning in result.warnings)


def test_full_analysis_completes_with_warnings_after_final_claim_validation_attempt() -> None:
    existing_session = build_session("session-existing")
    session_store = FakeSessionStore(existing_session)
    rewrite_service = RecordingCVRewriteService(build_cv_rewrite())
    cover_letter_service = RecordingCoverLetterService(build_risky_cover_letter())
    claim_validation_service = SequencedClaimValidationService(
        [
            build_claim_validation_result(
                cover_letter_unsupported=[build_cover_letter_unsupported_finding()]
            ),
            build_claim_validation_result(
                cover_letter_unsupported=[build_cover_letter_unsupported_finding()]
            ),
        ]
    )
    interview_prep_service = RecordingInterviewPrepService(build_interview_prep())
    orchestrator = CVAssistantOrchestrator(
        ingestion_service=RecordingIngestionService(build_parsed_cv(), build_job_description()),
        profile_extraction_service=RecordingProfileExtractionService(build_candidate_profile()),
        ats_audit_service=RecordingATSAuditService(build_ats_audit()),
        match_analysis_service=RecordingMatchAnalysisService(build_match_analysis()),
        cv_rewrite_service=rewrite_service,
        cover_letter_service=cover_letter_service,
        claim_validation_service=claim_validation_service,
        interview_prep_service=interview_prep_service,
        session_store=session_store,
        settings=build_settings(retries=1),
    )

    result = orchestrator.run_full_analysis(
        cv_file_path="resume.pdf",
        job_description_text="Target analytics role with ETL needs.",
        session_id=existing_session.session_id,
        requested_tones=("formal", "concise"),
    )

    completed_session = session_store.get_session(existing_session.session_id)
    assert result.session.status == "completed_with_warnings"
    assert completed_session.status == "completed_with_warnings"
    assert rewrite_service.calls == [None]
    assert len(cover_letter_service.revision_feedbacks) == 2
    assert interview_prep_service.calls == 1


def test_claim_validation_retry_feedback_adds_unchanged_output_note_on_repeated_draft() -> None:
    existing_session = build_session("session-existing")
    session_store = FakeSessionStore(existing_session)
    rewrite_service = RecordingCVRewriteService(build_cv_rewrite())
    cover_letter_service = RecordingCoverLetterService(build_risky_cover_letter())
    claim_validation_service = SequencedClaimValidationService(
        [
            build_claim_validation_result(
                cover_letter_unsupported=[build_cover_letter_unsupported_finding()]
            ),
            build_claim_validation_result(
                cover_letter_unsupported=[build_cover_letter_unsupported_finding()]
            ),
            build_claim_validation_result(
                cover_letter_unsupported=[build_cover_letter_unsupported_finding()]
            ),
        ]
    )
    interview_prep_service = RecordingInterviewPrepService(build_interview_prep())
    orchestrator = CVAssistantOrchestrator(
        ingestion_service=RecordingIngestionService(build_parsed_cv(), build_job_description()),
        profile_extraction_service=RecordingProfileExtractionService(build_candidate_profile()),
        ats_audit_service=RecordingATSAuditService(build_ats_audit()),
        match_analysis_service=RecordingMatchAnalysisService(build_match_analysis()),
        cv_rewrite_service=rewrite_service,
        cover_letter_service=cover_letter_service,
        claim_validation_service=claim_validation_service,
        interview_prep_service=interview_prep_service,
        session_store=session_store,
        settings=build_settings(retries=2),
    )

    result = orchestrator.run_full_analysis(
        cv_file_path="resume.pdf",
        job_description_text="Target analytics role with ETL needs.",
        session_id=existing_session.session_id,
        requested_tones=("formal", "concise"),
    )

    failed_session = session_store.get_session(existing_session.session_id)
    assert result.session.status == "completed_with_warnings"
    assert failed_session.status == "completed_with_warnings"
    assert len(cover_letter_service.revision_feedbacks) == 3
    assert cover_letter_service.revision_feedbacks[2] is not None
    assert "materially unchanged output" in str(cover_letter_service.revision_feedbacks[2])


def test_run_ats_only_skips_non_ats_services() -> None:
    orchestrator, _, _, interview_prep_service = build_orchestrator()

    result = orchestrator.run_ats_only(cv_file_path="resume.pdf")

    assert result.session.status == "completed"
    assert result.ats_audit is not None
    assert result.match_analysis is None
    assert result.cv_rewrite is None
    assert result.cover_letter is None
    assert result.interview_prep is None
    assert interview_prep_service.calls == 0


def test_default_orchestrator_factory_shares_runtime_dependency_graph(tmp_path: Path) -> None:
    settings = build_settings_with_data_dir(tmp_path)
    orchestrator = build_default_cv_assistant_orchestrator(settings=settings)

    ingestion_service = orchestrator._get_ingestion_service()  # pyright: ignore[reportPrivateUsage]
    profile_service = orchestrator._get_profile_extraction_service()  # pyright: ignore[reportPrivateUsage]
    ats_service = orchestrator._get_ats_audit_service()  # pyright: ignore[reportPrivateUsage]
    match_service = orchestrator._get_match_analysis_service()  # pyright: ignore[reportPrivateUsage]
    rewrite_service = orchestrator._get_cv_rewrite_service()  # pyright: ignore[reportPrivateUsage]
    cover_letter_service = orchestrator._get_cover_letter_service()  # pyright: ignore[reportPrivateUsage]
    claim_service = orchestrator._get_claim_validation_service()  # pyright: ignore[reportPrivateUsage]
    interview_service = orchestrator._get_interview_prep_service()  # pyright: ignore[reportPrivateUsage]
    session_store = orchestrator._get_session_store()  # pyright: ignore[reportPrivateUsage]

    expected_upload_root = tmp_path / "data" / "uploads"
    expected_artifact_root = tmp_path / "data" / "artifacts"
    ingestion_artifact_store = cast(Any, ingestion_service)._artifact_store
    profile_artifact_store = cast(Any, profile_service)._artifact_store
    ats_artifact_store = cast(Any, ats_service)._artifact_store
    match_artifact_store = cast(Any, match_service)._artifact_store
    rewrite_artifact_store = cast(Any, rewrite_service)._artifact_store
    cover_letter_artifact_store = cast(Any, cover_letter_service)._artifact_store
    claim_artifact_store = cast(Any, claim_service)._artifact_store
    interview_artifact_store = cast(Any, interview_service)._artifact_store
    shared_grounding_review = cast(Any, rewrite_service)._grounding_review_service

    assert ingestion_artifact_store._uploads_root == expected_upload_root
    assert profile_artifact_store._artifacts_root == expected_artifact_root
    assert ats_artifact_store._artifacts_root == expected_artifact_root
    assert match_artifact_store._artifacts_root == expected_artifact_root
    assert rewrite_artifact_store._artifacts_root == expected_artifact_root
    assert cover_letter_artifact_store._artifacts_root == expected_artifact_root
    assert claim_artifact_store._artifacts_root == expected_artifact_root
    assert interview_artifact_store._artifacts_root == expected_artifact_root
    assert isinstance(session_store, SessionStore)
    assert isinstance(profile_artifact_store, ArtifactStore)
    assert ingestion_artifact_store is profile_artifact_store
    assert profile_artifact_store is ats_artifact_store
    assert ats_artifact_store is match_artifact_store
    assert match_artifact_store is rewrite_artifact_store
    assert rewrite_artifact_store is cover_letter_artifact_store
    assert cover_letter_artifact_store is claim_artifact_store
    assert claim_artifact_store is interview_artifact_store
    assert cast(Any, ingestion_service)._session_store is session_store
    assert cast(Any, profile_service)._session_store is session_store
    assert cast(Any, ats_service)._session_store is session_store
    assert cast(Any, match_service)._session_store is session_store
    assert cast(Any, rewrite_service)._session_store is session_store
    assert cast(Any, cover_letter_service)._session_store is session_store
    assert cast(Any, claim_service)._session_store is session_store
    assert cast(Any, interview_service)._session_store is session_store
    assert isinstance(shared_grounding_review, GroundingReviewService)
    assert shared_grounding_review is cast(Any, cover_letter_service)._grounding_review_service
    assert cast(Any, rewrite_service)._settings is settings
    assert cast(Any, cover_letter_service)._settings is settings
    assert cast(Any, claim_service)._settings is settings
    assert cast(Any, interview_service)._settings is settings


def test_run_interview_only_requires_job_description() -> None:
    orchestrator, _, _, _ = build_orchestrator()

    with pytest.raises(OrchestratorInputError, match="requires either a job description"):
        orchestrator.run_interview_only(cv_file_path="resume.pdf")


def test_run_interview_only_runs_match_and_interview_flow() -> None:
    claim_validation_service = RecordingClaimValidationService(build_claim_validation_result())
    orchestrator, _, _, interview_prep_service = build_orchestrator(
        claim_validation_service=claim_validation_service
    )

    result = orchestrator.run_interview_only(
        cv_file_path="resume.pdf",
        job_description_file_path="job-description.pdf",
    )

    assert result.session.status == "completed"
    assert result.match_analysis is not None
    assert result.claim_validation is not None
    assert result.interview_prep is not None
    assert result.ats_audit is None
    assert interview_prep_service.calls == 1
    assert claim_validation_service.interview_prep_inputs == [result.interview_prep]


def test_run_interview_only_attempts_generation_once_when_retries_is_zero() -> None:
    claim_validation_service = RecordingClaimValidationService(build_claim_validation_result())
    orchestrator, _, _, interview_prep_service = build_orchestrator(
        claim_validation_service=claim_validation_service,
        settings=build_settings(retries=0),
    )

    result = orchestrator.run_interview_only(
        cv_file_path="resume.pdf",
        job_description_file_path="job-description.pdf",
    )

    assert result.interview_prep is not None
    assert interview_prep_service.calls == 1


def test_run_interview_only_fails_when_interview_prep_generation_fails() -> None:
    existing_session = build_session("session-existing")
    session_store = FakeSessionStore(existing_session)
    failing_interview_service = FailingInterviewPrepService("Interview prep exploded.")
    orchestrator = CVAssistantOrchestrator(
        ingestion_service=RecordingIngestionService(build_parsed_cv(), build_job_description()),
        profile_extraction_service=RecordingProfileExtractionService(build_candidate_profile()),
        match_analysis_service=RecordingMatchAnalysisService(build_match_analysis()),
        claim_validation_service=RecordingClaimValidationService(build_claim_validation_result()),
        interview_prep_service=failing_interview_service,
        session_store=session_store,
    )

    with pytest.raises(OrchestratorError, match="Interview-only analysis failed"):
        orchestrator.run_interview_only(
            cv_file_path="resume.pdf",
            job_description_file_path="job-description.pdf",
            session_id=existing_session.session_id,
        )

    failed_session = session_store.get_session(existing_session.session_id)
    assert failed_session.status == "failed"
    assert "Interview prep exploded." in str(failed_session.last_error)
    assert failing_interview_service.calls == 1


def test_run_cover_letter_only_requires_job_description() -> None:
    orchestrator, _, _, _ = build_orchestrator()

    with pytest.raises(OrchestratorInputError, match="requires either a job description"):
        orchestrator.run_cover_letter_only(cv_file_path="resume.pdf")


def test_run_cover_letter_only_runs_match_and_cover_letter_flow() -> None:
    claim_validation_service = RecordingClaimValidationService(build_claim_validation_result())
    orchestrator, _, cover_letter_service, interview_prep_service = build_orchestrator(
        claim_validation_service=claim_validation_service
    )

    result = orchestrator.run_cover_letter_only(
        cv_file_path="resume.pdf",
        job_description_file_path="job-description.pdf",
        requested_tones=("formal", "concise"),
    )

    assert result.session.status == "completed"
    assert result.match_analysis is not None
    assert result.cover_letter is not None
    assert result.claim_validation is not None
    assert result.ats_audit is None
    assert result.interview_prep is None
    assert cover_letter_service.calls == [("formal", "concise")]
    assert interview_prep_service.calls == 0


def test_run_cover_letter_only_completes_with_warnings_when_cover_letter_claims_remain() -> None:
    existing_session = build_session("session-existing")
    session_store = FakeSessionStore(existing_session)
    claim_validation_service = SequencedClaimValidationService(
        [
            build_claim_validation_result(
                cover_letter_unsupported=[build_cover_letter_unsupported_finding()]
            ),
            build_claim_validation_result(
                cover_letter_unsupported=[build_cover_letter_unsupported_finding()]
            ),
        ]
    )
    orchestrator, _, cover_letter_service, interview_prep_service = build_orchestrator(
        session_store=session_store,
        claim_validation_service=claim_validation_service,
        settings=build_settings(retries=1),
    )

    result = orchestrator.run_cover_letter_only(
        cv_file_path="resume.pdf",
        job_description_file_path="job-description.pdf",
        session_id=existing_session.session_id,
        requested_tones=("formal",),
    )

    assert result.session.status == "completed_with_warnings"
    assert result.claim_validation is not None
    assert len(cover_letter_service.revision_feedbacks) == 2
    assert cover_letter_service.revision_feedbacks[0] is None
    assert cover_letter_service.revision_feedbacks[1] is not None
    assert any("Claim validation warnings:" in warning for warning in result.warnings)
    assert interview_prep_service.calls == 0


def test_run_ats_only_rejects_conflicting_job_description_inputs() -> None:
    orchestrator, _, _, _ = build_orchestrator()

    with pytest.raises(OrchestratorInputError, match="Provide either job description text"):
        orchestrator.run_ats_only(
            cv_file_path="resume.pdf",
            job_description_text="text",
            job_description_file_path="job-description.pdf",
        )


def test_run_ats_only_does_not_construct_unused_match_analysis_service(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken_match_service() -> None:
        raise AssertionError("Match analysis service should stay unconstructed for ATS-only runs.")

    monkeypatch.setattr(
        "ai_cv_assistant.orchestrators.cv_assistant_orchestrator.MatchAnalysisService",
        broken_match_service,
    )
    orchestrator = CVAssistantOrchestrator(
        ingestion_service=RecordingIngestionService(build_parsed_cv(), build_job_description()),
        profile_extraction_service=RecordingProfileExtractionService(build_candidate_profile()),
        ats_audit_service=RecordingATSAuditService(build_ats_audit()),
        session_store=FakeSessionStore(),
    )

    result = orchestrator.run_ats_only(cv_file_path="resume.pdf")

    assert result.ats_audit is not None


def test_run_full_analysis_restores_previous_inputs_when_ingestion_fails_after_update() -> None:
    existing_session = build_session("session-existing").model_copy(
        update={
            "status": "completed",
            "uploaded_cv_path": "old-cv.pdf",
            "parsed_document_path": "old-parsed-document.json",
            "job_description_text": "old job description",
            "parsed_job_description_path": "old-job-description.json",
            "candidate_profile_path": "old-candidate-profile.json",
        }
    )
    session_store = FakeSessionStore(existing_session)
    orchestrator = CVAssistantOrchestrator(
        ingestion_service=FailingIngestionServiceAfterSessionUpdate(session_store),
        profile_extraction_service=RecordingProfileExtractionService(build_candidate_profile()),
        ats_audit_service=RecordingATSAuditService(build_ats_audit()),
        match_analysis_service=RecordingMatchAnalysisService(build_match_analysis()),
        cv_rewrite_service=RecordingCVRewriteService(build_cv_rewrite()),
        cover_letter_service=RecordingCoverLetterService(build_cover_letter()),
        claim_validation_service=RecordingClaimValidationService(build_claim_validation_result()),
        interview_prep_service=RecordingInterviewPrepService(build_interview_prep()),
        session_store=session_store,
    )

    with pytest.raises(OrchestratorError, match="Full analysis failed"):
        orchestrator.run_full_analysis(
            cv_file_path="resume.pdf",
            job_description_text="new job description",
            session_id=existing_session.session_id,
        )

    failed_session = session_store.get_session(existing_session.session_id)
    assert failed_session.status == "failed"
    assert failed_session.uploaded_cv_path == "old-cv.pdf"
    assert failed_session.parsed_document_path == "old-parsed-document.json"
    assert failed_session.job_description_text == "old job description"
    assert failed_session.parsed_job_description_path == "old-job-description.json"
    assert failed_session.candidate_profile_path == "old-candidate-profile.json"


def test_run_full_analysis_preserves_blocked_rewrite_review_without_promoting_blocked_artifact() -> (
    None
):
    existing_session = build_session("session-existing")
    session_store = FakeSessionStore(existing_session)
    rewrite_service = GroundingBlockedCVRewriteService(session_store)
    orchestrator = CVAssistantOrchestrator(
        ingestion_service=RecordingIngestionService(build_parsed_cv(), build_job_description()),
        profile_extraction_service=RecordingProfileExtractionService(build_candidate_profile()),
        ats_audit_service=RecordingATSAuditService(build_ats_audit()),
        match_analysis_service=RecordingMatchAnalysisService(build_match_analysis()),
        cv_rewrite_service=rewrite_service,
        cover_letter_service=RecordingCoverLetterService(build_cover_letter()),
        claim_validation_service=RecordingClaimValidationService(build_claim_validation_result()),
        interview_prep_service=RecordingInterviewPrepService(build_interview_prep()),
        session_store=session_store,
    )

    result = orchestrator.run_full_analysis(
        cv_file_path="resume.pdf",
        job_description_text="Target analytics role with ETL needs.",
        session_id=existing_session.session_id,
    )

    completed_session = session_store.get_session(existing_session.session_id)
    assert result.session.status == "completed_with_warnings"
    assert result.cv_rewrite is not None
    assert completed_session.cv_rewrite_path == "blocked_cv_rewrite.json"
    assert completed_session.cv_rewrite_grounding_review_path == "blocked_cv_rewrite_review.json"
    assert any("CV rewrite grounding review:" in warning for warning in result.warnings)


def test_run_full_analysis_preserves_blocked_cover_letter_review_without_promoting_blocked_artifact() -> (
    None
):
    existing_session = build_session("session-existing")
    session_store = FakeSessionStore(existing_session)
    cover_letter_service = GroundingBlockedCoverLetterService(session_store)
    orchestrator = CVAssistantOrchestrator(
        ingestion_service=RecordingIngestionService(build_parsed_cv(), build_job_description()),
        profile_extraction_service=RecordingProfileExtractionService(build_candidate_profile()),
        ats_audit_service=RecordingATSAuditService(build_ats_audit()),
        match_analysis_service=RecordingMatchAnalysisService(build_match_analysis()),
        cv_rewrite_service=RecordingCVRewriteService(build_cv_rewrite()),
        cover_letter_service=cover_letter_service,
        claim_validation_service=RecordingClaimValidationService(build_claim_validation_result()),
        interview_prep_service=RecordingInterviewPrepService(build_interview_prep()),
        session_store=session_store,
    )

    result = orchestrator.run_full_analysis(
        cv_file_path="resume.pdf",
        job_description_text="Target analytics role with ETL needs.",
        session_id=existing_session.session_id,
    )

    completed_session = session_store.get_session(existing_session.session_id)
    assert result.session.status == "completed_with_warnings"
    assert result.cover_letter is not None
    assert completed_session.cover_letter_path == "blocked_cover_letter.json"
    assert (
        completed_session.cover_letter_grounding_review_path == "blocked_cover_letter_review.json"
    )
    assert any("Cover letter grounding review:" in warning for warning in result.warnings)


def test_full_analysis_keeps_previous_cv_rewrite_when_claim_validation_retry_fails() -> None:
    existing_session = build_session("session-existing")
    session_store = FakeSessionStore(existing_session)
    rewrite_service = RetryFailingCVRewriteService(build_cv_rewrite())
    claim_validation_service = SequencedClaimValidationService(
        [
            build_claim_validation_result(
                cv_rewrite_unsupported=[build_cv_rewrite_unsupported_finding()]
            ),
            build_claim_validation_result(
                cv_rewrite_unsupported=[build_cv_rewrite_unsupported_finding()]
            ),
        ]
    )
    orchestrator = CVAssistantOrchestrator(
        ingestion_service=RecordingIngestionService(build_parsed_cv(), build_job_description()),
        profile_extraction_service=RecordingProfileExtractionService(build_candidate_profile()),
        ats_audit_service=RecordingATSAuditService(build_ats_audit()),
        match_analysis_service=RecordingMatchAnalysisService(build_match_analysis()),
        cv_rewrite_service=rewrite_service,
        cover_letter_service=RecordingCoverLetterService(build_cover_letter()),
        claim_validation_service=claim_validation_service,
        interview_prep_service=RecordingInterviewPrepService(build_interview_prep()),
        session_store=session_store,
        settings=build_settings(retries=1),
    )

    result = orchestrator.run_full_analysis(
        cv_file_path="resume.pdf",
        job_description_text="Target analytics role with ETL needs.",
        session_id=existing_session.session_id,
    )

    assert result.session.status == "completed_with_warnings"
    assert result.cv_rewrite is not None
    assert result.cv_rewrite.sections
    assert len(rewrite_service.calls) == 2
    assert rewrite_service.calls[0] is None
    assert rewrite_service.calls[1] is not None
    assert claim_validation_service.calls == 2
    assert any("Claim validation warnings:" in warning for warning in result.warnings)


def test_full_analysis_keeps_previous_cover_letter_when_claim_validation_retry_fails() -> None:
    existing_session = build_session("session-existing")
    session_store = FakeSessionStore(existing_session)
    cover_letter_service = RetryFailingCoverLetterService(build_risky_cover_letter())
    claim_validation_service = SequencedClaimValidationService(
        [
            build_claim_validation_result(
                cover_letter_unsupported=[build_cover_letter_unsupported_finding()]
            ),
            build_claim_validation_result(
                cover_letter_unsupported=[build_cover_letter_unsupported_finding()]
            ),
        ]
    )
    orchestrator = CVAssistantOrchestrator(
        ingestion_service=RecordingIngestionService(build_parsed_cv(), build_job_description()),
        profile_extraction_service=RecordingProfileExtractionService(build_candidate_profile()),
        ats_audit_service=RecordingATSAuditService(build_ats_audit()),
        match_analysis_service=RecordingMatchAnalysisService(build_match_analysis()),
        cv_rewrite_service=RecordingCVRewriteService(build_cv_rewrite()),
        cover_letter_service=cover_letter_service,
        claim_validation_service=claim_validation_service,
        interview_prep_service=RecordingInterviewPrepService(build_interview_prep()),
        session_store=session_store,
        settings=build_settings(retries=1),
    )

    result = orchestrator.run_full_analysis(
        cv_file_path="resume.pdf",
        job_description_text="Target analytics role with ETL needs.",
        session_id=existing_session.session_id,
        requested_tones=("formal", "concise"),
    )

    completed_session = session_store.get_session(existing_session.session_id)
    assert result.session.status == "completed_with_warnings"
    assert completed_session.status == "completed_with_warnings"
    assert result.cover_letter is not None
    assert len(result.cover_letter.letters) == 2
    assert len(cover_letter_service.revision_feedbacks) == 2
    assert cover_letter_service.revision_feedbacks[0] is None
    assert cover_letter_service.revision_feedbacks[1] is not None
    assert claim_validation_service.calls == 2
    assert any("Claim validation warnings:" in warning for warning in result.warnings)


def test_run_full_analysis_does_not_downgrade_unexpected_claim_validation_errors() -> None:
    existing_session = build_session("session-existing")
    session_store = FakeSessionStore(existing_session)
    orchestrator, _, _, interview_prep_service = build_orchestrator(
        session_store=session_store,
        claim_validation_service=BuggyClaimValidationService(),
    )

    with pytest.raises(OrchestratorError, match="Full analysis failed"):
        orchestrator.run_full_analysis(
            cv_file_path="resume.pdf",
            job_description_text="Target analytics role with ETL needs.",
            session_id=existing_session.session_id,
        )

    assert session_store.get_session(existing_session.session_id).status == "failed"
    assert "Unexpected claim validation bug." in str(
        session_store.get_session(existing_session.session_id).last_error
    )
    assert interview_prep_service.calls == 1


def test_run_full_analysis_fails_on_malformed_mandatory_cover_letter_review() -> None:
    existing_session = build_session("session-existing")
    session_store = FakeSessionStore(existing_session)
    claim_validation_service = MalformedCoverLetterClaimValidationService()
    orchestrator, _, cover_letter_service, interview_prep_service = build_orchestrator(
        session_store=session_store,
        claim_validation_service=claim_validation_service,
        settings=build_settings(retries=1),
    )

    result = orchestrator.run_full_analysis(
        cv_file_path="resume.pdf",
        job_description_text="Target analytics role with ETL needs.",
        session_id=existing_session.session_id,
        requested_tones=("formal",),
    )

    completed_session = session_store.get_session(existing_session.session_id)
    assert result.session.status == "completed_with_warnings"
    assert completed_session.status == "completed_with_warnings"
    assert claim_validation_service.calls == 3
    assert len(cover_letter_service.revision_feedbacks) == 2
    assert cover_letter_service.revision_feedbacks[0] is None
    assert cover_letter_service.revision_feedbacks[1] is not None
    assert interview_prep_service.calls == 1
    assert any(
        "Claim validation could not reliably review cover letter." in warning
        for warning in result.warnings
    )


def test_run_interview_only_completes_with_warnings_when_interview_prep_claims_remain() -> None:
    existing_session = build_session("session-existing")
    session_store = FakeSessionStore(existing_session)
    claim_validation_service = SequencedClaimValidationService(
        [
            build_claim_validation_result(
                interview_prep_unsupported=[build_interview_prep_unsupported_finding()]
            ),
            build_claim_validation_result(
                interview_prep_unsupported=[build_interview_prep_unsupported_finding()]
            ),
        ]
    )
    orchestrator, _, _, interview_prep_service = build_orchestrator(
        session_store=session_store,
        claim_validation_service=claim_validation_service,
        settings=build_settings(retries=1),
    )

    result = orchestrator.run_interview_only(
        cv_file_path="resume.pdf",
        job_description_file_path="job-description.pdf",
        session_id=existing_session.session_id,
    )

    assert result.session.status == "completed_with_warnings"
    assert result.claim_validation is not None
    assert result.claim_validation.unsupported_claims == [
        (
            "Interview prep (star_hints[0].action): Configured and integrated n8n agents "
            "into client systems to handle routine tasks automatically."
        )
    ]
    assert any("Claim validation warnings:" in warning for warning in result.warnings)
    assert interview_prep_service.calls == 2
