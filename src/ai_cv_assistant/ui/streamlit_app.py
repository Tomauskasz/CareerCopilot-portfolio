"""Streamlit app entrypoint for the CareerCopilot workspace UI."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Literal, cast

import streamlit as st
from streamlit.components.v1 import html as component_html
from streamlit.delta_generator import DeltaGenerator

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.orchestrators import (
    AnalysisRunResult,
    CVAssistantOrchestrator,
    ReviewWorkspaceSnapshotLoader,
    build_default_cv_assistant_orchestrator,
)

if TYPE_CHECKING:
    from ai_cv_assistant.ui.state import AnalysisOrchestratorProtocol, RunInputs
from ai_cv_assistant.orchestrators.errors import OrchestratorError, OrchestratorInputError
from ai_cv_assistant.schemas.cover_letter import COVER_LETTER_TONES, CoverLetterTone
from ai_cv_assistant.storage import ArtifactStore, RunStore, SessionStore
from ai_cv_assistant.ui.components import (
    COVER_LETTER_RERUN_ACTION_KEY,
    SETUP_LEAD_KEY,
    SETUP_MAIN_KEY,
    SETUP_MAIN_NARROW_KEY,
    SETUP_SHELL_KEY,
    UploadedFileProtocol,
    cleanup_temp_files,
    inject_styles,
    persist_uploaded_file,
    render_result_brief,
    render_result_overview,
    render_section_intro,
    render_workspace_header,
)
from ai_cv_assistant.ui.history import (
    build_session_history_rows,
    build_session_run_rows,
    coerce_active_run_selection,
    workspace_flow_label,
)
from ai_cv_assistant.ui.markup import (
    _sidebar_meta_markup,
    _sidebar_panel_markup,
    _sidebar_status_markup,
)
from ai_cv_assistant.ui.progress import (
    RunProgressUI,
    _progress_value_from_log_message,
    _run_progress_bar_markup,
    _run_progress_markup,
    attach_streamlit_progress_logger,
    detach_streamlit_progress_logger,
    ensure_terminal_progress_logging,
)
from ai_cv_assistant.ui.setup import (
    render_action_band,
    render_cv_upload_panel,
    render_full_flow_columns,
    render_narrow_flow_columns,
    render_role_input_panel,
    render_tone_panel,
)
from ai_cv_assistant.ui.state import (
    ACTIVE_RUN_SELECTION_STATE_KEY,
    ERROR_STATE_KEY,
    FLOW_CONFIGS,
    FLOW_STATE_KEY,
    INPUT_ERROR_STATE_KEY,
    RECENT_SESSIONS_STATE_KEY,
    REOPEN_INTENT_STATE_KEY,
    RESULT_SOURCE_STATE_KEY,
    RESULT_STATE_KEY,
    RUN_EXECUTE_PENDING_STATE_KEY,
    RUN_EXECUTING_STATE_KEY,
    RUN_PROGRESS_FLOW_STATE_KEY,
    RUN_PROGRESS_MESSAGE_STATE_KEY,
    RUN_PROGRESS_STATUS_STATE_KEY,
    RUN_PROGRESS_VALUE_STATE_KEY,
    RUN_REQUESTED_STATE_KEY,
    RUN_SETUP_STATE_KEY,
    RUN_START_PENDING_STATE_KEY,
    RUNNING_STATE_KEY,
    SESSION_RUNS_STATE_KEY,
    ActiveRunSelection,
    FlowConfig,
    FlowKey,
    HistoryBrowserState,
    ReopenRunIntent,
    RunInputs,
    SetupAssessment,
    SetupState,
)
from ai_cv_assistant.ui.workspace_features import build_review_workspace_feature_slots

# These functions remain in this module
# Import them from the module directly for backwards compatibility

__all__ = [
    "RunInputs",
    "FlowKey",
    "build_orchestrator",
    "_progress_value_from_log_message",
    "_render_review_setup",
    "_run_progress_bar_markup",
    "RunProgressUI",
]


def execute_analysis(
    orchestrator: AnalysisOrchestratorProtocol,
    run_inputs: RunInputs,
) -> AnalysisRunResult:
    """Execute analysis using the orchestrator with typed inputs."""
    if run_inputs.flow_key == "full":
        return orchestrator.run_full_analysis(
            cv_file_path=run_inputs.cv_file_path,
            job_description_text=run_inputs.job_description_text,
            job_description_file_path=run_inputs.job_description_file_path,
            requested_tones=run_inputs.requested_tones,
        )
    if run_inputs.flow_key == "ats_only":
        return orchestrator.run_ats_only(
            cv_file_path=run_inputs.cv_file_path,
            job_description_text=run_inputs.job_description_text,
            job_description_file_path=run_inputs.job_description_file_path,
        )
    if run_inputs.flow_key == "cover_letter_only":
        return orchestrator.run_cover_letter_only(
            cv_file_path=run_inputs.cv_file_path,
            job_description_text=run_inputs.job_description_text,
            job_description_file_path=run_inputs.job_description_file_path,
            requested_tones=run_inputs.requested_tones,
        )
    return orchestrator.run_interview_only(
        cv_file_path=run_inputs.cv_file_path,
        job_description_text=run_inputs.job_description_text,
        job_description_file_path=run_inputs.job_description_file_path,
    )


logger = logging.getLogger(__name__)

SCROLL_TARGET_STATE_KEY = "cv_assistant_scroll_target"

MAX_COVER_LETTER_TONES = len(COVER_LETTER_TONES)


def main() -> None:
    """Render the Streamlit interface and handle user-triggered runs."""

    ensure_terminal_progress_logging()
    st.set_page_config(
        page_title="Career Copilot",
        page_icon=":briefcase:",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    inject_styles()
    _initialize_main_session_state()

    settings = AppSettings()
    history_orchestrator = _build_history_orchestrator(settings)
    _process_reopen_intent(history_orchestrator)
    latest_result = st.session_state.get(RESULT_STATE_KEY)
    latest_result = latest_result if isinstance(latest_result, AnalysisRunResult) else None
    history_state = _load_history_browser_state(history_orchestrator)

    _render_sidebar(
        settings,
        latest_result,
        history_state,
        latest_flow_label=str(st.session_state.get(FLOW_STATE_KEY, "")) or None,
        run_in_progress=bool(st.session_state.get(RUNNING_STATE_KEY)),
    )
    render_workspace_header(
        title="Career Copilot",
        subtitle=("Check how your CV holds up against a job description, then fix the gaps."),
    )
    setup_state, run_clicked, progress_region = _render_review_setup(latest_result)
    queued_run_pending = bool(st.session_state.get(RUN_REQUESTED_STATE_KEY))
    execute_pending = bool(st.session_state.get(RUN_EXECUTE_PENDING_STATE_KEY))
    start_pending = bool(st.session_state.get(RUN_START_PENDING_STATE_KEY))
    run_executing = bool(st.session_state.get(RUN_EXECUTING_STATE_KEY))
    if (
        bool(st.session_state.get(RUNNING_STATE_KEY))
        and not queued_run_pending
        and not start_pending
        and not execute_pending
        and not run_executing
    ):
        _render_active_progress_if_needed(progress_region)
    if run_clicked and _queue_analysis_run(setup_state):
        st.rerun()
    _process_pending_run_state(
        progress_region=progress_region,
        settings=settings,
    )
    _render_result_area(setup_state, history_orchestrator=history_orchestrator, settings=settings)

    _render_scroll_focus_if_needed()


def _initialize_main_session_state() -> None:
    """Initialize the Streamlit session-state keys used by the main app path."""

    st.session_state.setdefault(RUNNING_STATE_KEY, False)
    st.session_state.setdefault(RUN_REQUESTED_STATE_KEY, False)
    st.session_state.setdefault(RUN_EXECUTE_PENDING_STATE_KEY, False)
    st.session_state.setdefault(RUN_START_PENDING_STATE_KEY, False)
    st.session_state.setdefault(RUN_EXECUTING_STATE_KEY, False)
    st.session_state.setdefault(RUN_SETUP_STATE_KEY, None)
    st.session_state.setdefault(SCROLL_TARGET_STATE_KEY, None)
    st.session_state.setdefault(RESULT_SOURCE_STATE_KEY, "live")
    st.session_state.setdefault(RUN_PROGRESS_FLOW_STATE_KEY, "full")
    st.session_state.setdefault(RUN_PROGRESS_MESSAGE_STATE_KEY, "Preparing review")
    st.session_state.setdefault(RUN_PROGRESS_VALUE_STATE_KEY, 0)
    st.session_state.setdefault(RUN_PROGRESS_STATUS_STATE_KEY, "running")
    st.session_state.setdefault(RECENT_SESSIONS_STATE_KEY, ())
    st.session_state.setdefault(SESSION_RUNS_STATE_KEY, ())
    st.session_state.setdefault(ACTIVE_RUN_SELECTION_STATE_KEY, ActiveRunSelection())
    st.session_state.setdefault(REOPEN_INTENT_STATE_KEY, None)


def _reset_invalid_pending_run_state() -> None:
    """Clear pending run flags when no valid setup state is stored."""

    st.session_state[RUN_REQUESTED_STATE_KEY] = False
    st.session_state[RUNNING_STATE_KEY] = False
    st.session_state[RUN_EXECUTE_PENDING_STATE_KEY] = False
    st.session_state[RUN_START_PENDING_STATE_KEY] = False
    st.session_state[RUN_EXECUTING_STATE_KEY] = False
    st.session_state[RUN_SETUP_STATE_KEY] = None


def _process_pending_run_state(*, progress_region: DeltaGenerator, settings: AppSettings) -> None:
    """Advance the rerun-driven run lifecycle state machine."""

    if bool(st.session_state.get(RUN_REQUESTED_STATE_KEY)):
        pending_setup_state = st.session_state.get(RUN_SETUP_STATE_KEY)
        if not isinstance(pending_setup_state, SetupState):
            _reset_invalid_pending_run_state()
        else:
            st.session_state[RUN_REQUESTED_STATE_KEY] = False
            st.session_state[RUN_START_PENDING_STATE_KEY] = True
            st.rerun()

    if bool(st.session_state.get(RUN_START_PENDING_STATE_KEY)):
        st.session_state[RUN_START_PENDING_STATE_KEY] = False
        st.session_state[RUN_EXECUTE_PENDING_STATE_KEY] = True
        st.rerun()

    if bool(st.session_state.get(RUN_EXECUTE_PENDING_STATE_KEY)):
        pending_setup_state = st.session_state.get(RUN_SETUP_STATE_KEY)
        st.session_state[RUN_EXECUTE_PENDING_STATE_KEY] = False
        if not isinstance(pending_setup_state, SetupState):
            _reset_invalid_pending_run_state()
            return
        if st.session_state.get(SCROLL_TARGET_STATE_KEY) == "progress":
            st.session_state[SCROLL_TARGET_STATE_KEY] = None
            _render_scroll_focus_script(".cc-run-progress", offset=20)
        _run_analysis(
            pending_setup_state,
            progress_region=progress_region,
            already_marked_running=True,
            settings=settings,
        )
        st.rerun()


def _render_result_area(
    setup_state: SetupState,
    *,
    history_orchestrator: CVAssistantOrchestrator,
    settings: AppSettings,
) -> None:
    """Render input errors, run feedback, and any latest result sections."""

    if input_error := st.session_state.get(INPUT_ERROR_STATE_KEY):
        st.error(str(input_error))

    latest_result = st.session_state.get(RESULT_STATE_KEY)
    latest_flow_label = st.session_state.get(
        FLOW_STATE_KEY,
        FLOW_CONFIGS[setup_state.flow_key].label,
    )
    run_error = st.session_state.get(ERROR_STATE_KEY)
    _render_run_feedback(
        latest_result if isinstance(latest_result, AnalysisRunResult) else None,
        str(run_error) if isinstance(run_error, str) else None,
    )
    if not isinstance(latest_result, AnalysisRunResult):
        return

    if st.session_state.get(RESULT_SOURCE_STATE_KEY) == "history":
        st.info("Reopened from saved run history. This did not start a new analysis.")

    render_result_overview(latest_result, str(latest_flow_label))
    if st.session_state.get(SCROLL_TARGET_STATE_KEY) == "summary":
        _render_scroll_focus_script(
            ".st-key-cc-overview-intro .cc-section-intro__eyebrow",
            offset=20,
        )
        st.session_state[SCROLL_TARGET_STATE_KEY] = None
    render_result_brief(
        latest_result,
        str(latest_flow_label),
        extension_slots=build_review_workspace_feature_slots(
            current_result=latest_result,
            orchestrator=history_orchestrator,
            settings=settings,
        ),
        section_action_renderers=_build_section_rerun_actions(latest_result, settings=settings),
    )


def _build_section_rerun_actions(
    latest_result: AnalysisRunResult,
    *,
    settings: AppSettings,
) -> dict[str, Callable[[], None]]:
    rerun_actions = _available_rerun_actions(latest_result)
    if not rerun_actions:
        return {}
    current_run_id = _current_persisted_run_id(latest_result)
    if current_run_id is None:
        return {}

    session_id = latest_result.session.session_id
    section_actions: dict[str, Callable[[], None]] = {}

    if "cv_rewrite" in rerun_actions:
        section_actions["Rewrite Plan"] = lambda: _render_rewrite_rerun_action(
            session_id=session_id,
            source_run_id=current_run_id,
            settings=settings,
        )
    if "cover_letter" in rerun_actions:
        section_actions["Cover Letters"] = lambda: _render_cover_letter_rerun_action(
            result=latest_result,
            session_id=session_id,
            source_run_id=current_run_id,
            settings=settings,
        )
    if "interview_prep" in rerun_actions:
        section_actions["Interview Prep"] = lambda: _render_interview_rerun_action(
            session_id=session_id,
            source_run_id=current_run_id,
            settings=settings,
        )
    return section_actions


def _render_rewrite_rerun_action(
    *,
    session_id: str,
    source_run_id: str,
    settings: AppSettings,
) -> None:
    if st.button(
        "Regenerate rewrite plan",
        key=f"rerun-rewrite-{session_id}-{source_run_id}",
        use_container_width=False,
        disabled=bool(st.session_state.get(RUNNING_STATE_KEY)),
    ):
        _execute_persisted_rerun(
            session_id=session_id,
            source_run_id=source_run_id,
            flow_label="Rewrite Rerun",
            settings=settings,
            runner=lambda orchestrator: orchestrator.rerun_cv_rewrite(
                session_id=session_id,
                source_run_id=source_run_id,
            ),
        )


def _render_cover_letter_rerun_action(
    *,
    result: AnalysisRunResult,
    session_id: str,
    source_run_id: str,
    settings: AppSettings,
) -> None:
    default_tones = (
        [letter.tone for letter in result.cover_letter.letters]
        if result.cover_letter is not None
        else []
    )
    tone_selector_key = f"rerun-cover-tones-{session_id}-{source_run_id}"
    current_tones = tuple(
        cast(list[CoverLetterTone], st.session_state.get(tone_selector_key, default_tones))
    )
    tone_col, action_col = st.columns((1.2, 0.8), gap="small", vertical_alignment="bottom")
    with tone_col:
        selected_tones = tuple(
            cast(
                list[CoverLetterTone],
                st.multiselect(
                    "Cover-letter tones",
                    options=list(COVER_LETTER_TONES),
                    default=default_tones,
                    key=tone_selector_key,
                    disabled=bool(st.session_state.get(RUNNING_STATE_KEY)),
                    max_selections=MAX_COVER_LETTER_TONES,
                    width=_cover_letter_tones_width(current_tones),
                ),
            )
        )
    with action_col:
        with st.container(key=COVER_LETTER_RERUN_ACTION_KEY):
            if st.button(
                "Regenerate cover letters",
                key=f"rerun-cover-{session_id}-{source_run_id}",
                use_container_width=True,
                disabled=bool(st.session_state.get(RUNNING_STATE_KEY)) or not selected_tones,
            ):
                _execute_persisted_rerun(
                    session_id=session_id,
                    source_run_id=source_run_id,
                    flow_label="Cover Letters Rerun",
                    settings=settings,
                    runner=lambda orchestrator: orchestrator.rerun_cover_letters(
                        session_id=session_id,
                        source_run_id=source_run_id,
                        requested_tones=selected_tones,
                    ),
                )


def _cover_letter_tones_width(selected_tones: tuple[CoverLetterTone, ...]) -> int:
    """Return a compact width for the cover-letter tone selector."""

    estimated_width = 72 + sum(34 + (8 * len(tone)) for tone in selected_tones)
    return max(220, min(380, estimated_width))


def _render_interview_rerun_action(
    *,
    session_id: str,
    source_run_id: str,
    settings: AppSettings,
) -> None:
    if st.button(
        "Regenerate interview prep",
        key=f"rerun-interview-{session_id}-{source_run_id}",
        use_container_width=False,
        disabled=bool(st.session_state.get(RUNNING_STATE_KEY)),
    ):
        _execute_persisted_rerun(
            session_id=session_id,
            source_run_id=source_run_id,
            flow_label="Interview Prep Rerun",
            settings=settings,
            runner=lambda orchestrator: orchestrator.rerun_interview_prep(
                session_id=session_id,
                source_run_id=source_run_id,
            ),
        )


def _available_rerun_actions(latest_result: AnalysisRunResult) -> tuple[str, ...]:
    actions: list[str] = []
    if latest_result.cv_rewrite is not None:
        actions.append("cv_rewrite")
    if latest_result.cover_letter is not None:
        actions.append("cover_letter")
    if latest_result.interview_prep is not None:
        actions.append("interview_prep")
    return tuple(actions)


def _render_sidebar(
    settings: AppSettings,
    latest_result: AnalysisRunResult | None,
    history_state: HistoryBrowserState,
    *,
    latest_flow_label: str | None,
    run_in_progress: bool,
) -> None:
    st.sidebar.markdown(
        _sidebar_panel_markup(
            eyebrow="Workspace",
            title="Current Session",
            body=("Current review state, flow, and source."),
        ),
        unsafe_allow_html=True,
    )

    with st.sidebar.container(border=True):
        if latest_result is None:
            st.caption("No review is open right now.")
        else:
            current_run_id = (
                latest_result.session.active_run_id or history_state.active_selection.run_id
            )
            current_run_text = current_run_id[:8] if current_run_id else "Live"
            flow_label = latest_flow_label or "Review"
            st.markdown(
                _sidebar_meta_markup(
                    (
                        ("Session", latest_result.session.session_id[:8]),
                        ("Status", latest_result.session.status.replace("_", " ")),
                        ("Flow", flow_label),
                        ("Run", current_run_text),
                    )
                ),
                unsafe_allow_html=True,
            )
            if history_state.active_selection.run_id is not None:
                st.caption("Reopened from saved history.")
            else:
                st.caption("This is the active live review.")

    st.sidebar.markdown(
        _sidebar_panel_markup(
            eyebrow="History",
            title="Saved Reviews",
            body=("Open a saved review or switch to another run."),
        ),
        unsafe_allow_html=True,
    )

    with st.sidebar.container(border=True):
        _render_history_browser(history_state, disabled=run_in_progress)

    with st.sidebar.container(border=True):
        st.markdown(
            _sidebar_panel_markup(
                eyebrow="Environment",
                title="System",
                body=("The app is ready. It will use the configured models for analysis."),
            ),
            unsafe_allow_html=True,
        )
        if settings.openai_api_key:
            st.markdown(_sidebar_status_markup("API connected"), unsafe_allow_html=True)
        else:
            st.sidebar.warning("OPENAI_API_KEY is missing. Analysis will not run.")
        st.markdown(
            _sidebar_meta_markup(_build_environment_sidebar_items(settings)),
            unsafe_allow_html=True,
        )


def _render_history_browser(history_state: HistoryBrowserState, *, disabled: bool) -> None:
    if not history_state.recent_sessions:
        st.caption("No saved reviews yet.")
        return

    session_rows = build_session_history_rows(
        history_state.recent_sessions,
        selected_session_id=history_state.active_selection.session_id,
    )
    run_rows = build_session_run_rows(
        history_state.session_runs,
        selected_run_id=history_state.active_selection.run_id,
    )
    for row in session_rows:
        session_label = f"Session {row.session_id[:8]} · {row.status.replace('_', ' ').title()}"
        with st.expander(session_label, expanded=row.is_selected):
            st.markdown(
                f'<div class="cc-sidebar-row-title">{row.title}</div>', unsafe_allow_html=True
            )
            st.caption(row.meta)
            if st.button(
                f"Browse {row.session_id[:8]}",
                key=f"browse-session-{row.session_id}",
                use_container_width=True,
                disabled=disabled or row.is_selected,
            ):
                st.session_state[ACTIVE_RUN_SELECTION_STATE_KEY] = ActiveRunSelection(
                    session_id=row.session_id
                )
                st.rerun()

            if not row.is_selected:
                continue
            if not run_rows:
                st.caption("No saved runs for this session.")
                continue

            for run_row in run_rows:
                st.markdown(
                    f'<div class="cc-sidebar-run-title">{run_row.title}</div>',
                    unsafe_allow_html=True,
                )
                meta_parts = [run_row.meta, *run_row.metrics]
                if run_row.warning_badge is not None:
                    meta_parts.append(run_row.warning_badge)
                st.caption(" | ".join(meta_parts))
                if run_row.error_message is not None:
                    st.caption(run_row.error_message)
                if st.button(
                    f"Open {run_row.run_id[:8]}",
                    key=f"open-run-{run_row.session_id}-{run_row.run_id}",
                    use_container_width=True,
                    disabled=disabled,
                ):
                    st.session_state[ACTIVE_RUN_SELECTION_STATE_KEY] = ActiveRunSelection(
                        session_id=run_row.session_id,
                        run_id=run_row.run_id,
                    )
                    st.session_state[REOPEN_INTENT_STATE_KEY] = ReopenRunIntent(
                        session_id=run_row.session_id,
                        run_id=run_row.run_id,
                    )
                    st.rerun()


def _build_environment_sidebar_items(settings: AppSettings) -> tuple[tuple[str, str], ...]:
    return (
        ("Model", settings.openai_model),
        ("Review model", settings.grounding_review_model or settings.openai_model),
        ("Embedding model", settings.embedding_model),
        ("Retries", str(settings.retries)),
        ("Data directory", str(settings.data_dir)),
    )


def _render_review_setup(
    latest_result: AnalysisRunResult | None,
) -> tuple[SetupState, bool, DeltaGenerator]:
    run_in_progress = bool(st.session_state.get(RUNNING_STATE_KEY))

    if latest_result is None:
        setup_container = st.container(border=False)
    else:
        setup_container = st.expander("New review", expanded=False)

    with setup_container:
        with st.container(key=SETUP_SHELL_KEY):
            if run_in_progress:
                st.markdown(
                    '<div class="cc-setup-shell-lock-state" aria-hidden="true"></div>',
                    unsafe_allow_html=True,
                )
            (
                flow_key,
                flow_config,
                job_description_mode,
                cv_uploaded,
                job_description_text,
                job_description_uploaded,
                requested_tones,
            ) = _render_flow_selector(latest_result, run_in_progress)

            if flow_key in {"full", "cover_letter_only"}:
                with st.container(key=SETUP_MAIN_KEY):
                    cv_col, role_col, tone_col = render_full_flow_columns()
                    cv_uploaded = render_cv_upload_panel(cv_col, disabled=run_in_progress)
                    (
                        job_description_mode,
                        job_description_text,
                        job_description_uploaded,
                    ) = render_role_input_panel(
                        role_col,
                        flow_config,
                        lock_mode_switch=run_in_progress,
                        disabled=run_in_progress,
                    )
                    requested_tones = render_tone_panel(
                        tone_col,
                        lock_dropdown=run_in_progress,
                        disabled=run_in_progress,
                    )
            else:
                with st.container(key=SETUP_MAIN_NARROW_KEY):
                    cv_col, role_col = render_narrow_flow_columns()
                    cv_uploaded = render_cv_upload_panel(cv_col, disabled=run_in_progress)
                    (
                        job_description_mode,
                        job_description_text,
                        job_description_uploaded,
                    ) = render_role_input_panel(
                        role_col,
                        flow_config,
                        lock_mode_switch=run_in_progress,
                        disabled=run_in_progress,
                    )
                    requested_tones = ("formal",)

            setup_state = SetupState(
                flow_key=flow_key,
                cv_uploaded=cv_uploaded,
                job_description_mode=job_description_mode,
                job_description_text=job_description_text,
                job_description_uploaded=job_description_uploaded,
                requested_tones=requested_tones,
            )
            assessment = _assess_setup_state(setup_state)
            if st.session_state.get(INPUT_ERROR_STATE_KEY) is not None:
                st.session_state[INPUT_ERROR_STATE_KEY] = None

            run_clicked = render_action_band(
                flow_config,
                assessment,
                run_in_progress=run_in_progress,
            )

    with st.container(key="cc-progress-region"):
        progress_region = st.empty()

    return (
        setup_state,
        run_clicked,
        progress_region,
    )


def _render_flow_selector(
    latest_result: AnalysisRunResult | None,
    run_in_progress: bool,
) -> tuple[
    FlowKey,
    FlowConfig,
    str,
    UploadedFileProtocol | None,
    str,
    UploadedFileProtocol | None,
    tuple[CoverLetterTone, ...],
]:
    active_flow_key = cast(FlowKey, st.session_state.get(RUN_PROGRESS_FLOW_STATE_KEY, "full"))
    if run_in_progress:
        st.session_state["flow-selector"] = active_flow_key

    with st.container(key=SETUP_LEAD_KEY):
        if latest_result is None:
            render_section_intro("Start Review")
        else:
            render_section_intro(
                "Run Another Review",
                eyebrow="Need another pass?",
                subtitle=(
                    "Your last results stay visible below. Open this section when you want a new pass."
                ),
            )
        with st.container(key="flow-selector-stack"):
            flow_key = cast(
                FlowKey,
                st.radio(
                    "Review type",
                    options=list(FLOW_CONFIGS.keys()),
                    format_func=lambda key: FLOW_CONFIGS[key].label,
                    horizontal=True,
                    key="flow-selector",
                    disabled=run_in_progress,
                ),
            )
            flow_config = FLOW_CONFIGS[flow_key]
            flow_note = flow_config.setup_note
            st.caption(flow_note)

    return (
        flow_key,
        flow_config,
        "paste",
        None,
        "",
        None,
        ("formal",),
    )


def _assess_setup_state(setup_state: SetupState) -> SetupAssessment:
    """Derive readiness and guidance for the current review setup."""

    from ai_cv_assistant.ui.setup import get_pasted_job_description_status

    if setup_state.cv_uploaded is None:
        return SetupAssessment(
            is_ready=False,
            blocking_error="Upload a CV to continue.",
            guidance="Upload your CV.",
        )

    if setup_state.flow_key in {"full", "interview_only", "cover_letter_only"}:
        if setup_state.job_description_mode == "paste":
            if setup_state.job_description_text.strip():
                jd_text, is_dirty = get_pasted_job_description_status()
                if is_dirty:
                    return SetupAssessment(
                        is_ready=False,
                        blocking_error="Save the job description edits before running.",
                        guidance="Click the save button (Ctrl+Enter) to apply your edits, then run.",
                    )
            else:
                return SetupAssessment(
                    is_ready=False,
                    blocking_error="Add the job description to continue.",
                    guidance="Paste the job description.",
                )
        if (
            setup_state.job_description_mode == "upload"
            and setup_state.job_description_uploaded is None
        ):
            return SetupAssessment(
                is_ready=False,
                blocking_error="Add the job description to continue.",
                guidance="Upload the job description file.",
            )

    if (
        setup_state.flow_key in {"full", "cover_letter_only"}
        and not 1 <= len(setup_state.requested_tones) <= MAX_COVER_LETTER_TONES
    ):
        return SetupAssessment(
            is_ready=False,
            blocking_error="Pick at least one cover letter tone to continue.",
            guidance="Select one or more tones.",
        )

    if setup_state.flow_key == "ats_only":
        return SetupAssessment(
            is_ready=True,
            blocking_error=None,
            guidance="Ready. Add a job description if you want ATS feedback tied to a role.",
        )

    return SetupAssessment(
        is_ready=True,
        blocking_error=None,
        guidance="Ready to run.",
    )


def _store_run_progress_snapshot(
    flow_key: FlowKey,
    message: str,
    value: int,
    status: str,
) -> None:
    st.session_state[RUN_PROGRESS_FLOW_STATE_KEY] = flow_key
    st.session_state[RUN_PROGRESS_MESSAGE_STATE_KEY] = message
    st.session_state[RUN_PROGRESS_VALUE_STATE_KEY] = value
    st.session_state[RUN_PROGRESS_STATUS_STATE_KEY] = status


def _queue_analysis_run(setup_state: SetupState) -> bool:
    if bool(st.session_state.get(RUNNING_STATE_KEY)):
        return False

    st.session_state[RUN_SETUP_STATE_KEY] = setup_state
    st.session_state[RUN_REQUESTED_STATE_KEY] = True
    st.session_state[RUN_EXECUTE_PENDING_STATE_KEY] = False
    st.session_state[RUN_START_PENDING_STATE_KEY] = False
    st.session_state[RUN_EXECUTING_STATE_KEY] = False
    st.session_state[RUNNING_STATE_KEY] = True
    st.session_state[INPUT_ERROR_STATE_KEY] = None
    st.session_state[ERROR_STATE_KEY] = None
    st.session_state[REOPEN_INTENT_STATE_KEY] = None
    st.session_state[SCROLL_TARGET_STATE_KEY] = "progress"
    _store_run_progress_snapshot(
        setup_state.flow_key,
        "Preparing review",
        0,
        "running",
    )
    return True


def _render_active_progress_if_needed(progress_region: DeltaGenerator) -> None:
    if not bool(st.session_state.get(RUNNING_STATE_KEY)):
        return

    message = str(st.session_state.get(RUN_PROGRESS_MESSAGE_STATE_KEY, "Preparing review"))
    value = int(st.session_state.get(RUN_PROGRESS_VALUE_STATE_KEY, 0))
    status = cast(
        Literal["running", "complete", "error"],
        st.session_state.get(RUN_PROGRESS_STATUS_STATE_KEY, "running"),
    )

    progress_region.markdown(
        _run_progress_markup(
            message,
            _run_progress_bar_markup(value, state=status),
            state=status,
        ),
        unsafe_allow_html=True,
    )


def _run_analysis(
    setup_state: SetupState,
    *,
    progress_region: DeltaGenerator | None,
    settings: AppSettings,
    already_marked_running: bool = False,
) -> None:
    if bool(st.session_state.get(RUNNING_STATE_KEY)) and not already_marked_running:
        return

    if not already_marked_running:
        st.session_state[RUNNING_STATE_KEY] = True
        _store_run_progress_snapshot(
            setup_state.flow_key,
            "Preparing review",
            0,
            "running",
        )
    st.session_state[RUN_EXECUTING_STATE_KEY] = True
    validation_error = _validate_run_inputs(setup_state)
    if validation_error is not None:
        st.session_state[INPUT_ERROR_STATE_KEY] = validation_error
        st.session_state[ERROR_STATE_KEY] = None
        st.session_state[RUNNING_STATE_KEY] = False
        st.session_state[RUN_EXECUTE_PENDING_STATE_KEY] = False
        st.session_state[RUN_START_PENDING_STATE_KEY] = False
        st.session_state[RUN_EXECUTING_STATE_KEY] = False
        st.session_state[RUN_SETUP_STATE_KEY] = None
        return

    assert setup_state.cv_uploaded is not None
    temp_paths: list[Path] = []
    if progress_region is None:
        progress_region = st.empty()
    message_placeholder = progress_region
    progress_ui = RunProgressUI(
        setup_state.flow_key,
        message_placeholder,
        on_update=lambda message, value, status: _store_run_progress_snapshot(
            setup_state.flow_key,
            message,
            value,
            status,
        ),
    )
    progress_logger, previous_level, status_log_handler = attach_streamlit_progress_logger(
        progress_ui
    )
    st.session_state[INPUT_ERROR_STATE_KEY] = None
    try:
        progress_ui.initialize()
        run_inputs, temp_paths = _build_run_inputs(setup_state)
        logger.info("UI: review submitted for flow %s", setup_state.flow_key)
        progress_ui.set_running()
        result = _execute_analysis(run_inputs, settings=settings)
    except OSError:
        logger.exception("Could not stage uploaded review files.")
        progress_ui.mark_failed()
        st.session_state[ERROR_STATE_KEY] = "Uploaded files could not be saved. Upload them again."
        return
    except (OrchestratorError, OrchestratorInputError) as exc:
        progress_ui.mark_failed()
        st.session_state[ERROR_STATE_KEY] = str(exc)
        return
    except Exception:
        logger.exception("Unexpected review failure.")
        progress_ui.mark_failed()
        st.session_state[ERROR_STATE_KEY] = (
            "Review failed. Your last completed results are still shown below."
        )
        return
    finally:
        st.session_state[RUNNING_STATE_KEY] = False
        st.session_state[RUN_EXECUTE_PENDING_STATE_KEY] = False
        st.session_state[RUN_START_PENDING_STATE_KEY] = False
        st.session_state[RUN_EXECUTING_STATE_KEY] = False
        st.session_state[RUN_SETUP_STATE_KEY] = None
        detach_streamlit_progress_logger(progress_logger, previous_level, status_log_handler)
        cleanup_temp_files(temp_paths)

    progress_ui.mark_complete()
    _store_open_result(
        result,
        source="live",
        flow_label=FLOW_CONFIGS[setup_state.flow_key].label,
        settings=settings,
    )
    st.session_state[SCROLL_TARGET_STATE_KEY] = "summary"


def _execute_persisted_rerun(
    *,
    session_id: str,
    source_run_id: str,
    flow_label: str,
    settings: AppSettings,
    runner: Callable[[CVAssistantOrchestrator], AnalysisRunResult],
) -> None:
    st.session_state[RUNNING_STATE_KEY] = True
    try:
        with st.spinner(f"Regenerating from saved run {source_run_id}..."):
            result = runner(build_orchestrator(settings))
    except (OrchestratorError, OrchestratorInputError) as exc:
        st.session_state[ERROR_STATE_KEY] = str(exc)
        st.session_state[ACTIVE_RUN_SELECTION_STATE_KEY] = ActiveRunSelection(
            session_id=session_id,
            run_id=source_run_id,
        )
        st.session_state[SCROLL_TARGET_STATE_KEY] = "summary"
    except Exception:
        logger.exception("Unexpected persisted rerun failure.")
        st.session_state[ERROR_STATE_KEY] = (
            "Saved-context rerun failed. Your last usable review is still shown below."
        )
        st.session_state[ACTIVE_RUN_SELECTION_STATE_KEY] = ActiveRunSelection(
            session_id=session_id,
            run_id=source_run_id,
        )
        st.session_state[SCROLL_TARGET_STATE_KEY] = "summary"
    else:
        _store_open_result(
            result,
            source="live",
            flow_label=flow_label,
            settings=settings,
        )
        st.session_state[SCROLL_TARGET_STATE_KEY] = "summary"
        st.rerun()
    finally:
        st.session_state[RUNNING_STATE_KEY] = False


def _store_open_result(
    result: AnalysisRunResult,
    *,
    source: Literal["history", "live"],
    flow_label: str,
    settings: AppSettings,
) -> None:
    selected_run_id = _latest_run_id_for_session(result.session.session_id, settings=settings)
    if selected_run_id is not None:
        result = replace(
            result,
            session=result.session.model_copy(update={"active_run_id": selected_run_id}),
        )
    st.session_state[RESULT_STATE_KEY] = result
    st.session_state[RESULT_SOURCE_STATE_KEY] = source
    st.session_state[FLOW_STATE_KEY] = flow_label
    st.session_state[ERROR_STATE_KEY] = None
    st.session_state[INPUT_ERROR_STATE_KEY] = None
    st.session_state[ACTIVE_RUN_SELECTION_STATE_KEY] = ActiveRunSelection(
        session_id=result.session.session_id,
        run_id=selected_run_id,
    )


def _latest_run_id_for_session(session_id: str, *, settings: AppSettings) -> str | None:
    try:
        runs = _build_history_orchestrator(settings).list_session_runs(session_id)
    except OrchestratorError:
        logger.exception(
            "Persisted run selection could not be refreshed for session %s.", session_id
        )
        return None
    if not runs:
        return None
    return runs[0].run_id


def _current_persisted_run_id(latest_result: AnalysisRunResult) -> str | None:
    if isinstance(latest_result.session.active_run_id, str) and latest_result.session.active_run_id:
        return latest_result.session.active_run_id
    active_selection = st.session_state.get(ACTIVE_RUN_SELECTION_STATE_KEY)
    if (
        isinstance(active_selection, ActiveRunSelection)
        and active_selection.session_id == latest_result.session.session_id
        and isinstance(active_selection.run_id, str)
        and active_selection.run_id
    ):
        return active_selection.run_id
    return None


def _load_history_browser_state(
    orchestrator: AnalysisOrchestratorProtocol,
) -> HistoryBrowserState:
    try:
        recent_sessions = tuple(orchestrator.list_sessions())
    except OrchestratorError:
        logger.exception("Workspace session history could not be loaded.")
        recent_sessions = ()

    requested_selection = st.session_state.get(ACTIVE_RUN_SELECTION_STATE_KEY)
    active_selection = (
        requested_selection
        if isinstance(requested_selection, ActiveRunSelection)
        else ActiveRunSelection()
    )
    session_runs: tuple = ()
    if recent_sessions:
        selected_session_id = active_selection.session_id or recent_sessions[0].session_id
        if selected_session_id not in {session.session_id for session in recent_sessions}:
            selected_session_id = recent_sessions[0].session_id
        try:
            session_runs = tuple(orchestrator.list_session_runs(selected_session_id))
        except OrchestratorError:
            logger.exception(
                "Workspace run history could not be loaded for session %s.",
                selected_session_id,
            )
            session_runs = ()
        active_selection = coerce_active_run_selection(
            recent_sessions,
            session_runs,
            requested=active_selection,
        )
        if (
            active_selection.session_id != selected_session_id
            and active_selection.session_id is not None
        ):
            try:
                session_runs = tuple(orchestrator.list_session_runs(active_selection.session_id))
            except OrchestratorError:
                logger.exception(
                    "Workspace run history could not be reloaded for session %s.",
                    active_selection.session_id,
                )
                session_runs = ()
            active_selection = coerce_active_run_selection(
                recent_sessions,
                session_runs,
                requested=active_selection,
            )

    reopen_intent = st.session_state.get(REOPEN_INTENT_STATE_KEY)
    browser_state = HistoryBrowserState(
        recent_sessions=recent_sessions,
        session_runs=session_runs,
        active_selection=active_selection,
        reopen_intent=reopen_intent if isinstance(reopen_intent, ReopenRunIntent) else None,
    )
    st.session_state[RECENT_SESSIONS_STATE_KEY] = browser_state.recent_sessions
    st.session_state[SESSION_RUNS_STATE_KEY] = browser_state.session_runs
    st.session_state[ACTIVE_RUN_SELECTION_STATE_KEY] = browser_state.active_selection
    st.session_state[REOPEN_INTENT_STATE_KEY] = browser_state.reopen_intent
    return browser_state


def _process_reopen_intent(orchestrator: AnalysisOrchestratorProtocol) -> None:
    intent = st.session_state.get(REOPEN_INTENT_STATE_KEY)
    if not isinstance(intent, ReopenRunIntent):
        return

    st.session_state[REOPEN_INTENT_STATE_KEY] = None
    try:
        reopened = orchestrator.load_persisted_run_result(
            session_id=intent.session_id,
            run_id=intent.run_id,
        )
    except OrchestratorError as exc:
        st.session_state[ERROR_STATE_KEY] = str(exc)
        return

    st.session_state[RESULT_STATE_KEY] = reopened
    st.session_state[RESULT_SOURCE_STATE_KEY] = "history"
    st.session_state[ERROR_STATE_KEY] = None
    st.session_state[INPUT_ERROR_STATE_KEY] = None
    st.session_state[FLOW_STATE_KEY] = _history_flow_label(intent.run_id)
    st.session_state[ACTIVE_RUN_SELECTION_STATE_KEY] = ActiveRunSelection(
        session_id=intent.session_id,
        run_id=intent.run_id,
    )
    st.session_state[SCROLL_TARGET_STATE_KEY] = "summary"


def _history_flow_label(run_id: str) -> str:
    runs = st.session_state.get(SESSION_RUNS_STATE_KEY)
    if not isinstance(runs, tuple):
        return "Saved Review"
    for run in runs:
        flow_key = getattr(run, "flow_key", None)
        if getattr(run, "run_id", None) == run_id and isinstance(flow_key, str):
            return workspace_flow_label(flow_key)
    return "Saved Review"


def _render_scroll_focus_if_needed() -> None:
    target = st.session_state.get(SCROLL_TARGET_STATE_KEY)
    if target is None:
        return
    st.session_state[SCROLL_TARGET_STATE_KEY] = None


def _render_scroll_focus_script(selector: str, *, offset: int = 0) -> None:
    component_html(
        f"""
        <script>
        (() => {{
          const selector = {selector!r};
          const offset = {offset};
          let attempts = 0;
          const maxAttempts = 20;

          const focusTarget = () => {{
            const doc = parent.document;
            const matches = doc.querySelectorAll(selector);
            const target = matches.length ? matches[matches.length - 1] : null;
            if (!target) return false;

            // Dynamically calculate Streamlit's floating header height to prevent text clipping!
            let dynamicOffset = offset;
            const header = doc.querySelector('#root > div:nth-child(1) > div.withScreencast > div > div > div > header > div') || doc.querySelector('header');
            if (header) {{
                dynamicOffset += header.getBoundingClientRect().height;
            }}

            // Apply dynamic scroll-margin to honor both padding offset AND the header height
            if (dynamicOffset) {{
              target.style.scrollMarginTop = dynamicOffset + 'px';
            }}

            // Use block 'start' to pin target to the top of the viewport perfectly below header
            target.scrollIntoView({{ behavior: 'smooth', block: 'start' }});
            target.focus({{ preventScroll: true }});
            return true;
          }};

          const retry = () => {{
            if (focusTarget()) {{
              return;
            }}
            attempts += 1;
            if (attempts >= maxAttempts) {{
              return;
            }}
            parent.requestAnimationFrame(retry);
          }};

          parent.requestAnimationFrame(retry);
        }})();
        </script>
        """,
        height=0,
        width=0,
    )


def _render_run_feedback(latest_result: AnalysisRunResult | None, run_error: str | None) -> None:
    """Render post-run errors directly below the progress area."""

    if run_error is None:
        return

    with st.container(key="cc-warning-region"):
        if run_error is not None:
            st.error(run_error)
            if latest_result is not None:
                st.info(
                    "Your last completed review is still shown below. Fix the issue, then rerun."
                )
            return


def _validate_run_inputs(setup_state: SetupState) -> str | None:
    """Return a user-facing validation error when the current inputs are incomplete."""
    return _assess_setup_state(setup_state).blocking_error


def build_orchestrator(settings: AppSettings | None = None) -> CVAssistantOrchestrator:
    """Create the default orchestrator used by the Streamlit UI."""
    return build_default_cv_assistant_orchestrator(settings=settings)


def _build_history_orchestrator(settings: AppSettings | None = None) -> CVAssistantOrchestrator:
    """Create a lightweight orchestrator for history browsing and reopen actions."""

    resolved_settings = settings or AppSettings()
    artifact_store = ArtifactStore(settings=resolved_settings)
    session_store = SessionStore(settings=resolved_settings)
    run_store = RunStore(settings=resolved_settings)
    workspace_loader = ReviewWorkspaceSnapshotLoader(
        settings=resolved_settings,
        session_store=session_store,
        run_store=run_store,
        artifact_store=artifact_store,
    )
    return CVAssistantOrchestrator(
        session_store=session_store,
        artifact_store=artifact_store,
        run_store=run_store,
        workspace_snapshot_loader=workspace_loader,
        settings=resolved_settings,
    )


def _execute_analysis(
    run_inputs: object, *, settings: AppSettings | None = None
) -> AnalysisRunResult:
    """Dispatch the validated UI inputs to the appropriate orchestration flow."""
    from ai_cv_assistant.ui.state import AnalysisOrchestratorProtocol, RunInputs

    typed_inputs = cast(RunInputs, run_inputs)
    typed_orchestrator = cast(AnalysisOrchestratorProtocol, build_orchestrator(settings))

    if typed_inputs.flow_key == "full":
        return typed_orchestrator.run_full_analysis(
            cv_file_path=typed_inputs.cv_file_path,
            job_description_text=typed_inputs.job_description_text,
            job_description_file_path=typed_inputs.job_description_file_path,
            requested_tones=typed_inputs.requested_tones,
        )
    if typed_inputs.flow_key == "ats_only":
        return typed_orchestrator.run_ats_only(
            cv_file_path=typed_inputs.cv_file_path,
            job_description_text=typed_inputs.job_description_text,
            job_description_file_path=typed_inputs.job_description_file_path,
        )
    if typed_inputs.flow_key == "cover_letter_only":
        return typed_orchestrator.run_cover_letter_only(
            cv_file_path=typed_inputs.cv_file_path,
            job_description_text=typed_inputs.job_description_text,
            job_description_file_path=typed_inputs.job_description_file_path,
            requested_tones=typed_inputs.requested_tones,
        )
    return typed_orchestrator.run_interview_only(
        cv_file_path=typed_inputs.cv_file_path,
        job_description_text=typed_inputs.job_description_text,
        job_description_file_path=typed_inputs.job_description_file_path,
    )


def _build_run_inputs(
    setup_state: SetupState,
) -> tuple[RunInputs, list[Path]]:
    """Stage uploaded files and build typed run inputs for the orchestrator."""
    from ai_cv_assistant.ui.state import RunInputs

    temp_paths: list[Path] = []
    try:
        cv_uploaded = cast(UploadedFileProtocol, setup_state.cv_uploaded)
        cv_temp_path = persist_uploaded_file(cv_uploaded, prefix="cv")
        temp_paths.append(cv_temp_path)

        job_text: str | None = None
        job_file_path: Path | None = None
        if setup_state.job_description_mode == "paste" and setup_state.job_description_text.strip():
            job_text = setup_state.job_description_text.strip()
        if (
            setup_state.job_description_mode == "upload"
            and setup_state.job_description_uploaded is not None
        ):
            job_file_path = persist_uploaded_file(
                cast(UploadedFileProtocol, setup_state.job_description_uploaded),
                prefix="job-description",
            )
            temp_paths.append(job_file_path)

        return (
            RunInputs(
                flow_key=setup_state.flow_key,
                cv_file_path=cv_temp_path,
                job_description_text=job_text,
                job_description_file_path=job_file_path,
                requested_tones=setup_state.requested_tones,
            ),
            temp_paths,
        )
    except Exception:
        cleanup_temp_files(temp_paths)
        raise


if __name__ == "__main__":
    main()
