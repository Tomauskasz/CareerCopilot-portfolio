"""Schema package for typed application contracts."""

from ai_cv_assistant.schemas.ats import ATSAuditResult, ATSIssue, RewriteTarget
from ai_cv_assistant.schemas.base import ContractModel, ScoreValue
from ai_cv_assistant.schemas.candidate import (
    CandidateProfile,
    EducationItem,
    ExperienceItem,
    ProjectItem,
)
from ai_cv_assistant.schemas.cover_letter import (
    ClaimValidationArtifactReview,
    ClaimValidationFinding,
    ClaimValidationResult,
    CoverLetterResult,
    CoverLetterVariant,
)
from ai_cv_assistant.schemas.document import DocumentMetadata, ParsedDocument
from ai_cv_assistant.schemas.grounding import GroundingIssue, GroundingReviewResult
from ai_cv_assistant.schemas.interview import InterviewPrepResult, InterviewQuestion, StarHint
from ai_cv_assistant.schemas.keyword_planner import (
    KeywordCoverageStatus,
    KeywordPlacementItem,
    KeywordPlacementPlanResult,
    KeywordPlacementTarget,
)
from ai_cv_assistant.schemas.matching import MatchAnalysisResult, RequirementItem, RequirementMatch
from ai_cv_assistant.schemas.rewrite import (
    CVRewriteResult,
    RewriteExample,
    RewritePlanItem,
    RewritePlanItemKind,
    RewritePlanSection,
)
from ai_cv_assistant.schemas.run_diff import (
    AnalysisDiffResult,
    ArtifactDiffSummary,
    FindingDelta,
    ListDelta,
    MetricDelta,
)
from ai_cv_assistant.schemas.session import SessionState
from ai_cv_assistant.schemas.story_bank import (
    StoryBankResult,
    StoryCard,
    StoryEvidenceReference,
    StoryStar,
    StoryUseCase,
)
from ai_cv_assistant.schemas.tailored_cv import (
    TailoredCVBlock,
    TailoredCVDraftPackage,
    TailoredCVDraftResult,
    TailoredCVSection,
)
from ai_cv_assistant.schemas.workspace import (
    ReviewWorkspaceSnapshot,
    RunArtifactPointer,
    RunManifest,
    RunSummary,
    SessionSummary,
    WorkspaceFlowKey,
    WorkspaceMetricValue,
)

__all__ = [
    "AnalysisDiffResult",
    "ATSAuditResult",
    "ATSIssue",
    "ArtifactDiffSummary",
    "CandidateProfile",
    "ClaimValidationArtifactReview",
    "ClaimValidationFinding",
    "ClaimValidationResult",
    "ContractModel",
    "CoverLetterResult",
    "CoverLetterVariant",
    "CVRewriteResult",
    "DocumentMetadata",
    "EducationItem",
    "ExperienceItem",
    "GroundingIssue",
    "GroundingReviewResult",
    "InterviewPrepResult",
    "InterviewQuestion",
    "KeywordCoverageStatus",
    "KeywordPlacementItem",
    "KeywordPlacementPlanResult",
    "KeywordPlacementTarget",
    "ListDelta",
    "MatchAnalysisResult",
    "MetricDelta",
    "ParsedDocument",
    "ProjectItem",
    "RequirementItem",
    "RequirementMatch",
    "ReviewWorkspaceSnapshot",
    "RewriteExample",
    "RewritePlanItem",
    "RewritePlanItemKind",
    "RewritePlanSection",
    "RewriteTarget",
    "RunArtifactPointer",
    "RunManifest",
    "RunSummary",
    "ScoreValue",
    "SessionState",
    "SessionSummary",
    "StoryBankResult",
    "StoryCard",
    "StoryEvidenceReference",
    "StoryStar",
    "StoryUseCase",
    "StarHint",
    "TailoredCVBlock",
    "TailoredCVDraftPackage",
    "TailoredCVDraftResult",
    "TailoredCVSection",
    "FindingDelta",
    "WorkspaceFlowKey",
    "WorkspaceMetricValue",
]
