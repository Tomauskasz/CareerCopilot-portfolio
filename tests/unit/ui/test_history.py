from __future__ import annotations

from datetime import UTC, datetime

from ai_cv_assistant.schemas.session import SessionStatus
from ai_cv_assistant.schemas.workspace import RunSummary, SessionSummary, WorkspaceFlowKey
from ai_cv_assistant.ui.history import (
    build_session_history_rows,
    build_session_run_rows,
    coerce_active_run_selection,
    format_history_timestamp,
    run_summary_label,
    session_summary_label,
)
from ai_cv_assistant.ui.state import ActiveRunSelection


def build_session_summary(
    *,
    session_id: str,
    active_run_id: str | None = None,
    status: SessionStatus = "completed",
) -> SessionSummary:
    timestamp = datetime(2026, 4, 11, 14, 30, tzinfo=UTC)
    return SessionSummary(
        session_id=session_id,
        status=status,
        created_at=timestamp,
        updated_at=timestamp,
        active_run_id=active_run_id,
    )


def build_run_summary(
    *,
    session_id: str,
    run_id: str,
    flow_key: WorkspaceFlowKey = "full",
    status: SessionStatus = "completed",
    warning_count: int = 0,
    completed: bool = True,
    error_message: str | None = None,
) -> RunSummary:
    started_at = datetime(2026, 4, 11, 14, 0, tzinfo=UTC)
    completed_at = datetime(2026, 4, 11, 14, 15, tzinfo=UTC) if completed else None
    return RunSummary(
        session_id=session_id,
        run_id=run_id,
        flow_key=flow_key,
        status=status,
        started_at=started_at,
        completed_at=completed_at,
        warning_count=warning_count,
        latest_result_metrics={},
        error_message=error_message,
    )


def test_session_summary_label_includes_status() -> None:
    summary = build_session_summary(session_id="session-001", status="completed_with_warnings")

    assert session_summary_label(summary) == "session-001 · Completed With Warnings"


def test_run_summary_label_uses_flow_label_and_run_id() -> None:
    summary = build_run_summary(
        session_id="session-001", run_id="run-001", flow_key="cover_letter_only"
    )

    assert run_summary_label(summary) == "Cover Letters · run-001"


def test_run_summary_label_uses_rerun_flow_label_and_run_id() -> None:
    summary = build_run_summary(
        session_id="session-001",
        run_id="run-001",
        flow_key="cover_letter_rerun",
    )

    assert run_summary_label(summary) == "Cover Letters Rerun · run-001"


def test_build_session_history_rows_marks_selected_session() -> None:
    session = build_session_summary(session_id="session-001", active_run_id="run-002")

    rows = build_session_history_rows([session], selected_session_id="session-001")

    assert len(rows) == 1
    assert rows[0].title == "session-001 · Completed"
    assert rows[0].meta == "Updated 2026-04-11 14:30 · Active run run-002"
    assert rows[0].is_selected is True


def test_build_session_run_rows_include_warning_badge_and_finished_time() -> None:
    run = build_run_summary(
        session_id="session-001",
        run_id="run-001",
        warning_count=2,
        error_message="warning present",
    )

    rows = build_session_run_rows([run], selected_run_id="run-001")

    assert rows[0].title == "Full Review · run-001"
    assert rows[0].meta == "Completed · Started 2026-04-11 14:00 · Finished 2026-04-11 14:15"
    assert rows[0].metrics == ()
    assert rows[0].warning_badge == "2 warnings"
    assert rows[0].error_message == "warning present"
    assert rows[0].is_selected is True


def test_coerce_active_run_selection_prefers_requested_valid_run() -> None:
    sessions = [build_session_summary(session_id="session-001", active_run_id="run-002")]
    runs = [
        build_run_summary(session_id="session-001", run_id="run-001"),
        build_run_summary(session_id="session-001", run_id="run-002"),
    ]

    selection = coerce_active_run_selection(
        sessions,
        runs,
        requested=ActiveRunSelection(session_id="session-001", run_id="run-001"),
    )

    assert selection == ActiveRunSelection(session_id="session-001", run_id="run-001")


def test_coerce_active_run_selection_falls_back_to_active_run() -> None:
    sessions = [build_session_summary(session_id="session-001", active_run_id="run-002")]
    runs = [
        build_run_summary(session_id="session-001", run_id="run-001"),
        build_run_summary(session_id="session-001", run_id="run-002"),
    ]

    selection = coerce_active_run_selection(
        sessions,
        runs,
        requested=ActiveRunSelection(session_id="session-001", run_id="missing"),
    )

    assert selection == ActiveRunSelection(session_id="session-001", run_id="run-002")


def test_coerce_active_run_selection_falls_back_to_first_available_session_and_run() -> None:
    sessions = [
        build_session_summary(session_id="session-002"),
        build_session_summary(session_id="session-001"),
    ]
    runs = [build_run_summary(session_id="session-002", run_id="run-003")]

    selection = coerce_active_run_selection(
        sessions,
        runs,
        requested=ActiveRunSelection(session_id="missing", run_id="missing"),
    )

    assert selection == ActiveRunSelection(session_id="session-002", run_id="run-003")


def test_coerce_active_run_selection_returns_empty_when_no_sessions_exist() -> None:
    selection = coerce_active_run_selection([], [])

    assert selection == ActiveRunSelection()


def test_format_history_timestamp_uses_compact_stable_format() -> None:
    value = datetime(2026, 4, 11, 9, 5, tzinfo=UTC)

    assert format_history_timestamp(value) == "2026-04-11 09:05"
