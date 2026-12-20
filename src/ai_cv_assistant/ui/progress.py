"""Progress UI components for Streamlit run status display."""

from __future__ import annotations

import html
import logging
import re
import sys
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Literal, cast

if TYPE_CHECKING:
    from streamlit.runtime.scriptrunner import ScriptRunContext

try:
    from streamlit.runtime.scriptrunner import add_script_run_ctx, get_script_run_ctx
except Exception:  # pragma: no cover - Streamlit runtime import is environment-specific.
    add_script_run_ctx = None
    get_script_run_ctx = None

logger = logging.getLogger(__name__)


def _capture_streamlit_script_run_ctx() -> ScriptRunContext | None:
    if get_script_run_ctx is None:
        return None
    return cast("ScriptRunContext | None", get_script_run_ctx(suppress_warning=True))


_STAGE_PROGRESS_PATTERN = re.compile(
    r"stage\s+(?P<current>\d+)\s*/\s*(?P<total>\d+)", re.IGNORECASE
)
_STEP_PREFIX_PATTERN = re.compile(r"^Step\s+\d+\s*/\s*\d+\s*:\s*", re.IGNORECASE)
_STEP_TEXT_PATTERN = re.compile(r"Step\s+(?P<current>\d+)\s*/\s*(?P<total>\d+)", re.IGNORECASE)
_STAGE_COMPLETE_PATTERN = re.compile(
    r"stage\s+(?P<current>\d+)\s*/\s*(?P<total>\d+)\s+complete\b",
    re.IGNORECASE,
)
_RETRY_PROGRESS_PATTERN = re.compile(
    r"retrying\s+(?P<artifact>cv rewrite|cover letter|interview prep)\s*\((?P<current>\d+)\s+of\s+(?P<total>\d+)\)",
    re.IGNORECASE,
)
_DRAFT_ATTEMPT_PATTERN = re.compile(
    r"(?P<artifact>cv rewrite|cover letter|interview prep)\s+draft\s+attempt\s+"
    r"(?P<current>\d+)\s+of\s+(?P<total>\d+)",
    re.IGNORECASE,
)
_CLAIM_VALIDATION_FINDINGS_PATTERN = re.compile(
    r"claim validation complete\s*\((?P<count>\d+) unsupported findings\)",
    re.IGNORECASE,
)
_TERMINAL_PROGRESS_HANDLER_NAME = "career_copilot_terminal_progress"


FlowKey = Literal["full", "ats_only", "interview_only", "cover_letter_only"]


@dataclass(slots=True, frozen=True)
class ProgressUpdate:
    """Parsed progress update emitted from runtime log lines."""

    value: int
    text: str
    allow_regress: bool = False
    retry_artifact: str | None = None
    clear_retry_artifact: str | None = None
    retry_current: int | None = None
    retry_total: int | None = None
    stage_index: int | None = None


@dataclass(slots=True, frozen=True)
class StageRetryState:
    """Retry state scoped to a specific progress stage."""

    artifact: str
    current: int | None = None
    total: int | None = None


ProgressMarker = tuple[str, int, str]

