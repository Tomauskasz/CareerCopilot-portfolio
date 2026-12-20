"""Typed error hierarchy for service-layer failures."""


class ServiceError(Exception):
    """Base exception for service-layer failures."""


class IngestionServiceError(ServiceError):
    """Raised when document ingestion fails."""


class UnsupportedIngestionInputError(IngestionServiceError):
    """Raised when the ingestion service receives an unsupported input type."""


class EmptyJobDescriptionTextError(IngestionServiceError):
    """Raised when pasted job-description text is empty after normalization."""


class ProfileExtractionServiceError(ServiceError):
    """Raised when profile extraction fails."""


class ProfileExtractionPromptError(ProfileExtractionServiceError):
    """Raised when the profile extraction prompt asset is missing or invalid."""


class ATSAuditServiceError(ServiceError):
    """Raised when ATS audit generation fails."""


class ATSAuditPromptError(ATSAuditServiceError):
    """Raised when the ATS audit prompt asset is missing or invalid."""


class MatchAnalysisServiceError(ServiceError):
    """Raised when match analysis generation fails."""


class MatchAnalysisPromptError(MatchAnalysisServiceError):
    """Raised when the match analysis prompt asset is missing or invalid."""


class CVRewriteServiceError(ServiceError):
    """Raised when CV rewrite generation fails."""


class CVRewritePromptError(CVRewriteServiceError):
    """Raised when the CV rewrite prompt asset is missing or invalid."""


class CoverLetterServiceError(ServiceError):
    """Raised when cover letter generation fails."""


class CoverLetterPromptError(CoverLetterServiceError):
    """Raised when the cover letter prompt asset is missing or invalid."""


class ClaimValidationServiceError(ServiceError):
    """Raised when claim validation fails."""


class ClaimValidationArtifactReviewError(ClaimValidationServiceError):
    """Raised when claim validation returns an artifact-specific malformed review."""

    def __init__(self, message: str, *, artifact_keys: tuple[str, ...]) -> None:
        super().__init__(message)
        self.artifact_keys = artifact_keys


class ClaimValidationPromptError(ClaimValidationServiceError):
    """Raised when the claim validation prompt asset is missing or invalid."""


class GroundingReviewServiceError(ServiceError):
    """Raised when grounding review generation fails."""


class GroundingReviewPromptError(GroundingReviewServiceError):
    """Raised when a grounding review prompt asset is missing or invalid."""


class InterviewPrepServiceError(ServiceError):
    """Raised when interview preparation generation fails."""


class InterviewPrepPromptError(InterviewPrepServiceError):
    """Raised when the interview prep prompt asset is missing or invalid."""


class KeywordPlacementPlannerServiceError(ServiceError):
    """Raised when keyword placement planning fails."""


class StoryBankServiceError(ServiceError):
    """Raised when story-bank generation fails."""


class StoryBankPromptError(StoryBankServiceError):
    """Raised when the story-bank prompt asset is missing or invalid."""


class TailoredCVDraftServiceError(ServiceError):
    """Raised when tailored CV draft generation fails."""


class TailoredCVDraftPromptError(TailoredCVDraftServiceError):
    """Raised when the tailored CV prompt asset is missing or invalid."""


class RunDiffServiceError(ServiceError):
    """Raised when run-diff generation fails."""


__all__ = [
    "ATSAuditPromptError",
    "ATSAuditServiceError",
    "ClaimValidationArtifactReviewError",
    "ClaimValidationPromptError",
    "ClaimValidationServiceError",
    "CoverLetterPromptError",
    "CoverLetterServiceError",
    "CVRewritePromptError",
    "CVRewriteServiceError",
    "EmptyJobDescriptionTextError",
    "GroundingReviewPromptError",
    "GroundingReviewServiceError",
    "IngestionServiceError",
    "InterviewPrepPromptError",
    "InterviewPrepServiceError",
    "MatchAnalysisPromptError",
    "MatchAnalysisServiceError",
    "KeywordPlacementPlannerServiceError",
    "ProfileExtractionPromptError",
    "ProfileExtractionServiceError",
    "RunDiffServiceError",
    "ServiceError",
    "StoryBankPromptError",
    "StoryBankServiceError",
    "TailoredCVDraftPromptError",
    "TailoredCVDraftServiceError",
    "UnsupportedIngestionInputError",
]
