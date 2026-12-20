"""Workspace snapshot loading for persisted review runs."""

from __future__ import annotations

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.ats import ATSAuditResult
from ai_cv_assistant.schemas.candidate import CandidateProfile
from ai_cv_assistant.schemas.cover_letter import (
    ClaimValidationArtifactReview,
    ClaimValidationResult,
    CoverLetterResult,
)
from ai_cv_assistant.schemas.document import ParsedDocument
from ai_cv_assistant.schemas.grounding import GroundingReviewResult
from ai_cv_assistant.schemas.interview import InterviewPrepResult
from ai_cv_assistant.schemas.keyword_planner import KeywordPlacementPlanResult
from ai_cv_assistant.schemas.matching import MatchAnalysisResult
from ai_cv_assistant.schemas.rewrite import CVRewriteResult
from ai_cv_assistant.schemas.session import SessionState
from ai_cv_assistant.schemas.story_bank import StoryBankResult
from ai_cv_assistant.schemas.tailored_cv import TailoredCVDraftResult
from ai_cv_assistant.schemas.workspace import (
    ReviewWorkspaceSnapshot,
    RunManifest,
    RunSummary,
    SessionSummary,
)
from ai_cv_assistant.storage.artifact_store import ArtifactStore
from ai_cv_assistant.storage.errors import ArtifactNotFoundError, RunStoreError
from ai_cv_assistant.storage.run_store import RunStore
from ai_cv_assistant.storage.session_store import SessionStore

_SNAPSHOT_ARTIFACT_MODELS = {
    "parsed_document": ("parsed_document", ParsedDocument),
    "parsed_job_description": ("job_description", ParsedDocument),
    "candidate_profile": ("candidate_profile", CandidateProfile),
    "ats_audit": ("ats_audit", ATSAuditResult),
    "match_analysis": ("match_analysis", MatchAnalysisResult),
    "keyword_placement_plan": ("keyword_placement_plan", KeywordPlacementPlanResult),
    "story_bank": ("story_bank", StoryBankResult),
    "cv_rewrite": ("cv_rewrite", CVRewriteResult),
    "cv_rewrite_grounding_review": (
        "cv_rewrite_grounding_review",
        GroundingReviewResult,
    ),
    "tailored_cv_draft": ("tailored_cv_draft", TailoredCVDraftResult),
    "tailored_cv_grounding_review": (
        "tailored_cv_grounding_review",
        GroundingReviewResult,
    ),
    "tailored_cv_claim_review": (
        "tailored_cv_claim_review",
        ClaimValidationArtifactReview,
    ),
    "cover_letter": ("cover_letter", CoverLetterResult),
    "cover_letter_grounding_review": (
        "cover_letter_grounding_review",
        GroundingReviewResult,
    ),
    "claim_validation": ("claim_validation", ClaimValidationResult),
    "interview_prep": ("interview_prep", InterviewPrepResult),
}


class ReviewWorkspaceSnapshotLoader:
    """Hydrate one persisted run into a typed workspace snapshot."""

    def __init__(
        self,
        *,
        settings: AppSettings | None = None,
        session_store: SessionStore | None = None,
        run_store: RunStore | None = None,
        artifact_store: ArtifactStore | None = None,
    ) -> None:
        self._settings = settings or AppSettings()
        self._session_store = session_store or SessionStore(settings=self._settings)
        self._run_store = run_store or RunStore(settings=self._settings)
        self._artifact_store = artifact_store or ArtifactStore(settings=self._settings)

    def load_snapshot(self, session_id: str, run_id: str) -> ReviewWorkspaceSnapshot:
        """Load one run snapshot from the session record, run index, and run manifest."""

        session = self._session_store.get_session(session_id)
        run = self._run_store.get_run(session_id, run_id)
        manifest = self._artifact_store.load_run_manifest(session_id, run_id)
        self._assert_manifest_matches_run_index(
            session_id=session_id, run_id=run_id, run=run, manifest=manifest
        )

        payload: dict[str, object] = {
            "session": self._to_session_summary(session),
            "run": run,
            "manifest": manifest,
        }
        for pointer in manifest.artifact_paths:
            target = _SNAPSHOT_ARTIFACT_MODELS.get(pointer.artifact_key)
            if target is None:
                continue
            field_name, model = target
            try:
                payload[field_name] = self._artifact_store.load_artifact_pointer(
                    session_id,
                    run_id,
                    pointer,
                    model=model,
                )
            except ArtifactNotFoundError:
                continue
        return ReviewWorkspaceSnapshot.model_validate(payload)

    @staticmethod
    def _assert_manifest_matches_run_index(
        *,
        session_id: str,
        run_id: str,
        run: RunSummary,
        manifest: RunManifest,
    ) -> None:
        if manifest.session_id != session_id or manifest.run_id != run_id:
            raise RunStoreError("Run manifest identity does not match the requested run.")
        if run.flow_key != manifest.flow_key:
            raise RunStoreError("Run manifest flow does not match the run index.")
        if run.status != manifest.status:
            raise RunStoreError("Run manifest status does not match the run index.")

    @staticmethod
    def _to_session_summary(session: SessionState) -> SessionSummary:
        return SessionSummary.model_validate(
            {
                "session_id": session.session_id,
                "status": session.status,
                "created_at": session.created_at,
                "updated_at": session.updated_at,
                "active_run_id": session.active_run_id,
            }
        )


__all__ = ["ReviewWorkspaceSnapshotLoader"]