_FLOW_PROGRESS_MARKERS: dict[FlowKey, tuple[ProgressMarker, ...]] = {
    "full": (
        ("full analysis started", 3, "Step 1/12: Starting full review..."),
        ("stage 1/8 ingest cv", 6, "Step 2/12: Reading CV..."),
        ("ingesting cv document", 8, "Step 2/12: Parsing CV file..."),
        ("parsed_document ready", 15, "Step 2/12: CV parsed."),
        ("stage 2/8 ingest role context", 18, "Step 3/12: Reading role context..."),
        (
            "ingesting uploaded job description",
            20,
            "Step 3/12: Parsing uploaded job description...",
        ),
        (
            "ingesting pasted job description text",
            20,
            "Step 3/12: Parsing pasted job description...",
        ),
        ("parsed_job_description ready", 24, "Step 3/12: Role context parsed."),
        (
            "pasted job description ingestion complete",
            24,
            "Step 3/12: Role context parsed.",
        ),
        ("stage 3/8 extract candidate profile", 30, "Step 4/12: Extracting candidate profile..."),
        (
            "generating candidate profile with llm",
            33,
            "Step 4/12: Modeling candidate profile...",
        ),
        ("candidate profile ready", 36, "Step 4/12: Candidate profile ready."),
        ("stage 4/8 run ats audit", 42, "Step 5/12: Running ATS audit..."),
        ("generating ats audit with llm", 46, "Step 5/12: Scoring ATS signals..."),
        ("ats audit ready", 54, "Step 5/12: ATS audit ready."),
        ("stage 5/8 run match analysis", 56, "Step 6/12: Running match analysis..."),
        (
            "extracting role requirements",
            59,
            "Step 6/12: Extracting role requirements...",
        ),
        (
            "computing semantic matches",
            62,
            "Step 6/12: Comparing semantic fit...",
        ),
        (
            "generating match explanations",
            65,
            "Step 6/12: Drafting fit explanations...",
        ),
        ("match analysis ready", 68, "Step 6/12: Match analysis ready."),
        ("stage 6/8 generate cv rewrite", 71, "Step 7/12: Drafting CV rewrite..."),
        ("cv rewrite draft attempt", 73, "Step 7/12: Generating CV rewrite draft..."),
        (
            "cv rewrite draft generated",
            75,
            "Step 7/12: Validating CV rewrite evidence...",
        ),
        ("cv rewrite artifact ready", 77, "Step 7/12: CV rewrite ready."),
        ("stage 7/8 generate cover letters", 79, "Step 8/12: Drafting cover letters..."),
        ("cover letter draft attempt", 80, "Step 8/12: Generating cover letter draft..."),
        (
            "cover letter draft generated",
            81,
            "Step 8/12: Reviewing cover letter grounding...",
        ),
        ("cover letter artifact ready", 83, "Step 8/12: Cover letters ready."),
        (
            "stage 8/8 generate interview prep and run final claim validation",
            85,
            "Step 9/12: Building interview prep...",
        ),
        (
            "starting interview prep generation",
            86,
            "Step 9/12: Starting interview prep generation...",
        ),
        (
            "generating interview prep draft",
            87,
            "Step 9/12: Generating interview prep draft...",
        ),
        ("interview prep ready", 89, "Step 9/12: Interview prep ready."),
        (
            "running final claim validation",
            91,
            "Step 10/12: Running trust check...",
        ),
        (
            "validating generated claims with llm",
            93,
            "Step 10/12: Validating generated claims...",
        ),
        (
            "saving claim validation artifact",
            94,
            "Step 11/12: Saving trust-check results...",
        ),
        ("full analysis complete", 96, "Step 12/12: Finalizing review output..."),
    ),
    "ats_only": (
        ("ats-only analysis started", 3, "Step 1/8: Starting ATS review..."),
        ("stage 1/4 ingest cv", 10, "Step 2/8: Reading CV..."),
        ("parsed_document ready", 20, "Step 2/8: CV parsed."),
        ("stage 2/4 ingest role context", 24, "Step 3/8: Reading role context..."),
        ("parsed_job_description ready", 30, "Step 3/8: Role context parsed."),
        (
            "pasted job description ingestion complete",
            30,
            "Step 3/8: Role context parsed.",
        ),
        (
            "stage 3/4 extract candidate profile",
            44,
            "Step 4/8: Extracting candidate profile...",
        ),
        ("candidate profile ready", 54, "Step 4/8: Candidate profile ready."),
        ("stage 4/4 run ats audit", 70, "Step 5/8: Running ATS audit..."),
        ("generating ats audit with llm", 78, "Step 6/8: Scoring ATS signals..."),
        ("ats audit ready", 90, "Step 7/8: ATS audit ready."),
        ("ats-only analysis complete", 96, "Step 8/8: Finalizing ATS output..."),
    ),
    "interview_only": (
        ("interview-only analysis started", 3, "Step 1/10: Starting interview review..."),
        ("stage 1/5 ingest cv", 10, "Step 2/10: Reading CV..."),
        ("parsed_document ready", 18, "Step 2/10: CV parsed."),
        ("stage 2/5 ingest role context", 22, "Step 3/10: Reading role context..."),
        ("parsed_job_description ready", 30, "Step 3/10: Role context parsed."),
        (
            "stage 3/5 extract candidate profile",
            40,
            "Step 4/10: Extracting candidate profile...",
        ),
        ("candidate profile ready", 48, "Step 4/10: Candidate profile ready."),
        ("stage 4/5 run match analysis", 58, "Step 5/10: Running match analysis..."),
        (
            "extracting role requirements",
            62,
            "Step 5/10: Extracting role requirements...",
        ),
        (
            "computing semantic matches",
            66,
            "Step 5/10: Comparing semantic fit...",
        ),
        (
            "generating match explanations",
            70,
            "Step 5/10: Drafting fit explanations...",
        ),
        ("match analysis ready", 74, "Step 5/10: Match analysis ready."),
        (
            "stage 5/5 generate interview prep and run trust check",
            79,
            "Step 6/10: Building interview prep...",
        ),
        (
            "starting interview prep generation",
            81,
            "Step 6/10: Starting interview prep generation...",
        ),
        (
            "generating interview prep draft",
            82,
            "Step 6/10: Generating interview prep draft...",
        ),
        ("interview prep ready", 85, "Step 6/10: Interview prep ready."),
        (
            "running final claim validation",
            88,
            "Step 7/10: Running trust check...",
        ),
        (
            "validating generated claims with llm",
            91,
            "Step 8/10: Validating generated claims...",
        ),
        (
            "saving claim validation artifact",
            93,
            "Step 9/10: Saving trust-check results...",
        ),
        (
            "interview-only analysis complete",
            96,
            "Step 10/10: Finalizing interview output...",
        ),
    ),
    "cover_letter_only": (
        ("cover-letter-only analysis started", 3, "Step 1/10: Starting cover letter review..."),
        ("stage 1/5 ingest cv", 10, "Step 2/10: Reading CV..."),
        ("parsed_document ready", 18, "Step 2/10: CV parsed."),
        ("stage 2/5 ingest role context", 22, "Step 3/10: Reading role context..."),
        ("parsed_job_description ready", 30, "Step 3/10: Role context parsed."),
        (
            "pasted job description ingestion complete",
            30,
            "Step 3/10: Role context parsed.",
        ),
        (
            "stage 3/5 extract candidate profile",
            40,
            "Step 4/10: Extracting candidate profile...",
        ),
        ("candidate profile ready", 48, "Step 4/10: Candidate profile ready."),
        ("stage 4/5 run match analysis", 58, "Step 5/10: Running match analysis..."),
        (
            "extracting role requirements",
            62,
            "Step 5/10: Extracting role requirements...",
        ),
        (
            "computing semantic matches",
            66,
            "Step 5/10: Comparing semantic fit...",
        ),
        (
            "generating match explanations",
            70,
            "Step 5/10: Drafting fit explanations...",
        ),
        ("match analysis ready", 74, "Step 5/10: Match analysis ready."),
        (
            "stage 5/5 generate cover letters and run trust check",
            79,
            "Step 6/10: Writing cover letters...",
        ),
        ("cover letter draft attempt", 81, "Step 6/10: Generating cover letter draft..."),
        (
            "cover letter draft generated",
            83,
            "Step 6/10: Reviewing cover letter grounding...",
        ),
        ("cover letter artifact ready", 85, "Step 6/10: Cover letters ready."),
        (
            "running final claim validation",
            88,
            "Step 7/10: Running trust check...",
        ),
        (
            "validating generated claims with llm",
            91,
            "Step 8/10: Validating generated claims...",
        ),
        (
            "saving claim validation artifact",
            93,
            "Step 9/10: Saving trust-check results...",
        ),
        (
            "cover-letter-only analysis complete",
            96,
            "Step 10/10: Finalizing cover letter output...",
        ),
    ),
}

