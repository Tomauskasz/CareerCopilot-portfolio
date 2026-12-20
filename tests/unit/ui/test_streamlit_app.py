from __future__ import annotations

import logging
import threading
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import cast

import pytest
from streamlit.delta_generator import DeltaGenerator

import ai_cv_assistant.ui.progress as progress_module
import ai_cv_assistant.ui.streamlit_app as streamlit_app
from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.orchestrators import AnalysisRunResult
from ai_cv_assistant.schemas.session import SessionState
from ai_cv_assistant.schemas.workspace import RunSummary, SessionSummary
from ai_cv_assistant.ui.components import ACTION_BAND_KEY, SETUP_MAIN_KEY
from ai_cv_assistant.ui.progress import (
    RunProgressUI,
    attach_streamlit_progress_logger,
    detach_streamlit_progress_logger,
    ensure_terminal_progress_logging,
)
from ai_cv_assistant.ui.streamlit_app import (
    FlowKey,
    RunInputs,
    SetupState,
    _assess_setup_state,
    _build_environment_sidebar_items,
    _build_run_inputs,
    _progress_value_from_log_message,
    _queue_analysis_run,
    _render_active_progress_if_needed,
    _render_review_setup,
    _render_run_feedback,
    _run_progress_bar_markup,
    _validate_run_inputs,
    execute_analysis,
)


@dataclass
class FakeOrchestrator:
    last_call: tuple[str, dict[str, object]] | None = None

    def list_sessions(self) -> tuple[SessionSummary, ...]:
        return ()

    def list_session_runs(self, session_id: str) -> tuple[RunSummary, ...]:
        del session_id
        return ()

    def load_persisted_run_result(
        self,
        *,
        session_id: str,
        run_id: str,
    ) -> AnalysisRunResult:
        del session_id, run_id
        return build_result()

    def run_full_analysis(self, **kwargs: object) -> AnalysisRunResult:
        self.last_call = ("full", kwargs)
        return build_result()

    def run_ats_only(self, **kwargs: object) -> AnalysisRunResult:
        self.last_call = ("ats_only", kwargs)
        return build_result()

    def run_interview_only(self, **kwargs: object) -> AnalysisRunResult:
        self.last_call = ("interview_only", kwargs)
        return build_result()

    def run_cover_letter_only(self, **kwargs: object) -> AnalysisRunResult:
        self.last_call = ("cover_letter_only", kwargs)
        return build_result()

    def rerun_cv_rewrite(self, **kwargs: object) -> AnalysisRunResult:
        self.last_call = ("cv_rewrite_rerun", kwargs)
        return build_result()

    def rerun_cover_letters(self, **kwargs: object) -> AnalysisRunResult:
        self.last_call = ("cover_letter_rerun", kwargs)
        return build_result()

    def rerun_interview_prep(self, **kwargs: object) -> AnalysisRunResult:
        self.last_call = ("interview_prep_rerun", kwargs)
        return build_result()


class DummyUpload:
    name = "resume.pdf"

    def getbuffer(self) -> memoryview:
        return memoryview(b"resume")


@dataclass
class FakeMessagePlaceholder:
    markdown_calls: list[str]

    def markdown(self, body: str, *, unsafe_allow_html: bool = False) -> str:
        assert unsafe_allow_html is True
        self.markdown_calls.append(body)
        return body


def build_result() -> AnalysisRunResult:
    now = datetime(2026, 3, 21, 18, 0, tzinfo=UTC)
    return AnalysisRunResult(
        session=SessionState(
            session_id="session-123",
            status="completed",
            created_at=now,
            updated_at=now,
        )
    )


def test_validate_run_inputs_requires_cv_upload() -> None:
    error = _validate_run_inputs(
        SetupState(
            flow_key="full",
            cv_uploaded=None,
            job_description_mode="paste",
            job_description_text="role text",
            job_description_uploaded=None,
            requested_tones=("formal", "concise"),
        )
    )

    assert error == "Upload a CV to continue."


def test_validate_run_inputs_requires_job_description_for_full_flow() -> None:
    error = _validate_run_inputs(
        SetupState(
            flow_key="full",
            cv_uploaded=DummyUpload(),
            job_description_mode="paste",
            job_description_text="   ",
            job_description_uploaded=None,
            requested_tones=("formal", "concise"),
        )
    )

    assert error == "Add the job description to continue."


