"""Service-boundary protocols for CVAssistantOrchestrator dependency injection."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from ai_cv_assistant.schemas.ats import ATSAuditResult
from ai_cv_assistant.schemas.candidate import CandidateProfile
from ai_cv_assistant.schemas.cover_letter import (
    ClaimValidationResult,
    CoverLetterResult,
    CoverLetterTone,
)
from ai_cv_assistant.schemas.document import ParsedDocument
from ai_cv_assistant.schemas.grounding import GroundingReviewResult
from ai_cv_assistant.schemas.interview import InterviewPrepResult
from ai_cv_assistant.schemas.matching import MatchAnalysisResult
from ai_cv_assistant.schemas.rewrite import CVRewriteResult
from ai_cv_assistant.schemas.session import SessionState


class SessionPersistenceProtocol(Protocol):
    """Persist and update typed session state during orchestration."""

    def create_session(self) -> SessionState:
        """Create and return a new session state record."""
        ...

    def get_session(
        self,
        session_id: str,
        *,
        expected_active_run_id: str | None = None,
    ) -> SessionState:
        """Load a session, optionally asserting the active run owner."""
        ...

    def update_session(
        self,
        session_id: str,
        patch: dict[str, object],
        *,
        expected_active_run_id: str | None = None,
    ) -> SessionState:
        """Patch a session and return the updated typed state."""
        ...


class IngestionServiceProtocol(Protocol):
    """Ingest uploaded CV and job-description sources into parsed documents."""

    def ingest_cv(
        self,
        file_path: str | Path,
        session_id: str,
        *,
        run_id: str | None = None,
    ) -> ParsedDocument:
        """Persist and parse the uploaded CV for a session."""
        ...

    def ingest_job_description(
        self,
        file_path: str | Path,
        session_id: str,
        *,
        run_id: str | None = None,
    ) -> ParsedDocument:
        """Persist and parse an uploaded job-description document."""
        ...

    def ingest_job_description_text(
        self,
        job_description_text: str,
        session_id: str,
        *,
        run_id: str | None = None,
    ) -> ParsedDocument:
        """Persist and parse pasted job-description text."""
        ...


class ProfileExtractionServiceProtocol(Protocol):
    """Extract a grounded candidate profile from parsed CV text."""

    def extract_profile(
        self,
        parsed_document: ParsedDocument,
        session_id: str,
        *,
        run_id: str | None = None,
    ) -> CandidateProfile:
        """Generate and persist a grounded candidate profile."""
        ...


class ATSAuditServiceProtocol(Protocol):
    """Generate a rubric-based ATS audit for a parsed CV."""

    def run_ats_audit(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        session_id: str,
        job_description: ParsedDocument | None = None,
        run_id: str | None = None,
    ) -> ATSAuditResult:
        """Run the ATS audit and persist the resulting artifact."""
        ...


class MatchAnalysisServiceProtocol(Protocol):
    """Explain CV-to-role fit from parsed evidence and requirements."""

    def run_match_analysis(
        self,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        job_description: ParsedDocument,
        session_id: str,
        run_id: str | None = None,
    ) -> MatchAnalysisResult:
        """Run semantic matching and persist the fit analysis."""
        ...


class CVRewriteServiceProtocol(Protocol):
    """Generate grounded CV rewrite guidance and review artifacts."""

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
        """Generate a rewrite plan and its grounding review."""
        ...


class CoverLetterServiceProtocol(Protocol):
    """Generate grounded cover-letter variants and review artifacts."""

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
        """Generate cover letters and the paired grounding review."""
        ...


class ClaimValidationServiceProtocol(Protocol):
    """Validate generated artifacts against parsed candidate evidence."""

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
        """Review generated artifacts and return artifact-scoped findings."""
        ...


class InterviewPrepServiceProtocol(Protocol):
    """Generate grounded interview-prep content for a target role."""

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
        """Generate and persist the interview-prep artifact."""
        ...


__all__ = [
    "ATSAuditServiceProtocol",
    "CVRewriteServiceProtocol",
    "ClaimValidationServiceProtocol",
    "CoverLetterServiceProtocol",
    "IngestionServiceProtocol",
    "InterviewPrepServiceProtocol",
    "MatchAnalysisServiceProtocol",
    "ProfileExtractionServiceProtocol",
    "SessionPersistenceProtocol",
]
