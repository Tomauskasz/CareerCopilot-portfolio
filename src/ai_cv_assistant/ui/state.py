"""State types and configuration for the Streamlit UI."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

from ai_cv_assistant.orchestrators import AnalysisRunResult
from ai_cv_assistant.schemas.cover_letter import CoverLetterTone
from ai_cv_assistant.schemas.workspace import RunSummary, SessionSummary

RESULT_STATE_KEY = "cv_assistant_result"
RESULT_SOURCE_STATE_KEY = "cv_assistant_result_source"
FLOW_STATE_KEY = "cv_assistant_flow"
ERROR_STATE_KEY = "cv_assistant_run_error"
INPUT_ERROR_STATE_KEY = "cv_assistant_input_error"
RUNNING_STATE_KEY = "cv_assistant_run_in_progress"
RUN_REQUESTED_STATE_KEY = "cv_assistant_run_requested"
RUN_EXECUTE_PENDING_STATE_KEY = "cv_assistant_run_execute_pending"
RUN_START_PENDING_STATE_KEY = "cv_assistant_run_start_pending"
RUN_EXECUTING_STATE_KEY = "cv_assistant_run_executing"
RUN_SETUP_STATE_KEY = "cv_assistant_run_setup_state"
RUN_PROGRESS_FLOW_STATE_KEY = "cv_assistant_run_progress_flow"
RUN_PROGRESS_MESSAGE_STATE_KEY = "cv_assistant_run_progress_message"
RUN_PROGRESS_VALUE_STATE_KEY = "cv_assistant_run_progress_value"
RUN_PROGRESS_STATUS_STATE_KEY = "cv_assistant_run_progress_status"
RECENT_SESSIONS_STATE_KEY = "cv_assistant_recent_sessions"
SESSION_RUNS_STATE_KEY = "cv_assistant_session_runs"
ACTIVE_RUN_SELECTION_STATE_KEY = "cv_assistant_active_run_selection"
REOPEN_INTENT_STATE_KEY = "cv_assistant_reopen_run_intent"

FlowKey = Literal["full", "ats_only", "interview_only", "cover_letter_only"]


@dataclass(frozen=True, slots=True)
class FlowConfig:
    """Configuration for a review flow type."""

    label: str
    description: str
    deliverables: tuple[str, ...]
    role_context_required: bool
    setup_note: str


FLOW_CONFIGS: dict[str, FlowConfig] = {
    "full": FlowConfig(
        label="Full Review",
        description=(
            "Run a full review for ATS findings, fit guidance, rewrite ideas, grounded cover "
            "letters, Trust Check, and interview prep."
        ),
        deliverables=(
            "Candidate profile",
            "ATS audit",
            "Role fit",
            "Rewrite plan",
            "Cover letters",
            "Trust check",
            "Interview prep",
        ),
        role_context_required=True,
        setup_note="Best when you want one complete brief for a specific target role.",
    ),
    "ats_only": FlowConfig(
        label="ATS Audit",
        description=(
            "Review the CV for structure, keyword coverage, and likely ATS friction without "
            "running the rest of the writing workflow."
        ),
        deliverables=("Candidate profile", "ATS audit", "Keyword gaps"),
        role_context_required=False,
        setup_note="Fastest option for a quick credibility and keyword pass.",
    ),
    "interview_only": FlowConfig(
        label="Interview Prep",
        description=(
            "Focus on role fit, weak areas, and interview prep without generating cover letters."
        ),
        deliverables=("Candidate profile", "Role fit", "Interview prep"),
        role_context_required=True,
        setup_note="Best when the CV is mostly set and you want targeted prep for interviews.",
    ),
    "cover_letter_only": FlowConfig(
        label="Cover Letters",
        description=(
            "Focus on role fit, grounded cover letters, and Trust Check without running ATS or "
            "interview prep."
        ),
        deliverables=("Candidate profile", "Role fit", "Cover letters", "Trust check"),
        role_context_required=True,
        setup_note="Best when you only need tailored cover-letter drafts with a trust check.",
    ),
}


JobDescriptionMode = Literal["paste", "upload"]


@dataclass(frozen=True, slots=True)
class RunInputs:
    """Validated inputs used to launch an orchestration flow."""

    flow_key: str
    cv_file_path: Path
    job_description_text: str | None
    job_description_file_path: Path | None
    requested_tones: tuple[CoverLetterTone, ...]


@dataclass(frozen=True, slots=True)
class SetupState:
    """Current state of the review setup form."""

    flow_key: FlowKey
    cv_uploaded: object | None
    job_description_mode: JobDescriptionMode
    job_description_text: str
    job_description_uploaded: object | None
    requested_tones: tuple[CoverLetterTone, ...]


@dataclass(frozen=True, slots=True)
class SetupAssessment:
    """Assessment of whether the current setup is ready to run."""

    is_ready: bool
    blocking_error: str | None
    guidance: str


@dataclass(frozen=True, slots=True)
class ActiveRunSelection:
    """Selected persisted session and run in the UI history browser."""

    session_id: str | None = None
    run_id: str | None = None


@dataclass(frozen=True, slots=True)
class ReopenRunIntent:
    """One-shot intent to reopen a persisted run in the main workspace."""

    session_id: str
    run_id: str


@dataclass(frozen=True, slots=True)
class HistoryBrowserState:
    """Typed browser state for recent sessions and one session's run list."""

    recent_sessions: tuple[SessionSummary, ...] = ()
    session_runs: tuple[RunSummary, ...] = ()
    active_selection: ActiveRunSelection = ActiveRunSelection()
    reopen_intent: ReopenRunIntent | None = None


