"""Default runtime composition helpers for orchestrator wiring."""

from __future__ import annotations

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.orchestrators.cv_assistant_orchestrator import CVAssistantOrchestrator
from ai_cv_assistant.orchestrators.workspace_loader import ReviewWorkspaceSnapshotLoader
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
from ai_cv_assistant.services.grounding_review_service import GroundingReviewService
from ai_cv_assistant.storage.artifact_store import ArtifactStore
from ai_cv_assistant.storage.run_store import RunStore
from ai_cv_assistant.storage.session_store import SessionStore


def build_default_cv_assistant_orchestrator(
    settings: AppSettings | None = None,
) -> CVAssistantOrchestrator:
    """Build the default orchestrator with one shared runtime dependency graph."""

    resolved_settings = settings or AppSettings()
    artifact_store = ArtifactStore(settings=resolved_settings)
    session_store = SessionStore(settings=resolved_settings)
    run_store = RunStore(settings=resolved_settings)
    grounding_review_service = GroundingReviewService(settings=resolved_settings)
    workspace_snapshot_loader = ReviewWorkspaceSnapshotLoader(
        settings=resolved_settings,
        session_store=session_store,
        run_store=run_store,
        artifact_store=artifact_store,
    )

    return CVAssistantOrchestrator(
        ingestion_service=IngestionService(
            artifact_store=artifact_store,
            session_store=session_store,
            settings=resolved_settings,
        ),
        profile_extraction_service=ProfileExtractionService(
            artifact_store=artifact_store,
            session_store=session_store,
            settings=resolved_settings,
        ),
        ats_audit_service=ATSAuditService(
            artifact_store=artifact_store,
            session_store=session_store,
            settings=resolved_settings,
        ),
        match_analysis_service=MatchAnalysisService(
            artifact_store=artifact_store,
            session_store=session_store,
            settings=resolved_settings,
        ),
        cv_rewrite_service=CVRewriteService(
            artifact_store=artifact_store,
            session_store=session_store,
            grounding_review_service=grounding_review_service,
            settings=resolved_settings,
        ),
        cover_letter_service=CoverLetterService(
            artifact_store=artifact_store,
            session_store=session_store,
            grounding_review_service=grounding_review_service,
            settings=resolved_settings,
        ),
        claim_validation_service=ClaimValidationService(
            artifact_store=artifact_store,
            session_store=session_store,
            settings=resolved_settings,
        ),
        interview_prep_service=InterviewPrepService(
            artifact_store=artifact_store,
            session_store=session_store,
            settings=resolved_settings,
        ),
        session_store=session_store,
        artifact_store=artifact_store,
        run_store=run_store,
        workspace_snapshot_loader=workspace_snapshot_loader,
        settings=resolved_settings,
    )


__all__ = ["build_default_cv_assistant_orchestrator"]