_RETRY_ANCHORS: dict[FlowKey, dict[str, int]] = {
    "full": {
        "cv rewrite": 71,
        "cover letter": 79,
        "interview prep": 85,
    },
    "ats_only": {},
    "interview_only": {
        "interview prep": 79,
    },
    "cover_letter_only": {
        "cover letter": 79,
    },
}

_DRAFT_ATTEMPT_ANCHORS: dict[FlowKey, dict[str, int]] = {
    "full": {
        "cv rewrite": 73,
        "cover letter": 80,
        "interview prep": 87,
    },
    "ats_only": {},
    "interview_only": {
        "interview prep": 82,
    },
    "cover_letter_only": {
        "cover letter": 81,
    },
}


def _step_index_from_text(text: str) -> int | None:
    match = _STEP_TEXT_PATTERN.search(text)
    if match is None:
        return None
    return int(match.group("current"))


def _build_flow_stage_step_map() -> dict[FlowKey, dict[int, int]]:
    mapping: dict[FlowKey, dict[int, int]] = {}
    stage_marker_pattern = re.compile(
        r"stage\s+(?P<current>\d+)\s*/\s*(?P<total>\d+)", re.IGNORECASE
    )
    for flow_key, markers in _FLOW_PROGRESS_MARKERS.items():
        flow_mapping: dict[int, int] = {}
        for marker, _value, text in markers:
            match = stage_marker_pattern.search(marker)
            if match is None:
                continue
            step_index = _step_index_from_text(text)
            if step_index is None:
                continue
            flow_mapping[int(match.group("current"))] = step_index
        mapping[flow_key] = flow_mapping
    return mapping