def test_validate_run_inputs_requires_job_description_for_cover_letter_only_flow() -> None:
    error = _validate_run_inputs(
        SetupState(
            flow_key="cover_letter_only",
            cv_uploaded=DummyUpload(),
            job_description_mode="paste",
            job_description_text="   ",
            job_description_uploaded=None,
            requested_tones=("formal",),
        )
    )

    assert error == "Add the job description to continue."


def test_build_environment_sidebar_items_lists_models_and_runtime_settings() -> None:
    settings = AppSettings.model_validate(
        {
            "OPENAI_API_KEY": "test-key",
            "GROUNDING_REVIEW_MODEL": "gpt-review",
        }
    )

    items = _build_environment_sidebar_items(settings)

    assert ("Model", settings.openai_model) in items
    assert ("Review model", "gpt-review") in items
    assert ("Embedding model", settings.embedding_model) in items


def test_validate_run_inputs_allows_ats_only_without_job_description() -> None:
    error = _validate_run_inputs(
        SetupState(
            flow_key="ats_only",
            cv_uploaded=DummyUpload(),
            job_description_mode="paste",
            job_description_text="",
            job_description_uploaded=None,
            requested_tones=("formal", "concise"),
        )
    )

    assert error is None


def test_assess_setup_state_reports_ready_guidance_for_ats_only_without_role() -> None:
    assessment = _assess_setup_state(
        SetupState(
            flow_key="ats_only",
            cv_uploaded=DummyUpload(),
            job_description_mode="paste",
            job_description_text="",
            job_description_uploaded=None,
            requested_tones=("formal", "concise"),
        )
    )

    assert assessment.is_ready is True
    assert assessment.blocking_error is None
    assert (
        assessment.guidance
        == "Ready. Add a job description if you want ATS feedback tied to a role."
    )


@pytest.mark.parametrize(
    ("flow_key", "expected_method"),
    [
        ("full", "full"),
        ("ats_only", "ats_only"),
        ("interview_only", "interview_only"),
        ("cover_letter_only", "cover_letter_only"),
    ],
)
def test_execute_analysis_routes_to_expected_orchestrator_method(
    flow_key: str,
    expected_method: str,
) -> None:
    orchestrator = FakeOrchestrator()
    run_inputs = RunInputs(
        flow_key=cast(FlowKey, flow_key),
        cv_file_path=Path("resume.pdf"),
        job_description_text="role text",
        job_description_file_path=None,
        requested_tones=("formal", "concise"),
    )

    execute_analysis(orchestrator, run_inputs)

    assert orchestrator.last_call is not None
    method_name, payload = orchestrator.last_call
    assert method_name == expected_method
    assert payload["cv_file_path"] == Path("resume.pdf")


def test_execute_analysis_passes_cover_letter_tones_to_full_flow() -> None:
    orchestrator = FakeOrchestrator()
    run_inputs = RunInputs(
        flow_key="full",
        cv_file_path=Path("resume.pdf"),
        job_description_text="role text",
        job_description_file_path=None,
        requested_tones=("formal", "tech_focused"),
    )

    execute_analysis(orchestrator, run_inputs)

    assert orchestrator.last_call == (
        "full",
        {
            "cv_file_path": Path("resume.pdf"),
            "job_description_text": "role text",
            "job_description_file_path": None,
            "requested_tones": ("formal", "tech_focused"),
        },
    )


def test_execute_analysis_passes_cover_letter_tones_to_cover_letter_only_flow() -> None:
    orchestrator = FakeOrchestrator()
    run_inputs = RunInputs(
        flow_key="cover_letter_only",
        cv_file_path=Path("resume.pdf"),
        job_description_text="role text",
        job_description_file_path=None,
        requested_tones=("formal", "tech_focused"),
    )

    execute_analysis(orchestrator, run_inputs)

    assert orchestrator.last_call == (
        "cover_letter_only",
        {
            "cv_file_path": Path("resume.pdf"),
            "job_description_text": "role text",
            "job_description_file_path": None,
            "requested_tones": ("formal", "tech_focused"),
        },
    )


