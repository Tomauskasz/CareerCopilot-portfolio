"""Session state contracts for orchestrated analysis runs."""

from datetime import datetime
from typing import Literal

from ai_cv_assistant.schemas.base import ContractModel

SessionStatus = Literal["created", "in_progress", "completed", "completed_with_warnings", "failed"]


class SessionState(ContractModel):
    """Persisted state for a user analysis session."""

    session_id: str
    status: SessionStatus = "created"
    active_run_id: str | None = None
    created_at: datetime
    updated_at: datetime
    uploaded_cv_path: str | None = None
    job_description_path: str | None = None
    job_description_text: str | None = None
    parsed_document_path: str | None = None
    parsed_job_description_path: str | None = None
    candidate_profile_path: str | None = None
    ats_audit_path: str | None = None
    match_analysis_path: str | None = None
    cv_rewrite_path: str | None = None
    cv_rewrite_grounding_review_path: str | None = None
    cover_letter_path: str | None = None
    cover_letter_grounding_review_path: str | None = None
    claim_validation_path: str | None = None
    interview_prep_path: str | None = None
    last_error: str | None = None


__all__ = ["SessionState", "SessionStatus"]