def _build_flow_marker_stage_map() -> dict[FlowKey, dict[str, int]]:
    mapping: dict[FlowKey, dict[str, int]] = {}
    stage_marker_pattern = re.compile(
        r"stage\s+(?P<current>\d+)\s*/\s*(?P<total>\d+)", re.IGNORECASE
    )
    for flow_key, markers in _FLOW_PROGRESS_MARKERS.items():
        flow_mapping: dict[str, int] = {}
        current_stage: int | None = None
        for marker, _value, _text in markers:
            match = stage_marker_pattern.search(marker)
            if match is not None:
                current_stage = int(match.group("current"))
            if current_stage is not None:
                flow_mapping[marker] = current_stage
        mapping[flow_key] = flow_mapping
    return mapping


_FLOW_STAGE_STEP_MAP = _build_flow_stage_step_map()
_FLOW_MARKER_STAGE_MAP = _build_flow_marker_stage_map()


class _StreamlitStatusLogHandler(logging.Handler):
    def __init__(self, progress_ui: RunProgressUI) -> None:
        super().__init__(level=logging.INFO)
        self._progress_ui = progress_ui

    def emit(self, record: logging.LogRecord) -> None:
        if record.levelno < logging.INFO:
            return
        try:
            message = self.format(record)
            self._progress_ui.append_log_message(message)
        except Exception:
            logger.debug("Failed to stream log record into Streamlit status UI.", exc_info=True)


@dataclass(slots=True)
class RunProgressUI:
    """UI for displaying run progress in Streamlit."""

    flow_key: FlowKey
    message_placeholder: object
    on_update: Callable[[str, int, Literal["running", "complete", "error"]], None] | None = None
    status: Literal["running", "complete", "error"] = "running"
    current_message: str = "Preparing review"
    current_value: int = 0
    active_stage_updates: dict[int, ProgressUpdate] = field(default_factory=dict)
    active_stage_retries: dict[int, StageRetryState] = field(default_factory=dict)
    _lock: threading.RLock = field(default_factory=threading.RLock)
    _owner_thread_id: int = field(default_factory=threading.get_ident)
    _script_run_ctx: ScriptRunContext | None = field(
        default_factory=_capture_streamlit_script_run_ctx
    )
    _bound_thread_ids: set[int] = field(default_factory=set)

    def initialize(self) -> None:
        with self._lock:
            self._render_message("Preparing review...")

    def set_running(self) -> None:
        with self._lock:
            self._render_message(self._running_progress_text())

    def append_log_message(self, message: str) -> None:
        with self._lock:
            lower_message = message.strip().lower()
            completed_stage = _completed_stage_index(self.flow_key, lower_message)
            if completed_stage is not None:
                self.active_stage_updates.pop(completed_stage, None)
                self.active_stage_retries.pop(completed_stage, None)
            parsed_progress = _progress_value_from_log_message(self.flow_key, message)
            if parsed_progress is not None:
                if parsed_progress.clear_retry_artifact is not None:
                    cleared_stage = _artifact_stage_index(
                        self.flow_key,
                        parsed_progress.clear_retry_artifact.lower(),
                    )
                    if cleared_stage is not None:
                        self.active_stage_updates.pop(cleared_stage, None)
                        self.active_stage_retries.pop(cleared_stage, None)
                if parsed_progress.stage_index is not None:
                    self.active_stage_updates[parsed_progress.stage_index] = parsed_progress
                    if parsed_progress.retry_artifact is not None:
                        self.active_stage_retries[parsed_progress.stage_index] = StageRetryState(
                            artifact=parsed_progress.retry_artifact,
                            current=parsed_progress.retry_current,
                            total=parsed_progress.retry_total,
                        )
                display_progress = parsed_progress
                display_stage = parsed_progress.stage_index
                if self.active_stage_updates:
                    earliest_stage = min(self.active_stage_updates)
                    display_progress = self.active_stage_updates[earliest_stage]
                    display_stage = earliest_stage
                allow_regress = (
                    parsed_progress.allow_regress or display_progress.value < self.current_value
                )
                self.set_progress(
                    display_progress.value,
                    display_progress.text,
                    allow_regress=allow_regress,
                    stage_index=display_stage,
                )
                return

            if self.active_stage_updates:
                earliest_stage = min(self.active_stage_updates)
                display_progress = self.active_stage_updates[earliest_stage]
                self.set_progress(
                    display_progress.value,
                    display_progress.text,
                    allow_regress=(display_progress.value < self.current_value),
                    stage_index=earliest_stage,
                )

    def mark_failed(self) -> None:
        with self._lock:
            self.status = "error"
            self.active_stage_updates.clear()
            self.active_stage_retries.clear()
            self._render_message("Review could not finish")

    def mark_complete(self) -> None:
        with self._lock:
            self.status = "complete"
            self.active_stage_updates.clear()
            self.active_stage_retries.clear()
            self.set_progress(100, "Review complete.")

    def set_progress(
        self,
        value: int,
        text: str,
        *,
        allow_regress: bool = False,
        stage_index: int | None = None,
    ) -> None:
        with self._lock:
            clamped = min(max(value, 0), 100)
            if allow_regress:
                self.current_value = clamped
            else:
                self.current_value = max(self.current_value, clamped)
            display_text = self._format_display_text(text, stage_index=stage_index)
            self.current_message = display_text
            self._render_message(display_text)

    def _format_display_text(self, text: str, *, stage_index: int | None) -> str:
        display_text = _strip_step_prefix(text)
        if stage_index is None:
            return display_text
        retry_state = self.active_stage_retries.get(stage_index)
        if retry_state is None or _message_includes_retry_context(display_text):
            return display_text
        retry_prefix = f"{retry_state.artifact} retry"
        if retry_state.current is not None and retry_state.total is not None:
            retry_prefix = f"{retry_state.artifact} retry {retry_state.current}/{retry_state.total}"
        return f"{retry_prefix}: {display_text}"

    def _render_message(self, message: str) -> None:
        self._ensure_streamlit_context_for_current_thread()
        if self.on_update is not None:
            self.on_update(message, self.current_value, self.status)
        markdown = getattr(self.message_placeholder, "markdown", None)
        if callable(markdown):
            markdown(
                _run_progress_markup(
                    message,
                    _run_progress_bar_markup(
                        self.current_value,
                        state=self.status,
                    ),
                    state=self.status,
                ),
                unsafe_allow_html=True,
            )

    def _running_progress_text(self) -> str:
        if self.flow_key == "full":
            return "Preparing full review pipeline..."
        if self.flow_key == "ats_only":
            return "Preparing ATS review pipeline..."
        if self.flow_key == "cover_letter_only":
            return "Preparing cover letter review pipeline..."
        return "Preparing interview review pipeline..."

    def _ensure_streamlit_context_for_current_thread(self) -> None:
        if self._script_run_ctx is None or add_script_run_ctx is None or get_script_run_ctx is None:
            return
        current_thread = threading.current_thread()
        current_thread_id = threading.get_ident()
        if (
            current_thread_id == self._owner_thread_id
            or current_thread_id in self._bound_thread_ids
        ):
            return
        if get_script_run_ctx(suppress_warning=True) is not None:
            self._bound_thread_ids.add(current_thread_id)
            return
        add_script_run_ctx(current_thread, self._script_run_ctx)
        self._bound_thread_ids.add(current_thread_id)