def test_execute_analysis_reuses_supplied_settings_for_orchestrator(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_settings: list[AppSettings | None] = []
    settings = AppSettings(OPENAI_API_KEY="test-key")

    monkeypatch.setattr(
        streamlit_app,
        "build_orchestrator",
        lambda supplied_settings=None: (
            captured_settings.append(supplied_settings) or FakeOrchestrator()
        ),
    )

    run_inputs = RunInputs(
        flow_key="full",
        cv_file_path=Path("resume.pdf"),
        job_description_text="role text",
        job_description_file_path=None,
        requested_tones=("formal", "concise"),
    )

    streamlit_app._execute_analysis(run_inputs, settings=settings)

    assert captured_settings == [settings]


def test_build_run_inputs_allows_ats_only_upload_mode_without_job_description(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    persisted_paths = [Path("temp-cv.pdf")]

    def fake_persist(uploaded_file: DummyUpload, *, prefix: str) -> Path:
        return persisted_paths[0] if prefix == "cv" else Path("job-description.pdf")

    monkeypatch.setattr("ai_cv_assistant.ui.streamlit_app.persist_uploaded_file", fake_persist)

    run_inputs, temp_paths = _build_run_inputs(
        SetupState(
            flow_key="ats_only",
            cv_uploaded=DummyUpload(),
            job_description_mode="upload",
            job_description_text="",
            job_description_uploaded=None,
            requested_tones=("formal", "concise"),
        )
    )

    assert run_inputs.job_description_file_path is None
    assert run_inputs.job_description_text is None
    assert temp_paths == [Path("temp-cv.pdf")]


def test_build_run_inputs_cleans_up_staged_files_when_job_upload_staging_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cleaned_paths: list[Path] = []
    staged_cv_path = Path("temp-cv.pdf")

    def fake_persist(uploaded_file: DummyUpload, *, prefix: str) -> Path:
        if prefix == "cv":
            return staged_cv_path
        raise OSError("disk full")

    monkeypatch.setattr("ai_cv_assistant.ui.streamlit_app.persist_uploaded_file", fake_persist)
    monkeypatch.setattr(
        "ai_cv_assistant.ui.streamlit_app.cleanup_temp_files",
        lambda paths: cleaned_paths.extend(paths),
    )

    with pytest.raises(OSError, match="disk full"):
        _build_run_inputs(
            SetupState(
                flow_key="full",
                cv_uploaded=DummyUpload(),
                job_description_mode="upload",
                job_description_text="",
                job_description_uploaded=DummyUpload(),
                requested_tones=("formal", "concise"),
            )
        )

    assert cleaned_paths == [staged_cv_path]


def test_progress_value_from_log_message_parses_full_stage_updates() -> None:
    progress = _progress_value_from_log_message(
        "full",
        "[INFO] Session abc: stage 3/8 extract candidate profile",
    )

    assert progress is not None
    assert progress.value == 30
    assert progress.text == "Step 4/12: Extracting candidate profile..."
    assert progress.allow_regress is False


def test_progress_value_from_log_message_maps_interview_only_service_updates() -> None:
    progress = _progress_value_from_log_message(
        "interview_only",
        "[INFO] Session abc: starting interview prep generation",
    )

    assert progress is not None
    assert progress.value == 81
    assert progress.text == "Step 6/10: Starting interview prep generation..."
    assert progress.allow_regress is False


def test_progress_value_from_log_message_maps_cover_letter_only_service_updates() -> None:
    progress = _progress_value_from_log_message(
        "cover_letter_only",
        "[INFO] Session abc: stage 5/5 generate cover letters and run trust check",
    )

    assert progress is not None
    assert progress.value == 79
    assert progress.text == "Step 6/10: Writing cover letters..."
    assert progress.allow_regress is False


def test_progress_value_from_log_message_ignores_stage_complete_messages() -> None:
    progress = _progress_value_from_log_message(
        "full",
        "[INFO] Session abc: stage 4/8 complete",
    )

    assert progress is None


def test_progress_value_from_log_message_maps_retry_with_regression() -> None:
    progress = _progress_value_from_log_message(
        "full",
        "[INFO] Session abc: retrying Interview prep (1 of 2)",
    )

    assert progress is not None
    assert progress.value == 85
    assert progress.allow_regress is True
    assert progress.text == "Retrying Interview prep (1/2) after trust-check findings..."
    assert progress.retry_artifact == "Interview prep"
    assert progress.retry_current == 1
    assert progress.retry_total == 2


def test_progress_value_from_log_message_maps_draft_attempt_with_retry_count() -> None:
    progress = _progress_value_from_log_message(
        "full",
        "[INFO] Session abc: interview prep draft attempt 2 of 3",
    )

    assert progress is not None
    assert progress.value == 87
    assert progress.text == "Step 9/12: Generating interview prep draft (attempt 2/3)..."
    assert progress.allow_regress is True
    assert progress.retry_artifact == "Interview prep"
    assert progress.retry_current == 2
    assert progress.retry_total == 3


def test_progress_value_from_log_message_clears_retry_when_artifact_ready() -> None:
    progress = _progress_value_from_log_message(
        "full",
        "[INFO] Session abc: cover letter artifact ready",
    )

    assert progress is not None
    assert progress.clear_retry_artifact == "Cover letter"


def test_run_progress_bar_markup_stops_running_animation_after_completion() -> None:
    running_markup = _run_progress_bar_markup(44, state="running")
    complete_markup = _run_progress_bar_markup(100, state="complete")

    assert "cc-run-progress-bar is-running" in running_markup
    assert "width: max(44%, var(--cc-progress-pill-min));" in running_markup
    assert "cc-run-progress-bar is-complete" in complete_markup
    assert "width: max(100%, var(--cc-progress-pill-min));" in complete_markup


def test_run_progress_markup_announces_status_and_uses_failed_error_label() -> None:
    running_markup = progress_module._run_progress_markup(
        "Generating CV rewrite draft...",
        state="running",
    )
    error_markup = progress_module._run_progress_markup(
        "Review could not finish",
        state="error",
    )

    assert 'role="status"' in running_markup
    assert 'aria-live="polite"' in running_markup
    assert 'aria-atomic="true"' in running_markup
    assert 'aria-busy="true"' in running_markup
    assert "Failed" in error_markup
    assert 'aria-busy="false"' in error_markup


def test_render_scroll_focus_script_uses_bounded_request_animation_frame(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rendered_scripts: list[str] = []

    monkeypatch.setattr(
        "ai_cv_assistant.ui.streamlit_app.component_html",
        lambda body, **kwargs: rendered_scripts.append(str(body)),
    )

    streamlit_app._render_scroll_focus_script(".cc-run-progress", offset=20)

    assert len(rendered_scripts) == 1
    assert "requestAnimationFrame" in rendered_scripts[0]
    assert "setInterval" not in rendered_scripts[0]


def test_streamlit_progress_logger_streams_messages_and_updates_progress() -> None:
    message_placeholder = FakeMessagePlaceholder(markdown_calls=[])
    progress_ui = RunProgressUI("full", message_placeholder)
    progress_logger = logging.getLogger("ai_cv_assistant")
    previous_level = progress_logger.level
    logger_with_handler, captured_previous_level, handler = attach_streamlit_progress_logger(
        progress_ui
    )

    try:
        logger_with_handler.info("Session abc: stage 4/8 run ATS audit")
    finally:
        detach_streamlit_progress_logger(logger_with_handler, captured_previous_level, handler)

    assert previous_level == captured_previous_level
    assert not any("[INFO]" in message for message in message_placeholder.markdown_calls)
    assert "Running ATS audit" in message_placeholder.markdown_calls[-1]
    assert "Step 5/12" not in message_placeholder.markdown_calls[-1]
    assert "cc-run-progress-bar is-running" in message_placeholder.markdown_calls[-1]
    assert "width: max(42%, var(--cc-progress-pill-min));" in message_placeholder.markdown_calls[-1]
    assert progress_logger.level == previous_level


def test_streamlit_progress_logger_accepts_worker_thread_retry_updates() -> None:
    message_placeholder = FakeMessagePlaceholder(markdown_calls=[])
    progress_ui = RunProgressUI("full", message_placeholder)
    progress_logger, captured_previous_level, handler = attach_streamlit_progress_logger(
        progress_ui
    )

    def emit_retry_log() -> None:
        progress_logger.info("Session abc: cover letter draft attempt 2 of 3")

    worker = threading.Thread(target=emit_retry_log, name="progress-worker")
    worker.start()
    worker.join(timeout=5)

    detach_streamlit_progress_logger(progress_logger, captured_previous_level, handler)

    assert worker.is_alive() is False
    assert progress_ui.current_message == "Generating cover letter draft (attempt 2/3)..."
    assert (
        "Generating cover letter draft (attempt 2/3)..." in message_placeholder.markdown_calls[-1]
    )


def test_run_progress_ui_binds_streamlit_context_for_worker_thread(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    attached_threads: list[str] = []
    worker_thread_name: dict[str, str | None] = {"value": None}

    monkeypatch.setattr(
        progress_module, "get_script_run_ctx", lambda suppress_warning=True: object()
    )
    progress_ui = RunProgressUI("full", FakeMessagePlaceholder(markdown_calls=[]))

    def fake_get_script_run_ctx(*, suppress_warning: bool = True) -> object | None:
        if threading.current_thread().name == "progress-worker":
            worker_thread_name["value"] = threading.current_thread().name
            return None
        return object()

    def fake_add_script_run_ctx(
        thread: threading.Thread | None = None, ctx: object | None = None
    ) -> object:
        attached_threads.append((thread or threading.current_thread()).name)
        return thread or threading.current_thread()

    monkeypatch.setattr(progress_module, "get_script_run_ctx", fake_get_script_run_ctx)
    monkeypatch.setattr(progress_module, "add_script_run_ctx", fake_add_script_run_ctx)

    worker = threading.Thread(
        target=lambda: progress_ui.append_log_message(
            "[INFO] Session abc: cover letter draft attempt 2 of 3"
        ),
        name="progress-worker",
    )
    worker.start()
    worker.join(timeout=5)

    assert worker.is_alive() is False
    assert worker_thread_name["value"] == "progress-worker"
    assert attached_threads == ["progress-worker"]


def test_run_progress_ui_allows_retry_rollbacks() -> None:
    message_placeholder = FakeMessagePlaceholder(markdown_calls=[])
    progress_ui = RunProgressUI("full", message_placeholder)

    progress_ui.set_progress(94, "Step 11/12: Saving trust-check results...")
    progress_ui.append_log_message("[INFO] Session abc: retrying Interview prep (1 of 2)")

    assert progress_ui.current_value == 85
    assert (
        progress_ui.current_message == "Retrying Interview prep (1/2) after trust-check findings..."
    )


def test_run_progress_ui_keeps_retry_status_visible_during_retry_work() -> None:
    message_placeholder = FakeMessagePlaceholder(markdown_calls=[])
    progress_ui = RunProgressUI("full", message_placeholder)

    progress_ui.append_log_message(
        "[INFO] Session abc: retrying CV rewrite generation after schema/parsing failure"
    )
    progress_ui.append_log_message("[INFO] Session abc: cv rewrite draft attempt 2 of 3")

    retry_state = progress_ui.active_stage_retries[6]
    assert retry_state.artifact == "CV rewrite"
    assert retry_state.current == 2
    assert retry_state.total == 3
    assert progress_ui.current_message == "Generating CV rewrite draft (attempt 2/3)..."


def test_run_progress_ui_prioritizes_earliest_active_parallel_stage() -> None:
    message_placeholder = FakeMessagePlaceholder(markdown_calls=[])
    progress_ui = RunProgressUI("full", message_placeholder)

    progress_ui.append_log_message("[INFO] Session abc: stage 4/8 run ATS audit")
    progress_ui.append_log_message("[INFO] Session abc: stage 5/8 run match analysis")
    progress_ui.append_log_message("[INFO] Session abc: stage 6/8 generate CV rewrite")

    assert progress_ui.current_value == 42
    assert progress_ui.current_message == "Running ATS audit..."


def test_run_progress_ui_advances_to_next_parallel_stage_when_earliest_completes() -> None:
    message_placeholder = FakeMessagePlaceholder(markdown_calls=[])
    progress_ui = RunProgressUI("full", message_placeholder)

    progress_ui.append_log_message("[INFO] Session abc: stage 4/8 run ATS audit")
    progress_ui.append_log_message("[INFO] Session abc: stage 5/8 run match analysis")
    progress_ui.append_log_message("[INFO] Session abc: stage 4/8 complete")

    assert progress_ui.current_value == 56
    assert progress_ui.current_message == "Running match analysis..."


def test_run_progress_ui_clears_retry_status_when_retry_section_finishes() -> None:
    message_placeholder = FakeMessagePlaceholder(markdown_calls=[])
    progress_ui = RunProgressUI("full", message_placeholder)

    progress_ui.append_log_message(
        "[INFO] Session abc: retrying Cover letter generation after validation feedback"
    )
    progress_ui.append_log_message("[INFO] Session abc: cover letter draft attempt 2 of 3")
    progress_ui.append_log_message("[INFO] Session abc: cover letter artifact ready")

    assert 7 not in progress_ui.active_stage_retries
    assert progress_ui.current_message == "Cover letters ready."


def test_run_progress_ui_clears_retry_status_when_run_moves_past_blocked_section() -> None:
    message_placeholder = FakeMessagePlaceholder(markdown_calls=[])
    progress_ui = RunProgressUI("full", message_placeholder)

    progress_ui.append_log_message(
        "[INFO] Session abc: retrying Interview prep after mechanical validation failure"
    )
    progress_ui.append_log_message("[INFO] Session abc: running final claim validation")

    assert 8 not in progress_ui.active_stage_retries
    assert progress_ui.current_message == "Running trust check..."


def test_run_progress_ui_limits_retry_context_to_selected_earliest_stage() -> None:
    message_placeholder = FakeMessagePlaceholder(markdown_calls=[])
    progress_ui = RunProgressUI("full", message_placeholder)

    progress_ui.append_log_message("[INFO] Session abc: stage 4/8 run ATS audit")
    progress_ui.append_log_message(
        "[INFO] Session abc: retrying CV rewrite generation after schema/parsing failure"
    )
    progress_ui.append_log_message("[INFO] Session abc: cv rewrite draft attempt 2 of 3")

    assert progress_ui.current_message == "Running ATS audit..."


def test_run_progress_ui_formats_single_retry_message_for_same_stage_follow_up() -> None:
    message_placeholder = FakeMessagePlaceholder(markdown_calls=[])
    progress_ui = RunProgressUI("full", message_placeholder)

    progress_ui.append_log_message(
        "[INFO] Session abc: retrying CV rewrite generation after schema/parsing failure"
    )
    progress_ui.append_log_message("[INFO] Session abc: cv rewrite draft generated")

    assert progress_ui.current_message == "CV rewrite retry: Validating CV rewrite evidence..."


def test_run_progress_ui_strips_step_prefix_from_displayed_message() -> None:
    message_placeholder = FakeMessagePlaceholder(markdown_calls=[])
    progress_ui = RunProgressUI("full", message_placeholder)

    progress_ui.set_progress(42, "Step 5/12: Running ATS audit...")

    assert progress_ui.current_message == "Running ATS audit..."
    assert "Step 5/12" not in message_placeholder.markdown_calls[-1]
    assert "Running ATS audit..." in message_placeholder.markdown_calls[-1]


def test_queue_analysis_run_marks_run_requested_and_stores_setup_state(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session_state: dict[str, object] = {}
    monkeypatch.setattr("ai_cv_assistant.ui.streamlit_app.st.session_state", session_state)

    setup_state = SetupState(
        flow_key="full",
        cv_uploaded=DummyUpload(),
        job_description_mode="paste",
        job_description_text="role text",
        job_description_uploaded=None,
        requested_tones=("formal",),
    )

    assert _queue_analysis_run(setup_state) is True

    assert session_state["cv_assistant_run_setup_state"] == setup_state
    assert session_state["cv_assistant_run_requested"] is True
    assert session_state["cv_assistant_run_in_progress"] is True
    assert session_state["cv_assistant_run_progress_flow"] == "full"
    assert session_state["cv_assistant_run_progress_message"] == "Preparing review"
    assert session_state["cv_assistant_run_progress_value"] == 0
    assert session_state["cv_assistant_run_progress_status"] == "running"


def test_ensure_terminal_progress_logging_adds_single_named_handler() -> None:
    progress_logger = logging.getLogger("ai_cv_assistant")
    original_handlers = list(progress_logger.handlers)
    original_level = progress_logger.level
    original_propagate = progress_logger.propagate

    for handler in list(progress_logger.handlers):
        if getattr(handler, "name", "") == "career_copilot_terminal_progress":
            progress_logger.removeHandler(handler)

    try:
        ensure_terminal_progress_logging()
        ensure_terminal_progress_logging()

        matching_handlers = [
            handler
            for handler in progress_logger.handlers
            if getattr(handler, "name", "") == "career_copilot_terminal_progress"
        ]
        assert len(matching_handlers) == 1
        assert progress_logger.level == logging.INFO
        assert progress_logger.propagate is False
    finally:
        progress_logger.handlers = original_handlers
        progress_logger.setLevel(original_level)
        progress_logger.propagate = original_propagate


def test_render_run_feedback_ignores_result_warnings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    warning_calls: list[str] = []

    class FakeBlock:
        def __enter__(self) -> FakeBlock:
            return self

        def __exit__(self, exc_type: object, exc: object, tb: object) -> bool:
            return False

    monkeypatch.setattr(
        "ai_cv_assistant.ui.streamlit_app.st.container",
        lambda *args, **kwargs: FakeBlock(),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.streamlit_app.st.warning",
        lambda message, *args, **kwargs: warning_calls.append(str(message)),
    )
    monkeypatch.setattr("ai_cv_assistant.ui.streamlit_app.st.error", lambda *args, **kwargs: None)
    monkeypatch.setattr("ai_cv_assistant.ui.streamlit_app.st.info", lambda *args, **kwargs: None)

    _render_run_feedback(
        replace(build_result(), warnings=("Check the dates.",)),
        None,
    )

    assert warning_calls == []


def test_render_run_feedback_prioritizes_run_error_and_keeps_last_result_note(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    error_calls: list[str] = []
    info_calls: list[str] = []
    warning_calls: list[str] = []

    class FakeBlock:
        def __enter__(self) -> FakeBlock:
            return self

        def __exit__(self, exc_type: object, exc: object, tb: object) -> bool:
            return False

    monkeypatch.setattr(
        "ai_cv_assistant.ui.streamlit_app.st.container",
        lambda *args, **kwargs: FakeBlock(),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.streamlit_app.st.error",
        lambda message, *args, **kwargs: error_calls.append(str(message)),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.streamlit_app.st.info",
        lambda message, *args, **kwargs: info_calls.append(str(message)),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.streamlit_app.st.warning",
        lambda message, *args, **kwargs: warning_calls.append(str(message)),
    )

    _render_run_feedback(
        replace(build_result(), warnings=("Check the dates.",)),
        "Review service unavailable.",
    )

    assert error_calls == ["Review service unavailable."]
    assert info_calls == [
        "Your last completed review is still shown below. Fix the issue, then rerun."
    ]
    assert warning_calls == []


def test_render_review_setup_places_ready_check_below_setup_columns(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stack: list[str] = []
    markdown_events: list[tuple[tuple[str, ...], str]] = []

    class FakeBlock:
        def __init__(self, name: str) -> None:
            self.name = name

        def __enter__(self) -> FakeBlock:
            stack.append(self.name)
            return self

        def __exit__(self, exc_type: object, exc: object, tb: object) -> bool:
            stack.pop()
            return False

    def fake_container(*, key: str | None = None, border: bool = False) -> FakeBlock:
        suffix = key if key is not None else ("borderless" if not border else "container")
        return FakeBlock(f"container:{suffix}")

    def fake_columns(spec: object, *, gap: str | None = None) -> tuple[FakeBlock, ...]:
        if spec == 3 or spec == (0.94, 1.14, 0.92):
            return (FakeBlock("cv_col"), FakeBlock("role_col"), FakeBlock("tone_col"))
        if spec == (0.96, 1.04):
            return (FakeBlock("cv_col"), FakeBlock("role_col"))
        raise AssertionError(f"Unexpected columns spec: {spec!r}")

    monkeypatch.setattr(
        "ai_cv_assistant.ui.streamlit_app.render_section_intro", lambda *args, **kwargs: None
    )
    monkeypatch.setattr("ai_cv_assistant.ui.streamlit_app.st.container", fake_container)
    monkeypatch.setattr("ai_cv_assistant.ui.streamlit_app.st.columns", fake_columns)
    monkeypatch.setattr(
        "ai_cv_assistant.ui.streamlit_app.st.markdown",
        lambda markup, **kwargs: markdown_events.append((tuple(stack), markup)),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.streamlit_app.st.radio",
        lambda label, *args, **kwargs: "full" if label == "Review type" else "paste",
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.streamlit_app.st.file_uploader", lambda *args, **kwargs: None
    )
    monkeypatch.setattr("ai_cv_assistant.ui.streamlit_app.st.text_area", lambda *args, **kwargs: "")
    monkeypatch.setattr(
        "ai_cv_assistant.ui.setup.st.popover",
        lambda *args, **kwargs: FakeBlock("tone-popover"),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.setup.st.form", lambda *args, **kwargs: FakeBlock("action-form")
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.setup.st.form_submit_button", lambda *args, **kwargs: False
    )
    monkeypatch.setattr("ai_cv_assistant.ui.setup.st.pills", lambda *args, **kwargs: ["formal"])
    monkeypatch.setattr("ai_cv_assistant.ui.streamlit_app.st.caption", lambda *args, **kwargs: None)
    monkeypatch.setattr("ai_cv_assistant.ui.streamlit_app.st.session_state", {})

    _render_review_setup(None)

    step_three_event = next(event for event in markdown_events if "Cover Letter Tone" in event[1])
    ready_event = next(event for event in markdown_events if "Blocked" in event[1])

    assert f"container:{SETUP_MAIN_KEY}" in step_three_event[0]
    assert "tone_col" in step_three_event[0]
    assert f"container:{ACTION_BAND_KEY}" in ready_event[0]
    assert f"container:{SETUP_MAIN_KEY}" not in ready_event[0]
    assert "cv_col" not in ready_event[0]
    assert "role_col" not in ready_event[0]
    assert "tone_col" not in ready_event[0]


def test_render_review_setup_places_progress_region_outside_expander_content(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stack: list[str] = []
    empty_stacks: list[tuple[str, ...]] = []

    class FakeBlock:
        def __init__(self, name: str) -> None:
            self.name = name

        def __enter__(self) -> FakeBlock:
            stack.append(self.name)
            return self

        def __exit__(self, exc_type: object, exc: object, tb: object) -> bool:
            stack.pop()
            return False

    def fake_container(*, key: str | None = None, border: bool = False) -> FakeBlock:
        suffix = key if key is not None else ("borderless" if not border else "container")
        return FakeBlock(f"container:{suffix}")

    monkeypatch.setattr(
        "ai_cv_assistant.ui.streamlit_app.render_section_intro", lambda *args, **kwargs: None
    )
    monkeypatch.setattr("ai_cv_assistant.ui.streamlit_app.st.container", fake_container)
    monkeypatch.setattr(
        "ai_cv_assistant.ui.streamlit_app.st.expander",
        lambda *args, **kwargs: FakeBlock("expander:fresh-review"),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.streamlit_app.st.columns",
        lambda spec, **kwargs: (
            (FakeBlock("cv_col"), FakeBlock("role_col"), FakeBlock("tone_col"))
            if spec == (0.94, 1.14, 0.92)
            else (_ for _ in ()).throw(AssertionError(f"Unexpected columns spec: {spec!r}"))
        ),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.streamlit_app.st.markdown", lambda *args, **kwargs: None
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.streamlit_app.st.radio",
        lambda label, *args, **kwargs: "full" if label == "Review type" else "paste",
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.streamlit_app.st.file_uploader", lambda *args, **kwargs: None
    )
    monkeypatch.setattr("ai_cv_assistant.ui.streamlit_app.st.text_area", lambda *args, **kwargs: "")
    monkeypatch.setattr(
        "ai_cv_assistant.ui.setup.st.popover",
        lambda *args, **kwargs: FakeBlock("tone-popover"),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.setup.st.form", lambda *args, **kwargs: FakeBlock("action-form")
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.setup.st.form_submit_button", lambda *args, **kwargs: False
    )
    monkeypatch.setattr("ai_cv_assistant.ui.setup.st.pills", lambda *args, **kwargs: ["formal"])
    monkeypatch.setattr("ai_cv_assistant.ui.streamlit_app.st.caption", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        "ai_cv_assistant.ui.streamlit_app.st.empty",
        lambda: empty_stacks.append(tuple(stack)) or object(),
    )
    monkeypatch.setattr("ai_cv_assistant.ui.streamlit_app.st.session_state", {})

    _render_review_setup(build_result())

    assert empty_stacks == [("container:cc-progress-region",)]


def test_render_active_progress_if_needed_uses_shared_progress_card_markup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    markdown_calls: list[str] = []

    class FakeBlock:
        def markdown(self, body: str, **kwargs: object) -> None:
            markdown_calls.append(str(body))

    monkeypatch.setattr(
        "ai_cv_assistant.ui.streamlit_app.st.session_state",
        {
            "cv_assistant_run_in_progress": True,
            "cv_assistant_run_progress_message": "Reading your CV carefully...",
            "cv_assistant_run_progress_value": 6,
            "cv_assistant_run_progress_status": "running",
        },
    )

    _render_active_progress_if_needed(cast(DeltaGenerator, FakeBlock()))

    assert len(markdown_calls) == 1
    assert 'class="cc-run-progress is-running"' in markdown_calls[0]
    assert 'class="cc-run-progress__topline"' in markdown_calls[0]
    assert "Reading your CV carefully..." in markdown_calls[0]
    assert "width: max(6%, var(--cc-progress-pill-min));" in markdown_calls[0]
