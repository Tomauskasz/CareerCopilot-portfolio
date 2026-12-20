"""Workspace browsing contracts for sessions and runs."""

from datetime import datetime
from typing import Literal

from pydantic import Field

from ai_cv_assistant.schemas.ats import ATSAuditResult
from ai_cv_assistant.schemas.base import ContractModel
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
from ai_cv_assistant.schemas.session import SessionStatus
from ai_cv_assistant.schemas.story_bank import StoryBankResult
from ai_cv_assistant.schemas.tailored_cv import TailoredCVDraftResult

WorkspaceFlowKey = Literal[
    "full",
    "ats_only",
    "interview_only",
    "cover_letter_only",
    "cv_rewrite_rerun",
    "cover_letter_rerun",
    "interview_prep_rerun",
]
WorkspaceMetricValue = int | float | str


class RunArtifactPointer(ContractModel):
    """Pointer to one persisted artifact produced by a run."""

    artifact_key: str = Field(min_length=1)
    path: str = Field(min_length=1)


class RunManifest(ContractModel):
    """Portable manifest describing one persisted run."""

    session_id: str = Field(min_length=1)
    run_id: str = Field(min_length=1)
    flow_key: WorkspaceFlowKey
    status: SessionStatus
    started_at: datetime
    completed_at: datetime | None = None
    warning_count: int = Field(default=0, ge=0)
    warnings: list[str] = Field(default_factory=list)
    artifact_paths: list[RunArtifactPointer] = Field(default_factory=list)
    latest_result_metrics: dict[str, WorkspaceMetricValue] = Field(default_factory=dict)
    error_message: str | None = Field(default=None, min_length=1)


class RunSummary(ContractModel):
    """Compact run record used for listing and selection."""

    session_id: str = Field(min_length=1)
    run_id: str = Field(min_length=1)
    flow_key: WorkspaceFlowKey
    status: SessionStatus
    started_at: datetime
    completed_at: datetime | None = None
    warning_count: int = Field(default=0, ge=0)
    latest_result_metrics: dict[str, WorkspaceMetricValue] = Field(default_factory=dict)
    error_message: str | None = Field(default=None, min_length=1)


class SessionSummary(ContractModel):
    """Compact session record used for workspace history listing."""

    session_id: str = Field(min_length=1)
    status: SessionStatus
    created_at: datetime
    updated_at: datetime
    active_run_id: str | None = None


class ReviewWorkspaceSnapshot(ContractModel):
    """Hydrated workspace view for one selected run."""

    session: SessionSummary
    run: RunSummary
    manifest: RunManifest
    parsed_document: ParsedDocument | None = None
    job_description: ParsedDocument | None = None
    candidate_profile: CandidateProfile | None = None
    ats_audit: ATSAuditResult | None = None
    match_analysis: MatchAnalysisResult | None = None
    keyword_placement_plan: KeywordPlacementPlanResult | None = None
    story_bank: StoryBankResult | None = None
    cv_rewrite: CVRewriteResult | None = None
    cv_rewrite_grounding_review: GroundingReviewResult | None = None
    tailored_cv_draft: TailoredCVDraftResult | None = None
    tailored_cv_grounding_review: GroundingReviewResult | None = None
    tailored_cv_claim_review: ClaimValidationArtifactReview | None = None
    cover_letter: CoverLetterResult | None = None
    cover_letter_grounding_review: GroundingReviewResult | None = None
    claim_validation: ClaimValidationResult | None = None
    interview_prep: InterviewPrepResult | None = None


__all__ = [
    "ReviewWorkspaceSnapshot",
    "RunArtifactPointer",
    "RunManifest",
    "RunSummary",
    "SessionSummary",
    "WorkspaceFlowKey",
    "WorkspaceMetricValue",
]