def _progress_value_from_log_message(
    flow_key: FlowKey,
    message: str,
) -> ProgressUpdate | None:
    normalized_message = message.strip()
    lower_message = normalized_message.lower()
    clear_retry_artifact = _retry_clear_artifact(flow_key, lower_message)

    retry_progress = _retry_progress_update(flow_key, lower_message)
    if retry_progress is not None:
        return retry_progress

    draft_attempt_progress = _draft_attempt_progress_update(
        flow_key,
        lower_message,
        clear_retry_artifact=clear_retry_artifact,
    )
    if draft_attempt_progress is not None:
        return draft_attempt_progress

    claim_validation_progress = _claim_validation_progress_update(flow_key, lower_message)
    if claim_validation_progress is not None:
        return claim_validation_progress

    for marker, value, text in _FLOW_PROGRESS_MARKERS[flow_key]:
        if marker in lower_message:
            return ProgressUpdate(
                value=value,
                text=text,
                clear_retry_artifact=clear_retry_artifact,
                stage_index=_FLOW_MARKER_STAGE_MAP[flow_key].get(marker),
            )

    match = _STAGE_PROGRESS_PATTERN.search(normalized_message)
    if match is not None:
        if "complete" in lower_message:
            return None
        current = int(match.group("current"))
        total = int(match.group("total"))
        if total > 0:
            progress_value = min(95, max(6, round(((current - 1) / total) * 100) + 6))
            return ProgressUpdate(
                value=progress_value,
                text=_friendly_stage_message(flow_key, normalized_message),
                clear_retry_artifact=clear_retry_artifact,
                stage_index=int(match.group("current")),
            )
    return None