class AnalysisOrchestratorProtocol(Protocol):
    """Subset of orchestrator methods used by the Streamlit UI."""

    def list_sessions(self) -> tuple[SessionSummary, ...]: ...

    def list_session_runs(self, session_id: str) -> tuple[RunSummary, ...]: ...

    def load_persisted_run_result(
        self,
        *,
        session_id: str,
        run_id: str,
    ) -> AnalysisRunResult: ...

    def run_full_analysis(
        self,
        *,
        cv_file_path: str | Path,
        job_description_text: str | None = None,
        job_description_file_path: str | Path | None = None,
        session_id: str | None = None,
        requested_tones: tuple[CoverLetterTone, ...] | list[CoverLetterTone] | None = None,
    ) -> AnalysisRunResult: ...

    def run_ats_only(
        self,
        *,
        cv_file_path: str | Path,
        job_description_text: str | None = None,
        job_description_file_path: str | Path | None = None,
        session_id: str | None = None,
    ) -> AnalysisRunResult: ...

    def run_interview_only(
        self,
        *,
        cv_file_path: str | Path,
        job_description_text: str | None = None,
        job_description_file_path: str | Path | None = None,
        session_id: str | None = None,
    ) -> AnalysisRunResult: ...

    def run_cover_letter_only(
        self,
        *,
        cv_file_path: str | Path,
        job_description_text: str | None = None,
        job_description_file_path: str | Path | None = None,
        session_id: str | None = None,
        requested_tones: tuple[CoverLetterTone, ...] | list[CoverLetterTone] | None = None,
    ) -> AnalysisRunResult: ...

    def rerun_cv_rewrite(
        self,
        *,
        session_id: str,
        source_run_id: str,
    ) -> AnalysisRunResult: ...

    def rerun_cover_letters(
        self,
        *,
        session_id: str,
        source_run_id: str,
        requested_tones: tuple[CoverLetterTone, ...] | list[CoverLetterTone] | None = None,
    ) -> AnalysisRunResult: ...

    def rerun_interview_prep(
        self,
        *,
        session_id: str,
        source_run_id: str,
    ) -> AnalysisRunResult: ...


__all__ = [
    "FlowConfig",
    "FLOW_CONFIGS",
    "FlowKey",
    "JobDescriptionMode",
    "RunInputs",
    "SetupState",
    "SetupAssessment",
    "AnalysisOrchestratorProtocol",
    "RESULT_STATE_KEY",
    "RESULT_SOURCE_STATE_KEY",
    "FLOW_STATE_KEY",
    "ERROR_STATE_KEY",
    "INPUT_ERROR_STATE_KEY",
    "RUNNING_STATE_KEY",
    "RUN_REQUESTED_STATE_KEY",
    "RUN_EXECUTE_PENDING_STATE_KEY",
    "RUN_START_PENDING_STATE_KEY",
    "RUN_SETUP_STATE_KEY",
    "RUN_PROGRESS_FLOW_STATE_KEY",
    "RUN_PROGRESS_MESSAGE_STATE_KEY",
    "RUN_PROGRESS_VALUE_STATE_KEY",
    "RUN_PROGRESS_STATUS_STATE_KEY",
    "RECENT_SESSIONS_STATE_KEY",
    "SESSION_RUNS_STATE_KEY",
    "ACTIVE_RUN_SELECTION_STATE_KEY",
    "REOPEN_INTENT_STATE_KEY",
    "ActiveRunSelection",
    "ReopenRunIntent",
    "HistoryBrowserState",
]
