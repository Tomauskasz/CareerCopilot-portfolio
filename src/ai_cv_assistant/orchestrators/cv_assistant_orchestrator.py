"""Application orchestrator for the CV assistant flows."""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import TypeVar
from uuid import uuid4

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.orchestrators.errors import OrchestratorError, OrchestratorInputError
from ai_cv_assistant.orchestrators.protocols import (
    ATSAuditServiceProtocol,
    ClaimValidationServiceProtocol,
    CoverLetterServiceProtocol,
    CVRewriteServiceProtocol,
    IngestionServiceProtocol,
    InterviewPrepServiceProtocol,
    MatchAnalysisServiceProtocol,
    ProfileExtractionServiceProtocol,
    SessionPersistenceProtocol,
)
from ai_cv_assistant.orchestrators.workspace_loader import ReviewWorkspaceSnapshotLoader
from ai_cv_assistant.schemas.ats import ATSAuditResult
from ai_cv_assistant.schemas.candidate import CandidateProfile
from ai_cv_assistant.schemas.cover_letter import (
    ClaimValidationArtifactReview,
    ClaimValidationFinding,
    ClaimValidationResult,
    CoverLetterResult,
    CoverLetterTone,
)
from ai_cv_assistant.schemas.document import ParsedDocument
from ai_cv_assistant.schemas.grounding import GroundingReviewResult
from ai_cv_assistant.schemas.interview import InterviewPrepResult
from ai_cv_assistant.schemas.matching import MatchAnalysisResult
from ai_cv_assistant.schemas.rewrite import CVRewriteResult
from ai_cv_assistant.schemas.session import SessionState, SessionStatus
from ai_cv_assistant.schemas.workspace import (
    ReviewWorkspaceSnapshot,
    RunArtifactPointer,
    RunManifest,
    RunSummary,
    SessionSummary,
    WorkspaceFlowKey,
    WorkspaceMetricValue,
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
from ai_cv_assistant.services.errors import ClaimValidationArtifactReviewError
from ai_cv_assistant.storage.artifact_store import ArtifactStore
from ai_cv_assistant.storage.errors import ArtifactStoreError, RunStoreError, SessionStoreError
from ai_cv_assistant.storage.run_store import RunStore
from ai_cv_assistant.storage.session_store import SessionStore

logger = logging.getLogger(__name__)

ArtifactT = TypeVar(
    "ArtifactT",
    CVRewriteResult,
    CoverLetterResult,
    InterviewPrepResult,
)
TaskResultT = TypeVar("TaskResultT")


@dataclass(slots=True, frozen=True)
class AnalysisRunResult:
    """Typed aggregate result returned by orchestration flows."""

    session: SessionState
    parsed_document: ParsedDocument | None = None
    job_description: ParsedDocument | None = None
    candidate_profile: CandidateProfile | None = None
    ats_audit: ATSAuditResult | None = None
    match_analysis: MatchAnalysisResult | None = None
    cv_rewrite: CVRewriteResult | None = None
    cv_rewrite_grounding_review: GroundingReviewResult | None = None
    cover_letter: CoverLetterResult | None = None
    cover_letter_grounding_review: GroundingReviewResult | None = None
    claim_validation: ClaimValidationResult | None = None
    interview_prep: InterviewPrepResult | None = None
    warnings: tuple[str, ...] = field(default_factory=tuple)


@dataclass(slots=True, frozen=True)
class _OptionalCVRewriteResult:
    cv_rewrite: CVRewriteResult | None
    grounding_review: GroundingReviewResult | None
    persisted: bool
    warnings: tuple[str, ...] = field(default_factory=tuple)


@dataclass(slots=True, frozen=True)
class _OptionalCoverLetterResult:
    cover_letter: CoverLetterResult | None
    grounding_review: GroundingReviewResult | None
    persisted: bool
    warnings: tuple[str, ...] = field(default_factory=tuple)


@dataclass(slots=True, frozen=True)
class _ParallelAuthoringStageResult:
    optional_cv_rewrite: _OptionalCVRewriteResult
    optional_cover_letter: _OptionalCoverLetterResult
    interview_prep: InterviewPrepResult | None
    interview_error: Exception | None


class CVAssistantOrchestrator:
    """Coordinate full and partial CV assistant flows across services."""

    MAX_PARALLEL_WORKERS = 3

    RETRY_NOTE_UNCHANGED_OUTPUT = (
        "The previous retry returned materially unchanged output for the implicated content. "
        "You must revise the affected wording instead of repeating or lightly paraphrasing it."
    )

    INPUT_FIELDS = frozenset(
        {
            "uploaded_cv_path",
            "job_description_path",
            "job_description_text",
            "parsed_document_path",
            "parsed_job_description_path",
        }
    )
    OUTPUT_FIELDS = frozenset(
        {
            "candidate_profile_path",
            "ats_audit_path",
            "match_analysis_path",
            "cv_rewrite_path",
            "cv_rewrite_grounding_review_path",
            "cover_letter_path",
            "cover_letter_grounding_review_path",
            "claim_validation_path",
            "interview_prep_path",
        }
    )
    CLEARABLE_FIELDS = INPUT_FIELDS | OUTPUT_FIELDS
    RUN_ARTIFACT_FIELDS = {
        "parsed_document_path": "parsed_document",
        "parsed_job_description_path": "parsed_job_description",
        "candidate_profile_path": "candidate_profile",
        "ats_audit_path": "ats_audit",
        "match_analysis_path": "match_analysis",
        "cv_rewrite_path": "cv_rewrite",
        "cv_rewrite_grounding_review_path": "cv_rewrite_grounding_review",
        "cover_letter_path": "cover_letter",
        "cover_letter_grounding_review_path": "cover_letter_grounding_review",
        "claim_validation_path": "claim_validation",
        "interview_prep_path": "interview_prep",
    }

    def __init__(
        self,
        ingestion_service: IngestionServiceProtocol | None = None,
        profile_extraction_service: ProfileExtractionServiceProtocol | None = None,
        ats_audit_service: ATSAuditServiceProtocol | None = None,
        match_analysis_service: MatchAnalysisServiceProtocol | None = None,
        cv_rewrite_service: CVRewriteServiceProtocol | None = None,
        cover_letter_service: CoverLetterServiceProtocol | None = None,
        claim_validation_service: ClaimValidationServiceProtocol | None = None,
        interview_prep_service: InterviewPrepServiceProtocol | None = None,
        session_store: SessionPersistenceProtocol | None = None,
        artifact_store: ArtifactStore | None = None,
        run_store: RunStore | None = None,
        workspace_snapshot_loader: ReviewWorkspaceSnapshotLoader | None = None,
        settings: AppSettings | None = None,
    ) -> None:
        self._settings = settings or AppSettings()
        self._ingestion_service = ingestion_service
        self._profile_extraction_service = profile_extraction_service
        self._ats_audit_service = ats_audit_service
        self._match_analysis_service = match_analysis_service
        self._cv_rewrite_service = cv_rewrite_service
        self._cover_letter_service = cover_letter_service
        self._claim_validation_service = claim_validation_service
        self._interview_prep_service = interview_prep_service
        self._session_store = session_store
        self._artifact_store = artifact_store
        self._run_store = run_store
        self._workspace_snapshot_loader = workspace_snapshot_loader

    def run_full_analysis(
        self,
        *,
        cv_file_path: str | Path,
        job_description_text: str | None = None,
        job_description_file_path: str | Path | None = None,
        session_id: str | None = None,
        requested_tones: tuple[CoverLetterTone, ...] | list[CoverLetterTone] | None = None,
    ) -> AnalysisRunResult:
        """Run the full MVP analysis flow for a CV and target role."""

        self._validate_job_description_inputs(
            job_description_text=job_description_text,
            job_description_file_path=job_description_file_path,
            required=True,
        )
        previous_session, session, run_id = self._start_session(session_id)
        run_started_at = session.updated_at
        preserved_fields: set[str] = set()
        ats_audit_service = self._get_ats_audit_service()
        match_analysis_service = self._get_match_analysis_service()
        run_warnings: list[str] = []
        cv_rewrite: CVRewriteResult | None = None
        cover_letter: CoverLetterResult | None = None
        cv_rewrite_grounding_review: GroundingReviewResult | None = None
        cover_letter_grounding_review: GroundingReviewResult | None = None
        cv_rewrite_persisted = False
        cover_letter_persisted = False

        try:
            logger.info("Session %s: full analysis started", session.session_id)
            parsed_document, job_description, candidate_profile = (
                self._prepare_full_analysis_inputs(
                    cv_file_path=cv_file_path,
                    job_description_text=job_description_text,
                    job_description_file_path=job_description_file_path,
                    session_id=session.session_id,
                    run_id=run_id,
                    preserved_fields=preserved_fields,
                )
            )
            ats_audit, match_analysis = self._run_parallel_ats_and_match_analysis(
                ats_audit_service=ats_audit_service,
                match_analysis_service=match_analysis_service,
                candidate_profile=candidate_profile,
                parsed_document=parsed_document,
                job_description=job_description,
                session_id=session.session_id,
                run_id=run_id,
                preserved_fields=preserved_fields,
            )
            authoring_stage = self._run_parallel_authoring_tasks(
                candidate_profile=candidate_profile,
                parsed_document=parsed_document,
                ats_audit=ats_audit,
                match_analysis=match_analysis,
                session_id=session.session_id,
                run_id=run_id,
                job_description=job_description,
                requested_tones=requested_tones,
            )

            cv_rewrite, cv_rewrite_grounding_review, cv_rewrite_persisted = (
                self._apply_optional_cv_rewrite_result(
                    authoring_stage.optional_cv_rewrite,
                    preserved_fields=preserved_fields,
                    run_warnings=run_warnings,
                    session_id=session.session_id,
                )
            )
            cover_letter, cover_letter_grounding_review, cover_letter_persisted = (
                self._apply_optional_cover_letter_result(
                    authoring_stage.optional_cover_letter,
                    preserved_fields=preserved_fields,
                    run_warnings=run_warnings,
                    session_id=session.session_id,
                )
            )
            if authoring_stage.interview_error is not None:
                raise authoring_stage.interview_error
            interview_prep = authoring_stage.interview_prep
            assert interview_prep is not None
            logger.info("Session %s: stage 8/8 complete", session.session_id)
            result = self._finalize_full_analysis_success(
                candidate_profile=candidate_profile,
                parsed_document=parsed_document,
                job_description=job_description,
                ats_audit=ats_audit,
                match_analysis=match_analysis,
                session_id=session.session_id,
                run_id=run_id,
                preserved_fields=preserved_fields,
                run_warnings=run_warnings,
                cv_rewrite=cv_rewrite,
                cv_rewrite_grounding_review=cv_rewrite_grounding_review,
                cv_rewrite_persisted=cv_rewrite_persisted,
                cover_letter=cover_letter,
                cover_letter_grounding_review=cover_letter_grounding_review,
                cover_letter_persisted=cover_letter_persisted,
                interview_prep=interview_prep,
                requested_tones=requested_tones,
            )
            self._record_completed_run(
                result,
                run_id=run_id,
                flow_key="full",
                started_at=run_started_at,
            )
            return result
        except Exception as exc:
            logger.info("Session %s: full analysis failed", session.session_id)
            self._mark_session_failed(
                session.session_id,
                exc,
                preserved_fields,
                flow_key="full",
                started_at=run_started_at,
                run_id=run_id,
                previous_session=previous_session,
            )
            raise OrchestratorError(
                f"Full analysis failed for session '{session.session_id}': {exc}"
            ) from exc

    def load_review_workspace_snapshot(
        self,
        *,
        session_id: str,
        run_id: str,
    ) -> ReviewWorkspaceSnapshot:
        """Load a typed persisted workspace snapshot for one run."""

        try:
            return self._get_workspace_snapshot_loader().load_snapshot(session_id, run_id)
        except (ArtifactStoreError, RunStoreError, SessionStoreError) as exc:
            raise OrchestratorError(
                f"Review workspace snapshot could not be loaded for run '{run_id}'."
            ) from exc

    def list_sessions(self) -> tuple[SessionSummary, ...]:
        """List persisted sessions for the workspace history UI."""

        session_store = self._get_session_store()
        if not isinstance(session_store, SessionStore):
            raise OrchestratorError("Workspace history requires a concrete SessionStore instance.")
        try:
            return tuple(session_store.list_sessions())
        except SessionStoreError as exc:
            raise OrchestratorError("Workspace session history could not be loaded.") from exc

    def list_session_runs(self, session_id: str) -> tuple[RunSummary, ...]:
        """List persisted runs for one workspace session."""

        try:
            return tuple(self._get_run_store().list_session_runs(session_id))
        except RunStoreError as exc:
            raise OrchestratorError(
                f"Workspace run history could not be loaded for session '{session_id}'."
            ) from exc

    def load_persisted_run_result(
        self,
        *,
        session_id: str,
        run_id: str,
    ) -> AnalysisRunResult:
        """Reconstruct an AnalysisRunResult from one persisted run snapshot."""

        snapshot = self.load_review_workspace_snapshot(session_id=session_id, run_id=run_id)
        return self._analysis_result_from_snapshot(snapshot)

    def rerun_cv_rewrite(
        self,
        *,
        session_id: str,
        source_run_id: str,
    ) -> AnalysisRunResult:
        """Regenerate only the CV rewrite from one persisted run snapshot."""

        previous_session, session, run_id = self._start_session(session_id)
        run_started_at = session.updated_at
        preserved_fields: set[str] = set()
        try:
            snapshot, source_session = self._load_rerun_snapshot(
                session_id=session_id,
                source_run_id=source_run_id,
            )
            if snapshot.parsed_document is None:
                raise OrchestratorInputError(
                    "CV rewrite rerun requires a persisted parsed CV for the selected run."
                )
            if snapshot.candidate_profile is None:
                raise OrchestratorInputError(
                    "CV rewrite rerun requires a persisted candidate profile for the selected run."
                )
            if snapshot.ats_audit is None:
                raise OrchestratorInputError(
                    "CV rewrite rerun requires a persisted ATS audit for the selected run."
                )
            if snapshot.match_analysis is None:
                raise OrchestratorInputError(
                    "CV rewrite rerun requires a persisted match analysis for the selected run."
                )

            logger.info("Session %s: rerun rewrite plan from run %s", session_id, source_run_id)
            cv_rewrite, cv_rewrite_grounding_review = self._get_cv_rewrite_service().rewrite_cv(
                snapshot.candidate_profile,
                snapshot.parsed_document,
                snapshot.ats_audit,
                snapshot.match_analysis,
                session_id,
                job_description=snapshot.job_description,
                run_id=run_id,
            )
            preserved_fields.update({"cv_rewrite_path", "cv_rewrite_grounding_review_path"})

            run_warnings: list[str] = self._collect_grounding_warnings(
                "CV rewrite",
                cv_rewrite_grounding_review,
            )
            (
                cv_rewrite,
                cover_letter,
                interview_prep,
                claim_validation,
                claim_validation_warnings,
            ) = self._run_claim_validation_with_retries(
                snapshot.candidate_profile,
                snapshot.parsed_document,
                snapshot.ats_audit,
                snapshot.match_analysis,
                session_id,
                cv_rewrite,
                snapshot.cover_letter,
                snapshot.interview_prep,
                run_id,
                job_description=snapshot.job_description,
                requested_tones=self._cover_letter_tones(snapshot.cover_letter),
                retryable_artifact_keys={"cv_rewrite"},
            )
            if claim_validation is not None:
                preserved_fields.add("claim_validation_path")
                run_warnings.extend(self._collect_claim_validation_warnings(claim_validation))
            run_warnings.extend(claim_validation_warnings)

            completed_session = self._finalize_session(
                session_id,
                run_id=run_id,
                status=("completed_with_warnings" if run_warnings else "completed"),
                last_error=None,
                preserved_fields=preserved_fields,
                restored_fields=self._rerun_restored_fields(
                    previous_session=previous_session,
                    source_session=source_session,
                    preserved_fields=preserved_fields,
                ),
            )
            result = AnalysisRunResult(
                session=completed_session,
                parsed_document=snapshot.parsed_document,
                job_description=snapshot.job_description,
                candidate_profile=snapshot.candidate_profile,
                ats_audit=snapshot.ats_audit,
                match_analysis=snapshot.match_analysis,
                cv_rewrite=cv_rewrite,
                cv_rewrite_grounding_review=cv_rewrite_grounding_review,
                cover_letter=cover_letter,
                cover_letter_grounding_review=snapshot.cover_letter_grounding_review,
                claim_validation=claim_validation,
                interview_prep=interview_prep,
                warnings=tuple(run_warnings),
            )
            self._record_completed_run(
                result,
                run_id=run_id,
                flow_key="cv_rewrite_rerun",
                started_at=run_started_at,
            )
            return result
        except Exception as exc:
            self._mark_session_failed(
                session_id,
                exc,
                preserved_fields,
                flow_key="cv_rewrite_rerun",
                started_at=run_started_at,
                run_id=run_id,
                previous_session=previous_session,
            )
            raise OrchestratorError(
                f"CV rewrite rerun failed for session '{session_id}': {exc}"
            ) from exc

    def rerun_cover_letters(
        self,
        *,
        session_id: str,
        source_run_id: str,
        requested_tones: tuple[CoverLetterTone, ...] | list[CoverLetterTone] | None = None,
    ) -> AnalysisRunResult:
        """Regenerate only the cover letters from one persisted run snapshot."""

        previous_session, session, run_id = self._start_session(session_id)
        run_started_at = session.updated_at
        preserved_fields: set[str] = set()
        try:
            snapshot, source_session = self._load_rerun_snapshot(
                session_id=session_id,
                source_run_id=source_run_id,
            )
            if snapshot.parsed_document is None:
                raise OrchestratorInputError(
                    "Cover-letter rerun requires a persisted parsed CV for the selected run."
                )
            if snapshot.candidate_profile is None:
                raise OrchestratorInputError(
                    "Cover-letter rerun requires a persisted candidate profile for the selected run."
                )
            if snapshot.match_analysis is None:
                raise OrchestratorInputError(
                    "Cover-letter rerun requires a persisted match analysis for the selected run."
                )
            if snapshot.job_description is None:
                raise OrchestratorInputError(
                    "Cover-letter rerun requires a persisted job description for the selected run."
                )

            selected_tones = requested_tones or self._cover_letter_tones(snapshot.cover_letter)
            logger.info("Session %s: rerun cover letters from run %s", session_id, source_run_id)
            cover_letter, cover_letter_grounding_review = (
                self._get_cover_letter_service().generate_cover_letters(
                    snapshot.candidate_profile,
                    snapshot.parsed_document,
                    snapshot.match_analysis,
                    session_id,
                    job_description=snapshot.job_description,
                    requested_tones=selected_tones,
                    run_id=run_id,
                )
            )
            preserved_fields.update({"cover_letter_path", "cover_letter_grounding_review_path"})

            run_warnings: list[str] = self._collect_grounding_warnings(
                "Cover letter",
                cover_letter_grounding_review,
            )
            (
                cv_rewrite,
                cover_letter,
                interview_prep,
                claim_validation,
                claim_validation_warnings,
            ) = self._run_claim_validation_with_retries(
                snapshot.candidate_profile,
                snapshot.parsed_document,
                snapshot.ats_audit,
                snapshot.match_analysis,
                session_id,
                snapshot.cv_rewrite,
                cover_letter,
                snapshot.interview_prep,
                run_id,
                job_description=snapshot.job_description,
                requested_tones=selected_tones,
                retryable_artifact_keys={"cover_letter"},
            )
            if claim_validation is not None:
                preserved_fields.add("claim_validation_path")
                run_warnings.extend(self._collect_claim_validation_warnings(claim_validation))
            run_warnings.extend(claim_validation_warnings)

            completed_session = self._finalize_session(
                session_id,
                run_id=run_id,
                status=("completed_with_warnings" if run_warnings else "completed"),
                last_error=None,
                preserved_fields=preserved_fields,
                restored_fields=self._rerun_restored_fields(
                    previous_session=previous_session,
                    source_session=source_session,
                    preserved_fields=preserved_fields,
                ),
            )
            result = AnalysisRunResult(
                session=completed_session,
                parsed_document=snapshot.parsed_document,
                job_description=snapshot.job_description,
                candidate_profile=snapshot.candidate_profile,
                ats_audit=snapshot.ats_audit,
                match_analysis=snapshot.match_analysis,
                cv_rewrite=cv_rewrite,
                cv_rewrite_grounding_review=snapshot.cv_rewrite_grounding_review,
                cover_letter=cover_letter,
                cover_letter_grounding_review=cover_letter_grounding_review,
                claim_validation=claim_validation,
                interview_prep=interview_prep,
                warnings=tuple(run_warnings),
            )
            self._record_completed_run(
                result,
                run_id=run_id,
                flow_key="cover_letter_rerun",
                started_at=run_started_at,
            )
            return result
        except Exception as exc:
            self._mark_session_failed(
                session_id,
                exc,
                preserved_fields,
                flow_key="cover_letter_rerun",
                started_at=run_started_at,
                run_id=run_id,
                previous_session=previous_session,
            )
            raise OrchestratorError(
                f"Cover-letter rerun failed for session '{session_id}': {exc}"
            ) from exc

    def rerun_interview_prep(
        self,
        *,
        session_id: str,
        source_run_id: str,
    ) -> AnalysisRunResult:
        """Regenerate only the interview prep from one persisted run snapshot."""

        previous_session, session, run_id = self._start_session(session_id)
        run_started_at = session.updated_at
        preserved_fields: set[str] = set()
        try:
            snapshot, source_session = self._load_rerun_snapshot(
                session_id=session_id,
                source_run_id=source_run_id,
            )
            if snapshot.parsed_document is None:
                raise OrchestratorInputError(
                    "Interview-prep rerun requires a persisted parsed CV for the selected run."
                )
            if snapshot.candidate_profile is None:
                raise OrchestratorInputError(
                    "Interview-prep rerun requires a persisted candidate profile for the selected run."
                )
            if snapshot.match_analysis is None:
                raise OrchestratorInputError(
                    "Interview-prep rerun requires a persisted match analysis for the selected run."
                )
            if snapshot.job_description is None:
                raise OrchestratorInputError(
                    "Interview-prep rerun requires a persisted job description for the selected run."
                )

            logger.info("Session %s: rerun interview prep from run %s", session_id, source_run_id)
            interview_prep = self._get_interview_prep_service().generate_interview_prep(
                snapshot.candidate_profile,
                snapshot.parsed_document,
                snapshot.match_analysis,
                session_id,
                job_description=snapshot.job_description,
                run_id=run_id,
            )
            preserved_fields.add("interview_prep_path")

            run_warnings: list[str] = []
            (
                cv_rewrite,
                cover_letter,
                interview_prep,
                claim_validation,
                claim_validation_warnings,
            ) = self._run_claim_validation_with_retries(
                snapshot.candidate_profile,
                snapshot.parsed_document,
                snapshot.ats_audit,
                snapshot.match_analysis,
                session_id,
                snapshot.cv_rewrite,
                snapshot.cover_letter,
                interview_prep,
                run_id,
                job_description=snapshot.job_description,
                requested_tones=self._cover_letter_tones(snapshot.cover_letter),
                retryable_artifact_keys={"interview_prep"},
            )
            if claim_validation is not None:
                preserved_fields.add("claim_validation_path")
                run_warnings.extend(self._collect_claim_validation_warnings(claim_validation))
            run_warnings.extend(claim_validation_warnings)

            completed_session = self._finalize_session(
                session_id,
                run_id=run_id,
                status=("completed_with_warnings" if run_warnings else "completed"),
                last_error=None,
                preserved_fields=preserved_fields,
                restored_fields=self._rerun_restored_fields(
                    previous_session=previous_session,
                    source_session=source_session,
                    preserved_fields=preserved_fields,
                ),
            )
            result = AnalysisRunResult(
                session=completed_session,
                parsed_document=snapshot.parsed_document,
                job_description=snapshot.job_description,
                candidate_profile=snapshot.candidate_profile,
                ats_audit=snapshot.ats_audit,
                match_analysis=snapshot.match_analysis,
                cv_rewrite=cv_rewrite,
                cv_rewrite_grounding_review=snapshot.cv_rewrite_grounding_review,
                cover_letter=cover_letter,
                cover_letter_grounding_review=snapshot.cover_letter_grounding_review,
                claim_validation=claim_validation,
                interview_prep=interview_prep,
                warnings=tuple(run_warnings),
            )
            self._record_completed_run(
                result,
                run_id=run_id,
                flow_key="interview_prep_rerun",
                started_at=run_started_at,
            )
            return result
        except Exception as exc:
            self._mark_session_failed(
                session_id,
                exc,
                preserved_fields,
                flow_key="interview_prep_rerun",
                started_at=run_started_at,
                run_id=run_id,
                previous_session=previous_session,
            )
            raise OrchestratorError(
                f"Interview-prep rerun failed for session '{session_id}': {exc}"
            ) from exc

    def _run_parallel_ats_and_match_analysis(
        self,
        *,
        ats_audit_service: ATSAuditServiceProtocol,
        match_analysis_service: MatchAnalysisServiceProtocol,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        job_description: ParsedDocument,
        session_id: str,
        run_id: str,
        preserved_fields: set[str],
    ) -> tuple[ATSAuditResult, MatchAnalysisResult]:
        """Run ATS audit and match analysis in parallel and preserve their fields."""

        logger.info("Session %s: stage 4/8 run ATS audit", session_id)
        logger.info("Session %s: stage 5/8 run match analysis", session_id)
        logger.info(
            "Session %s: parallel stage group started (max_workers=%d)",
            session_id,
            self.MAX_PARALLEL_WORKERS,
        )
        with ThreadPoolExecutor(max_workers=self.MAX_PARALLEL_WORKERS) as executor:
            ats_audit_future = executor.submit(
                self._run_logged_parallel_task,
                session_id,
                "stage_4_ats_audit",
                ats_audit_service.run_ats_audit,
                candidate_profile,
                parsed_document,
                session_id,
                job_description=job_description,
                run_id=run_id,
            )
            match_analysis_future = executor.submit(
                self._run_logged_parallel_task,
                session_id,
                "stage_5_match_analysis",
                match_analysis_service.run_match_analysis,
                candidate_profile,
                parsed_document,
                job_description,
                session_id,
                run_id=run_id,
            )

            match_error: Exception | None = None
            match_analysis: MatchAnalysisResult | None = None
            try:
                match_analysis = match_analysis_future.result()
                preserved_fields.add("match_analysis_path")
                logger.info("Session %s: stage 5/8 complete", session_id)
            except Exception as exc:
                match_error = exc

            ats_audit = ats_audit_future.result()
            preserved_fields.add("ats_audit_path")
            logger.info("Session %s: stage 4/8 complete", session_id)
            if match_error is not None:
                raise match_error
            assert match_analysis is not None
            return ats_audit, match_analysis

    def _run_parallel_authoring_tasks(
        self,
        *,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        ats_audit: ATSAuditResult,
        match_analysis: MatchAnalysisResult,
        session_id: str,
        run_id: str,
        job_description: ParsedDocument,
        requested_tones: tuple[CoverLetterTone, ...] | list[CoverLetterTone] | None,
    ) -> _ParallelAuthoringStageResult:
        """Run optional authoring stages in parallel and capture deferred errors."""

        logger.info("Session %s: stage 6/8 generate CV rewrite", session_id)
        logger.info("Session %s: stage 7/8 generate cover letters", session_id)
        logger.info(
            "Session %s: stage 8/8 generate interview prep and run final claim validation",
            session_id,
        )
        with ThreadPoolExecutor(max_workers=self.MAX_PARALLEL_WORKERS) as executor:
            cv_rewrite_future = executor.submit(
                self._run_logged_parallel_task,
                session_id,
                "stage_6_cv_rewrite",
                self._run_optional_cv_rewrite,
                candidate_profile,
                parsed_document,
                ats_audit,
                match_analysis,
                session_id,
                run_id=run_id,
                job_description=job_description,
            )
            cover_letter_future = executor.submit(
                self._run_logged_parallel_task,
                session_id,
                "stage_7_cover_letters",
                self._run_optional_cover_letters,
                candidate_profile,
                parsed_document,
                match_analysis,
                session_id,
                run_id=run_id,
                job_description=job_description,
                requested_tones=requested_tones,
            )
            interview_prep_future = executor.submit(
                self._run_logged_parallel_task,
                session_id,
                "stage_8_interview_prep",
                self._generate_interview_prep,
                candidate_profile,
                parsed_document,
                match_analysis,
                session_id,
                run_id,
                job_description,
            )

            interview_error: Exception | None = None
            interview_prep: InterviewPrepResult | None = None
            try:
                interview_prep = interview_prep_future.result()
            except Exception as exc:
                interview_error = exc

            optional_cv_rewrite = cv_rewrite_future.result()
            optional_cover_letter = cover_letter_future.result()
            logger.info("Session %s: parallel stage group complete", session_id)
            return _ParallelAuthoringStageResult(
                optional_cv_rewrite=optional_cv_rewrite,
                optional_cover_letter=optional_cover_letter,
                interview_prep=interview_prep,
                interview_error=interview_error,
            )

    def _apply_optional_cv_rewrite_result(
        self,
        optional_cv_rewrite: _OptionalCVRewriteResult,
        *,
        preserved_fields: set[str],
        run_warnings: list[str],
        session_id: str,
    ) -> tuple[CVRewriteResult | None, GroundingReviewResult | None, bool]:
        """Apply optional CV rewrite outputs and update preserved fields."""

        run_warnings.extend(optional_cv_rewrite.warnings)
        if optional_cv_rewrite.persisted:
            preserved_fields.update({"cv_rewrite_path", "cv_rewrite_grounding_review_path"})
        elif optional_cv_rewrite.grounding_review is not None:
            preserved_fields.add("cv_rewrite_grounding_review_path")
        logger.info("Session %s: stage 6/8 complete", session_id)
        return (
            optional_cv_rewrite.cv_rewrite,
            optional_cv_rewrite.grounding_review,
            optional_cv_rewrite.persisted,
        )

    def _apply_optional_cover_letter_result(
        self,
        optional_cover_letter: _OptionalCoverLetterResult,
        *,
        preserved_fields: set[str],
        run_warnings: list[str],
        session_id: str,
    ) -> tuple[CoverLetterResult | None, GroundingReviewResult | None, bool]:
        """Apply optional cover-letter outputs and update preserved fields."""

        run_warnings.extend(optional_cover_letter.warnings)
        if optional_cover_letter.persisted:
            preserved_fields.update({"cover_letter_path", "cover_letter_grounding_review_path"})
        elif optional_cover_letter.grounding_review is not None:
            preserved_fields.add("cover_letter_grounding_review_path")
        logger.info("Session %s: stage 7/8 complete", session_id)
        return (
            optional_cover_letter.cover_letter,
            optional_cover_letter.grounding_review,
            optional_cover_letter.persisted,
        )

    def _prepare_full_analysis_inputs(
        self,
        *,
        cv_file_path: str | Path,
        job_description_text: str | None,
        job_description_file_path: str | Path | None,
        session_id: str,
        run_id: str,
        preserved_fields: set[str],
    ) -> tuple[ParsedDocument, ParsedDocument, CandidateProfile]:
        """Ingest the full-analysis inputs and extract the candidate profile."""

        parsed_document, job_description = self._stage_ingest_inputs_parallel(
            cv_file_path=cv_file_path,
            session_id=session_id,
            run_id=run_id,
            preserved_fields=preserved_fields,
            job_description_text=job_description_text,
            job_description_file_path=job_description_file_path,
            required=True,
            cv_stage="1/8",
            role_stage="2/8",
        )
        assert job_description is not None
        candidate_profile = self._stage_extract_profile(
            parsed_document,
            session_id,
            run_id,
            preserved_fields,
            stage="3/8",
        )
        return parsed_document, job_description, candidate_profile

    def _finalize_full_analysis_success(
        self,
        *,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        job_description: ParsedDocument,
        ats_audit: ATSAuditResult,
        match_analysis: MatchAnalysisResult,
        session_id: str,
        run_id: str,
        preserved_fields: set[str],
        run_warnings: list[str],
        cv_rewrite: CVRewriteResult | None,
        cv_rewrite_grounding_review: GroundingReviewResult | None,
        cv_rewrite_persisted: bool,
        cover_letter: CoverLetterResult | None,
        cover_letter_grounding_review: GroundingReviewResult | None,
        cover_letter_persisted: bool,
        interview_prep: InterviewPrepResult,
        requested_tones: tuple[CoverLetterTone, ...] | list[CoverLetterTone] | None,
    ) -> AnalysisRunResult:
        """Run final validation, collect warnings, and finalize the full-analysis session."""

        (
            cv_rewrite,
            cover_letter,
            validated_interview_prep,
            claim_validation,
            claim_validation_warnings,
        ) = self._run_claim_validation_with_retries(
            candidate_profile,
            parsed_document,
            ats_audit,
            match_analysis,
            session_id,
            cv_rewrite,
            cover_letter,
            interview_prep,
            run_id=run_id,
            job_description=job_description,
            requested_tones=requested_tones,
        )
        assert validated_interview_prep is not None
        if cv_rewrite_persisted and cv_rewrite_grounding_review is not None:
            run_warnings.extend(
                self._collect_grounding_warnings("CV rewrite", cv_rewrite_grounding_review)
            )
        if cover_letter_persisted and cover_letter_grounding_review is not None:
            run_warnings.extend(
                self._collect_grounding_warnings("Cover letter", cover_letter_grounding_review)
            )
        if claim_validation is not None:
            preserved_fields.add("claim_validation_path")
            run_warnings.extend(self._collect_claim_validation_warnings(claim_validation))
        preserved_fields.add("interview_prep_path")
        run_warnings.extend(claim_validation_warnings)
        for warning in run_warnings:
            logger.warning("Analysis warning for session %s: %s", session_id, warning)
        completed_session = self._finalize_session(
            session_id,
            run_id=run_id,
            status=("completed_with_warnings" if run_warnings else "completed"),
            last_error=None,
            preserved_fields=preserved_fields,
        )
        logger.info(
            "Session %s: full analysis complete with status %s",
            session_id,
            completed_session.status,
        )
        return AnalysisRunResult(
            session=completed_session,
            parsed_document=parsed_document,
            job_description=job_description,
            candidate_profile=candidate_profile,
            ats_audit=ats_audit,
            match_analysis=match_analysis,
            cv_rewrite=cv_rewrite,
            cv_rewrite_grounding_review=cv_rewrite_grounding_review,
            cover_letter=cover_letter,
            cover_letter_grounding_review=cover_letter_grounding_review,
            claim_validation=claim_validation,
            interview_prep=validated_interview_prep,
            warnings=tuple(run_warnings),
        )

    def run_ats_only(
        self,
        *,
        cv_file_path: str | Path,
        job_description_text: str | None = None,
        job_description_file_path: str | Path | None = None,
        session_id: str | None = None,
    ) -> AnalysisRunResult:
        """Run the CV ingestion, profile extraction, and ATS-only flow."""

        self._validate_job_description_inputs(
            job_description_text=job_description_text,
            job_description_file_path=job_description_file_path,
            required=False,
        )
        previous_session, session, run_id = self._start_session(session_id)
        run_started_at = session.updated_at
        preserved_fields: set[str] = set()

        try:
            logger.info("Session %s: ATS-only analysis started", session.session_id)
            parsed_document, job_description = self._stage_ingest_inputs_parallel(
                cv_file_path=cv_file_path,
                session_id=session.session_id,
                run_id=run_id,
                preserved_fields=preserved_fields,
                job_description_text=job_description_text,
                job_description_file_path=job_description_file_path,
                required=False,
                cv_stage="1/4",
                role_stage="2/4",
            )
            candidate_profile = self._stage_extract_profile(
                parsed_document, session.session_id, run_id, preserved_fields, stage="3/4"
            )
            ats_audit = self._stage_run_ats_audit(
                candidate_profile,
                parsed_document,
                job_description,
                session.session_id,
                run_id,
                preserved_fields,
                stage="4/4",
            )
            completed_session = self._finalize_session(
                session.session_id,
                run_id=run_id,
                status="completed",
                last_error=None,
                preserved_fields=preserved_fields,
            )
            logger.info("Session %s: ATS-only analysis complete", session.session_id)
            result = AnalysisRunResult(
                session=completed_session,
                parsed_document=parsed_document,
                job_description=job_description,
                candidate_profile=candidate_profile,
                ats_audit=ats_audit,
            )
            self._record_completed_run(
                result,
                run_id=run_id,
                flow_key="ats_only",
                started_at=run_started_at,
            )
            return result
        except Exception as exc:
            logger.info("Session %s: ATS-only analysis failed", session.session_id)
            self._mark_session_failed(
                session.session_id,
                exc,
                preserved_fields,
                flow_key="ats_only",
                started_at=run_started_at,
                run_id=run_id,
                previous_session=previous_session,
            )
            raise OrchestratorError(
                f"ATS-only analysis failed for session '{session.session_id}': {exc}"
            ) from exc

    def run_interview_only(
        self,
        *,
        cv_file_path: str | Path,
        job_description_text: str | None = None,
        job_description_file_path: str | Path | None = None,
        session_id: str | None = None,
    ) -> AnalysisRunResult:
        """Run the interview-prep-focused flow."""

        self._validate_job_description_inputs(
            job_description_text=job_description_text,
            job_description_file_path=job_description_file_path,
            required=True,
        )
        previous_session, session, run_id = self._start_session(session_id)
        run_started_at = session.updated_at
        preserved_fields: set[str] = set()
        match_analysis_service = self._get_match_analysis_service()
        try:
            logger.info("Session %s: interview-only analysis started", session.session_id)
            parsed_document, job_description = self._stage_ingest_inputs_parallel(
                cv_file_path=cv_file_path,
                session_id=session.session_id,
                run_id=run_id,
                preserved_fields=preserved_fields,
                job_description_text=job_description_text,
                job_description_file_path=job_description_file_path,
                required=True,
                cv_stage="1/5",
                role_stage="2/5",
            )
            assert job_description is not None
            candidate_profile = self._stage_extract_profile(
                parsed_document, session.session_id, run_id, preserved_fields, stage="3/5"
            )
            logger.info("Session %s: stage 4/5 run match analysis", session.session_id)
            match_analysis = match_analysis_service.run_match_analysis(
                candidate_profile,
                parsed_document,
                job_description,
                session.session_id,
                run_id=run_id,
            )
            preserved_fields.add("match_analysis_path")
            logger.info("Session %s: stage 4/5 complete", session.session_id)
            logger.info(
                "Session %s: stage 5/5 generate interview prep and run trust check",
                session.session_id,
            )
            interview_prep = self._generate_interview_prep(
                candidate_profile,
                parsed_document,
                match_analysis,
                session.session_id,
                run_id=run_id,
                job_description=job_description,
            )
            run_warnings: list[str] = []
            claim_validation: ClaimValidationResult | None = None
            if interview_prep is not None:
                _, _, interview_prep, claim_validation, claim_validation_warnings = (
                    self._run_claim_validation_with_retries(
                        candidate_profile,
                        parsed_document,
                        None,
                        match_analysis,
                        session.session_id,
                        None,
                        None,
                        interview_prep,
                        run_id=run_id,
                        job_description=job_description,
                        requested_tones=None,
                    )
                )
                if claim_validation is not None:
                    preserved_fields.add("claim_validation_path")
                    run_warnings.extend(self._collect_claim_validation_warnings(claim_validation))
                preserved_fields.add("interview_prep_path")
                run_warnings.extend(claim_validation_warnings)
            logger.info("Session %s: stage 5/5 complete", session.session_id)
            completed_session = self._finalize_session(
                session.session_id,
                run_id=run_id,
                status=("completed_with_warnings" if run_warnings else "completed"),
                last_error=None,
                preserved_fields=preserved_fields,
            )
            logger.info("Session %s: interview-only analysis complete", session.session_id)
            result = AnalysisRunResult(
                session=completed_session,
                parsed_document=parsed_document,
                job_description=job_description,
                candidate_profile=candidate_profile,
                match_analysis=match_analysis,
                claim_validation=claim_validation,
                interview_prep=interview_prep,
                warnings=tuple(run_warnings),
            )
            self._record_completed_run(
                result,
                run_id=run_id,
                flow_key="interview_only",
                started_at=run_started_at,
            )
            return result
        except Exception as exc:
            logger.info("Session %s: interview-only analysis failed", session.session_id)
            self._mark_session_failed(
                session.session_id,
                exc,
                preserved_fields,
                flow_key="interview_only",
                started_at=run_started_at,
                run_id=run_id,
                previous_session=previous_session,
            )
            raise OrchestratorError(
                f"Interview-only analysis failed for session '{session.session_id}': {exc}"
            ) from exc

    def run_cover_letter_only(
        self,
        *,
        cv_file_path: str | Path,
        job_description_text: str | None = None,
        job_description_file_path: str | Path | None = None,
        session_id: str | None = None,
        requested_tones: tuple[CoverLetterTone, ...] | list[CoverLetterTone] | None = None,
    ) -> AnalysisRunResult:
        """Run the cover-letter-focused flow with Trust Check."""

        self._validate_job_description_inputs(
            job_description_text=job_description_text,
            job_description_file_path=job_description_file_path,
            required=True,
        )
        previous_session, session, run_id = self._start_session(session_id)
        run_started_at = session.updated_at
        preserved_fields: set[str] = set()
        match_analysis_service = self._get_match_analysis_service()
        try:
            logger.info("Session %s: cover-letter-only analysis started", session.session_id)
            parsed_document, job_description = self._stage_ingest_inputs_parallel(
                cv_file_path=cv_file_path,
                session_id=session.session_id,
                run_id=run_id,
                preserved_fields=preserved_fields,
                job_description_text=job_description_text,
                job_description_file_path=job_description_file_path,
                required=True,
                cv_stage="1/5",
                role_stage="2/5",
            )
            assert job_description is not None
            candidate_profile = self._stage_extract_profile(
                parsed_document, session.session_id, run_id, preserved_fields, stage="3/5"
            )
            logger.info("Session %s: stage 4/5 run match analysis", session.session_id)
            match_analysis = match_analysis_service.run_match_analysis(
                candidate_profile,
                parsed_document,
                job_description,
                session.session_id,
                run_id=run_id,
            )
            preserved_fields.add("match_analysis_path")
            logger.info("Session %s: stage 4/5 complete", session.session_id)
            logger.info(
                "Session %s: stage 5/5 generate cover letters and run trust check",
                session.session_id,
            )
            cover_letter, cover_letter_grounding_review = (
                self._get_cover_letter_service().generate_cover_letters(
                    candidate_profile,
                    parsed_document,
                    match_analysis,
                    session.session_id,
                    job_description=job_description,
                    requested_tones=requested_tones,
                    run_id=run_id,
                )
            )
            preserved_fields.update({"cover_letter_path", "cover_letter_grounding_review_path"})
            run_warnings: list[str] = []
            _, cover_letter, _, claim_validation, claim_validation_warnings = (
                self._run_claim_validation_with_retries(
                    candidate_profile,
                    parsed_document,
                    None,
                    match_analysis,
                    session.session_id,
                    None,
                    cover_letter,
                    None,
                    run_id=run_id,
                    job_description=job_description,
                    requested_tones=requested_tones,
                )
            )
            run_warnings.extend(
                self._collect_grounding_warnings(
                    "Cover letter",
                    cover_letter_grounding_review,
                )
            )
            if claim_validation is not None:
                preserved_fields.add("claim_validation_path")
                run_warnings.extend(self._collect_claim_validation_warnings(claim_validation))
            run_warnings.extend(claim_validation_warnings)
            logger.info("Session %s: stage 5/5 complete", session.session_id)
            completed_session = self._finalize_session(
                session.session_id,
                run_id=run_id,
                status=("completed_with_warnings" if run_warnings else "completed"),
                last_error=None,
                preserved_fields=preserved_fields,
            )
            logger.info("Session %s: cover-letter-only analysis complete", session.session_id)
            result = AnalysisRunResult(
                session=completed_session,
                parsed_document=parsed_document,
                job_description=job_description,
                candidate_profile=candidate_profile,
                match_analysis=match_analysis,
                cover_letter=cover_letter,
                cover_letter_grounding_review=cover_letter_grounding_review,
                claim_validation=claim_validation,
                warnings=tuple(run_warnings),
            )
            self._record_completed_run(
                result,
                run_id=run_id,
                flow_key="cover_letter_only",
                started_at=run_started_at,
            )
            return result
        except Exception as exc:
            logger.info("Session %s: cover-letter-only analysis failed", session.session_id)
            self._mark_session_failed(
                session.session_id,
                exc,
                preserved_fields,
                flow_key="cover_letter_only",
                started_at=run_started_at,
                run_id=run_id,
                previous_session=previous_session,
            )
            raise OrchestratorError(
                f"Cover-letter-only analysis failed for session '{session.session_id}': {exc}"
            ) from exc

    def _start_session(self, session_id: str | None) -> tuple[SessionState, SessionState, str]:
        session_store = self._get_session_store()
        run_id = str(uuid4())
        try:
            previous_session = (
                session_store.get_session(session_id)
                if session_id is not None
                else session_store.create_session()
            )
            started_session = session_store.update_session(
                previous_session.session_id,
                {
                    "status": "in_progress",
                    "last_error": None,
                    "active_run_id": run_id,
                },
            )
            return previous_session, started_session, run_id
        except SessionStoreError as exc:
            raise OrchestratorError(
                "Session state could not be prepared for orchestration."
            ) from exc

    def _finalize_session(
        self,
        session_id: str,
        *,
        run_id: str,
        status: str,
        last_error: str | None,
        preserved_fields: set[str],
        restored_fields: dict[str, object] | None = None,
    ) -> SessionState:
        patch: dict[str, object] = {
            field: None for field in self.CLEARABLE_FIELDS - preserved_fields
        }
        if restored_fields is not None:
            patch.update(restored_fields)
        patch.update({"status": status, "last_error": last_error, "active_run_id": None})
        session_store = self._get_session_store()
        try:
            return session_store.update_session(
                session_id,
                patch,
                expected_active_run_id=run_id,
            )
        except SessionStoreError as exc:
            raise OrchestratorError(
                f"Session '{session_id}' could not be finalized after orchestration."
            ) from exc

    def _mark_session_failed(
        self,
        session_id: str,
        exc: Exception,
        preserved_fields: set[str],
        *,
        flow_key: WorkspaceFlowKey,
        started_at: datetime,
        run_id: str,
        previous_session: SessionState,
    ) -> None:
        failed_run_session: SessionState | None = None
        try:
            failed_run_session = self._get_session_store().get_session(
                session_id,
                expected_active_run_id=run_id,
            )
        except SessionStoreError:
            logger.warning(
                "Failed to capture in-progress state for failed run %s.",
                run_id,
                exc_info=True,
            )
        try:
            failed_session = self._finalize_session(
                session_id,
                run_id=run_id,
                status="failed",
                last_error=str(exc),
                preserved_fields=preserved_fields,
                restored_fields={
                    **self._restore_input_fields(previous_session, preserved_fields),
                    **self._restore_output_fields(previous_session, preserved_fields),
                },
            )
            if failed_run_session is not None:
                self._record_failed_run(
                    failed_run_session,
                    flow_key=flow_key,
                    run_id=run_id,
                    started_at=started_at,
                    completed_at=failed_session.updated_at,
                    error_message=str(exc),
                    preserved_fields=preserved_fields,
                )
        except OrchestratorError:
            logger.warning("Failed to mark session %s as failed.", session_id, exc_info=True)

    def _record_completed_run(
        self,
        result: AnalysisRunResult,
        *,
        run_id: str,
        flow_key: WorkspaceFlowKey,
        started_at: datetime,
    ) -> None:
        manifest = self._build_run_manifest(
            session=result.session,
            run_id=run_id,
            flow_key=flow_key,
            status=result.session.status,
            started_at=started_at,
            completed_at=result.session.updated_at,
            warnings=result.warnings,
            error_message=result.session.last_error,
            latest_result_metrics=self._latest_result_metrics(result),
            included_fields=set(self.RUN_ARTIFACT_FIELDS),
        )
        self._persist_run_manifest(manifest)

    def _record_failed_run(
        self,
        session: SessionState,
        *,
        flow_key: WorkspaceFlowKey,
        run_id: str,
        started_at: datetime,
        completed_at: datetime,
        error_message: str,
        preserved_fields: set[str],
    ) -> None:
        manifest = self._build_run_manifest(
            session=session,
            run_id=run_id,
            flow_key=flow_key,
            status="failed",
            started_at=started_at,
            completed_at=completed_at,
            warnings=(),
            error_message=error_message,
            latest_result_metrics={},
            included_fields=preserved_fields,
        )
        self._persist_run_manifest(manifest)

    def _persist_run_manifest(self, manifest: RunManifest) -> None:
        try:
            manifest_path = self._get_artifact_store().save_run_manifest(manifest)
            self._get_run_store().upsert_run(manifest, manifest_path=str(manifest_path))
        except (ArtifactStoreError, RunStoreError):
            logger.warning(
                "Failed to persist run manifest for run %s.",
                manifest.run_id,
                exc_info=True,
            )

    def _build_run_manifest(
        self,
        *,
        session: SessionState,
        run_id: str,
        flow_key: WorkspaceFlowKey,
        status: SessionStatus,
        started_at: datetime,
        completed_at: datetime,
        warnings: tuple[str, ...] | list[str],
        error_message: str | None,
        latest_result_metrics: dict[str, WorkspaceMetricValue],
        included_fields: set[str],
    ) -> RunManifest:
        artifact_paths = self._artifact_pointers_from_session(
            session, included_fields=included_fields
        )
        return RunManifest(
            session_id=session.session_id,
            run_id=run_id,
            flow_key=flow_key,
            status=status,
            started_at=started_at,
            completed_at=completed_at,
            warning_count=len(warnings),
            warnings=list(warnings),
            artifact_paths=artifact_paths,
            latest_result_metrics=latest_result_metrics,
            error_message=error_message,
        )

    @classmethod
    def _artifact_pointers_from_session(
        cls,
        session: SessionState,
        *,
        included_fields: set[str],
    ) -> list[RunArtifactPointer]:
        payload = session.model_dump(mode="python")
        pointers: list[RunArtifactPointer] = []
        for field_name, artifact_key in cls.RUN_ARTIFACT_FIELDS.items():
            if field_name not in included_fields:
                continue
            path = payload.get(field_name)
            if not isinstance(path, str) or not path:
                continue
            pointers.append(RunArtifactPointer(artifact_key=artifact_key, path=path))
        return pointers

    @staticmethod
    def _latest_result_metrics(result: AnalysisRunResult) -> dict[str, WorkspaceMetricValue]:
        metrics: dict[str, WorkspaceMetricValue] = {}
        if result.ats_audit is not None:
            metrics["ats_score"] = result.ats_audit.overall_ats_score
        if result.match_analysis is not None:
            metrics["fit_score"] = result.match_analysis.overall_match_score
        if result.claim_validation is not None:
            metrics["unsupported_claim_count"] = len(result.claim_validation.unsupported_findings)
        return metrics

    @classmethod
    def _analysis_result_from_snapshot(
        cls,
        snapshot: ReviewWorkspaceSnapshot,
    ) -> AnalysisRunResult:
        return AnalysisRunResult(
            session=cls._snapshot_session_state(snapshot),
            parsed_document=snapshot.parsed_document,
            job_description=snapshot.job_description,
            candidate_profile=snapshot.candidate_profile,
            ats_audit=snapshot.ats_audit,
            match_analysis=snapshot.match_analysis,
            cv_rewrite=snapshot.cv_rewrite,
            cv_rewrite_grounding_review=snapshot.cv_rewrite_grounding_review,
            cover_letter=snapshot.cover_letter,
            cover_letter_grounding_review=snapshot.cover_letter_grounding_review,
            claim_validation=snapshot.claim_validation,
            interview_prep=snapshot.interview_prep,
            warnings=tuple(snapshot.manifest.warnings),
        )

    @classmethod
    def _snapshot_session_state(cls, snapshot: ReviewWorkspaceSnapshot) -> SessionState:
        reverse_lookup = {
            artifact_key: field_name for field_name, artifact_key in cls.RUN_ARTIFACT_FIELDS.items()
        }
        payload: dict[str, object] = {
            "session_id": snapshot.session.session_id,
            "status": snapshot.run.status,
            "active_run_id": snapshot.run.run_id,
            "created_at": snapshot.session.created_at,
            "updated_at": snapshot.run.completed_at or snapshot.run.started_at,
            "last_error": snapshot.manifest.error_message,
        }
        for pointer in snapshot.manifest.artifact_paths:
            field_name = reverse_lookup.get(pointer.artifact_key)
            if field_name is None:
                continue
            payload[field_name] = pointer.path
        return SessionState.model_validate(payload)

    def _load_rerun_snapshot(
        self,
        *,
        session_id: str,
        source_run_id: str,
    ) -> tuple[ReviewWorkspaceSnapshot, SessionState]:
        snapshot = self.load_review_workspace_snapshot(
            session_id=session_id,
            run_id=source_run_id,
        )
        return snapshot, self._snapshot_session_state(snapshot)

    @staticmethod
    def _cover_letter_tones(
        cover_letter: CoverLetterResult | None,
    ) -> tuple[CoverLetterTone, ...] | None:
        if cover_letter is None:
            return None
        return tuple(letter.tone for letter in cover_letter.letters)

    @classmethod
    def _rerun_restored_fields(
        cls,
        *,
        previous_session: SessionState,
        source_session: SessionState,
        preserved_fields: set[str],
    ) -> dict[str, object]:
        previous_values = previous_session.model_dump(mode="python")
        source_values = source_session.model_dump(mode="python")
        restored_fields: dict[str, object] = {
            field: previous_values.get(field)
            for field in cls.INPUT_FIELDS - set(cls.RUN_ARTIFACT_FIELDS) - preserved_fields
        }
        restored_fields.update(
            {
                field: source_values.get(field)
                for field in set(cls.RUN_ARTIFACT_FIELDS)
                - preserved_fields
                - {"claim_validation_path"}
            }
        )
        return restored_fields

    def _stage_ingest_cv(
        self,
        cv_file_path: str | Path,
        session_id: str,
        run_id: str,
        preserved_fields: set[str],
        *,
        stage: str,
    ) -> ParsedDocument:
        """Ingest the CV and track the preserved session fields."""
        logger.info("Session %s: stage %s ingest CV", session_id, stage)
        doc = self._get_ingestion_service().ingest_cv(cv_file_path, session_id, run_id=run_id)
        preserved_fields.update({"uploaded_cv_path", "parsed_document_path"})
        logger.info("Session %s: stage %s complete", session_id, stage)
        return doc

    def _stage_ingest_role_context(
        self,
        session_id: str,
        run_id: str,
        job_description_text: str | None,
        job_description_file_path: str | Path | None,
        preserved_fields: set[str],
        *,
        required: bool,
        stage: str,
    ) -> ParsedDocument | None:
        """Ingest the role context (file or text) and track preserved session fields."""
        logger.info("Session %s: stage %s ingest role context", session_id, stage)
        job_description = self._ingest_job_description(
            session_id=session_id,
            run_id=run_id,
            job_description_text=job_description_text,
            job_description_file_path=job_description_file_path,
            required=required,
        )
        preserved_fields.update(
            self._job_description_fields(job_description_text, job_description_file_path)
        )
        logger.info("Session %s: stage %s complete", session_id, stage)
        return job_description

    def _stage_extract_profile(
        self,
        parsed_document: ParsedDocument,
        session_id: str,
        run_id: str,
        preserved_fields: set[str],
        *,
        stage: str,
    ) -> CandidateProfile:
        """Extract the candidate profile and track the preserved session field."""
        logger.info("Session %s: stage %s extract candidate profile", session_id, stage)
        profile = self._get_profile_extraction_service().extract_profile(
            parsed_document, session_id, run_id=run_id
        )
        preserved_fields.add("candidate_profile_path")
        logger.info("Session %s: stage %s complete", session_id, stage)
        return profile

    def _stage_run_ats_audit(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        job_description: ParsedDocument | None,
        session_id: str,
        run_id: str,
        preserved_fields: set[str],
        *,
        stage: str,
    ) -> ATSAuditResult:
        """Run the ATS audit and track the preserved session field."""
        logger.info("Session %s: stage %s run ATS audit", session_id, stage)
        audit = self._get_ats_audit_service().run_ats_audit(
            candidate_profile,
            parsed_document,
            session_id,
            job_description=job_description,
            run_id=run_id,
        )
        preserved_fields.add("ats_audit_path")
        logger.info("Session %s: stage %s complete", session_id, stage)
        return audit

    def _run_logged_parallel_task(
        self,
        session_id: str,
        task_name: str,
        operation: Callable[..., TaskResultT],
        *args: object,
        **kwargs: object,
    ) -> TaskResultT:
        start = time.perf_counter()
        logger.info("Session %s: parallel task '%s' started", session_id, task_name)
        try:
            result = operation(*args, **kwargs)
        except Exception:
            elapsed_seconds = time.perf_counter() - start
            logger.info(
                "Session %s: parallel task '%s' failed after %.2fs",
                session_id,
                task_name,
                elapsed_seconds,
            )
            raise
        elapsed_seconds = time.perf_counter() - start
        logger.info(
            "Session %s: parallel task '%s' completed in %.2fs",
            session_id,
            task_name,
            elapsed_seconds,
        )
        return result

    def _stage_ingest_inputs_parallel(
        self,
        *,
        cv_file_path: str | Path,
        session_id: str,
        run_id: str,
        preserved_fields: set[str],
        job_description_text: str | None,
        job_description_file_path: str | Path | None,
        required: bool,
        cv_stage: str,
        role_stage: str,
    ) -> tuple[ParsedDocument, ParsedDocument | None]:
        logger.info("Session %s: stage %s ingest CV", session_id, cv_stage)
        logger.info("Session %s: stage %s ingest role context", session_id, role_stage)
        logger.info("Session %s: parallel ingest started (max_workers=2)", session_id)
        ingestion_service = self._get_ingestion_service()
        with ThreadPoolExecutor(max_workers=2) as executor:
            parsed_cv_future = executor.submit(
                self._run_logged_parallel_task,
                session_id,
                f"stage_{cv_stage}_ingest_cv",
                ingestion_service.ingest_cv,
                cv_file_path,
                session_id,
                run_id=run_id,
            )
            job_description_future = executor.submit(
                self._run_logged_parallel_task,
                session_id,
                f"stage_{role_stage}_ingest_role_context",
                lambda: self._ingest_job_description(
                    session_id=session_id,
                    run_id=run_id,
                    job_description_text=job_description_text,
                    job_description_file_path=job_description_file_path,
                    required=required,
                ),
            )
            parsed_document = parsed_cv_future.result()
            preserved_fields.update({"uploaded_cv_path", "parsed_document_path"})
            logger.info("Session %s: stage %s complete", session_id, cv_stage)
            job_description = job_description_future.result()
            preserved_fields.update(
                self._job_description_fields(job_description_text, job_description_file_path)
            )
        logger.info("Session %s: stage %s complete", session_id, role_stage)
        return parsed_document, job_description

    def _run_optional_cv_rewrite(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        ats_audit: ATSAuditResult,
        match_analysis: MatchAnalysisResult,
        session_id: str,
        *,
        run_id: str,
        job_description: ParsedDocument,
    ) -> _OptionalCVRewriteResult:
        try:
            cv_rewrite, grounding_review = self._get_cv_rewrite_service().rewrite_cv(
                candidate_profile,
                parsed_document,
                ats_audit,
                match_analysis,
                session_id,
                job_description=job_description,
                run_id=run_id,
            )
            return _OptionalCVRewriteResult(
                cv_rewrite=cv_rewrite,
                grounding_review=grounding_review,
                persisted=True,
            )
        except Exception as exc:
            return _OptionalCVRewriteResult(
                cv_rewrite=None,
                grounding_review=None,
                persisted=False,
                warnings=(f"CV rewrite failed: {exc}",),
            )

    def _run_optional_cover_letters(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_analysis: MatchAnalysisResult,
        session_id: str,
        *,
        run_id: str,
        job_description: ParsedDocument,
        requested_tones: tuple[CoverLetterTone, ...] | list[CoverLetterTone] | None,
    ) -> _OptionalCoverLetterResult:
        cover_letter, grounding_review = self._get_cover_letter_service().generate_cover_letters(
            candidate_profile,
            parsed_document,
            match_analysis,
            session_id,
            job_description=job_description,
            requested_tones=requested_tones,
            run_id=run_id,
        )
        return _OptionalCoverLetterResult(
            cover_letter=cover_letter,
            grounding_review=grounding_review,
            persisted=True,
        )

    def _ingest_job_description(
        self,
        *,
        session_id: str,
        run_id: str,
        job_description_text: str | None,
        job_description_file_path: str | Path | None,
        required: bool,
    ) -> ParsedDocument | None:
        ingestion_service = self._get_ingestion_service()
        if job_description_file_path is not None:
            return ingestion_service.ingest_job_description(
                job_description_file_path,
                session_id,
                run_id=run_id,
            )
        if job_description_text is not None:
            return ingestion_service.ingest_job_description_text(
                job_description_text,
                session_id,
                run_id=run_id,
            )
        if required:
            raise OrchestratorInputError(
                "This orchestration flow requires either a job description file or pasted text."
            )
        return None

    @staticmethod
    def _validate_job_description_inputs(
        *,
        job_description_text: str | None,
        job_description_file_path: str | Path | None,
        required: bool,
    ) -> None:
        if job_description_text is not None and job_description_file_path is not None:
            raise OrchestratorInputError(
                "Provide either job description text or a job description file, not both."
            )
        if required and job_description_text is None and job_description_file_path is None:
            raise OrchestratorInputError(
                "This orchestration flow requires either a job description file or pasted text."
            )

    @staticmethod
    def _job_description_fields(
        job_description_text: str | None,
        job_description_file_path: str | Path | None,
    ) -> set[str]:
        if job_description_file_path is not None:
            return {"job_description_path", "parsed_job_description_path"}
        if job_description_text is not None:
            return {"job_description_text", "parsed_job_description_path"}
        return set()

    @classmethod
    def _restore_input_fields(
        cls,
        previous_session: SessionState,
        preserved_fields: set[str],
    ) -> dict[str, object]:
        previous_values = previous_session.model_dump(mode="python")
        return {field: previous_values.get(field) for field in cls.INPUT_FIELDS - preserved_fields}

    @classmethod
    def _restore_output_fields(
        cls,
        previous_session: SessionState,
        preserved_fields: set[str],
    ) -> dict[str, object]:
        if previous_session.status not in {"completed", "completed_with_warnings"}:
            return {}
        previous_values = previous_session.model_dump(mode="python")
        return {field: previous_values.get(field) for field in cls.OUTPUT_FIELDS - preserved_fields}

    def _run_claim_validation(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        job_description: ParsedDocument | None,
        ats_audit_result: ATSAuditResult | None,
        match_analysis_result: MatchAnalysisResult | None,
        session_id: str,
        run_id: str,
        cover_letter: CoverLetterResult | None = None,
        cv_rewrite: CVRewriteResult | None = None,
        interview_prep: InterviewPrepResult | None = None,
    ) -> ClaimValidationResult:
        claim_validation_service = self._get_claim_validation_service()
        return claim_validation_service.validate_claims(
            candidate_profile,
            parsed_document,
            session_id,
            job_description=job_description,
            ats_audit_result=ats_audit_result,
            match_analysis_result=match_analysis_result,
            cover_letter_result=cover_letter,
            cv_rewrite_result=cv_rewrite,
            interview_prep_result=interview_prep,
            run_id=run_id,
        )

    def _retry_claim_validation_artifact(
        self,
        *,
        artifact_label: str,
        artifact: ArtifactT | None,
        retry_count: int,
        retry_limit: int,
        session_id: str,
        retry_notes: list[str],
        feedback_builder: Callable[[], str],
        retry_operation: Callable[[str], ArtifactT],
    ) -> tuple[ArtifactT | None, int, list[str], bool]:
        if artifact is None or retry_count >= retry_limit:
            return artifact, retry_count, retry_notes, False

        previous_artifact = artifact
        retry_count += 1
        logger.info(
            "Session %s: retrying %s (%s of %s)",
            session_id,
            artifact_label,
            retry_count,
            retry_limit,
        )
        try:
            artifact = retry_operation(feedback_builder())
            retry_notes = self._next_retry_notes(
                previous_artifact,
                artifact,
                retry_notes,
                session_id=session_id,
                artifact_label=artifact_label,
            )
        except Exception as exc:
            logger.warning(
                "Session %s: %s retry failed, keeping the previous draft: %s",
                session_id,
                artifact_label,
                exc,
            )
            artifact = previous_artifact
        return artifact, retry_count, retry_notes, True

    @staticmethod
    def _selected_validation_artifacts(
        *,
        cv_rewrite: CVRewriteResult | None,
        cover_letter: CoverLetterResult | None,
        interview_prep: InterviewPrepResult | None,
        validation_skip_keys: set[str],
    ) -> tuple[CVRewriteResult | None, CoverLetterResult | None, InterviewPrepResult | None]:
        """Return the artifacts that should participate in the next validation loop."""

        return (
            None if "cv_rewrite" in validation_skip_keys else cv_rewrite,
            None if "cover_letter" in validation_skip_keys else cover_letter,
            None if "interview_prep" in validation_skip_keys else interview_prep,
        )

    @staticmethod
    def _has_validation_artifacts(
        cv_rewrite: CVRewriteResult | None,
        cover_letter: CoverLetterResult | None,
        interview_prep: InterviewPrepResult | None,
    ) -> bool:
        """Return whether any artifact remains eligible for claim validation."""

        return any(
            (
                cv_rewrite is not None,
                cover_letter is not None,
                interview_prep is not None,
            )
        )

    def _run_claim_validation_with_retries(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        ats_audit: ATSAuditResult | None,
        match_analysis: MatchAnalysisResult,
        session_id: str,
        cv_rewrite: CVRewriteResult | None,
        cover_letter: CoverLetterResult | None,
        interview_prep: InterviewPrepResult | None,
        run_id: str,
        *,
        job_description: ParsedDocument | None,
        requested_tones: tuple[CoverLetterTone, ...] | list[CoverLetterTone] | None,
        retryable_artifact_keys: set[str] | None = None,
    ) -> tuple[
        CVRewriteResult | None,
        CoverLetterResult | None,
        InterviewPrepResult | None,
        ClaimValidationResult | None,
        list[str],
    ]:
        cv_retry_count = 0
        cover_letter_retry_count = 0
        interview_prep_retry_count = 0
        retry_notes: dict[str, list[str]] = {
            "cv_rewrite": [],
            "cover_letter": [],
            "interview_prep": [],
        }
        validation_skip_keys: set[str] = set()
        validation_warnings: list[str] = []
        allowed_retry_keys = retryable_artifact_keys or {
            "cv_rewrite",
            "cover_letter",
            "interview_prep",
        }

        while True:
            validation_cv_rewrite, validation_cover_letter, validation_interview_prep = (
                self._selected_validation_artifacts(
                    cv_rewrite=cv_rewrite,
                    cover_letter=cover_letter,
                    interview_prep=interview_prep,
                    validation_skip_keys=validation_skip_keys,
                )
            )
            if not self._has_validation_artifacts(
                validation_cv_rewrite,
                validation_cover_letter,
                validation_interview_prep,
            ):
                return cv_rewrite, cover_letter, interview_prep, None, validation_warnings

            try:
                claim_validation = self._run_claim_validation(
                    candidate_profile,
                    parsed_document,
                    job_description,
                    ats_audit,
                    match_analysis,
                    session_id,
                    run_id,
                    cover_letter=validation_cover_letter,
                    cv_rewrite=validation_cv_rewrite,
                    interview_prep=validation_interview_prep,
                )
            except ClaimValidationArtifactReviewError as exc:
                (
                    cv_rewrite,
                    cover_letter,
                    interview_prep,
                    cv_retry_count,
                    cover_letter_retry_count,
                    interview_prep_retry_count,
                    retry_notes,
                    retried,
                    warning,
                ) = self._handle_claim_validation_review_error(
                    error=exc,
                    candidate_profile=candidate_profile,
                    parsed_document=parsed_document,
                    job_description=job_description,
                    ats_audit=ats_audit,
                    match_analysis=match_analysis,
                    session_id=session_id,
                    run_id=run_id,
                    cv_rewrite=cv_rewrite,
                    cover_letter=cover_letter,
                    interview_prep=interview_prep,
                    cv_retry_count=cv_retry_count,
                    cover_letter_retry_count=cover_letter_retry_count,
                    interview_prep_retry_count=interview_prep_retry_count,
                    retry_notes=retry_notes,
                    requested_tones=requested_tones,
                    retryable_artifact_keys=allowed_retry_keys,
                )
                if retried:
                    continue

                validation_skip_keys.update(exc.artifact_keys)
                if warning not in validation_warnings:
                    validation_warnings.append(warning)
                continue

            if not claim_validation.unsupported_findings:
                return (
                    cv_rewrite,
                    cover_letter,
                    interview_prep,
                    claim_validation,
                    validation_warnings,
                )

            (
                cv_rewrite,
                cover_letter,
                interview_prep,
                cv_retry_count,
                cover_letter_retry_count,
                interview_prep_retry_count,
                retry_notes,
                retried,
            ) = self._retry_claim_validation_after_validation(
                claim_validation=claim_validation,
                retry_claims=self._group_retry_claims(claim_validation),
                candidate_profile=candidate_profile,
                parsed_document=parsed_document,
                job_description=job_description,
                ats_audit=ats_audit,
                match_analysis=match_analysis,
                session_id=session_id,
                run_id=run_id,
                cv_rewrite=cv_rewrite,
                cover_letter=cover_letter,
                interview_prep=interview_prep,
                cv_retry_count=cv_retry_count,
                cover_letter_retry_count=cover_letter_retry_count,
                interview_prep_retry_count=interview_prep_retry_count,
                retry_notes=retry_notes,
                requested_tones=requested_tones,
                retryable_artifact_keys=allowed_retry_keys,
            )

            if not retried:
                logger.info(
                    "Session %s: claim validation retries exhausted or no implicated "
                    "artifacts left",
                    session_id,
                )
                return (
                    cv_rewrite,
                    cover_letter,
                    interview_prep,
                    claim_validation,
                    validation_warnings,
                )

    def _handle_claim_validation_review_error(
        self,
        *,
        error: ClaimValidationArtifactReviewError,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        job_description: ParsedDocument | None,
        ats_audit: ATSAuditResult | None,
        match_analysis: MatchAnalysisResult,
        session_id: str,
        run_id: str,
        cv_rewrite: CVRewriteResult | None,
        cover_letter: CoverLetterResult | None,
        interview_prep: InterviewPrepResult | None,
        cv_retry_count: int,
        cover_letter_retry_count: int,
        interview_prep_retry_count: int,
        retry_notes: dict[str, list[str]],
        requested_tones: tuple[CoverLetterTone, ...] | list[CoverLetterTone] | None,
        retryable_artifact_keys: set[str],
    ) -> tuple[
        CVRewriteResult | None,
        CoverLetterResult | None,
        InterviewPrepResult | None,
        int,
        int,
        int,
        dict[str, list[str]],
        bool,
        str,
    ]:
        """Retry implicated artifacts after a claim-validation review-shape failure."""

        implicated_keys = set(error.artifact_keys)
        retried = False
        cv_rewrite, cv_retry_count, retry_notes["cv_rewrite"], cv_rewrite_retried = (
            self._retry_cv_rewrite_after_review_error(
                implicated_keys=implicated_keys,
                retryable_artifact_keys=retryable_artifact_keys,
                error=error,
                candidate_profile=candidate_profile,
                parsed_document=parsed_document,
                job_description=job_description,
                ats_audit=ats_audit,
                match_analysis=match_analysis,
                session_id=session_id,
                run_id=run_id,
                cv_rewrite=cv_rewrite,
                cv_retry_count=cv_retry_count,
                retry_notes=retry_notes["cv_rewrite"],
            )
        )
        retried = retried or cv_rewrite_retried
        (
            cover_letter,
            cover_letter_retry_count,
            retry_notes["cover_letter"],
            cover_letter_retried,
        ) = self._retry_cover_letter_after_review_error(
            implicated_keys=implicated_keys,
            retryable_artifact_keys=retryable_artifact_keys,
            error=error,
            candidate_profile=candidate_profile,
            parsed_document=parsed_document,
            job_description=job_description,
            match_analysis=match_analysis,
            session_id=session_id,
            run_id=run_id,
            cover_letter=cover_letter,
            cover_letter_retry_count=cover_letter_retry_count,
            retry_notes=retry_notes["cover_letter"],
            requested_tones=requested_tones,
        )
        retried = retried or cover_letter_retried
        (
            interview_prep,
            interview_prep_retry_count,
            retry_notes["interview_prep"],
            interview_retried,
        ) = self._retry_interview_prep_after_review_error(
            implicated_keys=implicated_keys,
            retryable_artifact_keys=retryable_artifact_keys,
            error=error,
            candidate_profile=candidate_profile,
            parsed_document=parsed_document,
            job_description=job_description,
            match_analysis=match_analysis,
            session_id=session_id,
            run_id=run_id,
            interview_prep=interview_prep,
            interview_prep_retry_count=interview_prep_retry_count,
            retry_notes=retry_notes["interview_prep"],
        )
        retried = retried or interview_retried
        warning = self._claim_validation_review_error_warning(error)
        if not retried:
            logger.warning("Session %s: %s", session_id, warning)
        return (
            cv_rewrite,
            cover_letter,
            interview_prep,
            cv_retry_count,
            cover_letter_retry_count,
            interview_prep_retry_count,
            retry_notes,
            retried,
            warning,
        )

    def _group_retry_claims(
        self,
        validation_result: ClaimValidationResult,
    ) -> dict[str, list[ClaimValidationFinding]]:
        return {
            "cover_letter": (
                list(validation_result.cover_letter_review.unsupported_findings)
                if validation_result.cover_letter_review is not None
                else []
            ),
            "cv_rewrite": (
                list(validation_result.cv_rewrite_review.unsupported_findings)
                if validation_result.cv_rewrite_review is not None
                else []
            ),
            "interview_prep": (
                list(validation_result.interview_prep_review.unsupported_findings)
                if validation_result.interview_prep_review is not None
                else []
            ),
        }

    def _retry_cv_rewrite_after_review_error(
        self,
        *,
        implicated_keys: set[str],
        retryable_artifact_keys: set[str],
        error: ClaimValidationArtifactReviewError,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        job_description: ParsedDocument | None,
        ats_audit: ATSAuditResult | None,
        match_analysis: MatchAnalysisResult,
        session_id: str,
        run_id: str,
        cv_rewrite: CVRewriteResult | None,
        cv_retry_count: int,
        retry_notes: list[str],
    ) -> tuple[CVRewriteResult | None, int, list[str], bool]:
        """Retry the CV rewrite after a claim-validation review error when implicated."""

        if (
            cv_rewrite is None
            or ats_audit is None
            or "cv_rewrite" not in implicated_keys
            or "cv_rewrite" not in retryable_artifact_keys
        ):
            return cv_rewrite, cv_retry_count, retry_notes, False
        return self._retry_claim_validation_artifact(
            artifact_label="CV rewrite",
            artifact=cv_rewrite,
            retry_count=cv_retry_count,
            retry_limit=self._settings.retries,
            session_id=session_id,
            retry_notes=retry_notes,
            feedback_builder=lambda: self._build_claim_validation_error_feedback(
                artifact_label="CV rewrite",
                error=error,
                additional_notes=retry_notes,
            ),
            retry_operation=lambda feedback: self._get_cv_rewrite_service().rewrite_cv(
                candidate_profile,
                parsed_document,
                ats_audit,
                match_analysis,
                session_id,
                job_description=job_description,
                revision_feedback=feedback,
                run_id=run_id,
            )[0],
        )

    def _retry_cover_letter_after_review_error(
        self,
        *,
        implicated_keys: set[str],
        retryable_artifact_keys: set[str],
        error: ClaimValidationArtifactReviewError,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        job_description: ParsedDocument | None,
        match_analysis: MatchAnalysisResult,
        session_id: str,
        run_id: str,
        cover_letter: CoverLetterResult | None,
        cover_letter_retry_count: int,
        retry_notes: list[str],
        requested_tones: tuple[CoverLetterTone, ...] | list[CoverLetterTone] | None,
    ) -> tuple[CoverLetterResult | None, int, list[str], bool]:
        """Retry the cover letter after a claim-validation review error when implicated."""

        if (
            cover_letter is None
            or "cover_letter" not in implicated_keys
            or "cover_letter" not in retryable_artifact_keys
        ):
            return cover_letter, cover_letter_retry_count, retry_notes, False
        return self._retry_claim_validation_artifact(
            artifact_label="Cover letter",
            artifact=cover_letter,
            retry_count=cover_letter_retry_count,
            retry_limit=self._settings.retries,
            session_id=session_id,
            retry_notes=retry_notes,
            feedback_builder=lambda: self._build_claim_validation_error_feedback(
                artifact_label="Cover letter",
                error=error,
                additional_notes=retry_notes,
            ),
            retry_operation=lambda feedback: (
                self._get_cover_letter_service().generate_cover_letters(
                    candidate_profile,
                    parsed_document,
                    match_analysis,
                    session_id,
                    job_description=job_description,
                    requested_tones=requested_tones,
                    revision_feedback=feedback,
                    run_id=run_id,
                )[0]
            ),
        )

    def _retry_interview_prep_after_review_error(
        self,
        *,
        implicated_keys: set[str],
        retryable_artifact_keys: set[str],
        error: ClaimValidationArtifactReviewError,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        job_description: ParsedDocument | None,
        match_analysis: MatchAnalysisResult,
        session_id: str,
        run_id: str,
        interview_prep: InterviewPrepResult | None,
        interview_prep_retry_count: int,
        retry_notes: list[str],
    ) -> tuple[InterviewPrepResult | None, int, list[str], bool]:
        """Retry interview prep after a claim-validation review error when implicated."""

        if (
            interview_prep is None
            or "interview_prep" not in implicated_keys
            or "interview_prep" not in retryable_artifact_keys
        ):
            return interview_prep, interview_prep_retry_count, retry_notes, False
        return self._retry_claim_validation_artifact(
            artifact_label="Interview prep",
            artifact=interview_prep,
            retry_count=interview_prep_retry_count,
            retry_limit=self._settings.retries,
            session_id=session_id,
            retry_notes=retry_notes,
            feedback_builder=lambda: self._build_claim_validation_error_feedback(
                artifact_label="Interview prep",
                error=error,
                additional_notes=retry_notes,
            ),
            retry_operation=lambda feedback: (
                self._get_interview_prep_service().generate_interview_prep(
                    candidate_profile,
                    parsed_document,
                    match_analysis,
                    session_id,
                    job_description=job_description,
                    revision_feedback=feedback,
                    run_id=run_id,
                )
            ),
        )

    def _retry_cv_rewrite_after_validation(
        self,
        *,
        claim_validation: ClaimValidationResult,
        retry_claims: dict[str, list[ClaimValidationFinding]],
        retryable_artifact_keys: set[str],
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        job_description: ParsedDocument | None,
        ats_audit: ATSAuditResult | None,
        match_analysis: MatchAnalysisResult,
        session_id: str,
        run_id: str,
        cv_rewrite: CVRewriteResult | None,
        cv_retry_count: int,
        retry_notes: list[str],
    ) -> tuple[CVRewriteResult | None, int, list[str], bool]:
        """Retry CV rewrite after unsupported claim findings when implicated."""

        if (
            cv_rewrite is None
            or ats_audit is None
            or not retry_claims["cv_rewrite"]
            or "cv_rewrite" not in retryable_artifact_keys
        ):
            return cv_rewrite, cv_retry_count, retry_notes, False
        return self._retry_claim_validation_artifact(
            artifact_label="CV rewrite",
            artifact=cv_rewrite,
            retry_count=cv_retry_count,
            retry_limit=self._settings.retries,
            session_id=session_id,
            retry_notes=retry_notes,
            feedback_builder=lambda: self._build_claim_validation_feedback(
                artifact_label="CV rewrite",
                artifact_review=claim_validation.cv_rewrite_review,
                additional_notes=retry_notes,
            ),
            retry_operation=lambda feedback: self._get_cv_rewrite_service().rewrite_cv(
                candidate_profile,
                parsed_document,
                ats_audit,
                match_analysis,
                session_id,
                job_description=job_description,
                revision_feedback=feedback,
                run_id=run_id,
            )[0],
        )

    def _retry_cover_letter_after_validation(
        self,
        *,
        claim_validation: ClaimValidationResult,
        retry_claims: dict[str, list[ClaimValidationFinding]],
        retryable_artifact_keys: set[str],
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        job_description: ParsedDocument | None,
        match_analysis: MatchAnalysisResult,
        session_id: str,
        run_id: str,
        cover_letter: CoverLetterResult | None,
        cover_letter_retry_count: int,
        retry_notes: list[str],
        requested_tones: tuple[CoverLetterTone, ...] | list[CoverLetterTone] | None,
    ) -> tuple[CoverLetterResult | None, int, list[str], bool]:
        """Retry cover letters after unsupported claim findings when implicated."""

        if (
            cover_letter is None
            or not retry_claims["cover_letter"]
            or "cover_letter" not in retryable_artifact_keys
        ):
            return cover_letter, cover_letter_retry_count, retry_notes, False
        return self._retry_claim_validation_artifact(
            artifact_label="Cover letter",
            artifact=cover_letter,
            retry_count=cover_letter_retry_count,
            retry_limit=self._settings.retries,
            session_id=session_id,
            retry_notes=retry_notes,
            feedback_builder=lambda: self._build_claim_validation_feedback(
                artifact_label="Cover letter",
                artifact_review=claim_validation.cover_letter_review,
                additional_notes=retry_notes,
            ),
            retry_operation=lambda feedback: (
                self._get_cover_letter_service().generate_cover_letters(
                    candidate_profile,
                    parsed_document,
                    match_analysis,
                    session_id,
                    job_description=job_description,
                    requested_tones=requested_tones,
                    revision_feedback=feedback,
                    run_id=run_id,
                )[0]
            ),
        )

    def _retry_interview_prep_after_validation(
        self,
        *,
        claim_validation: ClaimValidationResult,
        retry_claims: dict[str, list[ClaimValidationFinding]],
        retryable_artifact_keys: set[str],
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        job_description: ParsedDocument | None,
        match_analysis: MatchAnalysisResult,
        session_id: str,
        run_id: str,
        interview_prep: InterviewPrepResult | None,
        interview_prep_retry_count: int,
        retry_notes: list[str],
    ) -> tuple[InterviewPrepResult | None, int, list[str], bool]:
        """Retry interview prep after unsupported claim findings when implicated."""

        if (
            interview_prep is None
            or not retry_claims["interview_prep"]
            or "interview_prep" not in retryable_artifact_keys
        ):
            return interview_prep, interview_prep_retry_count, retry_notes, False
        return self._retry_claim_validation_artifact(
            artifact_label="Interview prep",
            artifact=interview_prep,
            retry_count=interview_prep_retry_count,
            retry_limit=self._settings.retries,
            session_id=session_id,
            retry_notes=retry_notes,
            feedback_builder=lambda: self._build_claim_validation_feedback(
                artifact_label="Interview prep",
                artifact_review=claim_validation.interview_prep_review,
                additional_notes=retry_notes,
            ),
            retry_operation=lambda feedback: (
                self._get_interview_prep_service().generate_interview_prep(
                    candidate_profile,
                    parsed_document,
                    match_analysis,
                    session_id,
                    job_description=job_description,
                    revision_feedback=feedback,
                    run_id=run_id,
                )
            ),
        )

    def _retry_claim_validation_after_validation(
        self,
        *,
        claim_validation: ClaimValidationResult,
        retry_claims: dict[str, list[ClaimValidationFinding]],
        retryable_artifact_keys: set[str],
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        job_description: ParsedDocument | None,
        ats_audit: ATSAuditResult | None,
        match_analysis: MatchAnalysisResult,
        session_id: str,
        run_id: str,
        cv_rewrite: CVRewriteResult | None,
        cover_letter: CoverLetterResult | None,
        interview_prep: InterviewPrepResult | None,
        cv_retry_count: int,
        cover_letter_retry_count: int,
        interview_prep_retry_count: int,
        retry_notes: dict[str, list[str]],
        requested_tones: tuple[CoverLetterTone, ...] | list[CoverLetterTone] | None,
    ) -> tuple[
        CVRewriteResult | None,
        CoverLetterResult | None,
        InterviewPrepResult | None,
        int,
        int,
        int,
        dict[str, list[str]],
        bool,
    ]:
        retried = False

        cv_rewrite, cv_retry_count, retry_notes["cv_rewrite"], cv_rewrite_retried = (
            self._retry_cv_rewrite_after_validation(
                claim_validation=claim_validation,
                retry_claims=retry_claims,
                retryable_artifact_keys=retryable_artifact_keys,
                candidate_profile=candidate_profile,
                parsed_document=parsed_document,
                job_description=job_description,
                ats_audit=ats_audit,
                match_analysis=match_analysis,
                session_id=session_id,
                run_id=run_id,
                cv_rewrite=cv_rewrite,
                cv_retry_count=cv_retry_count,
                retry_notes=retry_notes["cv_rewrite"],
            )
        )
        retried = retried or cv_rewrite_retried
        (
            cover_letter,
            cover_letter_retry_count,
            retry_notes["cover_letter"],
            cover_letter_retried,
        ) = self._retry_cover_letter_after_validation(
            claim_validation=claim_validation,
            retry_claims=retry_claims,
            retryable_artifact_keys=retryable_artifact_keys,
            candidate_profile=candidate_profile,
            parsed_document=parsed_document,
            job_description=job_description,
            match_analysis=match_analysis,
            session_id=session_id,
            run_id=run_id,
            cover_letter=cover_letter,
            cover_letter_retry_count=cover_letter_retry_count,
            retry_notes=retry_notes["cover_letter"],
            requested_tones=requested_tones,
        )
        retried = retried or cover_letter_retried
        (
            interview_prep,
            interview_prep_retry_count,
            retry_notes["interview_prep"],
            interview_prep_retried,
        ) = self._retry_interview_prep_after_validation(
            claim_validation=claim_validation,
            retry_claims=retry_claims,
            retryable_artifact_keys=retryable_artifact_keys,
            candidate_profile=candidate_profile,
            parsed_document=parsed_document,
            job_description=job_description,
            match_analysis=match_analysis,
            session_id=session_id,
            run_id=run_id,
            interview_prep=interview_prep,
            interview_prep_retry_count=interview_prep_retry_count,
            retry_notes=retry_notes["interview_prep"],
        )
        retried = retried or interview_prep_retried

        return (
            cv_rewrite,
            cover_letter,
            interview_prep,
            cv_retry_count,
            cover_letter_retry_count,
            interview_prep_retry_count,
            retry_notes,
            retried,
        )

    @staticmethod
    def _build_claim_validation_feedback(
        *,
        artifact_label: str,
        artifact_review: ClaimValidationArtifactReview | None,
        additional_notes: list[str],
    ) -> str:
        if artifact_review is None:
            return (
                f"Claim validation flagged the previous {artifact_label} draft. Regenerate that "
                "artifact conservatively and materially change any unsupported wording."
            )
        payload = {
            "artifact": artifact_label,
            "correction_objective": (
                "Regenerate only this artifact using the full context. Materially revise the "
                "implicated content instead of repeating it, and prefer omission, preserved "
                "ambiguity, or clearly future-oriented wording over unsupported factual "
                "resolution."
            ),
            "unsupported_claims_to_fix": [
                {
                    "location": finding.location,
                    "observed_text": finding.observed_text,
                    "reason": finding.reason,
                    "risk_dimension": CVAssistantOrchestrator._classify_retry_claim(finding),
                    "correction_expectation": CVAssistantOrchestrator._correction_expectation(
                        finding
                    ),
                    "safer_rewrite": finding.safer_rewrite,
                }
                for finding in artifact_review.unsupported_findings
            ],
            "retry_principles": [
                (
                    "Treat assertive candidate-facing claims more strictly than advisory or "
                    "conditional guidance."
                ),
                (
                    "Do not resolve ambiguous role status, role level, collaboration, or "
                    "readiness into stronger facts unless the source states them explicitly."
                ),
                "Keep future-oriented motivation clearly non-evidentiary.",
                (
                    "Keep editorial or conditional rewrite guidance advisory instead of "
                    "turning it into candidate facts."
                ),
                "Prefer omission over unsupported escalation.",
            ],
            "artifact_summary": artifact_review.summary,
            "additional_retry_notes": additional_notes,
        }
        return (
            f"Claim validation rejected the previous {artifact_label} draft. Use the corrective "
            "retry brief below and materially change the implicated wording.\n"
            "Corrective retry brief JSON:\n"
            f"{json.dumps(payload, indent=2, ensure_ascii=False)}"
        )

    @staticmethod
    def _build_claim_validation_error_feedback(
        *,
        artifact_label: str,
        error: ClaimValidationArtifactReviewError,
        additional_notes: list[str],
    ) -> str:
        payload = {
            "artifact": artifact_label,
            "correction_objective": (
                "Regenerate only this artifact more conservatively. Simplify or remove any "
                "claim that is not explicitly supported by the CV or role context. Prefer "
                "omission, narrower wording, or future-oriented phrasing over unsupported facts."
            ),
            "review_error": str(error),
            "retry_principles": [
                "Make every assertive candidate-facing statement directly traceable to the source CV.",
                "Do not imply collaboration, ownership, readiness, or business impact unless stated explicitly.",
                "Prefer short, concrete wording over broad motivational or persuasive language.",
                "Materially change the wording instead of repeating the same risky phrasing.",
            ],
            "additional_retry_notes": additional_notes,
        }
        return (
            f"Claim validation could not reliably review the previous {artifact_label} draft. "
            "Regenerate the artifact conservatively using the retry brief below and materially "
            "reduce unsupported or speculative wording.\n"
            "Corrective retry brief JSON:\n"
            f"{json.dumps(payload, indent=2, ensure_ascii=False)}"
        )

    @staticmethod
    def _claim_validation_review_error_warning(error: ClaimValidationArtifactReviewError) -> str:
        labels = ", ".join(key.replace("_", " ") for key in error.artifact_keys)
        return (
            "Claim validation could not reliably review "
            f"{labels}. Treat those outputs as partially unverified. Reason: {error}"
        )

    @classmethod
    def _classify_retry_claim(cls, finding: ClaimValidationFinding) -> str:
        claim_lower = f"{finding.observed_text} {finding.reason}".lower()
        if any(token in claim_lower for token in ("former", "past tense", "current", "intern")):
            return "ambiguous_role_status_or_label"
        if any(
            token in claim_lower
            for token in ("collaborat", "ownership", "team", "lead", "testing", "contribution")
        ):
            return "relationship_or_scope_escalation"
        if any(
            token in claim_lower for token in ("ready", "readiness", "business context", "apply")
        ):
            return "capability_or_readiness_escalation"
        if any(
            token in claim_lower
            for token in ("suggestion", "recommendation", "prioritized", "remove", "add degree")
        ):
            return "editorial_or_conditional_guidance"
        return "unsupported_factual_inference"

    @staticmethod
    def _correction_expectation(finding: ClaimValidationFinding) -> str:
        claim_lower = f"{finding.observed_text} {finding.reason}".lower()
        if any(token in claim_lower for token in ("former", "past tense", "current")):
            return (
                "Preserve the source ambiguity about whether the role is current or former "
                "unless the CV states that status explicitly."
            )
        if "intern" in claim_lower:
            return (
                "Keep the original role label unless the CV explicitly states a more "
                "specific level such as internship."
            )
        if any(
            token in claim_lower for token in ("collaborat", "ownership", "team", "lead", "testing")
        ):
            return (
                "Remove implied collaboration, testing, ownership, or team scope unless the "
                "source states that relationship explicitly."
            )
        if any(
            token in claim_lower for token in ("ready", "readiness", "business context", "apply")
        ):
            return (
                "Restate the idea as future-oriented interest or motivation, not current "
                "readiness or direct contribution experience."
            )
        if any(
            token in claim_lower
            for token in ("suggestion", "recommendation", "remove", "add degree")
        ):
            return (
                "Keep the item advisory or conditional only, and avoid presenting it as a "
                "factual claim about the candidate."
            )
        return (
            "Remove or restate the claim conservatively so it stays within explicit source "
            "evidence."
        )

    @classmethod
    def _next_retry_notes(
        cls,
        previous_artifact: CVRewriteResult | CoverLetterResult | InterviewPrepResult,
        new_artifact: CVRewriteResult | CoverLetterResult | InterviewPrepResult,
        existing_notes: list[str],
        *,
        session_id: str,
        artifact_label: str,
    ) -> list[str]:
        if previous_artifact.model_dump_json(exclude_none=True) != new_artifact.model_dump_json(
            exclude_none=True
        ):
            return []
        logger.info(
            "Session %s: %s retry produced materially unchanged output",
            session_id,
            artifact_label,
        )
        if cls.RETRY_NOTE_UNCHANGED_OUTPUT in existing_notes:
            return existing_notes
        return [*existing_notes, cls.RETRY_NOTE_UNCHANGED_OUTPUT]

    def _generate_interview_prep(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        session_id: str,
        run_id: str,
        job_description: ParsedDocument | None,
    ) -> InterviewPrepResult | None:
        interview_prep_service = self._get_interview_prep_service()
        interview_prep = interview_prep_service.generate_interview_prep(
            candidate_profile,
            parsed_document,
            match_result,
            session_id,
            job_description=job_description,
            run_id=run_id,
        )
        logger.info("Session %s: interview prep generated successfully", session_id)
        return interview_prep

    @staticmethod
    def _collect_grounding_warnings(
        label: str,
        review: GroundingReviewResult,
    ) -> list[str]:
        if review.verdict == "pass":
            return []
        issue_preview = ", ".join(issue.offending_text for issue in review.issues)
        suffix = f" Offending text: {issue_preview}." if issue_preview else ""
        return [f"{label} grounding review: {review.summary}.{suffix}"]

    @staticmethod
    def _collect_claim_validation_warnings(result: ClaimValidationResult) -> list[str]:
        if not result.unsupported_findings:
            return []
        return [
            "Claim validation warnings: " + "; ".join(result.unsupported_claims),
        ]

    def _get_ingestion_service(self) -> IngestionServiceProtocol:
        if self._ingestion_service is None:
            self._ingestion_service = IngestionService(settings=self._settings)
        return self._ingestion_service

    def _get_profile_extraction_service(self) -> ProfileExtractionServiceProtocol:
        if self._profile_extraction_service is None:
            self._profile_extraction_service = ProfileExtractionService(settings=self._settings)
        return self._profile_extraction_service

    def _get_ats_audit_service(self) -> ATSAuditServiceProtocol:
        if self._ats_audit_service is None:
            self._ats_audit_service = ATSAuditService(settings=self._settings)
        return self._ats_audit_service

    def _get_match_analysis_service(self) -> MatchAnalysisServiceProtocol:
        if self._match_analysis_service is None:
            self._match_analysis_service = MatchAnalysisService(settings=self._settings)
        return self._match_analysis_service

    def _get_cv_rewrite_service(self) -> CVRewriteServiceProtocol:
        if self._cv_rewrite_service is None:
            self._cv_rewrite_service = CVRewriteService(settings=self._settings)
        return self._cv_rewrite_service

    def _get_cover_letter_service(self) -> CoverLetterServiceProtocol:
        if self._cover_letter_service is None:
            self._cover_letter_service = CoverLetterService(settings=self._settings)
        return self._cover_letter_service

    def _get_claim_validation_service(self) -> ClaimValidationServiceProtocol:
        if self._claim_validation_service is None:
            self._claim_validation_service = ClaimValidationService(settings=self._settings)
        return self._claim_validation_service

    def _get_interview_prep_service(self) -> InterviewPrepServiceProtocol:
        if self._interview_prep_service is None:
            self._interview_prep_service = InterviewPrepService(settings=self._settings)
        return self._interview_prep_service

    def _get_session_store(self) -> SessionPersistenceProtocol:
        if self._session_store is None:
            self._session_store = SessionStore(settings=self._settings)
        return self._session_store

    def _get_artifact_store(self) -> ArtifactStore:
        if self._artifact_store is None:
            self._artifact_store = ArtifactStore(settings=self._settings)
        return self._artifact_store

    def _get_run_store(self) -> RunStore:
        if self._run_store is None:
            self._run_store = RunStore(settings=self._settings)
        return self._run_store

    def _get_workspace_snapshot_loader(self) -> ReviewWorkspaceSnapshotLoader:
        if self._workspace_snapshot_loader is None:
            session_store = self._get_session_store()
            if not isinstance(session_store, SessionStore):
                raise OrchestratorError(
                    "Workspace snapshot loading requires a concrete SessionStore instance."
                )
            self._workspace_snapshot_loader = ReviewWorkspaceSnapshotLoader(
                settings=self._settings,
                session_store=session_store,
                run_store=self._get_run_store(),
                artifact_store=self._get_artifact_store(),
            )
        return self._workspace_snapshot_loader


__all__ = ["AnalysisRunResult", "CVAssistantOrchestrator"]