def _retry_progress_update(flow_key: FlowKey, lower_message: str) -> ProgressUpdate | None:
    match = _RETRY_PROGRESS_PATTERN.search(lower_message)
    if match is not None:
        artifact = match.group("artifact")
        current = int(match.group("current"))
        total = int(match.group("total"))
        anchor = _RETRY_ANCHORS.get(flow_key, {}).get(artifact)
        if anchor is not None:
            labels = {
                "cv rewrite": "CV rewrite",
                "cover letter": "Cover letter",
                "interview prep": "Interview prep",
            }
            label = labels.get(artifact, artifact.title())
            return ProgressUpdate(
                value=anchor,
                text=f"Retrying {label} ({current}/{total}) after trust-check findings...",
                allow_regress=True,
                retry_artifact=label,
                retry_current=current,
                retry_total=total,
                stage_index=_artifact_stage_index(flow_key, artifact),
            )

    if "retrying cv rewrite generation" in lower_message:
        detail = "after validation feedback"
        if "schema/parsing failure" in lower_message:
            detail = "after schema/parsing failure"
        elif "mechanical check failure" in lower_message:
            detail = "after evidence-check failure"
        return ProgressUpdate(
            value=_RETRY_ANCHORS.get(flow_key, {}).get("cv rewrite", 71),
            text=f"Retrying CV rewrite {detail}...",
            allow_regress=True,
            retry_artifact="CV rewrite",
            stage_index=_artifact_stage_index(flow_key, "cv rewrite"),
        )

    if "retrying cover letter generation" in lower_message:
        detail = "after validation feedback"
        if "mechanical check failure" in lower_message:
            detail = "after evidence-check failure"
        return ProgressUpdate(
            value=_RETRY_ANCHORS.get(flow_key, {}).get("cover letter", 79),
            text=f"Retrying cover letter {detail}...",
            allow_regress=True,
            retry_artifact="Cover letter",
            stage_index=_artifact_stage_index(flow_key, "cover letter"),
        )

    if "retrying interview prep" in lower_message:
        detail = "after validation feedback"
        if "mechanical validation failure" in lower_message:
            detail = "after evidence-check failure"
        return ProgressUpdate(
            value=_RETRY_ANCHORS.get(flow_key, {}).get("interview prep", 79),
            text=f"Retrying interview prep {detail}...",
            allow_regress=True,
            retry_artifact="Interview prep",
            stage_index=_artifact_stage_index(flow_key, "interview prep"),
        )

    return None


def _draft_attempt_progress_update(
    flow_key: FlowKey,
    lower_message: str,
    *,
    clear_retry_artifact: str | None = None,
) -> ProgressUpdate | None:
    match = _DRAFT_ATTEMPT_PATTERN.search(lower_message)
    if match is None:
        return None

    artifact = match.group("artifact")
    current = int(match.group("current"))
    total = int(match.group("total"))
    labels = {
        "cv rewrite": "CV rewrite",
        "cover letter": "Cover letter",
        "interview prep": "Interview prep",
    }
    marker_text = {
        "cv rewrite": "Step 7/12: Generating CV rewrite draft...",
        "cover letter": (
            "Step 8/12: Generating cover letter draft..."
            if flow_key == "full"
            else "Step 6/10: Generating cover letter draft..."
        ),
        "interview prep": (
            "Step 9/12: Generating interview prep draft..."
            if flow_key == "full"
            else "Step 6/10: Generating interview prep draft..."
        ),
    }
    anchor = _RETRY_ANCHORS.get(flow_key, {}).get(artifact)
    marker_value = _DRAFT_ATTEMPT_ANCHORS.get(flow_key, {}).get(artifact, anchor or 0)
    label = labels.get(artifact, artifact.title())
    return ProgressUpdate(
        value=marker_value,
        text=f"{marker_text[artifact][:-3]} (attempt {current}/{total})...",
        allow_regress=(anchor is not None and current > 1),
        retry_artifact=label if current > 1 else None,
        clear_retry_artifact=clear_retry_artifact,
        retry_current=current if current > 1 else None,
        retry_total=total if current > 1 else None,
        stage_index=_artifact_stage_index(flow_key, artifact),
    )


def _artifact_stage_index(flow_key: FlowKey, artifact: str) -> int | None:
    artifact_stage_map: dict[FlowKey, dict[str, int]] = {
        "full": {"cv rewrite": 6, "cover letter": 7, "interview prep": 8},
        "ats_only": {},
        "interview_only": {"interview prep": 5},
        "cover_letter_only": {"cover letter": 5},
    }
    return artifact_stage_map.get(flow_key, {}).get(artifact)


def _completed_stage_index(flow_key: FlowKey, lower_message: str) -> int | None:
    match = _STAGE_COMPLETE_PATTERN.search(lower_message)
    if match is None:
        return None
    stage_index = int(match.group("current"))
    if stage_index in _FLOW_STAGE_STEP_MAP.get(flow_key, {}):
        return stage_index
    return None


def _claim_validation_progress_update(
    flow_key: FlowKey, lower_message: str
) -> ProgressUpdate | None:
    match = _CLAIM_VALIDATION_FINDINGS_PATTERN.search(lower_message)
    if match is None:
        return None
    count = int(match.group("count"))
    clear_step_text = {
        "full": "Step 12/12: Trust check clear. Finalizing...",
        "interview_only": "Step 10/10: Trust check clear. Finalizing...",
        "cover_letter_only": "Step 10/10: Trust check clear. Finalizing...",
    }
    findings_step_text = {
        "full": "Step 10/12",
        "interview_only": "Step 7/10",
        "cover_letter_only": "Step 7/10",
    }
    if count <= 0:
        return ProgressUpdate(
            value=95,
            text=clear_step_text.get(flow_key, "Step 10/10: Trust check clear. Finalizing..."),
        )
    return ProgressUpdate(
        value=88 if flow_key != "full" else 91,
        text=(
            f"{findings_step_text.get(flow_key, 'Step 10/12')}: Trust check found {count} unsupported claims. "
            "Reviewing impacted outputs..."
        ),
        allow_regress=True,
    )


def _retry_clear_artifact(flow_key: FlowKey, lower_message: str) -> str | None:
    clear_markers: tuple[tuple[str, str], ...] = (
        ("cv rewrite artifact ready", "CV rewrite"),
        ("cover letter artifact ready", "Cover letter"),
        ("interview prep ready", "Interview prep"),
        ("running final claim validation", "Interview prep"),
        ("saving claim validation artifact", "Interview prep"),
    )
    if flow_key == "interview_only":
        clear_markers = (
            ("interview prep ready", "Interview prep"),
            ("running final claim validation", "Interview prep"),
            ("saving claim validation artifact", "Interview prep"),
        )
    if flow_key == "cover_letter_only":
        clear_markers = (
            ("cover letter artifact ready", "Cover letter"),
            ("running final claim validation", "Cover letter"),
            ("saving claim validation artifact", "Cover letter"),
        )
    for marker, artifact in clear_markers:
        if marker in lower_message:
            return artifact
    return None


_ENCOURAGING_MESSAGES = [
    "Working...",
    "Still running...",
    "Checking results...",
    "Finalizing...",
    "Almost done...",
]

_PROGRESS_ENCODO_MESSAGES = [
    "Reading CV...",
    "Checking experience...",
    "Finding key signals...",
    "Checking role fit...",
    "Building candidate profile...",
    "Checking ATS signals...",
    "Comparing skills to the role...",
    "Drafting CV fixes...",
    "Writing cover letters...",
    "Preparing interview questions...",
    "Running trust checks...",
    "Checking final output...",
]


def _friendly_stage_message(flow_key: FlowKey, message: str) -> str:
    lower_message = message.lower()
    stage_messages: dict[FlowKey, tuple[tuple[str, str], ...]] = {
        "full": (
            ("ingest cv", "Step 2/12: Reading CV..."),
            ("ingest role context", "Step 3/12: Reading role context..."),
            ("extract candidate profile", "Step 4/12: Building candidate profile..."),
            ("run ats audit", "Step 5/12: Checking ATS signals..."),
            ("run match analysis", "Step 6/12: Checking role fit..."),
            ("generate cv rewrite", "Step 7/12: Drafting CV fixes..."),
            ("generate cover letters", "Step 8/12: Writing cover letters..."),
            (
                "generate interview prep and run final claim validation",
                "Step 9/12: Generating interview prep and running trust checks...",
            ),
        ),
        "ats_only": (
            ("ingest cv", "Step 2/8: Reading CV..."),
            ("ingest optional role context", "Step 3/8: Reading role context..."),
            ("extract candidate profile", "Step 4/8: Building candidate profile..."),
            ("run ats audit", "Step 5/8: Checking ATS signals..."),
        ),
        "interview_only": (
            ("ingest cv", "Step 2/10: Reading CV..."),
            ("ingest role context", "Step 3/10: Reading role context..."),
            ("extract candidate profile", "Step 4/10: Building candidate profile..."),
            ("run match analysis", "Step 5/10: Checking role fit..."),
            ("generate interview prep", "Step 6/10: Generating interview questions..."),
        ),
        "cover_letter_only": (
            ("ingest cv", "Step 2/10: Reading CV..."),
            ("ingest role context", "Step 3/10: Reading role context..."),
            ("extract candidate profile", "Step 4/10: Building candidate profile..."),
            ("run match analysis", "Step 5/10: Checking role fit..."),
            (
                "generate cover letters and run trust check",
                "Step 6/10: Writing cover letters and running trust checks...",
            ),
        ),
    }
    for marker, label in stage_messages[flow_key]:
        if marker in lower_message:
            return label
    return "Working through review steps..."


def _strip_step_prefix(text: str) -> str:
    stripped = _STEP_PREFIX_PATTERN.sub("", text.strip(), count=1)
    return stripped or text.strip()


def _message_includes_retry_context(text: str) -> bool:
    lower_text = text.lower()
    if lower_text.startswith("retrying ") or " retry " in lower_text:
        return True
    return bool(re.search(r"\(attempt\s+\d+\s*/\s*\d+\)", lower_text, re.IGNORECASE))


def _run_progress_markup(
    message: str,
    progress_markup: str = "",
    *,
    state: Literal["running", "complete", "error"],
) -> str:
    state_class = {
        "running": "is-running",
        "complete": "is-complete",
        "error": "is-error",
    }[state]
    state_chip = {
        "running": "Live",
        "complete": "Ready",
        "error": "Failed",
    }[state]
    aria_busy = "true" if state == "running" else "false"
    checkmark_svg = (
        '<span class="cc-progress-icon cc-progress-icon--check cc-success-checkmark">'
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M5 13l4 4L19 7"/></svg></span>'
    )
    icon = {
        "running": '<span class="cc-progress-icon cc-progress-icon--pulse"></span>',
        "complete": checkmark_svg,
        "error": '<span class="cc-progress-icon cc-progress-icon--alert"></span>',
    }[state]
    return (
        f'<section class="cc-run-progress {state_class}" role="status" aria-live="polite" '
        f'aria-atomic="true" aria-busy="{aria_busy}">'
        '<div class="cc-run-progress__topline">'
        f'<div class="cc-run-progress__eyebrow">{icon}<span>{html.escape(message)}</span></div>'
        f'<div class="cc-run-progress__state-chip">{html.escape(state_chip)}</div>'
        "</div>"
        f"{progress_markup}"
        "</section>"
    )


def _run_progress_bar_markup(
    value: int,
    *,
    state: Literal["running", "complete", "error"],
) -> str:
    state_class = {
        "running": "is-running",
        "complete": "is-complete",
        "error": "is-error",
    }[state]
    clamped_value = max(0, min(value, 100))
    fill_content = (
        f'<span class="cc-run-progress-bar__value">{clamped_value}%</span>'
        if clamped_value > 0
        else ""
    )
    width_style = (
        f"max({clamped_value}%, var(--cc-progress-pill-min))" if clamped_value > 0 else "0%"
    )
    return (
        f'<div class="cc-run-progress-bar {state_class}" aria-hidden="true">'
        '<div class="cc-run-progress-bar__track">'
        f'<div class="cc-run-progress-bar__fill" style="width: {width_style};">'
        f"{fill_content}"
        '<span class="cc-run-progress-bar__flare"></span>'
        "</div>"
        "</div>"
        "</div>"
    )


def attach_streamlit_progress_logger(
    progress_ui: RunProgressUI,
) -> tuple[logging.Logger, int, _StreamlitStatusLogHandler]:
    """Attach a log handler to capture progress updates for Streamlit UI."""
    progress_logger = logging.getLogger("ai_cv_assistant")
    previous_level = progress_logger.level
    progress_logger.setLevel(logging.INFO)
    status_log_handler = _StreamlitStatusLogHandler(progress_ui)
    status_log_handler.setFormatter(logging.Formatter("[%(levelname)s] %(message)s"))
    progress_logger.addHandler(status_log_handler)
    return progress_logger, previous_level, status_log_handler


def ensure_terminal_progress_logging() -> None:
    """Ensure terminal progress logging is configured."""
    progress_logger = logging.getLogger("ai_cv_assistant")
    progress_logger.setLevel(logging.INFO)
    progress_logger.propagate = False
    for handler in progress_logger.handlers:
        if getattr(handler, "name", "") == _TERMINAL_PROGRESS_HANDLER_NAME:
            return

    terminal_handler = logging.StreamHandler(sys.stderr)
    terminal_handler.set_name(_TERMINAL_PROGRESS_HANDLER_NAME)
    terminal_handler.setLevel(logging.INFO)
    terminal_handler.setFormatter(logging.Formatter("[%(levelname)s][%(threadName)s] %(message)s"))
    progress_logger.addHandler(terminal_handler)


def detach_streamlit_progress_logger(
    progress_logger: logging.Logger,
    previous_level: int,
    status_log_handler: _StreamlitStatusLogHandler,
) -> None:
    """Remove the Streamlit progress log handler and restore previous level."""
    progress_logger.removeHandler(status_log_handler)
    progress_logger.setLevel(previous_level)


__all__ = [
    "FlowKey",
    "ProgressUpdate",
    "RunProgressUI",
    "attach_streamlit_progress_logger",
    "ensure_terminal_progress_logging",
    "detach_streamlit_progress_logger",
]
